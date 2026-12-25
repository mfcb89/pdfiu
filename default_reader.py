"""Ask Windows which application opens PDF files."""

import ctypes
from urllib.parse import quote


ASSOCSTR_PROGID = 20
ASSOCSTR_APPID = 21
# Written by packaging/windows.iss, or by Windows when the user browses to PDFiu.exe.
INSTALLER_PROGIDS = {"pdfiu.document", "applications\\pdfiu.exe"}


def package_app_id():
    """Return the Microsoft Store application id, or None for the classic installer."""
    size = ctypes.c_uint32(512)
    buffer = ctypes.create_unicode_buffer(size.value)
    if ctypes.WinDLL("kernel32").GetCurrentApplicationUserModelId(ctypes.byref(size), buffer) != 0:
        return None
    return buffer.value


def association(kind, extension=".pdf"):
    size = ctypes.c_ulong(1024)
    buffer = ctypes.create_unicode_buffer(size.value)
    query = ctypes.WinDLL("shlwapi").AssocQueryStringW
    query.argtypes = (ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_void_p)
    return buffer.value if query(0, kind, extension, None, buffer, ctypes.byref(size)) == 0 else ""


def is_default_pdf_reader():
    app_id = package_app_id()
    if app_id:
        return association(ASSOCSTR_APPID).casefold() == app_id.casefold()
    return association(ASSOCSTR_PROGID).casefold() in INSTALLER_PROGIDS


def default_apps_url():
    """Windows only lets the user change this, so open the settings page of PDFiu itself."""
    app_id = package_app_id()
    target = f"registeredAUMID={quote(app_id, safe='')}" if app_id else "registeredAppUser=PDFiu"
    return f"ms-settings:defaultapps?{target}"
