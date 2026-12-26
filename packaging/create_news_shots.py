"""Capture the pictures of the news cards from the real app, in both languages and themes.

Every name and document here is invented. Never use a real document or an example taken from the tests.
"""

import argparse
import os
from pathlib import Path
from shutil import copyfile
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
WINDOW = 870, 594
SHOT = 46, 82, 824, 463  # Tabs, panel, and page, without the bars around them.

TEXTS = {
    "es": {
        # The redaction cards use the contract of the guided tour, so people can try there what they see here.
        "contract": ("Anexo de ejemplo", "Contrato de alquiler"),
        "minutes": ("Acta de la junta", "Acta de la junta general ordinaria", "Comunidad de propietarios. 12 de marzo de 2026", (
            ("1. Aprobación de las cuentas", "Se aprueban por unanimidad las cuentas de 2025. Los gastos fueron de 31.240 euros y queda un "
             "saldo a favor de 4.180 euros."),
            ("2. Presupuesto de 2026", "Se aprueba un presupuesto de 32.500 euros. Las cuotas ordinarias no cambian."),
            ("3. Reparación de la cubierta", "Se presentan tres ofertas. Se elige la más económica, de 18.400 euros, con diez años de garantía."),
            None,
            ("4. Derrama", "La obra se paga con una derrama en cuatro cuotas. La primera vence el 30 de abril de 2026."),
            ("5. Ruegos y preguntas", "El administrador pedirá precio para cambiar las luces del garaje antes del 15 de mayo."))),
        "summary": "Acta de la junta de una comunidad de propietarios, celebrada el 12 de marzo de 2026 [p. 1].\n\n## Importes\n\n"
                   "- Presupuesto de 2026: **32.500 euros** [p. 1].\n- Reparación de la cubierta: **18.400 euros** [p. 1].\n\n"
                   "## Fechas y plazos\n\n- Primera cuota de la derrama: **30 de abril** [p. 2].\n"
                   "- Precio de las luces del garaje: **antes del 15 de mayo** [p. 2].",
        "report": ("Informe anual", "Informe anual de mantenimiento", "Edificio de oficinas. Ejercicio 2025", (
            ("1. Alcance", "Este informe recoge las revisiones de climatización, ascensores y protección contra incendios."),
            ("2. Resultado", "Se hicieron 46 revisiones. Se corrigieron 9 incidencias y quedan 2 pendientes de recibir material."),
            ("3. Recomendaciones", "Conviene sustituir la bomba de circulación de la planta baja antes del próximo invierno."))),
        "redacted": "censurado", "compressed": "comprimido",
        "compressed_note": "Copia comprimida guardada: 1,8 MB en lugar de 6,4 MB.",
    },
    "en": {
        "contract": ("Practice appendix", "Tenancy agreement"),
        "minutes": ("Meeting minutes", "Minutes of the annual general meeting", "Residents’ association. March 12, 2026", (
            ("1. Approval of the accounts", "The 2025 accounts are approved unanimously. Expenses came to £31,240, leaving a balance of £4,180."),
            ("2. Budget for 2026", "A budget of £32,500 is approved. The regular service charge does not change."),
            ("3. Roof repairs", "Three quotes are presented. The lowest is chosen, at £18,400 with a ten-year guarantee."),
            None,
            ("4. Special charge", "The work is paid for with a special charge in four installments. The first is due on April 30, 2026."),
            ("5. Any other business", "The managing agent will get a price for new garage lights before May 15."))),
        "summary": "Minutes of a residents’ association meeting held on March 12, 2026 [p. 1].\n\n## Amounts\n\n"
                   "- Budget for 2026: **£32,500** [p. 1].\n- Roof repairs: **£18,400** [p. 1].\n\n"
                   "## Dates and deadlines\n\n- First installment of the special charge: **April 30** [p. 2].\n"
                   "- Price for the garage lights: **before May 15** [p. 2].",
        "report": ("Annual report", "Annual maintenance report", "Office building. Year 2025", (
            ("1. Scope", "This report covers the inspections of the heating and cooling, elevators, and fire protection."),
            ("2. Outcome", "There were 46 inspections. Nine faults were repaired, and two are waiting for parts."),
            ("3. Recommendations", "The circulation pump on the ground floor should be replaced before next winter."))),
        "redacted": "redacted", "compressed": "compressed",
        "compressed_note": "Compressed copy saved: 1.8 MB instead of 6.4 MB.",
    },
}


def write_pdf(path, title, subtitle, sections, top=790):
    """Write a plain office document. None starts a new page."""
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import Paragraph

    page = Canvas(str(path), pagesize=A4)

    def write(text, size, gap, bold=False):
        nonlocal top
        block = Paragraph(text, ParagraphStyle("text", fontName="Times-Bold" if bold else "Times-Roman", fontSize=size, leading=size * 1.35))
        height = block.wrap(A4[0] - 120, 800)[1]
        block.drawOn(page, 60, top - height)
        top -= height + gap

    write(title, 22, 2, bold=True)
    write(subtitle, 13, 20)
    for section in sections:
        if section is None:
            page.showPage()
            top = 790
            continue
        write(section[0], 14, 3, bold=True)
        write(section[1], 14, 14)
    page.save()


