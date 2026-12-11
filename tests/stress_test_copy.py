"""Stress test and copy-paste comparison suite for PDFiu.

Usage:
    .venv/Scripts/python.exe tests/stress_test_copy.py [--win-clipboard] [path/to/file_or_dir ...]

Drop real PDFs into tests/copy_stress_pdfs/ (gitignored) or pass file/directory paths on the command line
to verify every page's Ctrl+A + Ctrl+C clipboard output against reference PDF text extractors.
"""

import argparse
import ctypes
from ctypes import wintypes
import difflib
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DROPIN_DIR = Path(__file__).resolve().parent / "copy_stress_pdfs"


def find_anomalies(text):
    issues = []
    for idx, ch in enumerate(text):
        code = ord(ch)
        if ch in "\n\t":
            continue
        if code < 32 or 0x7F <= code <= 0x9F:
            issues.append((idx, hex(code), repr(ch)))
        elif code in (0x00AD, 0x200B, 0x2028, 0x2029, 0xFEFF, 0xFFFE, 0xFFFF):
            issues.append((idx, hex(code), repr(ch)))
        elif 0xD800 <= code <= 0xDFFF:
            issues.append((idx, hex(code), "lone-surrogate"))
        elif 0xE000 <= code <= 0xF8FF:
            issues.append((idx, hex(code), "PUA"))
    return issues


def _split_source_pua_anomalies(copied, anomalies, plumber_raw, pypdf_raw):
    from pdf_ops import _COPY_REPLACE_MAP

    real_anomalies = []
    source_pua_notes = []
    seen_pua = set()
    for idx, code_hex, kind in anomalies:
        ch = chr(int(code_hex, 16)) if kind == "PUA" else ""
        if kind == "PUA" and ch not in _COPY_REPLACE_MAP and ch in plumber_raw and ch in pypdf_raw:
            snippet = copied[max(0, idx - 8):idx + 9].replace("\n", " ") if idx >= 0 else ch
            if (code_hex, snippet) not in seen_pua:
                seen_pua.add((code_hex, snippet))
                source_pua_notes.append(f"{code_hex} in {snippet!r}")
        else:
            real_anomalies.append((idx, code_hex, kind))
    return real_anomalies, source_pua_notes


def find_win32_anomalies(raw_cf_text):
    issues = []
    if "\r\r\n" in raw_cf_text:
        issues.append((-1, "CRLFx2", "double CR before LF"))
    for idx, ch in enumerate(raw_cf_text):
        if ch == "\r":
            if idx + 1 >= len(raw_cf_text) or raw_cf_text[idx + 1] != "\n":
                issues.append((idx, "0x0d", "lone CR"))
        elif ch == "\n":
            if idx == 0 or raw_cf_text[idx - 1] != "\r":
                issues.append((idx, "0x0a", "bare LF"))
    cleaned = raw_cf_text.replace("\r\n", "\n")
    issues.extend(find_anomalies(cleaned))
    return issues


class Win32Clipboard:
    CF_UNICODETEXT = 13

    def __init__(self, app):
        self.app = app
        self.user32 = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

        self.user32.OpenClipboard.argtypes = [wintypes.HWND]
        self.user32.OpenClipboard.restype = wintypes.BOOL
        self.user32.CloseClipboard.argtypes = []
        self.user32.CloseClipboard.restype = wintypes.BOOL
        self.user32.IsClipboardFormatAvailable.argtypes = [wintypes.UINT]
        self.user32.IsClipboardFormatAvailable.restype = wintypes.BOOL
        self.user32.GetClipboardData.argtypes = [wintypes.UINT]
        self.user32.GetClipboardData.restype = wintypes.HANDLE

        self.kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalLock.restype = ctypes.c_void_p
        self.kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalUnlock.restype = wintypes.BOOL
        self.kernel32.GlobalSize.argtypes = [wintypes.HGLOBAL]
        self.kernel32.GlobalSize.restype = ctypes.c_size_t

    def read_unicode(self):
        for _ in range(40):
            if self.user32.OpenClipboard(None):
                break
            self.app.processEvents()
            time.sleep(0.025)
        else:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self.user32.IsClipboardFormatAvailable(self.CF_UNICODETEXT):
                return None
            handle = self.user32.GetClipboardData(self.CF_UNICODETEXT)
            if not handle:
                return None
            ptr = self.kernel32.GlobalLock(handle)
            if not ptr:
                return None
            try:
                size = self.kernel32.GlobalSize(handle)
                raw = ctypes.string_at(ptr, size)
                text = raw.decode("utf-16-le", errors="replace")
                nul = text.find("\x00")
                return text[:nul] if nul >= 0 else text
            finally:
                self.kernel32.GlobalUnlock(handle)
        finally:
            self.user32.CloseClipboard()


