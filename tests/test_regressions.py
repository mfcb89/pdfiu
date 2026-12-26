import importlib.util
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

READY = all(importlib.util.find_spec(name) for name in ("PySide6", "pypdf", "pypdfium2", "reportlab", "PIL"))


def text_pdf(path, pages):
    from reportlab.pdfgen.canvas import Canvas

    canvas = Canvas(str(path), pagesize=(400, 400))
    for index in range(pages):
        canvas.drawString(150, 200, f"Página {index + 1}")
        canvas.showPage()
    canvas.save()
    return path


def image_stream(writer, color, mode="RGB"):
    from io import BytesIO
    from PIL import Image
    from pypdf.generic import NameObject, NumberObject, StreamObject

    data = BytesIO()
    Image.new(mode, (64, 64), color).save(data, "JPEG", quality=95)
    stream = StreamObject()
    stream._data = data.getvalue()
    stream.update({
        NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Image"),
        NameObject("/Width"): NumberObject(64), NameObject("/Height"): NumberObject(64),
        NameObject("/ColorSpace"): NameObject("/DeviceCMYK" if mode == "CMYK" else "/DeviceRGB"),
        NameObject("/BitsPerComponent"): NumberObject(8), NameObject("/Filter"): NameObject("/DCTDecode"),
    })
    return writer._add_object(stream), stream._data


def set_page(writer, page, content, xobjects):
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject("/Contents")] = writer._add_object(stream)
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/XObject"): xobjects})


