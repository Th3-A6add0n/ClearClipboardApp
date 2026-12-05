"""
ClearClipboardApp - Windows system tray applet.

Left-click the tray icon  -> clears the clipboard immediately
                             (same as Settings > System > Clipboard > Clear).
Right-click the tray icon -> menu with "Clear Clipboard" and "Exit".

Pure Win32 via ctypes - no third-party dependencies.

What the Settings "Clear clipboard data" button does, and what this does:
  1. Win32 EmptyClipboard() on the current clipboard (clears current data,
     including anything staged in clipboard chain viewers).
  2. Deletes the persisted clipboard-history store files (Win+V history),
     if that store exists on this machine.
"""

import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes

def _resource_dir():
    """Folder holding bundled resources (works inside PyInstaller too)."""
    if getattr(sys, "_MEIPASS", None):  # frozen by PyInstaller (onefile)
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = _resource_dir()
ICON_PATH = os.path.join(APP_DIR, "assets", "icon.ico")

# Persisted clipboard-history store (present only if clipboard history
# has been used on this machine). Removing these files additionally
# empties the Win+V history list, like the Settings button does.
HISTORY_DIR = os.path.join(
    os.environ.get("LOCALAPPDATA", ""), "Microsoft", "Windows", "Clipboard"
)

# ---------------------------------------------------------------- Win32 API

user32 = ctypes.windll.user32
shell32 = ctypes.windll.shell32
kernel32 = ctypes.windll.kernel32

WM_DESTROY = 0x0002
WM_RBUTTONUP = 0x0205
WM_LBUTTONDBLCLK = 0x0203
WM_LBUTTONDOWN = 0x0201
WM_CALLBACK = 0x7B53  # custom message the tray icon sends us
WM_COMMAND = 0x0111

NIM_ADD = 0x00000000
NIM_MODIFY = 0x00000001
NIM_DELETE = 0x00000002
NIF_MESSAGE = 0x00000001
NIF_ICON = 0x00000002
NIF_TIP = 0x00000004

ID_CLEAR = 1
ID_EXIT = 2
HWND_MESSAGE = -3
TOOLTIP = "Clear Clipboard (click to clear)"

class _GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.ULONG), ("Data2", wintypes.USHORT),
                ("Data3", wintypes.USHORT), ("Data4", wintypes.BYTE * 8)]


class _NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", wintypes.WCHAR * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", wintypes.WCHAR * 256),
        ("uTimeout", wintypes.UINT),
        ("szInfoTitle", wintypes.WCHAR * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", _GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]

Shell_NotifyIconW = shell32.Shell_NotifyIconW
Shell_NotifyIconW.restype = wintypes.BOOL
Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(_NOTIFYICONDATAW)]

LoadImageW = user32.LoadImageW
LoadImageW.restype = wintypes.HICON
LoadImageW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR,
                       wintypes.UINT, ctypes.c_int, ctypes.c_int, wintypes.UINT]

GetModuleHandleW = kernel32.GetModuleHandleW
GetModuleHandleW.restype = wintypes.HMODULE
GetModuleHandleW.argtypes = [wintypes.LPCWSTR]

class _WNDCLASS(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        ("lpfnWndProc", ctypes.c_void_p),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]

RegisterClassW = user32.RegisterClassW
RegisterClassW.restype = wintypes.ATOM
RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASS)]

CreateWindowExW = user32.CreateWindowExW
CreateWindowExW.restype = wintypes.HWND
CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                            wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                            ctypes.c_int, ctypes.c_int, wintypes.HWND,
                            wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID]

DefWindowProcW = user32.DefWindowProcW
DefWindowProcW.restype = ctypes.c_long
DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                           wintypes.LPARAM]

CreatePopupMenu = user32.CreatePopupMenu
CreatePopupMenu.restype = wintypes.HMENU

AppendMenuW = user32.AppendMenuW
AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t,
                        wintypes.LPCWSTR]

DestroyMenu = user32.DestroyMenu
DestroyMenu.restype = wintypes.BOOL
DestroyMenu.argtypes = [wintypes.HMENU]

GetCursorPos = user32.GetCursorPos
GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]

SetForegroundWindow = user32.SetForegroundWindow
SetForegroundWindow.restype = wintypes.BOOL
SetForegroundWindow.argtypes = [wintypes.HWND]

TrackPopupMenu = user32.TrackPopupMenu
TrackPopupMenu.restype = wintypes.BOOL
TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int,
                           ctypes.c_int, ctypes.c_int, wintypes.HWND,
                           wintypes.LPVOID]

PostMessageW = user32.PostMessageW
PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                         wintypes.LPARAM]

GetMessageW = user32.GetMessageW
GetMessageW.restype = wintypes.BOOL
GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                        wintypes.UINT, wintypes.UINT]

TranslateMessage = user32.TranslateMessage
TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]

DispatchMessageW = user32.DispatchMessageW
DispatchMessageW.restype = ctypes.c_long
DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]

OpenClipboard = user32.OpenClipboard
OpenClipboard.restype = wintypes.BOOL
OpenClipboard.argtypes = [wintypes.HWND]

CloseClipboard = user32.CloseClipboard
CloseClipboard.restype = wintypes.BOOL

EmptyClipboard = user32.EmptyClipboard
EmptyClipboard.restype = wintypes.BOOL

DestroyWindow = user32.DestroyWindow
DestroyWindow.restype = wintypes.BOOL
DestroyWindow.argtypes = [wintypes.HWND]

PostQuitMessage = user32.PostQuitMessage
PostQuitMessage.argtypes = [ctypes.c_int]

