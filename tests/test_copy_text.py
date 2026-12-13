import importlib.util
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HAS_COPY_DEPS = all(
    importlib.util.find_spec(m) is not None
    for m in ("PySide6", "pypdf", "pypdfium2", "reportlab", "pdfplumber")
)


def _find_anomalies(text):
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


def _build_tounicode_pdf(destination, cmap_entries, stream_bytes, widths=None):
    from pypdf import PdfWriter
    from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject

    writer = PdfWriter()
    page = writer.add_blank_page(595, 842)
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
        f"{len(cmap_entries)} beginbfchar",
    ]
    for code_hex, uni_hex in cmap_entries:
        cmap_lines.append(f"<{code_hex}> <{uni_hex}>")
    cmap_lines.extend([
        "endbfchar",
        "endcmap",
        "CMapName currentdict /CMap defineresource pop",
        "end",
        "end",
    ])
    cmap = DecodedStreamObject()
    cmap.set_data("\n".join(cmap_lines).encode("ascii"))
    count = len(cmap_entries)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
        NameObject("/FirstChar"): NumberObject(1),
        NameObject("/LastChar"): NumberObject(count),
        NameObject("/Widths"): ArrayObject([NumberObject(w) for w in (widths or [550] * count)]),
        NameObject("/ToUnicode"): writer._add_object(cmap),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    })
    stream = DecodedStreamObject()
    stream.set_data(stream_bytes)
    page[NameObject("/Contents")] = writer._add_object(stream)
    with open(destination, "wb") as handle:
        writer.write(handle)


