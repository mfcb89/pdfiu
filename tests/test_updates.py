import importlib.util
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

HAS_PYSIDE6 = importlib.util.find_spec("PySide6") is not None


@unittest.skipUnless(HAS_PYSIDE6, "PySide6 not installed in this environment")
class WeeklyUpdatesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        import pdfiu

        cls.app = QApplication.instance() or QApplication([])
        cls.pdfiu = pdfiu

    def _make_window(self, tmp_dir):
        from PySide6.QtCore import QSettings

        prefs = QSettings(str(Path(tmp_dir) / "prefs.ini"), QSettings.Format.IniFormat)
        prefs.setValue("idioma/interfaz", "es")
        window = self.pdfiu.PDFiu(show_startup=False, preferences=prefs)
        return window, prefs

    def _pump_until_idle(self, window, timeout=3.0):
        deadline = time.monotonic() + timeout
        while window._update_check_active and time.monotonic() < deadline:
            self.app.processEvents()
            time.sleep(0.01)
        self.app.processEvents()
        self.assertFalse(window._update_check_active, "Silent update check did not finish in time")

    def test_standalone_default_enabled_and_opt_out_skips_startup_check(self):
        with TemporaryDirectory() as tmp:
            window, prefs = self._make_window(tmp)
            try:
                self.assertTrue(prefs.value("actualizaciones/comprobar_al_iniciar", True, type=bool))
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=None) as mock_latest:
                    window.schedule_update_check()
                    self._pump_until_idle(window)
                mock_latest.assert_called_once()

                prefs.setValue("actualizaciones/comprobar_al_iniciar", False)
                prefs.setValue("actualizaciones/ultima_comprobacion", 0)
                prefs.sync()
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release") as mock_latest:
                    window.schedule_update_check()
                mock_latest.assert_not_called()
                self.assertFalse(window._update_check_active)
            finally:
                window.close()

    def test_store_package_isolation_silent_manual_and_preferences(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QCheckBox, QDialog, QLabel, QMessageBox

        with TemporaryDirectory() as tmp:
            window, prefs = self._make_window(tmp)
            prefs.setValue("actualizaciones/comprobar_al_iniciar", True)
            prefs.sync()
            try:
                with patch.object(self.pdfiu, "is_store_package", return_value=True), \
                     patch.object(self.pdfiu, "latest_release") as mock_latest:
                    window.schedule_update_check()
                    window.check_updates(silent=True)
                mock_latest.assert_not_called()
                self.assertFalse(window._update_check_active)

                # Manual Store check shows Store message, opens STORE_PROTOCOL_URL, and warns on failure
                opened_urls = []
                warnings = []

                def fake_msg_exec(msg_box):
                    self.assertTrue(
                        "Microsoft Store gestiona las actualizaciones de esta versión" in msg_box.text()
                        or "Microsoft Store manages updates for this version" in msg_box.text(),
                        msg_box.text(),
                    )
                    open_btn = next(b for b in msg_box.buttons() if "Microsoft Store" in b.text())
                    msg_box.clickedButton = lambda: open_btn
                    return 0

                with patch.object(self.pdfiu, "is_store_package", return_value=True), \
                     patch.object(self.pdfiu, "latest_release") as mock_latest, \
                     patch.object(QMessageBox, "exec", new=fake_msg_exec), \
                     patch.object(QMessageBox, "warning", side_effect=lambda *args: warnings.append(args)), \
                     patch.object(self.pdfiu.QDesktopServices, "openUrl", side_effect=lambda url: (opened_urls.append(url.toString()), False)[1]):
                    window.check_updates(silent=False)

                mock_latest.assert_not_called()
                self.assertEqual(opened_urls, [self.pdfiu.STORE_PROTOCOL_URL])
                self.assertEqual(len(warnings), 1)
                self.assertIn("Microsoft Store", warnings[0][2])

                # Preferences hides startup checkbox and preserves existing setting
                def fake_prefs_exec(dialog):
                    checkboxes = [
                        cb for cb in dialog.findChildren(QCheckBox)
                        if "actualizaciones" in cb.text().lower() or "updates" in cb.text().lower()
                    ]
                    self.assertEqual(checkboxes, [])
                    labels = [
                        lbl.text() for lbl in dialog.findChildren(QLabel)
                        if "Microsoft Store" in lbl.text()
                    ]
                    self.assertTrue(labels)
                    return QDialog.DialogCode.Accepted

                with patch.object(self.pdfiu, "is_store_package", return_value=True), \
                     patch.object(QDialog, "exec", new=fake_prefs_exec):
                    window.show_preferences()
                self.assertTrue(prefs.value("actualizaciones/comprobar_al_iniciar", False, type=bool))
            finally:
                window.close()

    def test_weekly_cooldown_blocks_recent_and_allows_due_check(self):
        from release_info import UPDATE_CHECK_INTERVAL_SECONDS

        with TemporaryDirectory() as tmp:
            window, prefs = self._make_window(tmp)
            prefs.setValue("actualizaciones/comprobar_al_iniciar", True)
            prefs.setValue("actualizaciones/ultima_comprobacion", int(time.time()) - 3600)
            prefs.sync()
            try:
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release") as mock_latest:
                    window.schedule_update_check()
                mock_latest.assert_not_called()

                prefs.setValue("actualizaciones/ultima_comprobacion", int(time.time()) - UPDATE_CHECK_INTERVAL_SECONDS - 10)
                prefs.sync()
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=None) as mock_latest:
                    window.schedule_update_check()
                    self._pump_until_idle(window)
                mock_latest.assert_called_once()
            finally:
                window.close()

    def test_silent_update_shows_nonblocking_strip_dismiss_and_skip(self):
        from release_info import ReleaseInfo

        release_v2 = ReleaseInfo(version="2.0.0", url="https://example.com/2.0.0", notes="<b>HTML</b>")
        release_v3 = ReleaseInfo(version="3.0.0", url="https://example.com/3.0.0", notes="Notes")

        with TemporaryDirectory() as tmp:
            window, prefs = self._make_window(tmp)
            prefs.setValue("actualizaciones/comprobar_al_iniciar", True)
            window.show()
            self.app.processEvents()
            try:
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=release_v2), \
                     patch.object(self.pdfiu.QMessageBox, "exec") as mock_modal:
                    window.schedule_update_check()
                    self._pump_until_idle(window)
                mock_modal.assert_not_called()
                self.assertFalse(window.update_strip.isHidden())
                self.assertIn("2.0.0", window.update_strip_label.text())
                self.assertNotIn("HTML", window.update_strip_label.text())
                self.assertGreater(int(prefs.value("actualizaciones/ultima_comprobacion", 0)), 0)

                # "Ahora no" hides strip without skipping version
                window.update_dismiss_btn.click()
                self.assertTrue(window.update_strip.isHidden())
                self.assertEqual(prefs.value("actualizaciones/version_omitida", ""), "")

                # Show again, then "Omitir esta versión" stores version_omitida and hides
                prefs.setValue("actualizaciones/ultima_comprobacion", 0)
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=release_v2):
                    window.schedule_update_check()
                    self._pump_until_idle(window)
                self.assertFalse(window.update_strip.isHidden())
                window.update_skip_btn.click()
                self.assertTrue(window.update_strip.isHidden())
                self.assertEqual(prefs.value("actualizaciones/version_omitida", ""), "2.0.0")

                # Skipped version stays suppressed on next silent check
                prefs.setValue("actualizaciones/ultima_comprobacion", 0)
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=release_v2):
                    window.schedule_update_check()
                    self._pump_until_idle(window)
                self.assertTrue(window.update_strip.isHidden())

                # Newer version still surfaces
                prefs.setValue("actualizaciones/ultima_comprobacion", 0)
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=release_v3):
                    window.schedule_update_check()
                    self._pump_until_idle(window)
                self.assertFalse(window.update_strip.isHidden())
                self.assertIn("3.0.0", window.update_strip_label.text())
            finally:
                window.close()

    def test_silent_network_error_does_not_advance_last_checked(self):
        with TemporaryDirectory() as tmp:
            window, prefs = self._make_window(tmp)
            prefs.setValue("actualizaciones/comprobar_al_iniciar", True)
            prefs.setValue("actualizaciones/ultima_comprobacion", 12345)
            window.show()
            self.app.processEvents()
            try:
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", side_effect=OSError("offline")), \
                     patch.object(self.pdfiu.QMessageBox, "warning") as mock_warn:
                    window.check_updates(silent=True)
                    self._pump_until_idle(window)
                mock_warn.assert_not_called()
                self.assertEqual(int(prefs.value("actualizaciones/ultima_comprobacion", 0)), 12345)
                self.assertTrue(window.menu_update.isEnabled())
            finally:
                window.close()

    def test_manual_check_bypasses_cooldown_and_skipped_and_uses_plain_text(self):
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QMessageBox
        from release_info import ReleaseInfo

        release = ReleaseInfo(version="2.0.0", url="https://example.com/2.0.0", notes="<b>Not HTML</b>")

        with TemporaryDirectory() as tmp:
            window, prefs = self._make_window(tmp)
            prefs.setValue("actualizaciones/ultima_comprobacion", int(time.time()))
            prefs.setValue("actualizaciones/version_omitida", "2.0.0")
            try:
                observed_formats = []

                def fake_exec(msg_box):
                    observed_formats.append(msg_box.textFormat())
                    dismiss_btn = next(b for b in msg_box.buttons() if "Ahora no" in b.text() or "Not now" in b.text())
                    msg_box.clickedButton = lambda: dismiss_btn
                    return 0

                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", return_value=release), \
                     patch.object(QMessageBox, "exec", new=fake_exec):
                    window.check_updates(silent=False)
                    deadline = time.monotonic() + 3.0
                    while window.job is not None and time.monotonic() < deadline:
                        self.app.processEvents()
                        time.sleep(0.01)
                    self.app.processEvents()

                self.assertEqual(observed_formats, [Qt.TextFormat.PlainText])
                self.assertGreater(int(prefs.value("actualizaciones/ultima_comprobacion", 0)), 0)
                self.assertTrue(window.menu_update.isEnabled())
            finally:
                window.close()

    def test_duplicate_suppression_and_close_while_blocked_does_not_hang(self):
        started = threading.Event()
        release_gate = threading.Event()

        def slow_latest_release(_channel):
            started.set()
            release_gate.wait(timeout=2.0)
            return None

        with TemporaryDirectory() as tmp:
            window, _ = self._make_window(tmp)
            window.show()
            self.app.processEvents()
            try:
                with patch.object(self.pdfiu, "is_store_package", return_value=False), \
                     patch.object(self.pdfiu, "latest_release", side_effect=slow_latest_release) as mock_latest:
                    window.check_updates(silent=True)
                    self.assertTrue(started.wait(timeout=1.0))
                    self.assertTrue(window._update_check_active)
                    self.assertFalse(window.menu_update.isEnabled())

                    # Duplicate silent and manual checks must be suppressed while active
                    window.check_updates(silent=True)
                    window.check_updates(silent=False)
                    self.assertEqual(mock_latest.call_count, 1)

                    # Closing while blocked must return immediately without hanging
                    t0 = time.monotonic()
                    window.close()
                    elapsed = time.monotonic() - t0
                    self.assertLess(elapsed, 0.5)
                    self.assertFalse(window._update_check_active)
                    self.assertFalse(window._update_poll_timer.isActive())
                    self.assertTrue(window.menu_update.isEnabled())
            finally:
                release_gate.set()


if __name__ == "__main__":
    unittest.main()