TRACK_POPUP_MENU_FLAGS = 0x0001 | 0x0002 | 0x0004 | 0x0008 | 0x0100  # TPM_RIGHTBUTTON|LEFTALIGN|TOP|NOAnimate|VERTBAR


# ------------------------------------------------------------ clipboard ops

def empty_clipboard(retries: int = 10, delay: float = 0.05) -> bool:
    """Call EmptyClipboard() the same way the Settings app does.

    The clipboard can be momentarily locked by other apps (clipboard
    managers, Office, RDP sessions), so retry briefly.
    """
    for _ in range(retries):
        if user32.OpenClipboard(None):
            try:
                user32.EmptyClipboard()
                return True
            finally:
                user32.CloseClipboard()
        time.sleep(delay)
    return False


def clear_history_store() -> None:
    """Remove persisted clipboard-history files, if the store exists."""
    if not os.path.isdir(HISTORY_DIR):
        return
    for root, _dirs, files in os.walk(HISTORY_DIR):
        for name in files:
            path = os.path.join(root, name)
            try:
                os.chmod(path, 0o600)
                os.remove(path)
            except OSError:
                pass  # locked by the Clipboard service; skip


def clear_clipboard(nid: _NOTIFYICONDATAW) -> None:
    ok = empty_clipboard()
    clear_history_store()
    # Flash the tooltip as feedback.
    nid.szTip = "Clipboard cleared!" if ok else "Clipboard was locked by another app"
    Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))

    def restore():
        time.sleep(2.5)
        nid.szTip = TOOLTIP
        Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid))
    threading.Thread(target=restore, daemon=True).start()


# ------------------------------------------------------------ tray plumbing

class TrayApp:
    def __init__(self):
        self.nid = _NOTIFYICONDATAW()
        self.nid.cbSize = ctypes.sizeof(_NOTIFYICONDATAW)
        self.menu = None
        self.proc = self._make_wndproc()  # keep a reference alive forever

    def _make_wndproc(self):
        WNDPROC = ctypes.WINFUNCTYPE(
            ctypes.c_long, wintypes.HWND, wintypes.UINT,
            wintypes.WPARAM, wintypes.LPARAM)

        def wndproc(hwnd, msg, wp, lp):
            if msg == WM_CALLBACK:
                # lp carries the mouse message, not the icon ID.
                if lp == WM_LBUTTONDOWN or lp == WM_LBUTTONDBLCLK:
                    clear_clipboard(self.nid)
                elif lp == WM_RBUTTONUP:
                    self._show_menu(hwnd)
            elif msg == WM_COMMAND:
                if wp & 0xFFFF == ID_EXIT:
                    DestroyWindow(hwnd)
                    return 0
                elif wp & 0xFFFF == ID_CLEAR:
                    clear_clipboard(self.nid)
            elif msg == WM_DESTROY:
                Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self.nid))
                PostQuitMessage(0)
                return 0
            return DefWindowProcW(hwnd, msg, wp, lp)

        return WNDPROC(wndproc)

    def _show_menu(self, hwnd):
        menu = user32.CreatePopupMenu()
        user32.AppendMenuW(menu, 0, ID_CLEAR, "Clear Clipboard")
        user32.AppendMenuW(menu, 0x00000800, 0, "")  # MF_SEPARATOR
        user32.AppendMenuW(menu, 0, ID_EXIT, "Exit")

        pos = wintypes.POINT()
        user32.GetCursorPos(ctypes.byref(pos))
        user32.SetForegroundWindow(hwnd)  # required so menu closes on click-away
        user32.TrackPopupMenu(menu, TRACK_POPUP_MENU_FLAGS,
                              pos.x, pos.y, 0, hwnd, None)
        user32.PostMessageW(hwnd, WM_COMMAND, 0, 0)  # let TrackPopupMenu return
        user32.DestroyMenu(menu)

    def run(self):
        hinstance = GetModuleHandleW(None)

        wc = _WNDCLASS()
        wc.lpfnWndProc = ctypes.cast(self.proc, ctypes.c_void_p)
        wc.hInstance = hinstance
        wc.lpszClassName = "ClearClipboardTrayWindow"
        class_atom = RegisterClassW(ctypes.byref(wc))
        if not class_atom:
            raise OSError("RegisterClass failed")

        hwnd = CreateWindowExW(
            0, wc.lpszClassName, None, 0, 0, 0, 0, 0,
            HWND_MESSAGE, 0, hinstance, None)
        if not hwnd:
            raise OSError("CreateWindow failed")

        # Load our .ico file as the tray icon.
        # 1 = IMAGE_ICON, LR_LOADFROMFILE=0x10, LR_DEFAULTSIZE=0x40
        hicon = LoadImageW(None, ICON_PATH, 1, 0, 0, 0x00000010 | 0x00004000)
        if not hicon:
            raise OSError(f"Could not load icon: {ICON_PATH}")

        self.nid.hWnd = hwnd
        self.nid.uID = 1
        self.nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        self.nid.uCallbackMessage = WM_CALLBACK
        self.nid.hIcon = hicon
        self.nid.szTip = TOOLTIP

        if not Shell_NotifyIconW(NIM_ADD, ctypes.byref(self.nid)):
            raise OSError("Shell_NotifyIcon add failed")

        # Message loop.
        msg = wintypes.MSG()
        while GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            TranslateMessage(ctypes.byref(msg))
            DispatchMessageW(ctypes.byref(msg))


if __name__ == "__main__":
    TrayApp().run()