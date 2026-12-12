"""Early startup bootstrap before importing the heavy PDF stack."""

import os
from pathlib import Path
import sys

from PySide6.QtCore import QEvent, QSettings
from PySide6.QtWidgets import QApplication

from app_logging import setup_logging
from pdfiu_ui import apply_theme, brand_icon, configure_icon_screens, startup_screen
from release_info import APP_NAME, APP_VERSION
from translations import initialize_language, tr


ROOT = Path(__file__).resolve().parent
RUNTIME = Path(os.environ.get("PDFIU_RUNTIME", ROOT / "runtime"))
WINDOWS_BUNDLE = sys.platform == "win32" and getattr(sys, "frozen", False)
_windows_setup_mutex = None


def ensure_runtime_deps_on_path():
    deps_dir = RUNTIME / "deps"
    if deps_dir.is_dir():
        deps_str = str(deps_dir)
        if deps_str not in sys.path:
            sys.path.insert(0, deps_str)


def acquire_windows_setup_mutex():
    global _windows_setup_mutex
    if not WINDOWS_BUNDLE or _windows_setup_mutex is not None:
        return _windows_setup_mutex
    import ctypes
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create_mutex = kernel.CreateMutexW
    create_mutex.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
    create_mutex.restype = wintypes.HANDLE
    # Inno Setup shares this mutex with older installations.
    handle = create_mutex(None, False, r"Local\PDFiu.Setup.AA1A6AE8")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    _windows_setup_mutex = handle
    return handle


def create_preferences():
    if WINDOWS_BUNDLE:
        local_data = Path(os.environ["LOCALAPPDATA"])
        data = local_data / APP_NAME
        data.mkdir(parents=True, exist_ok=True)
        preferences_file = data / "preferencias.ini"
        preferences = QSettings(str(preferences_file), QSettings.Format.IniFormat)
        legacy = local_data / "Folio PDF" / "preferencias.ini"
        if not preferences_file.exists() and legacy.is_file():
            old_preferences = QSettings(str(legacy), QSettings.Format.IniFormat)
            for key in old_preferences.allKeys():
                preferences.setValue(key, old_preferences.value(key))
            preferences.sync()
        return preferences
    preferences = QSettings(
        QSettings.Format.IniFormat, QSettings.Scope.UserScope, APP_NAME, APP_NAME
    )
    if not Path(preferences.fileName()).is_file():
        old_preferences = QSettings(
            QSettings.Format.IniFormat, QSettings.Scope.UserScope, "Folio PDF", "Folio PDF"
        )
        for key in old_preferences.allKeys():
            preferences.setValue(key, old_preferences.value(key))
        preferences.sync()
    return preferences


class PDFiuApplication(QApplication):
    """Handle macOS Finder 'Open With' / double-click FileOpen events safely."""

    def __init__(self, argv):
        super().__init__(argv)
        self._window = None
        self._pending_files = []

    def attach_window(self, window):
        self._window = window
        pending, self._pending_files = self._pending_files, []
        for path in pending:
            self._open_file(path)

    def _open_file(self, path):
        if self._window is None:
            self._pending_files.append(path)
            return
        suffix = Path(path).suffix.lower()
        if suffix == ".pdf":
            self._window.open_path(path)
            self._window.raise_()
            self._window.activateWindow()
        else:
            from pdf_ops import is_image_path

            if is_image_path(path):
                self._window.open_input_paths([path])
                self._window.raise_()
                self._window.activateWindow()

    def event(self, event):
        if event.type() == QEvent.Type.FileOpen:
            path = event.file()
            if path:
                self._open_file(path)
                return True
        return super().event(event)


def bootstrap_application(argv):
    ensure_runtime_deps_on_path()
    setup_logging(APP_NAME, APP_VERSION)
    acquire_windows_setup_mutex()
    application = PDFiuApplication(argv)
    application.setApplicationName(APP_NAME)
    application.setApplicationVersion(APP_VERSION)
    application.setWindowIcon(brand_icon())
    application.setStyle("Fusion")
    preferences = create_preferences()
    initialize_language(preferences.value("idioma/interfaz", "system"))
    apply_theme(application, preferences.value("apariencia/tema", "system"))
    configure_icon_screens(application)
    splash = startup_screen(tr("Proyecto libre creado por mfcb89"))
    splash.show()
    application.processEvents()
    return application, preferences, splash
