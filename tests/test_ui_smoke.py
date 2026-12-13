import importlib.util
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
class UiSmokeTests(unittest.TestCase):
    def test_main_window_initializes_themes_and_command_palette(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        import pdfiu

        app = QApplication.instance() or QApplication([])
        app.setStyle("Fusion")
        window = pdfiu.PDFiu(show_startup=False)
        try:
            self.assertEqual(pdfiu.apply_theme(app, "dark"), "dark")
            self.assertEqual(pdfiu.apply_theme(app, "light"), "light")
            commands = window.collect_palette_commands()
            self.assertGreater(len(commands), 10)
            window.filter_bookmarks("test")
            window.filter_bookmarks("")
        finally:
            window.close()
            window.deleteLater()
            app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()

    def test_page_grid_accepts_drops_and_reorders_items(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QMimeData, QPointF, Qt
        from PySide6.QtGui import QDragEnterEvent, QDropEvent
        from PySide6.QtWidgets import QApplication, QListWidgetItem
        from pdfiu_dialogs import _PageGrid

        app = QApplication.instance() or QApplication([])
        grid = _PageGrid()
        self.assertTrue(grid.acceptDrops())
        self.assertTrue(grid.viewport().acceptDrops())
        for i in range(4):
            item = QListWidgetItem(f"P{i + 1}")
            item.setData(Qt.ItemDataRole.UserRole, i)
            grid.addItem(item)
        grid.resize(600, 400)
        grid.show()
        app.processEvents()

        mime = QMimeData()
        mime.setData(_PageGrid.GRID_MIME, b"0")
        enter = QDragEnterEvent(grid.viewport().rect().center(), Qt.DropAction.MoveAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        grid.dragEnterEvent(enter)
        self.assertTrue(enter.isAccepted())

        # Drop page 0 at the end (after page 3)
        drop_pos = QPointF(grid.viewport().width() - 5, grid.viewport().height() - 5)
        drop = QDropEvent(drop_pos, Qt.DropAction.MoveAction, mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        grid.dropEvent(drop)
        self.assertTrue(drop.isAccepted())
        order = [grid.item(r).data(Qt.ItemDataRole.UserRole) for r in range(grid.count())]
        self.assertEqual(order, [1, 2, 3, 0])
        grid.close()

    def test_compress_dialog_presets_and_advanced_toggle(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from pdfiu_dialogs import CompressDialog

        app = QApplication.instance() or QApplication([])
        dialog = CompressDialog(None)
        try:
            self.assertEqual(dialog.current_settings()["preset"], "recommended")
            self.assertTrue(dialog.advanced_box.isHidden())
            dialog.advanced_toggle.setChecked(True)
            self.assertFalse(dialog.advanced_box.isHidden())
            dialog.grayscale.setChecked(True)
            self.assertEqual(dialog.current_settings()["preset"], "custom")
            self.assertTrue(dialog.current_settings()["grayscale"])
            dialog.apply_preset_index(2)
            self.assertEqual(dialog.current_settings()["preset"], "extreme")
            self.assertTrue(dialog.current_settings()["clean_metadata"])
            self.assertFalse(dialog.current_settings()["grayscale"])
            self.assertEqual(dialog.current_settings()["rasterize_mode"], "none")
            dialog.rasterize_mode.setCurrentIndex(1)
            self.assertEqual(dialog.current_settings()["rasterize_mode"], "heavy")
            self.assertEqual(dialog.current_settings()["preset"], "custom")
        finally:
            dialog.close()

    def test_message_box_buttons_are_not_clipped(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
        import pdfiu_ui

        app = QApplication.instance() or QApplication([])
        app.setStyle("Fusion")
        for theme in ("light", "dark"):
            pdfiu_ui.apply_theme(app, theme)
            dialog = QMessageBox()
            try:
                dialog.setWindowTitle("Guardar copia censurada")
                dialog.setText("Se borrarán las zonas marcadas. Las demás páginas conservarán el texto y los vectores.")
                dialog.setInformativeText(
                    "Solo las páginas con marcas se convierten en imágenes. Puedes recuperar su texto con OCR."
                )
                dialog.addButton("Censurar sin OCR", QMessageBox.ButtonRole.ActionRole)
                dialog.addButton("Con texto seleccionable (OCR)", QMessageBox.ButtonRole.AcceptRole)
                dialog.addButton(QMessageBox.StandardButton.Cancel).setText("Cancelar")
                dialog.show()
                app.processEvents()
                buttons = [b for b in dialog.findChildren(QPushButton) if b.text()]
                self.assertEqual(len(buttons), 3)
                for btn in buttons:
                    self.assertGreaterEqual(
                        btn.width(),
                        btn.sizeHint().width(),
                        f"Button {btn.text()!r} clipped in {theme} theme ({btn.width()} < {btn.sizeHint().width()})",
                    )
            finally:
                dialog.close()

    def test_visual_signature_dialog_initializes(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from pdfiu_dialogs import VisualSignatureDialog

        app = QApplication.instance() or QApplication([])
        dialog = VisualSignatureDialog(None)
        try:
            self.assertFalse(dialog.place_btn.isEnabled())
            self.assertTrue(dialog.remove_white.isChecked())
        finally:
            dialog.close()

    def test_stamp_rect_embeds_visual_signature_end_to_end(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image, ImageDraw
        from PySide6.QtCore import QEvent, QRectF
        from PySide6.QtWidgets import QApplication
        import pdfiu
        from pdf_ops import blank_pdf

        app = QApplication.instance() or QApplication([])
        window = pdfiu.PDFiu(show_startup=False)
        try:
            with TemporaryDirectory() as tmp:
                pdf_path = Path(tmp) / "doc.pdf"
                blank_pdf(pdf_path, 595, 842)
                sig_path = Path(tmp) / "sig.png"
                img = Image.new("RGB", (200, 80), "white")
                ImageDraw.Draw(img).line((10, 40, 190, 40), fill=(20, 40, 120), width=6)
                img.save(sig_path)

                window.open_path(pdf_path)
                before_size = window.path.stat().st_size
                window.pending_stamp = (str(sig_path), True)
                window.select_mode("signature-stamp")
                window.handle_rectangle(QRectF(40, 40, 180, 70))
                self.assertTrue(window.dirty)
                self.assertGreater(window.path.stat().st_size, before_size)
                self.assertIsNone(window.view.mode)
                window.view.close_pdfium_document()
        finally:
            window.dirty = False
            window.view.close_pdfium_document()
            window.close()
            window.deleteLater()
            app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()

    def test_macos_info_plist_registers_pdf_document_type(self):
        import plistlib
        from tempfile import TemporaryDirectory

        sys.path.insert(0, str(ROOT / "packaging"))
        try:
            import build_app
            from release_info import APP_VERSION
        finally:
            if str(ROOT / "packaging") in sys.path:
                sys.path.remove(str(ROOT / "packaging"))

        with TemporaryDirectory() as tmp:
            bundle = Path(tmp) / "PDFiu.app"
            plist_path = bundle / "Contents" / "Info.plist"
            plist_path.parent.mkdir(parents=True)
            with plist_path.open("wb") as stream:
                plistlib.dump({"CFBundleName": "PDFiu", "CFBundleShortVersionString": "0.0.0"}, stream)

            build_app.patch_macos_info_plist(bundle)

            with plist_path.open("rb") as stream:
                updated = plistlib.load(stream)
            self.assertEqual(updated["CFBundleShortVersionString"], APP_VERSION)
            self.assertEqual(updated["CFBundleVersion"], APP_VERSION)
            doc_types = updated["CFBundleDocumentTypes"]
            self.assertEqual(len(doc_types), 1)
            self.assertIn("com.adobe.pdf", doc_types[0]["LSItemContentTypes"])
            self.assertIn("pdf", doc_types[0]["CFBundleTypeExtensions"])

    def test_file_open_event_queues_and_opens_pdfs(self):
        from types import SimpleNamespace
        from PySide6.QtCore import QEvent
        import pdfiu

        class _DummyWindow:
            def __init__(self):
                self.opened = []
                self.raised = 0
                self.activated = 0

            def open_path(self, path):
                self.opened.append(path)

            def raise_(self):
                self.raised += 1

            def activateWindow(self):
                self.activated += 1

        class _DummyFileOpenEvent:
            def __init__(self, path):
                self._path = path

            def type(self):
                return QEvent.Type.FileOpen

            def file(self):
                return self._path

        holder = SimpleNamespace(_window=None, _pending_files=[])
        holder._open_file = lambda path: pdfiu.PDFiuApplication._open_file(holder, path)
        self.assertTrue(pdfiu.PDFiuApplication.event(holder, _DummyFileOpenEvent("/tmp/queued.pdf")))
        self.assertTrue(pdfiu.PDFiuApplication.event(holder, _DummyFileOpenEvent("/tmp/ignored.txt")))
        window = _DummyWindow()
        pdfiu.PDFiuApplication.attach_window(holder, window)
        self.assertTrue(pdfiu.PDFiuApplication.event(holder, _DummyFileOpenEvent("/tmp/live.PDF")))
        self.assertEqual(window.opened, ["/tmp/queued.pdf", "/tmp/live.PDF"])
        self.assertEqual(window.raised, 2)
        self.assertEqual(window.activated, 2)

    def test_word_line_shift_select_all_escape_and_search_prefill(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from tempfile import TemporaryDirectory
        from PySide6.QtCore import QEvent, QPointF
        from PySide6.QtWidgets import QApplication
        from reportlab.pdfgen.canvas import Canvas
        import pdfiu
        from pdfiu_views import PageView

        self.assertEqual(PageView.word_span_at("Hola mundo, prueba", 6), (5, 9))
        self.assertEqual(PageView.word_span_at("Hola mundo, prueba", 1), (0, 3))

        app = QApplication.instance() or QApplication([])
        window = pdfiu.PDFiu(show_startup=False)
        try:
            with TemporaryDirectory() as tmp:
                pdf_path = Path(tmp) / "office.pdf"
                canvas = Canvas(str(pdf_path), pagesize=(595, 842))
                canvas.setFont("Helvetica", 14)
                canvas.drawString(72, 740, "Primera linea completa de texto")
                canvas.drawString(72, 700, "Segunda linea diferente")
                canvas.showPage()
                canvas.drawString(72, 740, "Pagina dos")
                canvas.showPage()
                canvas.save()

                window.open_path(pdf_path)
                app.processEvents()
                _, _, coords = window.view.text_source

                # Double-click word selection
                word_pt = QPointF(*coords.device(135, 745))
                self.assertTrue(window.view.select_word_at(word_pt))
                self.assertEqual(window.view.copied_text.strip(), "linea")

                # Triple-click line selection
                self.assertTrue(window.view.select_line_at(word_pt))
                self.assertEqual(window.view.copied_text.strip(), "Primera linea completa de texto")

                # Ctrl+F pre-fills selected text
                window.open_search()
                self.assertEqual(window.find_input.text(), "Primera linea completa de texto")
                window.close_find_bar()

                # Shift+Click extends selection to second line
                second_pt = QPointF(*coords.device(160, 705))
                self.assertTrue(window.view.extend_selection_to(second_pt))
                self.assertIn("Segunda", window.view.copied_text)

                # Esc clears active text selection
                window.escape_view()
                self.assertEqual(window.view.copied_text, "")

                # Ctrl+A selects all text on current page
                window.select_all_text()
                self.assertIn("Primera linea", window.view.copied_text)
                self.assertIn("Segunda linea diferente", window.view.copied_text)
                window.view.close_pdfium_document()
        finally:
            window.dirty = False
            window.view.close_pdfium_document()
            window.close()
            window.deleteLater()
            app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
            app.processEvents()

    def test_shortcuts_dialog_builds_and_filters(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from pdfiu_dialogs import ShortcutsDialog

        app = QApplication.instance() or QApplication([])
        for is_mac, expected_mod in ((True, "⌘"), (False, "Ctrl+")):
            dialog = ShortcutsDialog(None, is_mac=is_mac)
            try:
                sections = dialog.sections(is_mac=is_mac)
                self.assertEqual(len(sections), 4)
                all_keys = " ".join(keys for _, entries in sections for _, keys in entries)
                self.assertIn(expected_mod, all_keys)
                dialog.apply_filter("triple")
                visible_rows = sum(
                    1 for _, rows in dialog._cards for widget, _ in rows if not widget.isHidden()
                )
                self.assertEqual(visible_rows, 1)
                self.assertTrue(dialog.empty_label.isHidden())
                dialog.apply_filter("zzzz-inexistente")
                self.assertFalse(dialog.empty_label.isHidden())
            finally:
                dialog.close()

    def test_drag_and_drop_image_accepts_common_formats(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from PIL import Image
        from PySide6.QtCore import QMimeData, QUrl
        from PySide6.QtWidgets import QApplication
        from pdfiu_views import PageList

        _ = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            jpg = Path(tmp) / "foto.jpg"
            png = Path(tmp) / "captura.png"
            txt = Path(tmp) / "notas.txt"
            Image.new("RGB", (80, 60), (10, 80, 160)).save(jpg, format="JPEG")
            Image.new("RGB", (80, 60), (160, 80, 10)).save(png, format="PNG")
            txt.write_text("hola", encoding="utf-8")

            mime_imgs = QMimeData()
            mime_imgs.setUrls([QUrl.fromLocalFile(str(jpg)), QUrl.fromLocalFile(str(png))])
            self.assertEqual(PageList.openable_paths(mime_imgs), [jpg, png])

            mime_bad = QMimeData()
            mime_bad.setUrls([QUrl.fromLocalFile(str(jpg)), QUrl.fromLocalFile(str(txt))])
            self.assertEqual(PageList.openable_paths(mime_bad), [])

    def test_form_direct_radio_click_and_inline_editors_no_crash(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from pypdf import PdfWriter
        from pypdf.generic import (
            ArrayObject, DecodedStreamObject, DictionaryObject,
            NameObject, NumberObject, RectangleObject, TextStringObject,
        )
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication, QComboBox, QLineEdit
        import pdfiu

        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "form_ui.pdf"
            writer = PdfWriter()
            page = writer.add_blank_page(width=400, height=300)
            annots = ArrayObject()
            fields_arr = ArrayObject()

            def ap(filled):
                s = DecodedStreamObject()
                s[NameObject("/Type")] = NameObject("/XObject")
                s[NameObject("/Subtype")] = NameObject("/Form")
                s[NameObject("/BBox")] = RectangleObject([0, 0, 20, 20])
                s.set_data(b"0 0 0 rg 2 2 16 16 re f" if filled else b"1 1 1 rg 0 0 20 20 re f")
                return writer._add_object(s)

            radio = DictionaryObject({
                NameObject("/FT"): NameObject("/Btn"),
                NameObject("/Ff"): NumberObject(1 << 15),
                NameObject("/T"): TextStringObject("cumple"),
                NameObject("/V"): NameObject("/Si"),
                NameObject("/Kids"): ArrayObject(),
            })
            radio_ref = writer._add_object(radio)
            for state, rect, active in (("/Si", [40, 220, 60, 240], True), ("/No", [100, 220, 120, 240], False)):
                kid = DictionaryObject({
                    NameObject("/Type"): NameObject("/Annot"),
                    NameObject("/Subtype"): NameObject("/Widget"),
                    NameObject("/Rect"): RectangleObject(rect),
                    NameObject("/Parent"): radio_ref,
                    NameObject("/AS"): NameObject(state if active else "/Off"),
                    NameObject("/AP"): DictionaryObject({
                        NameObject("/N"): DictionaryObject({
                            NameObject(state): ap(True),
                            NameObject("/Off"): ap(False),
                        })
                    }),
                })
                kid_ref = writer._add_object(kid)
                radio[NameObject("/Kids")].append(kid_ref)
                annots.append(kid_ref)
            fields_arr.append(radio_ref)

            tx = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Tx"),
                NameObject("/T"): TextStringObject("municipio"),
                NameObject("/V"): TextStringObject("Castalla"),
                NameObject("/DA"): TextStringObject("/Helv 10 Tf 0 g"),
                NameObject("/Rect"): RectangleObject([40, 140, 240, 164]),
            })
            tx_ref = writer._add_object(tx)
            annots.append(tx_ref)
            fields_arr.append(tx_ref)

            ch = DictionaryObject({
                NameObject("/Type"): NameObject("/Annot"),
                NameObject("/Subtype"): NameObject("/Widget"),
                NameObject("/FT"): NameObject("/Ch"),
                NameObject("/Ff"): NumberObject(1 << 17),
                NameObject("/T"): TextStringObject("mes"),
                NameObject("/V"): TextStringObject("Enero"),
                NameObject("/Opt"): ArrayObject([TextStringObject("Enero"), TextStringObject("Diciembre")]),
                NameObject("/DA"): TextStringObject("/Helv 10 Tf 0 g"),
                NameObject("/Rect"): RectangleObject([40, 80, 200, 104]),
            })
            ch_ref = writer._add_object(ch)
            annots.append(ch_ref)
            fields_arr.append(ch_ref)

            page[NameObject("/Annots")] = annots
            writer._root_object[NameObject("/AcroForm")] = DictionaryObject({
                NameObject("/Fields"): fields_arr,
                NameObject("/DA"): TextStringObject("/Helv 10 Tf 0 g"),
            })
            with open(pdf, "wb") as handle:
                writer.write(handle)

            window = pdfiu.PDFiu(show_startup=False)
            try:
                window.open_path(pdf)
                app.processEvents()

                # Direct click on NO radio button toggles immediately without opening a popup editor
                no_field = next(f for f in window.current_fields if f.name == "cumple" and f.on_state == "/No")
                window.apply_form_field(no_field)
                app.processEvents()
                self.assertIsNone(window.view.inline_editor)
                self.assertTrue(next(f for f in window.current_fields if f.name == "cumple" and f.on_state == "/No").checked)
                self.assertFalse(next(f for f in window.current_fields if f.name == "cumple" and f.on_state == "/Si").checked)

                # Direct click on SI switches back immediately
                si_field = next(f for f in window.current_fields if f.name == "cumple" and f.on_state == "/Si")
                window.apply_form_field(si_field)
                app.processEvents()
                self.assertIsNone(window.view.inline_editor)
                self.assertTrue(next(f for f in window.current_fields if f.name == "cumple" and f.on_state == "/Si").checked)

                # Inline text editor commits cleanly via editingFinished without crashing
                tx_field = next(f for f in window.current_fields if f.name == "municipio")
                window.apply_form_field(tx_field)
                self.assertIsNotNone(window.view.inline_editor)
                line_edit = window.view.inline_editor[1]
                self.assertIsInstance(line_edit, QLineEdit)
                line_edit.setText("Alicante")
                line_edit.editingFinished.emit()
                app.processEvents()
                self.assertIsNone(window.view.inline_editor)
                self.assertEqual(next(f for f in window.current_fields if f.name == "municipio").value, "Alicante")

                # Inline combobox commits cleanly via activated without crashing
                ch_field = next(f for f in window.current_fields if f.name == "mes")
                window.apply_form_field(ch_field)
                self.assertIsNotNone(window.view.inline_editor)
                combo = window.view.inline_editor[1]
                self.assertIsInstance(combo, QComboBox)
                combo.setCurrentIndex(1)
                combo.activated.emit(1)
                app.processEvents()
                self.assertIsNone(window.view.inline_editor)
                self.assertEqual(next(f for f in window.current_fields if f.name == "mes").value, "Diciembre")
            finally:
                window.dirty = False
                window.view.close_pdfium_document()
                window.close()
                window.deleteLater()
                app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                app.processEvents()


if __name__ == "__main__":
    unittest.main()
