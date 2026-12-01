"""Integração nativa Win32 para janela frameless com Aero Snap (Win+Setas) no Windows."""

from __future__ import annotations

import contextlib
import ctypes
import sys
from collections.abc import Callable
from ctypes import wintypes

WM_NCCALCSIZE = 0x0083
WM_NCHITTEST = 0x0084

GWL_STYLE = -16
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
WS_MINIMIZEBOX = 0x00020000
WS_MAXIMIZEBOX = 0x00010000
WS_SYSMENU = 0x00080000

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_FRAMECHANGED = 0x0020

SM_CXSIZEFRAME = 32
SM_CYSIZEFRAME = 33
SM_CXPADDEDBORDER = 92

HTCLIENT = 1
HTCAPTION = 2
HTLEFT = 10
HTRIGHT = 11
HTTOP = 12
HTTOPLEFT = 13
HTTOPRIGHT = 14
HTBOTTOM = 15
HTBOTTOMLEFT = 16
HTBOTTOMRIGHT = 17

DWMWA_USE_IMMERSIVE_DARK_MODE = 20

_IS_WIN32 = sys.platform == "win32"

if _IS_WIN32:
    _user32 = ctypes.windll.user32
    _dwmapi = ctypes.windll.dwmapi

    _LONG_PTR = ctypes.c_ssize_t

    class _MSG(ctypes.Structure):
        _fields_ = [
            ("hwnd", wintypes.HWND),
            ("message", wintypes.UINT),
            ("wParam", wintypes.WPARAM),
            ("lParam", wintypes.LPARAM),
            ("time", wintypes.DWORD),
            ("pt", wintypes.POINT),
        ]

    class _NCCALCSIZE_PARAMS(ctypes.Structure):
        _fields_ = [
            ("rgrc", wintypes.RECT * 3),
            ("lppos", ctypes.c_void_p),
        ]

    class _MARGINS(ctypes.Structure):
        _fields_ = [
            ("cxLeftWidth", ctypes.c_int),
            ("cxRightWidth", ctypes.c_int),
            ("cyTopHeight", ctypes.c_int),
            ("cyBottomHeight", ctypes.c_int),
        ]

    if ctypes.sizeof(ctypes.c_void_p) == 8:
        _get_window_long_ptr = _user32.GetWindowLongPtrW
        _set_window_long_ptr = _user32.SetWindowLongPtrW
    else:
        _get_window_long_ptr = _user32.GetWindowLongW
        _set_window_long_ptr = _user32.SetWindowLongW

    _get_window_long_ptr.argtypes = [wintypes.HWND, ctypes.c_int]
    _get_window_long_ptr.restype = _LONG_PTR

    _set_window_long_ptr.argtypes = [wintypes.HWND, ctypes.c_int, _LONG_PTR]
    _set_window_long_ptr.restype = _LONG_PTR

    _user32.SetWindowPos.argtypes = [
        wintypes.HWND,
        wintypes.HWND,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        ctypes.c_int,
        wintypes.UINT,
    ]
    _user32.SetWindowPos.restype = wintypes.BOOL

    _user32.IsZoomed.argtypes = [wintypes.HWND]
    _user32.IsZoomed.restype = wintypes.BOOL

    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL

    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _user32.GetSystemMetrics.restype = ctypes.c_int

    _get_dpi_for_window = getattr(_user32, "GetDpiForWindow", None)
    if _get_dpi_for_window is not None:
        _get_dpi_for_window.argtypes = [wintypes.HWND]
        _get_dpi_for_window.restype = wintypes.UINT

    _get_system_metrics_for_dpi = getattr(_user32, "GetSystemMetricsForDpi", None)
    if _get_system_metrics_for_dpi is not None:
        _get_system_metrics_for_dpi.argtypes = [ctypes.c_int, wintypes.UINT]
        _get_system_metrics_for_dpi.restype = ctypes.c_int

    _dwmapi.DwmExtendFrameIntoClientArea.argtypes = [
        wintypes.HWND,
        ctypes.POINTER(_MARGINS),
    ]
    _dwmapi.DwmExtendFrameIntoClientArea.restype = ctypes.c_long

    _dwmapi.DwmSetWindowAttribute.argtypes = [
        wintypes.HWND,
        wintypes.DWORD,
        ctypes.c_void_p,
        wintypes.DWORD,
    ]
    _dwmapi.DwmSetWindowAttribute.restype = ctypes.c_long