@unittest.skipUnless(READY, "PySide6 or PDF dependencies not installed in this environment")
class PdfRegressionTests(unittest.TestCase):
    def setUp(self):
        import pdf_ops

        self.ops = pdf_ops
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def pixel(self, path, page, point):
        with self.ops.pdfium_reader(path) as document:
            return self.ops.render_page(document, page, dpi=72).getpixel(point)

    def test_form_collapsed_to_zero_width_is_not_drawn(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DictionaryObject, NameObject

        source = text_pdf(self.folder / "text.pdf", 1)
        writer = PdfWriter()
        page = writer.add_blank_page(400, 400)
        original = PdfReader(source).pages[0]
        form = original.get_contents().clone(writer)
        form.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
                     NameObject("/BBox"): original.mediabox, NameObject("/Resources"): original["/Resources"].clone(writer)})
        for matrix, expected in ((b"1 0 0 1 0 0", False), (b"0 0 0 1 0 0", True)):
            set_page(writer, page, b"q " + matrix + b" cm /F Do Q",
                     DictionaryObject({NameObject("/F"): writer._add_object(form)}))
            target = self.folder / "form.pdf"
            writer.write(target)
            with self.ops.pdfium_reader(target) as document:
                blank = self.ops.render_page(document, 0, dpi=72).convert("L").getextrema() == (255, 255)
            self.assertEqual(blank, expected, matrix)

    def test_redacted_copy_and_search_drop_the_collapsed_copy_of_the_text(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DictionaryObject, NameObject

        original = PdfReader(text_pdf(self.folder / "text.pdf", 2))
        writer = PdfWriter()
        for source_page in original.pages:
            page = writer.add_blank_page(400, 400)
            forms = DictionaryObject()
            for name in ("/V", "/G"):
                form = source_page.get_contents().clone(writer)
                form.update({NameObject("/Type"): NameObject("/XObject"), NameObject("/Subtype"): NameObject("/Form"),
                             NameObject("/BBox"): source_page.mediabox, NameObject("/Resources"): source_page["/Resources"].clone(writer)})
                forms[NameObject(name)] = writer._add_object(form)
            set_page(writer, page, b"q 1 0 0 1 0 0 cm /V Do Q q 0 0 0 1 0 0 cm /G Do Q", forms)
        source, target = self.folder / "ghost.pdf", self.folder / "redacted.pdf"
        writer.write(source)
        found = self.ops.locate_private_data(source, lambda *_: None, extra=[("other", "Página 2")], kinds=())[0]
        self.assertEqual([(item.page, len(item.boxes)) for item in found], [(1, 1)])
        self.ops.redact_copy(source, target, {0: ((10, 10, 20, 20),)}, lambda *_: None)
        page = PdfReader(target).pages[1]
        self.assertEqual(page.extract_text().count("Página 2"), 1)
        self.assertEqual(list(page["/Resources"]["/XObject"]), ["/V"])
        with self.ops.pdfium_reader(target) as document:
            self.assertFalse(self.ops.page_has_collapsed_content(document, 1))
            self.assertEqual(document[1].render(scale=1).to_pil().convert("L").crop((0, 0, 100, 400)).getextrema(), (255, 255))

    def test_redaction_drops_images_listed_in_shared_resources(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import DictionaryObject, NameObject

        writer = PdfWriter()
        secret, secret_data = image_stream(writer, (200, 10, 10))
        public, public_data = image_stream(writer, (10, 10, 200))
        shared = DictionaryObject({NameObject("/S"): secret, NameObject("/P"): public})
        for name in (b"/S", b"/P"):
            set_page(writer, writer.add_blank_page(400, 400), b"400 0 0 400 0 0 cm " + name + b" Do", shared)
        source, target = self.folder / "shared.pdf", self.folder / "redacted.pdf"
        writer.write(source)
        self.ops.redact_copy(source, target, {0: [(0, 0, 400, 400)]}, lambda *_: None)
        stored = {getattr(item.get_object(), "_data", None) for item in PdfWriter(clone_from=PdfReader(target))._objects if item}
        self.assertNotIn(secret_data, stored)
        self.assertIn(public_data, stored)

    def test_multipage_tiff_keeps_every_frame(self):
        from PIL import Image

        frames = [Image.new("RGB", (50, 50), color) for color in ("red", "blue")]
        source, target = self.folder / "scan.tif", self.folder / "scan.pdf"
        frames[0].save(source, save_all=True, append_images=frames[1:])
        self.ops.images_to_pdf([(source, 0)], target, lambda *_: None)
        self.assertEqual(self.pixel(target, 0, (297, 421)), (255, 0, 0))
        self.assertEqual(self.pixel(target, 1, (297, 421)), (0, 0, 255))

    def test_stamp_is_upright_on_rotated_pages(self):
        from PIL import Image
        from pypdf import PdfWriter
        from pypdf.generic import RectangleObject

        stamp = Image.new("RGB", (100, 100), "blue")
        stamp.paste((255, 0, 0), (0, 0, 50, 100))
        stamp.save(self.folder / "stamp.png")
        for angle in (0, 90, 180, 270):
            writer = PdfWriter()
            page = writer.add_blank_page(400, 400)
            page.mediabox = page.cropbox = RectangleObject((100, 100, 500, 500))
            page.rotate(angle)
            source, target = self.folder / "page.pdf", self.folder / "stamped.pdf"
            writer.write(source)
            self.ops.add_signature_stamp(source, target, 0, (200, 200, 400, 400), self.folder / "stamp.png")
            self.assertEqual(self.pixel(target, 0, (150, 200)), (255, 0, 0), angle)
            self.assertEqual(self.pixel(target, 0, (250, 200)), (0, 0, 255), angle)

    def test_merged_forms_keep_both_values(self):
        from pypdf import PdfReader
        from reportlab.pdfgen.canvas import Canvas

        paths = []
        for value in ("ana", "luis"):
            paths.append(self.folder / f"{value}.pdf")
            canvas = Canvas(str(paths[-1]))
            canvas.acroForm.textfield(name="nombre", value=value, x=100, y=700, width=100, height=20)
            canvas.showPage()
            canvas.save()
        target = self.folder / "merged.pdf"
        self.ops.merge(paths, target)
        fields = PdfReader(target).get_fields()
        self.assertEqual({name: field.get("/V") for name, field in fields.items() if field.get("/FT")},
                         {"nombre": "ana", "Insertado_1.nombre": "luis"})

    def test_reordering_keeps_attachments_and_layers(self):
        from pypdf import PdfReader, PdfWriter
        from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject

        writer = PdfWriter(clone_from=str(text_pdf(self.folder / "two.pdf", 2)))
        writer.add_attachment("nota.txt", b"hola")
        layer = writer._add_object(DictionaryObject({NameObject("/Type"): NameObject("/OCG"),
                                                     NameObject("/Name"): TextStringObject("Cotas")}))
        writer.root_object[NameObject("/OCProperties")] = DictionaryObject({NameObject("/OCGs"): ArrayObject([layer])})
        source, target = self.folder / "layers.pdf", self.folder / "reordered.pdf"
        writer.write(source)
        self.ops.edit_pages(source, target, [1, 0])
        result = PdfReader(target)
        self.assertEqual(result.attachments["nota.txt"], [b"hola"])
        self.assertEqual(result.root_object["/OCProperties"]["/OCGs"][0]["/Name"], "Cotas")

    def test_compressing_cmyk_does_not_invert_colors(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject, NameObject

        writer = PdfWriter()
        image, _ = image_stream(writer, (0, 200, 200, 0), "CMYK")
        set_page(writer, writer.add_blank_page(400, 400), b"400 0 0 400 0 0 cm /I Do", DictionaryObject({NameObject("/I"): image}))
        source, target = self.folder / "cmyk.pdf", self.folder / "small.pdf"
        writer.write(source)
        self.ops.compress_copy(source, target, quality=80, compact=True)
        for before, after in zip(self.pixel(source, 0, (200, 200)), self.pixel(target, 0, (200, 200))):
            self.assertAlmostEqual(before, after, delta=40)


@unittest.skipUnless(READY, "PySide6 or PDF dependencies not installed in this environment")
class WindowRegressionTests(unittest.TestCase):
    def setUp(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QSettings
        from PySide6.QtWidgets import QApplication
        import pdfiu

        self.pdfiu = pdfiu
        self.app = QApplication.instance() or QApplication([])
        folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.preferences = QSettings(str(self.folder / "preferences.ini"), QSettings.Format.IniFormat)
        self.window = pdfiu.PDFiu(show_startup=False, preferences=self.preferences)
        self.addCleanup(self.close_window)
        self.window.resize(1200, 800)
        self.window.show()

    def close_window(self):
        for state in self.window.work_docs.values():
            state.dirty = False
        self.window.dirty = False
        self.window.close()
        self.window.deleteLater()

    def pump(self, seconds=0.12):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            self.app.processEvents()
            time.sleep(0.005)

    def test_two_page_view_can_reach_every_page(self):
        self.window.new_work_document(text_pdf(self.folder / "a.pdf", 5))
        self.window.view.set_two_page(True)
        visited = []
        for _ in range(4):
            self.window.goto(self.window.current + 1)
            self.pump()
            visited.append(self.window.current)
        self.assertEqual(visited, [1, 2, 3, 4])

    def test_moved_tab_stays_in_place_when_the_page_changes(self):
        for name in "abc":
            self.window.new_work_document(text_pdf(self.folder / f"{name}.pdf", 3))
        self.window.doc_tabs.moveTab(2, 0)
        self.window.goto(1)
        self.pump()
        self.assertEqual([self.window.doc_tabs.tabText(index) for index in range(3)], ["c.pdf", "a.pdf", "b.pdf"])
        self.assertEqual(self.window.doc_tabs.currentIndex(), 0)

    def test_annotation_can_be_deleted_from_a_protected_pdf(self):
        from PySide6.QtWidgets import QMessageBox
        from pypdf import PdfWriter
        from pypdf.annotations import Text

        writer = PdfWriter(clone_from=str(text_pdf(self.folder / "a.pdf", 1)))
        writer.add_annotation(0, Text(text="hola", rect=(50, 50, 80, 80)))
        writer.encrypt("", owner_password="owner")
        writer.write(self.folder / "protected.pdf")
        self.window.new_work_document(self.folder / "protected.pdf")
        self.window.open_comments()
        self.window.review_list.setCurrentRow(0)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Yes):
            self.window.delete_comment()
        self.assertFalse(self.window.document_reader.pages[0].get("/Annots"))

    def test_a_finished_copy_opens_in_its_own_tab_with_a_notice(self):
        window, copy = self.window, self.folder / "copy.pdf"
        window.new_work_document(text_pdf(self.folder / "a.pdf", 3))
        for pages in (3, 2):
            window.open_copy(text_pdf(copy, pages), "Saved", page=1)
            self.pump()
            self.assertEqual([window.doc_tabs.tabText(index) for index in range(window.doc_tabs.count())], ["a.pdf", "copy.pdf"])
            self.assertEqual((window.path.name, window.current, len(window.document_reader.pages)), ("copy.pdf", 1, pages))
            window.doc_tabs.setCurrentIndex(0)
            self.pump()
        self.assertFalse(window.toast.isHidden())
        self.assertIn("copy.pdf", window.toast_detail.text())
        window.toast_timer.setInterval(20)
        window.show_toast("Saved", "copy.pdf")
        self.pump()
        self.assertTrue(window.toast.isHidden())

    def test_open_file_can_be_replaced(self):
        path = text_pdf(self.folder / "a.pdf", 1)
        self.window.new_work_document(path)
        self.pump()
        os.replace(text_pdf(self.folder / "export.pdf", 2), path)

    def test_news_appear_once_after_an_update(self):
        window, dialogs = self.window, []
        with patch.object(self.pdfiu, "NewsCards", side_effect=lambda news, parent: dialogs.append(news) or Mock()):
            self.assertFalse(window.show_news_after_update(first_run=True))
            self.preferences.remove("ayuda/novedades_vistas")
            self.assertTrue(window.show_news_after_update(first_run=False))
            self.assertFalse(window.show_news_after_update(first_run=False))
            self.assertEqual([[version for version, _ in news] for news in dialogs], [["1.1.0"]])
            # With a document open, offer them without covering it.
            window.new_work_document(text_pdf(self.folder / "a.pdf", 1))
            self.preferences.setValue("ayuda/novedades_vistas", "1.0.5")
            self.assertTrue(window.show_news_after_update(first_run=False))
            self.assertFalse(window.news_strip.isHidden())
            self.assertEqual(len(dialogs), 1)

    def test_news_cards_have_their_pictures_and_move(self):
        from whats_new import NewsCards, picture_path, releases

        for version, cards in releases():
            for name, _, _ in cards:
                for language in ("es", "en"):
                    for theme in ("light", "dark"):
                        self.assertTrue(picture_path(version, name, language, theme).is_file(), (name, language, theme))
        dialog = NewsCards(releases()[:1], self.window)
        dialog.open()
        self.assertFalse(any(picture.isNull() for picture in dialog.picture.pictures))
        titles = [dialog.title.text()]
        for _ in dialog.cards[1:]:
            dialog.next.click()
            dialog.slide.setCurrentTime(dialog.slide.duration())
            titles.append(dialog.title.text())
        self.assertEqual(titles, [title for _, _, title, _ in dialog.cards])
        self.assertEqual(dialog.fade.opacity(), 1)
        crossed = NewsCards(releases()[:1], self.window)
        crossed.open()
        # The last button and the cross both close, once the card has faded out.
        for window, close in ((dialog, dialog.next), (crossed, crossed.close_button)):
            window.appear.setCurrentTime(window.appear.duration())
            self.assertTrue(window.isVisible())
            close.click()
            self.assertTrue(window.isVisible())
            window.appear.setCurrentTime(window.appear.duration())
            self.assertFalse(window.isVisible())

    def test_default_reader_prompt_appears_once_a_week(self):
        window = self.window

        def shown():
            window.reader_strip.hide()
            window.schedule_default_reader_prompt()
            return not window.reader_strip.isHidden()

        self.assertFalse(shown())
        with patch.object(self.pdfiu, "WINDOWS_BUNDLE", True), \
                patch.object(self.pdfiu, "is_default_pdf_reader", return_value=False) as default:
            self.assertTrue(shown())
            self.assertFalse(shown())
            self.preferences.setValue("lector/ultimo_aviso", int(time.time()) - 8 * 86400)
            self.assertTrue(shown())
            self.preferences.setValue("lector/ultimo_aviso", 0)
            default.return_value = True
            self.assertFalse(shown())
            default.return_value = False
            window.silence_default_reader()
            self.assertFalse(shown())


if __name__ == "__main__":
    unittest.main()