def _build_synthetic_suite(tmp_dir):
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas

    cases = []

    # 1. Hyphenation & hard hyphens
    p1 = tmp_dir / "01_hyphenation_wrap.pdf"
    c = Canvas(str(p1), pagesize=(595, 842))
    c.setFont("Helvetica", 12)
    c.drawString(72, 760, "Esto es una pala-")
    c.drawString(72, 745, "bra dividida.")
    c.drawString(72, 725, "auto-moto")
    c.drawString(72, 710, "y 28001-")
    c.drawString(72, 695, "0000.")
    c.showPage()
    c.save()
    cases.append((
        "synth:01_hyphenation_wrap.pdf",
        p1,
        ["Esto es una palabra dividida.\nauto-moto\ny 28001-\n0000."],
    ))

    # 2. Spanish TrueType + ligatures + NFD + exotic spaces + symbols
    arial = Path(r"C:\Windows\Fonts\arial.ttf")
    if arial.exists():
        if "ArialCLIStress" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ArialCLIStress", str(arial)))
        p2 = tmp_dir / "02_spanish_ttf_unicode_ligatures.pdf"
        c = Canvas(str(p2), pagesize=(595, 842))
        c.setFont("ArialCLIStress", 11)
        c.drawString(60, 760, "Espa\u00f1ol: \u00e1\u00e9\u00ed\u00f3\u00fa\u00f1\u00fc \u00bf\u00a1 \u20ac \u2014 \u2013 m\u00b2 10\u00b3 \u00bd \u00ba \u00aa \u2122")
        c.drawString(60, 740, "Ligaduras: \ufb01gura \ufb02ujo o\ufb03cina a\ufb00aire")
        c.drawString(60, 720, "NFD: cafe\u0301 nin\u0303o | 100\u00a0\u20ac")
        c.showPage()
        c.save()
        cases.append((
            "synth:02_spanish_ttf_unicode_ligatures.pdf",
            p2,
            ["Español: áéíóúñü ¿¡ € — – m² 10³ ½ º ª ™\nLigaduras: figura flujo officina affaire\nNFD: café niño | 100 €"],
        ))

    # 3. Custom ToUnicode CMap with gremlins, PUA bullets, emoji surrogate pair
    p3 = tmp_dir / "03_tounicode_gremlins_pua_emoji.pdf"
    writer = PdfWriter()
    page = writer.add_blank_page(595, 842)
    entries = [
        ("01", "0048"),
        ("02", "006F"),
        ("03", "006C"),
        ("04", "0061"),
        ("05", "0020"),
        ("06", "D83DDE00"),
        ("07", "FB01"),
        ("08", "F0B7"),
        ("09", "F0FC"),
        ("0A", "00AD"),
        ("0B", "FEFF"),
        ("0C", "200B"),
        ("0D", "0000"),
        ("0E", "FFFE"),
        ("0F", "2028"),
    ]
    cmap_lines = [
        "/CIDInit /ProcSet findresource begin",
        "12 dict begin",
        "begincmap",
        "/CIDSystemInfo << /Registry (Adobe) /Ordering (UCS) /Supplement 0 >> def",
        "/CMapName /Adobe-Identity-UCS def",
        "/CMapType 2 def",
        "1 begincodespacerange",
        "<00> <FF>",
        "endcodespacerange",
        f"{len(entries)} beginbfchar",
        *[f"<{k}> <{v}>" for k, v in entries],
        "endbfchar",
        "endcmap",
        "CMapName currentdict /CMap defineresource pop",
        "end",
        "end",
    ]
    cmap = DecodedStreamObject()
    cmap.set_data("\n".join(cmap_lines).encode("ascii"))
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/FirstChar"): NumberObject(1),
        NameObject("/LastChar"): NumberObject(len(entries)),
        NameObject("/Widths"): ArrayObject([NumberObject(600)] * len(entries)),
        NameObject("/ToUnicode"): writer._add_object(cmap),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    })
    stream = DecodedStreamObject()
    stream.set_data(b"BT /F1 14 Tf 72 750 Td <010203040506050708090A0B0C0D0E0F0104> Tj ET")
    page[NameObject("/Contents")] = writer._add_object(stream)
    with open(p3, "wb") as handle:
        writer.write(handle)
    cases.append((
        "synth:03_tounicode_gremlins_pua_emoji.pdf",
        p3,
        ["Hola 😀 fi•✓\nHa"],
    ))

    # 4. Rotated pages 90 / 180 / 270
    p4 = tmp_dir / "04_rotated_pages.pdf"
    c = Canvas(str(p4), pagesize=(595, 842))
    for deg in (90, 180, 270):
        c.setFont("Helvetica", 13)
        c.drawString(72, 750, f"Pagina rotada {deg} grados")
        c.drawString(72, 725, "Segunda linea de control")
        c.showPage()
    c.save()
    writer = PdfWriter(clone_from=str(p4))
    for i, deg in enumerate((90, 180, 270)):
        writer.pages[i].rotate(deg)
    with open(p4, "wb") as handle:
        writer.write(handle)
    cases.append((
        "synth:04_rotated_pages.pdf",
        p4,
        [
            "Segunda linea de control\nPagina rotada 90 grados",
            "Pagina rotada 180 grados\nSegunda linea de control",
            "Pagina rotada 270 grados\nSegunda linea de control",
        ],
    ))

    # 5. Dense 10-page document
    p5 = tmp_dir / "05_dense_10pages.pdf"
    c = Canvas(str(p5), pagesize=(595, 842))
    expected_5 = []
    for p in range(10):
        c.setFont("Helvetica", 10)
        lines = []
        for row in range(38):
            line = f"Pag {p + 1:02d} Fila {row + 1:02d} - Valor {100 + row},50 EUR"
            c.drawString(50, 790 - row * 18, line)
            lines.append(line)
        c.showPage()
        expected_5.append("\n".join(lines))
    c.save()
    cases.append(("synth:05_dense_10pages.pdf", p5, expected_5))

    return cases