@unittest.skipUnless(HAS_COPY_DEPS, "PySide6 or PDF dependencies not installed")
class CopyTextStressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        import pdfiu
        import pdf_ops

        cls.app = QApplication.instance() or QApplication([])
        cls.pdfiu = pdfiu
        cls.pdf_ops = pdf_ops

    def _open_window(self):
        win = self.pdfiu.PDFiu(show_startup=False)
        return win

    def _close_window(self, win):
        from PySide6.QtCore import QEvent

        win.dirty = False
        win.view.close_pdfium_document()
        win.close_all_documents()
        win.close()
        win.deleteLater()
        self.app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def _copy_all_page(self, win, page_index=0):
        win.goto(page_index)
        self.app.processEvents()
        win.view.clear_text()
        self.assertTrue(win.view.select_all_text(), f"select_all_text failed on page {page_index}")
        self.app.clipboard().clear()
        self.assertTrue(win.view.copy_text(), f"copy_text failed on page {page_index}")
        return self.app.clipboard().text()

    def test_sanitize_copied_text_rules(self):
        s = self.pdf_ops.sanitize_copied_text
        self.assertEqual(s("pala\ufffe\r\nbra"), "palabra")
        self.assertEqual(s("docu\u00ad\nmento"), "documento")
        self.assertEqual(s("linea1\r\nlinea2\rlinea3\u2028linea4\u2029linea5"), "linea1\nlinea2\nlinea3\nlinea4\nlinea5")
        self.assertEqual(s("A\x00\x02\x07\x0b\x0c\x1f\x7f\x80\x9f\u00ad\u200b\ufeff\ufffe\uffff\ud800B"), "AB")
        self.assertEqual(s("col1\tcol2\n\U0001f468\u200d\U0001f469\u200d\U0001f467"), "col1\tcol2\n\U0001f468\u200d\U0001f469\u200d\U0001f467")
        self.assertEqual(
            s("\uf0b7 \uf0a7 \uf0d8 \uf0fc \uf076 \uf02d \uf0a8 \uf0fe \uf0e0 \uf06f \uf071 \uf075 \uf0b0 \uf0d4"),
            "• ▪ ➢ ✓ ❖ - ☐ ☑ → ○ ❑ ❖ ° →",
        )
        self.assertEqual(s("\ufb00 \ufb01 \ufb02 \ufb03 \ufb04 \ufb05 \ufb06"), "ff fi fl ffi ffl st st")
        self.assertEqual(s("100\u00a0€ A\u2009B\u202fC\u2000D\u3000E"), "100 € A B C D\u3000E")
        self.assertEqual(s("cafe\u0301 nin\u0303o m² 10³ ½ º ª ™"), "café niño m² 10³ ½ º ª ™")

    def test_builtin_welcome_pdfs_copy_cleanly(self):
        import pdfplumber

        welcome_dir = ROOT / "assets" / "bienvenida"
        pdfs = sorted(welcome_dir.glob("*.pdf"))
        self.assertTrue(pdfs)
        win = self._open_window()
        try:
            for pdf_path in pdfs:
                win.open_path(pdf_path)
                self.app.processEvents()
                with pdfplumber.open(pdf_path) as plumber_pdf:
                    for page_idx in range(win.count):
                        copied = self._copy_all_page(win, page_idx)
                        self.assertTrue(copied.strip())
                        self.assertEqual(_find_anomalies(copied), [], f"Anomalies in {pdf_path.name} p{page_idx + 1}")
                        with self.pdf_ops.page_text(pdf_path, page_idx) as content:
                            self.assertEqual(copied, self.pdf_ops.extract_text_range(content))
                        ref_words = set((plumber_pdf.pages[page_idx].extract_text() or "").split())
                        copied_words = set(copied.split())
                        if ref_words:
                            overlap = len(ref_words & copied_words) / len(ref_words)
                            self.assertGreaterEqual(overlap, 0.90, f"Low overlap on {pdf_path.name} p{page_idx + 1}")
        finally:
            self._close_window(win)

    def test_hyphenation_full_and_partial_selection(self):
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "hyphen.pdf"
                c = Canvas(str(pdf), pagesize=(595, 842))
                c.setFont("Helvetica", 12)
                c.drawString(72, 760, "Esto es una pala-")
                c.drawString(72, 745, "bra dividida.")
                c.drawString(72, 725, "La administracion publi-")
                c.drawString(72, 710, "ca garantiza.")
                c.drawString(72, 690, "Informa-")
                c.drawString(72, 675, "cion general.")
                c.showPage()
                c.save()

                win.open_path(pdf)
                copied = self._copy_all_page(win, 0)
                self.assertEqual(
                    copied,
                    "Esto es una palabra dividida.\nLa administracion publica garantiza.\nInformacion general.",
                )
                self.assertEqual(_find_anomalies(copied), [])

                # Partial selection stopping directly on the line-wrap hyphen keeps trailing "-"
                with self.pdf_ops.page_text(pdf, 0) as content:
                    self.assertEqual(self.pdf_ops.extract_text_range(content, 0, 17), "Esto es una pala-")

                # Double-click on 'pala' bridges across line-wrap hyphen to select 'palabra'
                _, _, coords = win.view.text_source
                from PySide6.QtCore import QPointF

                self.assertTrue(win.view.select_word_at(QPointF(*coords.device(152, 764))))
                self.assertEqual(win.view.copied_text, "palabra")
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_real_hyphens_and_numeric_ranges(self):
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "real_hyphens.pdf"
                c = Canvas(str(pdf), pagesize=(595, 842))
                c.setFont("Helvetica", 12)
                c.drawString(72, 760, "auto-moto")
                c.drawString(72, 745, "y siguiente.")
                c.drawString(72, 720, "28001-")
                c.drawString(72, 705, "0000")
                c.drawString(72, 680, "10 -")
                c.drawString(72, 665, "20")
                c.drawString(72, 640, "doble--")
                c.drawString(72, 625, "guion")
                c.showPage()
                c.save()

                win.open_path(pdf)
                copied = self._copy_all_page(win, 0)
                self.assertEqual(
                    copied,
                    "auto-moto\ny siguiente.\n28001-\n0000\n10 -\n20\ndoble--\nguion",
                )
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_spanish_multilingual_nfd_ligatures_and_spaces_ttf(self):
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen.canvas import Canvas

        arial = Path(r"C:\Windows\Fonts\arial.ttf")
        if not arial.exists():
            self.skipTest("arial.ttf not found on system")
        if "ArialStressTest" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("ArialStressTest", str(arial)))

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "ttf_unicode.pdf"
                c = Canvas(str(pdf), pagesize=(595, 842))
                c.setFont("ArialStressTest", 11)
                c.drawString(60, 760, "Espa\u00f1ol: \u00e1\u00e9\u00ed\u00f3\u00fa\u00f1\u00fc \u00c1\u00c9\u00cd\u00d3\u00da\u00d1\u00dc \u00bf\u00a1 \u20ac \u2014 \u2013 \u201ccomillas\u201d m\u00b2 10\u00b3 \u00bd \u00ba \u00aa \u2122 \u00b0C")
                c.drawString(60, 740, "Ligaduras: \ufb01gura \ufb02ujo o\ufb03cina a\ufb00aire ca\ufb04e \ufb05op \ufb06art")
                c.drawString(60, 720, "NFD: cafe\u0301 nin\u0303o a\u0301rbol")
                c.drawString(60, 700, "Espacios: 100\u00a0\u20ac A\u2009B\u202fC")
                c.showPage()
                c.save()

                win.open_path(pdf)
                copied = self._copy_all_page(win, 0)
                self.assertEqual(
                    copied,
                    "Español: áéíóúñü ÁÉÍÓÚÑÜ ¿¡ € — – “comillas” m² 10³ ½ º ª ™ °C\n"
                    "Ligaduras: figura flujo officina affaire caffle ſtop start\n"
                    "NFD: café niño árbol\n"
                    "Espacios: 100 € A B C",
                )
                self.assertEqual(_find_anomalies(copied), [])
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_custom_tounicode_cmap_gremlins_pua_and_surrogates(self):
        from PySide6.QtCore import QPointF

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "cmap.pdf"
                entries = [
                    ("01", "0048"),              # H
                    ("02", "006F"),              # o
                    ("03", "006C"),              # l
                    ("04", "0061"),              # a
                    ("05", "0020"),              # space
                    ("06", "D83DDE00"),          # 😀
                    ("07", "FB01"),              # fi
                    ("08", "006600660069"),      # ffi
                    ("09", "00630061006600650301"),  # café (NFD)
                    ("0A", "F0B7"),              # •
                    ("0B", "F0A7"),              # ▪
                    ("0C", "F0D8"),              # ➢
                    ("0D", "F0FC"),              # ✓
                    ("0E", "F076"),              # ❖
                    ("0F", "F02D"),              # -
                    ("10", "F0A8"),              # ☐
                    ("11", "F0FE"),              # ☑
                    ("12", "F0E0"),              # →
                    ("13", "00AD"),              # soft hyphen
                    ("14", "FEFF"),              # BOM
                    ("15", "200B"),              # ZWSP
                    ("16", "2028"),              # line sep
                    ("17", "2029"),              # para sep
                    ("18", "0000"),              # unmapped / NUL -> FFFE
                    ("19", "0007"),              # BEL
                    ("1A", "000C"),              # FF
                    ("1B", "FFFE"),              # non-char
                    ("1C", "001F"),              # ASCII control US
                ]
                stream = (
                    b"BT /F1 14 Tf 72 750 Td "
                    b"<010203040506050705080509> Tj "
                    b"0 -24 Td "
                    b"<0A0B0C0D0E0F10111213141518191A1B1C16011704> Tj "
                    b"ET"
                )
                _build_tounicode_pdf(pdf, entries, stream, widths=[600] * len(entries))

                win.open_path(pdf)
                copied = self._copy_all_page(win, 0)
                self.assertEqual(
                    copied,
                    "Hola 😀 fi ffi café\n•▪➢✓❖-☐☑→\nH\na",
                )
                self.assertEqual(_find_anomalies(copied), [])

                # Double-click on 'Hola' in a page containing surrogate emoji must select full 'Hola'
                _, _, coords = win.view.text_source
                pt_hola = QPointF(*coords.device(82, 754))
                self.assertTrue(win.view.select_word_at(pt_hola))
                self.assertEqual(win.view.copied_text, "Hola")

                # Triple-click on line with surrogate emoji must select full line including emoji
                self.assertTrue(win.view.select_line_at(pt_hola))
                self.assertEqual(win.view.copied_text, "Hola 😀 fi ffi café")

                # Partial extraction stopping on high surrogate or starting on low surrogate preserves 😀
                with self.pdf_ops.page_text(pdf, 0) as content:
                    emoji_high_idx = 5
                    self.assertEqual(self.pdf_ops.extract_text_range(content, 0, emoji_high_idx + 1), "Hola 😀")
                    self.assertTrue(self.pdf_ops.extract_text_range(content, emoji_high_idx + 1, 4).startswith("😀"))

                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_rotated_pages_and_vertical_text_selection(self):
        from PySide6.QtCore import QPointF
        from pypdf import PdfWriter
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                for rot in (90, 180, 270):
                    pr = Path(tmp) / f"rot_{rot}.pdf"
                    c = Canvas(str(pr), pagesize=(595, 842))
                    c.setFont("Helvetica", 14)
                    c.drawString(72, 750, "Primera linea rotada")
                    c.drawString(72, 720, "Segunda linea rotada")
                    c.showPage()
                    c.save()
                    writer = PdfWriter(clone_from=str(pr))
                    writer.pages[0].rotate(rot)
                    with open(pr, "wb") as handle:
                        writer.write(handle)

                    win.open_path(pr)
                    self.app.processEvents()
                    _, _, coords = win.view.text_source
                    pt = QPointF(*coords.device(100, 754))
                    self.assertTrue(win.view.select_word_at(pt))
                    self.assertEqual(win.view.copied_text, "Primera")
                    self.assertTrue(win.view.select_line_at(pt))
                    self.assertEqual(win.view.copied_text, "Primera linea rotada")

                    # Drag past the end of line
                    win.view.begin_text(QPointF(*coords.device(74, 754)))
                    win.view.extend_text(QPointF(*coords.device(450, 754)))
                    win.view.finish_text(QPointF(*coords.device(450, 754)))
                    self.assertEqual(win.view.copied_text, "Primera linea rotada")

                    copied = self._copy_all_page(win, 0)
                    self.assertNotIn("\r", copied)
                    self.assertIn("Primera linea rotada", copied)
                    self.assertIn("Segunda linea rotada", copied)

                # Vertical text inside unrotated page
                pv = Path(tmp) / "vert.pdf"
                c = Canvas(str(pv), pagesize=(595, 842))
                c.setFont("Helvetica", 14)
                c.saveState()
                c.translate(200, 400)
                c.rotate(90)
                c.drawString(0, 0, "Texto vertical uno")
                c.drawString(0, -25, "Texto vertical dos")
                c.restoreState()
                c.showPage()
                c.save()
                win.open_path(pv)
                self.app.processEvents()
                _, _, coords = win.view.text_source
                self.assertTrue(win.view.select_line_at(QPointF(*coords.device(196, 440))))
                self.assertEqual(win.view.copied_text, "Texto vertical uno")
                self.assertEqual(self._copy_all_page(win, 0), "Texto vertical uno\nTexto vertical dos")
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_drag_edge_cases_reverse_drag_and_shift_click(self):
        from PySide6.QtCore import QPointF
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "drag.pdf"
                c = Canvas(str(pdf), pagesize=(595, 842))
                c.setFont("Helvetica", 14)
                c.drawString(72, 750, "Primera linea completa")
                c.drawString(72, 720, "Segunda linea final")
                c.showPage()
                c.save()

                win.open_path(pdf)
                self.app.processEvents()
                _, _, coords = win.view.text_source

                # Drag ending >200pt past end of line 1
                win.view.begin_text(QPointF(*coords.device(74, 754)))
                win.view.extend_text(QPointF(*coords.device(500, 754)))
                win.view.finish_text(QPointF(*coords.device(500, 754)))
                self.assertEqual(win.view.copied_text, "Primera linea completa")

                # Drag ending 30pt below last line
                win.view.begin_text(QPointF(*coords.device(74, 754)))
                win.view.extend_text(QPointF(*coords.device(220, 680)))
                win.view.finish_text(QPointF(*coords.device(220, 680)))
                self.assertEqual(win.view.copied_text, "Primera linea completa\nSegunda linea final")

                # Drag starting 16pt left of text
                win.view.begin_text(QPointF(*coords.device(56, 754)))
                win.view.extend_text(QPointF(*coords.device(130, 754)))
                win.view.finish_text(QPointF(*coords.device(130, 754)))
                self.assertTrue(win.view.copied_text.startswith("Primera"))

                # Reverse drag (bottom-right to top-left)
                win.view.begin_text(QPointF(*coords.device(180, 724)))
                win.view.extend_text(QPointF(*coords.device(74, 754)))
                win.view.finish_text(QPointF(*coords.device(74, 754)))
                self.assertIn("Primera linea completa", win.view.copied_text)
                self.assertIn("Segunda", win.view.copied_text)

                # Shift+Click extension past line end
                self.assertTrue(win.view.select_word_at(QPointF(*coords.device(82, 754))))
                self.assertTrue(win.view.extend_selection_to(QPointF(*coords.device(460, 724))))
                self.assertEqual(win.view.copied_text, "Primera linea completa\nSegunda linea final")
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_multicolumn_table_kerning_acroform_and_encrypted(self):
        from pypdf import PdfWriter
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject, RectangleObject, TextStringObject
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                # Columns + table
                p_layout = Path(tmp) / "layout.pdf"
                c = Canvas(str(p_layout), pagesize=(595, 842))
                c.setFont("Helvetica", 11)
                c.drawString(50, 760, "Columna uno")
                c.drawString(320, 760, "Columna dos")
                c.drawString(60, 700, "Concepto")
                c.drawString(240, 700, "Precio")
                c.showPage()
                c.save()
                win.open_path(p_layout)
                copied = self._copy_all_page(win, 0)
                self.assertIn("Columna uno", copied)
                self.assertIn("Columna dos", copied)
                self.assertIn("Concepto", copied)
                self.assertIn("Precio", copied)
                self.assertEqual(_find_anomalies(copied), [])

                # TJ kerning
                p_kern = Path(tmp) / "kern.pdf"
                w = PdfWriter()
                pg = w.add_blank_page(595, 842)
                font = DictionaryObject({
                    NameObject("/Type"): NameObject("/Font"),
                    NameObject("/Subtype"): NameObject("/Type1"),
                    NameObject("/BaseFont"): NameObject("/Helvetica"),
                })
                pg[NameObject("/Resources")] = DictionaryObject({
                    NameObject("/Font"): DictionaryObject({NameObject("/F1"): w._add_object(font)})
                })
                s = DecodedStreamObject()
                s.set_data(b"BT /F1 12 Tf 72 750 Td [(Ho) -20 (la) -250 (Mun) 15 (do)] TJ ET")
                pg[NameObject("/Contents")] = w._add_object(s)
                with open(p_kern, "wb") as handle:
                    w.write(handle)
                win.open_path(p_kern)
                self.assertEqual(self._copy_all_page(win, 0), "Hola Mundo")

                # AcroForm + Highlight annotation
                p_form = Path(tmp) / "form.pdf"
                c = Canvas(str(p_form), pagesize=(595, 842))
                c.setFont("Helvetica", 12)
                c.drawString(72, 750, "Texto base")
                c.showPage()
                c.save()
                w = PdfWriter(clone_from=str(p_form))
                tx = DictionaryObject({
                    NameObject("/Type"): NameObject("/Annot"),
                    NameObject("/Subtype"): NameObject("/Widget"),
                    NameObject("/FT"): NameObject("/Tx"),
                    NameObject("/T"): TextStringObject("campo"),
                    NameObject("/V"): TextStringObject("Valor formulario"),
                    NameObject("/DA"): TextStringObject("/Helv 12 Tf 0 g"),
                    NameObject("/Rect"): RectangleObject([72, 700, 260, 722]),
                })
                from pypdf.generic import ArrayObject

                tx_ref = w._add_object(tx)
                w.pages[0][NameObject("/Annots")] = ArrayObject([tx_ref])
                w._root_object[NameObject("/AcroForm")] = DictionaryObject({
                    NameObject("/Fields"): ArrayObject([tx_ref]),
                    NameObject("/DA"): TextStringObject("/Helv 12 Tf 0 g"),
                    NameObject("/NeedAppearances"): NameObject("/true"),
                })
                p_form2 = Path(tmp) / "form_out.pdf"
                with open(p_form, "wb") as handle:
                    w.write(handle)
                self.pdf_ops.add_review_annotation(p_form, p_form2, 0, [(72, 748, 160, 764)], note="Nota", underline=False)
                win.open_path(p_form2)
                copied_form = self._copy_all_page(win, 0)
                self.assertIn("Texto base", copied_form)
                self.assertIn("Valor formulario", copied_form)
                self.assertEqual(_find_anomalies(copied_form), [])

                # Encrypted PDF
                p_enc = Path(tmp) / "enc.pdf"
                self.pdf_ops.protect_copy(p_form, p_enc, "secreto")
                with self.pdf_ops.page_text(p_enc, 0, password="secreto") as content:
                    extracted = self.pdf_ops.extract_text_range(content)
                self.assertIn("Texto base", extracted)
                self.assertEqual(_find_anomalies(extracted), [])
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_dense_multipage_stress(self):
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "dense_10p.pdf"
                c = Canvas(str(pdf), pagesize=(595, 842))
                expected_pages = []
                for p in range(10):
                    c.setFont("Helvetica", 10)
                    lines = []
                    for row in range(46):
                        line = f"Pag {p + 1:02d} Linea {row + 1:02d}: 123,45 EUR - Ref A-{p}{row:02d} (OK)"
                        c.drawString(50, 800 - row * 16, line)
                        lines.append(line)
                    c.showPage()
                    expected_pages.append("\n".join(lines))
                c.save()

                win.open_path(pdf)
                total_chars = 0
                for p in range(10):
                    copied = self._copy_all_page(win, p)
                    self.assertEqual(copied, expected_pages[p])
                    self.assertEqual(_find_anomalies(copied), [])
                    total_chars += len(copied)
                self.assertGreater(total_chars, 20000)
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_ocr_pdf_copy(self):
        from reportlab.pdfgen.canvas import Canvas

        tessdata = ROOT / "runtime" / "tessdata"
        if not tessdata.exists() or importlib.util.find_spec("tesserocr") is None:
            self.skipTest("Tesseract tessdata or tesserocr not available")

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                p_src = Path(tmp) / "src.pdf"
                c = Canvas(str(p_src), pagesize=(595, 842))
                c.setFont("Helvetica", 16)
                c.drawString(72, 750, "Factura numero 2026-001")
                c.drawString(72, 720, "Importe total 1250 EUR")
                c.showPage()
                c.save()

                with self.pdf_ops.pdfium_reader(p_src) as doc:
                    img = self.pdf_ops.render_page(doc, 0, dpi=200)
                img_path = Path(tmp) / "scan.png"
                img.save(img_path)
                p_img = Path(tmp) / "scan.pdf"
                self.pdf_ops.images_to_pdf([(img_path, 0)], p_img, lambda d, t: None)
                p_ocr = Path(tmp) / "scan_ocr.pdf"
                self.pdf_ops.ocr_document(p_img, p_ocr, tessdata, "spa+eng", lambda d, t: None)

                win.open_path(p_ocr)
                copied = self._copy_all_page(win, 0)
                self.assertIn("Factura", copied)
                self.assertIn("2026", copied)
                self.assertEqual(_find_anomalies(copied), [])
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)

    def test_ctrl_c_focus_isolation_and_secondary_view(self):
        from reportlab.pdfgen.canvas import Canvas

        win = self._open_window()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                pdf = Path(tmp) / "focus.pdf"
                c = Canvas(str(pdf), pagesize=(595, 842))
                c.setFont("Helvetica", 12)
                c.drawString(72, 750, "Texto PDF seleccionado")
                c.showPage()
                c.save()

                win.open_path(pdf)
                win.show()
                self.app.processEvents()

                # Select PDF text, then select text inside find_input and trigger menu_copy_text
                self.assertTrue(win.view.select_all_text())
                win.open_search(use_selection=False)
                win.find_input.setText("BUSQUEDA_INPUT")
                win.find_input.setFocus()
                win.find_input.selectAll()
                self.app.processEvents()
                self.assertIs(self.app.focusWidget(), win.find_input)

                self.app.clipboard().clear()
                win.menu_copy_text.trigger()
                self.assertEqual(self.app.clipboard().text(), "BUSQUEDA_INPUT")

                # Return focus to PDF view -> menu_copy_text copies PDF text
                win.view.setFocus()
                self.app.processEvents()
                self.app.clipboard().clear()
                win.menu_copy_text.trigger()
                self.assertEqual(self.app.clipboard().text(), "Texto PDF seleccionado")

                # Secondary view copy
                win.open_secondary_view()
                self.app.processEvents()
                sec_map = win.document_views.get(win.work_key, {})
                self.assertTrue(sec_map)
                sec_window, (sec_view, _) = next(iter(sec_map.items()))
                self.assertTrue(sec_view.select_all_text())
                self.app.clipboard().clear()
                self.assertTrue(sec_view.copy_text())
                self.assertEqual(self.app.clipboard().text(), "Texto PDF seleccionado")
                sec_view.close_pdfium_document()
                sec_window.close()
                sec_window.deleteLater()
                win.view.close_pdfium_document()
            finally:
                self._close_window(win)


if __name__ == "__main__":
    unittest.main()