def capture(language, theme, output):
    os.environ.update(QT_QPA_PLATFORM="offscreen", QT_SCALE_FACTOR="2")
    if sys.platform == "win32":
        os.environ["QT_QPA_FONTDIR"] = str(Path(os.environ["WINDIR"]) / "Fonts")
    sys.path.insert(0, str(ROOT))
    from PySide6.QtCore import QRect, QSettings
    from PySide6.QtWidgets import QApplication
    from translations import initialize_language, tr

    initialize_language(language)
    import pdfiu
    from pdf_ops import locate_private_data, redact_copy, render_around
    from pdfiu_ai import KINDS, PrivateDataDialog, PrivateDataReview, Summary

    app = QApplication([])
    app.setStyle("Fusion")
    pdfiu.apply_theme(app, theme)
    texts = TEXTS[language]
    with TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        folder = Path(folder)
        preferences = QSettings(str(folder / "preferences.ini"), QSettings.Format.IniFormat)
        preferences.setValue("ayuda/bienvenida_resuelta", True)

        def shoot(widget, name):
            end = time.monotonic() + 1.2
            while time.monotonic() < end:
                app.processEvents()
                time.sleep(0.01)
            area = QRect(*SHOT) if isinstance(widget, pdfiu.PDFiu) else widget.rect()
            assert widget.grab(area).save(str(output / f"{name}-{language}-{theme}.webp"), "WEBP", 90)

        def document(key, suffix=""):
            name, title, subtitle, sections = texts[key]
            path = folder / f"{name}{suffix}.pdf"
            write_pdf(path, title, subtitle, sections, 730 if key == "report" else 790)  # Below the message.
            return path

        def window():
            result = pdfiu.PDFiu(show_startup=False, preferences=preferences)
            result.resize(*WINDOW)
            result.show()
            return result

        practice, contract_name = texts["contract"]
        contract = folder / f"{contract_name}.pdf"
        copyfile(ROOT / "assets" / "bienvenida" / f"{practice}.pdf", contract)
        first = window()
        first.new_work_document(contract)
        matches, _ = locate_private_data(contract, lambda *_: None, kinds=KINDS)
        dialog = PrivateDataDialog(PrivateDataReview(matches), lambda match, width, height, zoom: render_around(
            first.view.pdfium_document(), match.page, match.boxes, width, height, zoom), lambda _: [], preferences)
        dialog.resize(1000, 562)  # Narrower columns would cut the names.
        dialog.show()
        shoot(dialog, "datos")

        boxes = {}
        for match in matches:
            boxes.setdefault(match.page, []).extend(match.boxes)
        redacted = folder / f"{contract.stem} - {texts['redacted']}.pdf"
        redact_copy(contract, redacted, boxes, lambda *_: None)
        first.open_copy(redacted, tr("Copia censurada guardada{0}.").format("") + " " +
                        tr("Comprobado: no queda ninguno de los {0} textos marcados.").format(len(matches)))
        first.toast.hide()  # The page matters more here, and the last picture shows the message.
        first.viewer_hud.setMaximumHeight(0)
        first.toggle_navigation()
        app.processEvents()
        first.view.fit_width()
        shoot(first, "censura")

        second = window()
        second.new_work_document(document("minutes"))
        second.summaries[second.work_key] = Summary(texts["summary"], tr("Todo el documento"))
        second.summary_panel.show_summary(second.summaries[second.work_key])
        second.open_summary()
        second.navigator_panel.setMaximumHeight(0)  # Leave its room to the summary.
        app.processEvents()
        second.view.fit_width()
        shoot(second, "resumen")

        third = window()
        third.new_work_document(document("report"))
        third.open_copy(document("report", f" - {texts['compressed']}"), texts["compressed_note"])
        third.toggle_navigation()
        third.viewer_hud.setMaximumHeight(0)
        app.processEvents()
        third.view.fit_width()
        shoot(third, "copias")
        for widget in (dialog, first, second, third):
            widget.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", help="Release whose cards use these pictures, such as 1.1.0")
    parser.add_argument("--only", nargs=2, metavar=("LANGUAGE", "THEME"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    target = ROOT / "assets" / "novedades" / args.version
    target.mkdir(parents=True, exist_ok=True)
    if args.only:
        capture(*args.only, target)
        sys.exit()
    runs = [subprocess.Popen([sys.executable, __file__, args.version, "--only", language, theme])
            for language in TEXTS for theme in ("light", "dark")]
    sys.exit(any([run.wait() for run in runs]))