def _word_recall(reference_text, copied_text):
    ref_tokens = reference_text.split()
    if not ref_tokens:
        return 1.0 if not copied_text.strip() else 0.0
    copied_set = set(copied_text.split())
    hits = sum(1 for token in ref_tokens if token in copied_set)
    return hits / len(ref_tokens)


def _compare_external_page(copied, plumber_text, pypdf_text):
    from pdf_ops import sanitize_copied_text

    ref_plumber = sanitize_copied_text(plumber_text or "")
    ref_pypdf = sanitize_copied_text(pypdf_text or "")
    recall_plumber = _word_recall(ref_plumber, copied)
    recall_pypdf = _word_recall(ref_pypdf, copied)
    ratio_plumber = difflib.SequenceMatcher(None, " ".join(ref_plumber.split()), " ".join(copied.split())).ratio()
    return recall_plumber, recall_pypdf, ratio_plumber, ref_plumber


def run_stress(paths, *, win_clipboard=False):
    if not win_clipboard:
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    else:
        os.environ.pop("QT_QPA_PLATFORM", None)

    import pdfplumber
    from pypdf import PdfReader
    from PySide6.QtWidgets import QApplication
    import pdfiu

    app = QApplication.instance() or QApplication([])
    win32_cb = Win32Clipboard(app) if win_clipboard and sys.platform == "win32" else None
    prior_clipboard = win32_cb.read_unicode() if win32_cb is not None else None

    win = pdfiu.PDFiu(show_startup=False)
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        try:
            all_cases = _build_synthetic_suite(Path(tmp))
            for pdf_path in paths:
                all_cases.append((str(pdf_path), pdf_path, None))

            for label, pdf_path, expected_pages in all_cases:
                try:
                    win.open_path(pdf_path)
                    app.processEvents()
                except Exception as exc:
                    results.append((label, 0, 0, 1, 0.0, f"OPEN ERROR: {exc}", False))
                    continue

                plumber_pdf = pdfplumber.open(pdf_path)
                pypdf_reader = PdfReader(str(pdf_path))
                total_chars = 0
                total_anomalies = 0
                min_similarity = 1.0
                notes = []
                passed = True

                try:
                    for page_idx in range(win.count):
                        win.goto(page_idx)
                        app.processEvents()
                        win.view.clear_text()
                        selected = win.view.select_all_text()

                        plumber_raw = plumber_pdf.pages[page_idx].extract_text() or ""
                        pypdf_raw = pypdf_reader.pages[page_idx].extract_text() or ""

                        if not selected:
                            if plumber_raw.strip() or pypdf_raw.strip():
                                passed = False
                                notes.append(f"p{page_idx + 1}: PDFiu=empty vs ref non-empty")
                            else:
                                notes.append(f"p{page_idx + 1}: scanned/empty")
                            continue

                        if not win.view.copy_text():
                            passed = False
                            notes.append(f"p{page_idx + 1}: copy_text() returned False")
                            continue

                        app.processEvents()
                        copied = app.clipboard().text()
                        total_chars += len(copied)
                        anomalies = find_anomalies(copied)
                        if win32_cb is not None:
                            for _ in range(4):
                                app.processEvents()
                                time.sleep(0.015)
                            cf_raw = win32_cb.read_unicode() or ""
                            anomalies.extend(find_win32_anomalies(cf_raw))
                            if cf_raw.replace("\r\n", "\n") != copied:
                                passed = False
                                notes.append(f"p{page_idx + 1}: CF_UNICODETEXT mismatch vs Qt clipboard")

                        if expected_pages is None:
                            anomalies, source_pua = _split_source_pua_anomalies(
                                copied, anomalies, plumber_raw, pypdf_raw
                            )
                            if source_pua:
                                notes.append(f"p{page_idx + 1}: source-PDF PUA {', '.join(source_pua)}")

                        if anomalies:
                            passed = False
                            total_anomalies += len(anomalies)
                            notes.append(f"p{page_idx + 1}: anomalies={anomalies[:3]}")

                        if expected_pages is not None:
                            expected = expected_pages[page_idx]
                            if copied != expected:
                                passed = False
                                min_similarity = min(
                                    min_similarity,
                                    difflib.SequenceMatcher(None, expected, copied).ratio(),
                                )
                                notes.append(f"p{page_idx + 1}: mismatch expected={expected!r} got={copied!r}")
                        else:
                            r_pl, r_py, ratio, _ = _compare_external_page(copied, plumber_raw, pypdf_raw)
                            min_similarity = min(min_similarity, max(r_pl, r_py, ratio))
                            if max(r_pl, r_py) < 0.85:
                                passed = False
                                notes.append(
                                    f"p{page_idx + 1}: low recall plumber={r_pl:.2f} pypdf={r_py:.2f} ratio={ratio:.2f}"
                                )
                finally:
                    plumber_pdf.close()

                results.append((
                    label,
                    win.count,
                    total_chars,
                    total_anomalies,
                    min_similarity,
                    "; ".join(notes[:3]) if notes else "exact/clean",
                    passed,
                ))
            win.view.close_pdfium_document()
        finally:
            win.dirty = False
            win.view.close_pdfium_document()
            win.close_all_documents()
            win.close()
            if win32_cb is not None:
                if prior_clipboard is not None:
                    from pdfiu_views import set_clipboard_text

                    set_clipboard_text(prior_clipboard)
                else:
                    app.clipboard().clear()
                app.processEvents()

    return results


