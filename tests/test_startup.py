import importlib.util
import os
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None
HAS_PDF_DEPS = HAS_PYSIDE6 and all(
    importlib.util.find_spec(m) is not None for m in ("pypdf", "pypdfium2")
)


class StartupOptimizationTests(unittest.TestCase):
    def _run_import_probe(self, module_name, forbidden):
        script = (
            "import importlib, sys; "
            f"importlib.import_module({module_name!r}); "
            f"loaded = [m for m in {list(forbidden)!r} if m in sys.modules]; "
            "assert not loaded, f'Unexpected imports: {loaded}'; "
        )
        if module_name == "pdfiu":
            script += (
                "from PySide6.QtWidgets import QApplication; "
                "assert QApplication.instance() is None, 'Importing pdfiu must not create QApplication'"
            )
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
    def test_bootstrap_and_ui_do_not_import_pdf_stack(self):
        forbidden = ("pdf_ops", "pypdf", "pypdfium2", "reportlab")
        self._run_import_probe("pdfiu_ui", forbidden)
        if HAS_PYSIDE6:
            self._run_import_probe(
                "pdfiu_bootstrap",
                forbidden + (
                    "pdfiu_views", "pdfiu_dialogs", "pdf_print",
                    "pdf_print_dialog", "pdf_archive", "document_export", "plan_tools",
                ),
            )

    @unittest.skipUnless(HAS_PDF_DEPS, "PySide6 or PDF dependencies not installed in this environment")
    def test_pdf_ops_does_not_import_reportlab_on_import(self):
        self._run_import_probe("pdf_ops", ("reportlab",))

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
    def test_pdfiu_import_defers_feature_modules_and_skips_qapplication(self):
        self._run_import_probe(
            "pdfiu",
            ("reportlab", "pdf_print", "pdf_print_dialog", "pdf_archive", "document_export", "plan_tools"),
        )

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
    def test_header_editor_and_reportlab_ops_work_with_lazy_imports(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PIL import Image
        from PySide6.QtWidgets import QApplication
        import pdf_ops
        from pdfiu_ui import HeaderEditor

        _ = QApplication.instance() or QApplication([])
        editor = HeaderEditor()
        try:
            editor.text.setPlainText("Cabecera de prueba")
            lines = editor.formatted_lines()
            self.assertEqual(len(lines), 1)
            self.assertIsInstance(lines[0][0], pdf_ops.HeaderRun)
            self.assertEqual(lines[0][0].text, "Cabecera de prueba")
        finally:
            editor.close()
            editor.deleteLater()

        with TemporaryDirectory() as tmp:
            img_path = Path(tmp) / "sample.png"
            pdf_path = Path(tmp) / "sample.pdf"
            out_path = Path(tmp) / "stamped.pdf"
            Image.new("RGB", (100, 100), (20, 40, 80)).save(img_path)
            pdf_ops.images_to_pdf([(str(img_path), 0)], pdf_path, lambda *_: None)
            pdf_ops.add_header_footer(pdf_path, out_path, [0], "Página {página}", True, "center", 24, 24, 10)
            with pdf_ops.page_text(out_path, 0) as content:
                self.assertIn("Página 1", content.get_text_range())

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
    def test_screen_aware_dpr_icon_rendering_and_refresh(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from types import SimpleNamespace
        from PySide6.QtWidgets import QApplication
        import pdfiu_ui

        app = QApplication.instance() or QApplication([])
        pdfiu_ui._reset_icon_screen_cache()
        try:
            fake_screens = [
                SimpleNamespace(devicePixelRatio=lambda: 1.5),
                SimpleNamespace(devicePixelRatio=lambda: 1.0),
                SimpleNamespace(devicePixelRatio=lambda: 1.5),
                SimpleNamespace(devicePixelRatio=lambda: 0.0),
            ]
            with patch.object(pdfiu_ui.QGuiApplication, "screens", return_value=fake_screens):
                dprs = pdfiu_ui._compute_icon_dprs()
            self.assertEqual(dprs, (1.0, 1.5))

            pdfiu_ui._icon_dpr_tuple = (1.0,)
            render_calls = []
            orig_render = pdfiu_ui._render_icon.__wrapped__

            def counting_render(*args):
                render_calls.append(args[-1])
                return orig_render(*args)

            with patch.object(pdfiu_ui, "_render_icon", side_effect=counting_render):
                rendered = pdfiu_ui.icon("document", 16)
            self.assertFalse(rendered.isNull())
            self.assertEqual(render_calls, [(1.0,)])
            self.assertEqual(len(rendered.availableSizes()), 1)

            # Trigger DPR tuple change refresh without crashing
            with patch.object(pdfiu_ui.QGuiApplication, "screens", return_value=[SimpleNamespace(devicePixelRatio=lambda: 2.0)]), \
                 patch.object(pdfiu_ui, "refresh_widget_icons") as mock_refresh:
                pdfiu_ui._refresh_icons_if_dpr_changed(app)
            self.assertEqual(pdfiu_ui.icon_dprs(), (1.0, 2.0))
            mock_refresh.assert_called_once_with(app)
        finally:
            pdfiu_ui._reset_icon_screen_cache()
            pdfiu_ui.configure_icon_screens(app)

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
    def test_dark_theme_before_window_construction_renders_dark_icons_in_one_pass(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        import pdfiu
        import pdfiu_ui

        app = QApplication.instance() or QApplication([])
        try:
            self.assertEqual(pdfiu_ui.apply_theme(app, "dark"), "dark")
            with patch.object(pdfiu_ui, "apply_theme") as mock_apply:
                window = pdfiu.PDFiu(show_startup=False)
                try:
                    mock_apply.assert_not_called()
                    self.assertEqual(pdfiu_ui._active_theme, "dark")
                    self.assertEqual(pdfiu_ui.icon_ink(), "#dce6f2")
                finally:
                    window.close()
                    window.deleteLater()
                    app.sendPostedEvents(None, QEvent.Type.DeferredDelete)
                    app.processEvents()
        finally:
            pdfiu_ui.apply_theme(app, "light")

    @unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
    def test_macos_compatibility_guards(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        import ctypes
        from types import SimpleNamespace
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QApplication
        import app_logging
        import pdfiu_bootstrap
        import pdfiu_views

        app = QApplication.instance() or QApplication([])

        prev_mutex = pdfiu_bootstrap._windows_setup_mutex
        pdfiu_bootstrap._windows_setup_mutex = None
        try:
            with patch.object(pdfiu_bootstrap, "WINDOWS_BUNDLE", False), \
                 patch.object(ctypes, "WinDLL", side_effect=AssertionError("WinDLL should not be called"), create=True):
                self.assertIsNone(pdfiu_bootstrap.acquire_windows_setup_mutex())
        finally:
            pdfiu_bootstrap._windows_setup_mutex = prev_mutex

        with patch.object(app_logging.sys, "platform", "darwin"):
            expected = Path.home() / ".local" / "state" / "PDFiu" / "logs"
            self.assertEqual(app_logging.log_directory("PDFiu"), expected)

        with patch.object(pdfiu_views.sys, "platform", "darwin"), \
             patch.object(ctypes, "WinDLL", side_effect=AssertionError("WinDLL should not be called"), create=True):
            pdfiu_views.set_clipboard_text("Hola macOS")
            self.assertEqual(app.clipboard().text(), "Hola macOS")

        class _DummyWindow:
            def __init__(self):
                self.pdfs = []
                self.inputs = []
                self.raised = 0
                self.activated = 0

            def open_path(self, path):
                self.pdfs.append(path)

            def open_input_paths(self, paths):
                self.inputs.append(list(paths))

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
        holder._open_file = lambda path: pdfiu_bootstrap.PDFiuApplication._open_file(holder, path)
        self.assertTrue(pdfiu_bootstrap.PDFiuApplication.event(holder, _DummyFileOpenEvent("/tmp/queued.pdf")))
        self.assertTrue(pdfiu_bootstrap.PDFiuApplication.event(holder, _DummyFileOpenEvent("/tmp/queued.png")))
        window = _DummyWindow()
        pdfiu_bootstrap.PDFiuApplication.attach_window(holder, window)
        self.assertEqual(window.pdfs, ["/tmp/queued.pdf"])
        self.assertEqual(window.inputs, [["/tmp/queued.png"]])
        self.assertEqual(window.raised, 2)
        self.assertEqual(window.activated, 2)


if __name__ == "__main__":
    unittest.main()
