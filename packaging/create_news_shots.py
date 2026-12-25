"""Capture the pictures of the news cards from the real app, in both languages and themes.

Every name and document here is invented. Never use a real document or an example taken from the tests.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
WINDOW = 870, 594
SHOT = 46, 82, 824, 463  # Tabs, panel, and page, without the bars around them.

TEXTS = {
    "es": {
        "mill": ("Encargo del molino", "Restauración del Molino de la Loma", (
            ("Quién lo encarga", "Doña Clara Montiel Roca, con DNI 99999999R y domicilio en Calle del Almendro, 14, 2.º A."),
            ("Contacto", "Correo clara@molino.example. Preguntar por Clara Montiel Roca."),
            ("Trabajo", "Reparar las cuatro aspas, cambiar el eje de roble y encalar la torre antes del otoño."),
            ("Pago", "La mitad al empezar y el resto al terminar, en la cuenta ES91 2100 0418 4502 0005 1332."),
            ("Firma", "Clara Montiel Roca"))),
        "cakes": ("Concurso de tartas", "Concurso de tartas de Villaluna", (
            ("Quién puede participar", "Cualquier persona aficionada a la repostería, sola o en pareja."),
            ("Inscripción", "Cuesta 12 euros y se paga en la caseta de la plaza."),
            ("Entrega", "Las tartas se entregan antes de las 11:00 del 9 de mayo."),
            ("Premio", "La tarta ganadora recibe 300 euros y un delantal bordado."))),
        "summary": "Son las bases de un concurso popular de repostería [p. 1].\n\n## Importes\n\n- **12 euros** de inscripción [p. 1].\n"
                   "- **300 euros** y un delantal para la tarta ganadora [p. 1].\n\n## Fechas y plazos\n\n"
                   "- Entrega **antes de las 11:00 del 9 de mayo** [p. 1].",
        "mushrooms": ("Catálogo de setas", "Setas del bosque de Valdeniebla", (
            ("Níscalo", "Sale en otoño bajo los pinos. Sombrero anaranjado con círculos."),
            ("Seta de cardo", "Crece en prados secos. Carne firme y sabor suave."),
            ("Trompeta amarilla", "Forma grupos entre el musgo. Tiene el pie hueco."))),
        "redacted": "censurado", "compressed": "comprimido",
        "compressed_note": "Copia comprimida guardada: 1,8 MB en lugar de 6,4 MB.",
    },
    "en": {
        "mill": ("Windmill order", "Repairs to the Hilltop Windmill", (
            ("Client", "Ms Clara Whitlock, email clara@windmill.example. Ask for Clara Whitlock."),
            ("Address", "14 Almond Street, Moonbrook."),
            ("Work", "Repair the four sails, replace the oak shaft, and whitewash the tower before autumn."),
            ("Payment", "Half at the start and half at the end, to account GB82 WEST 1234 5698 7654 32."),
            ("Signature", "Clara Whitlock"))),
        "cakes": ("Cake contest", "Moonbrook Cake Contest", (
            ("Who can enter", "Anyone who loves baking, alone or with a partner."),
            ("Entry", "It costs 12 euros, payable at the stand in the square."),
            ("Delivery", "Cakes must be delivered before 11:00 on May 9."),
            ("Prize", "The winning cake receives 300 euros and an embroidered apron."))),
        "summary": "These are the rules of a local baking contest [p. 1].\n\n## Amounts\n\n- **12 euros** to enter [p. 1].\n"
                   "- **300 euros** and an apron for the winning cake [p. 1].\n\n## Dates and deadlines\n\n"
                   "- Delivery **before 11:00 on May 9** [p. 1].",
        "mushrooms": ("Mushroom catalog", "Mushrooms of Mistvale Forest", (
            ("Saffron milk cap", "Appears in autumn under pine trees. Orange cap with rings."),
            ("King trumpet", "Grows in dry meadows. Firm flesh and mild flavor."),
            ("Yellowfoot", "Forms groups in the moss. It has a hollow stem."))),
        "redacted": "redacted", "compressed": "compressed",
        "compressed_note": "Compressed copy saved: 1.8 MB instead of 6.4 MB.",
    },
}


def write_pdf(path, title, sections):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.platypus import Paragraph

    page = Canvas(str(path), pagesize=A4)
    page.setFillColor(HexColor("#317f72"))
    page.rect(0, 822, A4[0], 20, fill=1, stroke=0)
    top = 790
    for text, size, color, gap in ((title, 25, "#182a3d", 22), *(
            row for heading, body in sections for row in ((heading, 14, "#236152", 5), (body, 15, "#35415a", 17)))):
        bold = size != 15
        block = Paragraph(text, ParagraphStyle("text", fontName="Helvetica-Bold" if bold else "Helvetica", fontSize=size,
                                               leading=size * 1.35, textColor=HexColor(color)))
        height = block.wrap(A4[0] - 100, 800)[1]
        block.drawOn(page, 50, top - height)
        top -= height + gap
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
            name, title, sections = texts[key]
            path = folder / f"{name}{suffix}.pdf"
            write_pdf(path, title, sections)
            return path

        def window():
            result = pdfiu.PDFiu(show_startup=False, preferences=preferences)
            result.resize(*WINDOW)
            result.show()
            return result

        mill = document("mill")
        first = window()
        first.new_work_document(mill)
        matches, _ = locate_private_data(mill, lambda *_: None, kinds=KINDS)
        dialog = PrivateDataDialog(PrivateDataReview(matches), lambda match, width, height, zoom: render_around(
            first.view.pdfium_document(), match.page, match.boxes, width, height, zoom), lambda _: [], preferences)
        dialog.resize(1000, 562)  # Narrower columns would cut the names.
        dialog.show()
        shoot(dialog, "datos")

        boxes = {}
        for match in matches:
            boxes.setdefault(match.page, []).extend(match.boxes)
        redacted = folder / f"{mill.stem} - {texts['redacted']}.pdf"
        redact_copy(mill, redacted, boxes, lambda *_: None)
        first.open_copy(redacted, tr("Copia censurada guardada{0}.").format("") + " " +
                        tr("Comprobado: no queda ninguno de los {0} textos marcados.").format(len(matches)))
        first.toast.hide()  # The page matters more here, and the last picture shows the message.
        first.viewer_hud.setMaximumHeight(0)
        first.toggle_navigation()
        app.processEvents()
        first.view.fit_width()
        shoot(first, "censura")

        second = window()
        second.new_work_document(document("cakes"))
        second.summaries[second.work_key] = Summary(texts["summary"], tr("Todo el documento"))
        second.summary_panel.show_summary(second.summaries[second.work_key])
        second.open_summary()
        second.navigator_panel.setMaximumHeight(0)  # Leave its room to the summary.
        app.processEvents()
        second.view.fit_width()
        shoot(second, "resumen")

        third = window()
        third.new_work_document(document("mushrooms"))
        third.open_copy(document("mushrooms", f" - {texts['compressed']}"), texts["compressed_note"])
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