def _collect_target_pdfs(cli_paths):
    pdfs = sorted((ROOT / "assets" / "bienvenida").glob("*.pdf"))
    if DROPIN_DIR.exists():
        pdfs.extend(sorted(DROPIN_DIR.glob("*.pdf")))
    for raw in cli_paths:
        target = Path(raw)
        if target.is_dir():
            pdfs.extend(sorted(target.glob("*.pdf")))
        elif target.is_file() and target.suffix.lower() == ".pdf":
            pdfs.append(target)
    seen = set()
    unique = []
    for item in pdfs:
        resolved = item.resolve()
        if resolved not in seen:
            seen.add(resolved)
            unique.append(item)
    return unique


def main():
    parser = argparse.ArgumentParser(description="PDFiu Ctrl+A + Ctrl+C stress test & reference comparison")
    parser.add_argument("--win-clipboard", action="store_true", help="Verify real Win32 CF_UNICODETEXT clipboard output")
    parser.add_argument("paths", nargs="*", help="Additional PDF files or directories to test")
    args = parser.parse_args()

    targets = _collect_target_pdfs(args.paths)
    results = run_stress(targets, win_clipboard=args.win_clipboard)

    print(f"{'PDF':55} {'Pages':>5} {'Chars':>8} {'Anom':>5} {'Sim':>6}  {'Status':6}  Notes")
    print("-" * 120)
    failures = 0
    for label, pages, chars, anom, sim, note, passed in results:
        status = "PASS" if passed else "FAIL"
        if not passed:
            failures += 1
        short_label = label if len(label) <= 55 else "..." + label[-52:]
        print(f"{short_label:55} {pages:>5} {chars:>8} {anom:>5} {sim:>6.2f}  {status:6}  {note}")
    print("-" * 120)
    print(f"Total: {len(results)} PDFs, Failures: {failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