def enable_frameless_aero_snap(hwnd: int) -> bool:
    """Aplica estilos Win32 que habilitam Aero Snap (Win+Setas), sombra DWM e redimensionamento."""
    if not _IS_WIN32 or not hwnd:
        return False
    try:
        style = _get_window_long_ptr(hwnd, GWL_STYLE)
        required = WS_THICKFRAME | WS_CAPTION | WS_MAXIMIZEBOX | WS_MINIMIZEBOX | WS_SYSMENU
        if (style & required) != required:
            _set_window_long_ptr(hwnd, GWL_STYLE, style | required)
            _user32.SetWindowPos(
                hwnd,
                0,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED,
            )

        margins = _MARGINS(1, 1, 1, 1)
        with contextlib.suppress(Exception):
            _dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))
        return True
    except Exception:
        return False


def set_dwm_dark_mode(hwnd: int, is_dark: bool) -> None:
    """Sincroniza o atributo DWM dark mode do Windows 10/11 para evitar flash claro."""
    if not _IS_WIN32 or not hwnd:
        return
    with contextlib.suppress(Exception):
        val = ctypes.c_int(1 if is_dark else 0)
        _dwmapi.DwmSetWindowAttribute(
            hwnd,
            DWMWA_USE_IMMERSIVE_DARK_MODE,
            ctypes.byref(val),
            ctypes.sizeof(val),
        )


def _resize_frame_metrics(hwnd: int) -> tuple[int, int]:
    """Retorna (frame_x, frame_y) em pixels físicos para compensar bordas ao maximizar."""
    dpi = 96
    if _get_dpi_for_window is not None:
        with contextlib.suppress(Exception):
            dpi = int(_get_dpi_for_window(hwnd)) or 96

    if _get_system_metrics_for_dpi is not None:
        with contextlib.suppress(Exception):
            padded = int(_get_system_metrics_for_dpi(SM_CXPADDEDBORDER, dpi))
            fx = int(_get_system_metrics_for_dpi(SM_CXSIZEFRAME, dpi)) + padded
            fy = int(_get_system_metrics_for_dpi(SM_CYSIZEFRAME, dpi)) + padded
            return fx, fy

    padded = int(_user32.GetSystemMetrics(SM_CXPADDEDBORDER))
    fx = int(_user32.GetSystemMetrics(SM_CXSIZEFRAME)) + padded
    fy = int(_user32.GetSystemMetrics(SM_CYSIZEFRAME)) + padded
    return fx, fy


def handle_frameless_native_event(
    event_type: bytes,
    message: object,
    *,
    dpr: float,
    resize_border_px: int,
    is_caption_point: Callable[[float, float], bool],
) -> tuple[bool, int] | None:
    """Processa WM_NCCALCSIZE e WM_NCHITTEST para Aero Snap nativo em janela frameless.

    Retorna ``(True, lresult)`` quando a mensagem foi tratada ou ``None`` para delegar ao Qt.
    """
    if not _IS_WIN32 or event_type != b"windows_generic_MSG":
        return None

    try:
        msg_ptr = int(message)  # type: ignore[call-overload]
        if not msg_ptr:
            return None
        msg = _MSG.from_address(msg_ptr)
    except Exception:
        return None

    hwnd = msg.hwnd
    if not hwnd:
        return None

    if msg.message == WM_NCCALCSIZE:
        if msg.wParam != 0 and msg.lParam:
            if _user32.IsZoomed(hwnd):
                params = ctypes.cast(msg.lParam, ctypes.POINTER(_NCCALCSIZE_PARAMS)).contents
                fx, fy = _resize_frame_metrics(hwnd)
                params.rgrc[0].left += fx
                params.rgrc[0].top += fy
                params.rgrc[0].right -= fx
                params.rgrc[0].bottom -= fy
            return True, 0
        return None

    if msg.message == WM_NCHITTEST:
        x_phys = ctypes.c_short(msg.lParam & 0xFFFF).value
        y_phys = ctypes.c_short((msg.lParam >> 16) & 0xFFFF).value

        rect = wintypes.RECT()
        if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            return None

        is_maximized = bool(_user32.IsZoomed(hwnd))
        scale = max(1.0, float(dpr))

        if not is_maximized:
            border = max(6, round(resize_border_px * scale))
            on_left = x_phys < rect.left + border
            on_right = x_phys >= rect.right - border
            on_top = y_phys < rect.top + border
            on_bottom = y_phys >= rect.bottom - border

            if on_top and on_left:
                return True, HTTOPLEFT
            if on_top and on_right:
                return True, HTTOPRIGHT
            if on_bottom and on_left:
                return True, HTBOTTOMLEFT
            if on_bottom and on_right:
                return True, HTBOTTOMRIGHT
            if on_left:
                return True, HTLEFT
            if on_right:
                return True, HTRIGHT
            if on_top:
                return True, HTTOP
            if on_bottom:
                return True, HTBOTTOM

        lx = (x_phys - rect.left) / scale
        ly = (y_phys - rect.top) / scale
        if is_caption_point(lx, ly):
            return True, HTCAPTION

    return None
