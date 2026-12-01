"""Diálogo nativo Windows (IFileOpenDialog) com preservação da ordem de seleção de arquivos."""

from __future__ import annotations

import contextlib
import ctypes
import sys
from collections.abc import Sequence
from ctypes import wintypes
from pathlib import Path
from uuid import UUID

from PySide6.QtWidgets import QFileDialog, QWidget

_IS_WIN32 = sys.platform == "win32"


class SelectionOrderTracker:
    """Rastreia a ordem cronológica em que arquivos são selecionados pelo usuário."""

    def __init__(self) -> None:
        self._order: list[str] = []

    @staticmethod
    def _norm(path: str) -> str:
        return path.casefold() if _IS_WIN32 else path

    def reset(self) -> None:
        """Limpa o histórico de seleção (ex.: ao trocar de pasta)."""
        self._order.clear()

    def update(self, current_items: Sequence[str]) -> None:
        """Atualiza a lista ordenada conforme o conjunto atual selecionado no diálogo."""
        current_set = {self._norm(p) for p in current_items}
        kept: list[str] = []
        kept_norm: set[str] = set()

        for item in self._order:
            norm = self._norm(item)
            if norm in current_set and norm not in kept_norm:
                kept.append(item)
                kept_norm.add(norm)

        for item in current_items:
            norm = self._norm(item)
            if norm not in kept_norm:
                kept.append(item)
                kept_norm.add(norm)

        self._order = kept

    def reconcile(self, final_results: Sequence[str]) -> list[str]:
        """Reordena os resultados finais confirmados respeitando a ordem cronológica rastreada."""
        if not final_results:
            return []
        by_norm = {self._norm(p): p for p in final_results}
        ordered: list[str] = []
        used: set[str] = set()

        for tracked in self._order:
            norm = self._norm(tracked)
            if norm in by_norm and norm not in used:
                ordered.append(by_norm[norm])
                used.add(norm)

        for item in final_results:
            norm = self._norm(item)
            if norm not in used:
                ordered.append(item)
                used.add(norm)

        return ordered


if _IS_WIN32:
    _ole32 = ctypes.windll.ole32
    _shell32 = ctypes.windll.shell32

    S_OK = 0
    S_FALSE = 1
    E_NOTIMPL = ctypes.c_long(0x80004001).value
    E_NOINTERFACE = ctypes.c_long(0x80004002).value
    HRESULT_CANCELLED = ctypes.c_long(0x800704C7).value
    RPC_E_CHANGED_MODE = ctypes.c_long(0x80010106).value

    CLSCTX_INPROC_SERVER = 0x1
    FOS_FORCEFILESYSTEM = 0x00000040
    FOS_ALLOWMULTISELECT = 0x00000200
    FOS_PATHMUSTEXIST = 0x00000800
    FOS_FILEMUSTEXIST = 0x00001000
    SIGDN_FILESYSPATH = 0x80058000

    class _GUID(ctypes.Structure):
        _fields_ = [
            ("Data1", wintypes.DWORD),
            ("Data2", wintypes.WORD),
            ("Data3", wintypes.WORD),
            ("Data4", ctypes.c_ubyte * 8),
        ]

        @classmethod
        def from_uuid(cls, uuid_str: str) -> _GUID:
            u = UUID(uuid_str)
            d4 = (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:])
            return cls(u.time_low, u.time_mid, u.time_hi_version, d4)

        def matches(self, other: _GUID) -> bool:
            return bytes(self) == bytes(other)

    class _COMDLG_FILTERSPEC(ctypes.Structure):
        _fields_ = [
            ("pszName", wintypes.LPCWSTR),
            ("pszSpec", wintypes.LPCWSTR),
        ]

    _CLSID_FILE_OPEN_DIALOG = _GUID.from_uuid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")
    _IID_IUNKNOWN = _GUID.from_uuid("00000000-0000-0000-C000-000000000046")
    _IID_IFILE_OPEN_DIALOG = _GUID.from_uuid("D57C7288-D4AD-4768-BE02-9D969532D960")
    _IID_IFILE_DIALOG_EVENTS = _GUID.from_uuid("973510DB-7D7F-452B-8975-74A85828D354")
    _IID_ISHELL_ITEM = _GUID.from_uuid("43826D1E-E718-42EE-BC55-A1E261C37BFE")

    _ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    _ole32.CoInitializeEx.restype = ctypes.c_long

    _ole32.CoUninitialize.argtypes = []
    _ole32.CoUninitialize.restype = None

    _ole32.CoCreateInstance.argtypes = [
        ctypes.POINTER(_GUID),
        ctypes.c_void_p,
        wintypes.DWORD,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _ole32.CoCreateInstance.restype = ctypes.c_long

    _ole32.CoTaskMemFree.argtypes = [ctypes.c_void_p]
    _ole32.CoTaskMemFree.restype = None

    _shell32.SHCreateItemFromParsingName.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_void_p,
        ctypes.POINTER(_GUID),
        ctypes.POINTER(ctypes.c_void_p),
    ]
    _shell32.SHCreateItemFromParsingName.restype = ctypes.c_long

    def _vtable_fn(
        com_ptr: ctypes.c_void_p,
        index: int,
        restype: object,
        *argtypes: object,
    ) -> object:
        vtable_ptr = ctypes.cast(com_ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn_addr = vtable_ptr[index]
        proto = ctypes.WINFUNCTYPE(restype, ctypes.c_void_p, *argtypes)
        return proto(fn_addr)

    def _com_release(com_ptr: ctypes.c_void_p | None) -> None:
        if com_ptr and com_ptr.value:
            with contextlib.suppress(Exception):
                release = _vtable_fn(com_ptr, 2, wintypes.ULONG)
                release(com_ptr)  # type: ignore[operator]

    def _shell_item_to_path(item_ptr: ctypes.c_void_p) -> str | None:
        get_display_name = _vtable_fn(
            item_ptr, 5, ctypes.c_long, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)
        )
        str_ptr = ctypes.c_void_p()
        hr = get_display_name(item_ptr, SIGDN_FILESYSPATH, ctypes.byref(str_ptr))  # type: ignore[operator]
        if hr != S_OK or not str_ptr.value:
            return None
        try:
            return ctypes.wstring_at(str_ptr.value)
        finally:
            _ole32.CoTaskMemFree(str_ptr)

    def _shell_item_array_to_paths(array_ptr: ctypes.c_void_p) -> list[str]:
        get_count = _vtable_fn(array_ptr, 7, ctypes.c_long, ctypes.POINTER(wintypes.DWORD))
        get_item_at = _vtable_fn(
            array_ptr, 8, ctypes.c_long, wintypes.DWORD, ctypes.POINTER(ctypes.c_void_p)
        )
        count = wintypes.DWORD(0)
        if get_count(array_ptr, ctypes.byref(count)) != S_OK:  # type: ignore[operator]
            return []
        paths: list[str] = []
        for idx in range(count.value):
            item_ptr = ctypes.c_void_p()
            if get_item_at(array_ptr, idx, ctypes.byref(item_ptr)) == S_OK and item_ptr.value:  # type: ignore[operator]
                try:
                    path = _shell_item_to_path(item_ptr)
                    if path:
                        paths.append(path)
                finally:
                    _com_release(item_ptr)
        return paths

    _QI_TYPE = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)
    )
    _ADDREF_TYPE = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)
    _RELEASE_TYPE = ctypes.WINFUNCTYPE(wintypes.ULONG, ctypes.c_void_p)
    _ON_FILE_OK_TYPE = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
    _ON_FOLDER_CHANGING_TYPE = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
    )
    _ON_FOLDER_CHANGE_TYPE = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
    _ON_SELECTION_CHANGE_TYPE = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
    _ON_SHARE_VIOLATION_TYPE = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
    )
    _ON_TYPE_CHANGE_TYPE = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p)
    _ON_OVERWRITE_TYPE = ctypes.WINFUNCTYPE(
        ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
    )

    class _FileDialogEventsVTable(ctypes.Structure):
        _fields_ = [
            ("QueryInterface", _QI_TYPE),
            ("AddRef", _ADDREF_TYPE),
            ("Release", _RELEASE_TYPE),
            ("OnFileOk", _ON_FILE_OK_TYPE),
            ("OnFolderChanging", _ON_FOLDER_CHANGING_TYPE),
            ("OnFolderChange", _ON_FOLDER_CHANGE_TYPE),
            ("OnSelectionChange", _ON_SELECTION_CHANGE_TYPE),
            ("OnShareViolation", _ON_SHARE_VIOLATION_TYPE),
            ("OnTypeChange", _ON_TYPE_CHANGE_TYPE),
            ("OnOverwrite", _ON_OVERWRITE_TYPE),
        ]

    class _FileDialogEventsObj(ctypes.Structure):
        _fields_ = [("lpVtbl", ctypes.POINTER(_FileDialogEventsVTable))]

    class _ComSelectionEventsSink:
        """Implementação COM de IFileDialogEvents que rastreia cliques de seleção."""

        def __init__(self, dialog_ptr: ctypes.c_void_p, tracker: SelectionOrderTracker) -> None:
            self._dialog_ptr = dialog_ptr
            self._tracker = tracker
            self._ref_count = 1

            self._vtable = _FileDialogEventsVTable(
                QueryInterface=_QI_TYPE(self._query_interface),
                AddRef=_ADDREF_TYPE(self._add_ref),
                Release=_RELEASE_TYPE(self._release),
                OnFileOk=_ON_FILE_OK_TYPE(lambda _this, _pfd: E_NOTIMPL),
                OnFolderChanging=_ON_FOLDER_CHANGING_TYPE(lambda _this, _pfd, _psi: E_NOTIMPL),
                OnFolderChange=_ON_FOLDER_CHANGE_TYPE(self._on_folder_change),
                OnSelectionChange=_ON_SELECTION_CHANGE_TYPE(self._on_selection_change),
                OnShareViolation=_ON_SHARE_VIOLATION_TYPE(
                    lambda _this, _pfd, _psi, _resp: E_NOTIMPL
                ),
                OnTypeChange=_ON_TYPE_CHANGE_TYPE(lambda _this, _pfd: E_NOTIMPL),
                OnOverwrite=_ON_OVERWRITE_TYPE(lambda _this, _pfd, _psi, _resp: E_NOTIMPL),
            )
            self._com_obj = _FileDialogEventsObj(lpVtbl=ctypes.pointer(self._vtable))

        @property
        def ptr(self) -> ctypes.c_void_p:
            return ctypes.c_void_p(ctypes.addressof(self._com_obj))

        def _query_interface(
            self,
            this_ptr: int,
            riid_ptr: ctypes.POINTER(_GUID),
            ppv_ptr: ctypes.POINTER(ctypes.c_void_p),
        ) -> int:
            if not riid_ptr or not ppv_ptr:
                return E_NOINTERFACE
            iid = riid_ptr.contents
            if iid.matches(_IID_IUNKNOWN) or iid.matches(_IID_IFILE_DIALOG_EVENTS):
                self._ref_count += 1
                ppv_ptr.contents = ctypes.c_void_p(this_ptr)
                return S_OK
            ppv_ptr.contents = ctypes.c_void_p(0)
            return E_NOINTERFACE

        def _add_ref(self, _this_ptr: int) -> int:
            self._ref_count += 1
            return self._ref_count

        def _release(self, _this_ptr: int) -> int:
            self._ref_count = max(0, self._ref_count - 1)
            return self._ref_count

        def _on_folder_change(self, _this_ptr: int, _pfd: int) -> int:
            self._tracker.reset()
            return S_OK

        def _on_selection_change(self, _this_ptr: int, _pfd: int) -> int:
            with contextlib.suppress(Exception):
                get_selected = _vtable_fn(
                    self._dialog_ptr, 28, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p)
                )
                arr_ptr = ctypes.c_void_p()
                hr = get_selected(self._dialog_ptr, ctypes.byref(arr_ptr))  # type: ignore[operator]
                if hr == S_OK and arr_ptr.value:
                    try:
                        selected = _shell_item_array_to_paths(arr_ptr)
                        self._tracker.update(selected)
                    finally:
                        _com_release(arr_ptr)
            return S_OK


class _Win32DialogFallbackError(RuntimeError):
    """Indica falha na abertura do diálogo COM nativo para acionar fallback Qt."""


def _open_files_win32_ordered(
    hwnd: int,
    title: str,
    initial_dir: str,
    filters: Sequence[tuple[str, str]],
    *,
    _dry_run: bool = False,
) -> list[str]:
    if not _IS_WIN32:
        raise _Win32DialogFallbackError("Plataforma não Windows")

    co_hr = _ole32.CoInitializeEx(None, 0x2)  # COINIT_APARTMENTTHREADED
    should_uninit = co_hr in (S_OK, S_FALSE)
    if co_hr not in (S_OK, S_FALSE, RPC_E_CHANGED_MODE):
        raise _Win32DialogFallbackError(f"CoInitializeEx falhou: {co_hr}")

    dialog_ptr = ctypes.c_void_p()
    folder_item_ptr = ctypes.c_void_p()
    cookie = wintypes.DWORD(0)
    advised = False

    try:
        hr = _ole32.CoCreateInstance(
            ctypes.byref(_CLSID_FILE_OPEN_DIALOG),
            None,
            CLSCTX_INPROC_SERVER,
            ctypes.byref(_IID_IFILE_OPEN_DIALOG),
            ctypes.byref(dialog_ptr),
        )
        if hr != S_OK or not dialog_ptr.value:
            raise _Win32DialogFallbackError(f"CoCreateInstance falhou: {hr}")

        # Configura opções (multi-seleção + arquivos existentes)
        get_opts = _vtable_fn(dialog_ptr, 10, ctypes.c_long, ctypes.POINTER(wintypes.DWORD))
        set_opts = _vtable_fn(dialog_ptr, 9, ctypes.c_long, wintypes.DWORD)
        opts = wintypes.DWORD(0)
        if get_opts(dialog_ptr, ctypes.byref(opts)) == S_OK:  # type: ignore[operator]
            new_opts = (
                opts.value
                | FOS_ALLOWMULTISELECT
                | FOS_FILEMUSTEXIST
                | FOS_PATHMUSTEXIST
                | FOS_FORCEFILESYSTEM
            )
            set_opts(dialog_ptr, new_opts)  # type: ignore[operator]

        # Título
        set_title = _vtable_fn(dialog_ptr, 17, ctypes.c_long, wintypes.LPCWSTR)
        set_title(dialog_ptr, title)  # type: ignore[operator]

        # Filtros de extensão
        if filters:
            spec_array = (_COMDLG_FILTERSPEC * len(filters))(
                *(_COMDLG_FILTERSPEC(name, pattern) for name, pattern in filters)
            )
            set_types = _vtable_fn(
                dialog_ptr,
                4,
                ctypes.c_long,
                wintypes.UINT,
                ctypes.POINTER(_COMDLG_FILTERSPEC),
            )
            set_types(dialog_ptr, len(filters), spec_array)  # type: ignore[operator]

        # Diretório inicial
        if initial_dir and Path(initial_dir).is_dir():
            hr_folder = _shell32.SHCreateItemFromParsingName(
                str(Path(initial_dir)),
                None,
                ctypes.byref(_IID_ISHELL_ITEM),
                ctypes.byref(folder_item_ptr),
            )
            if hr_folder == S_OK and folder_item_ptr.value:
                set_folder = _vtable_fn(dialog_ptr, 12, ctypes.c_long, ctypes.c_void_p)
                set_folder(dialog_ptr, folder_item_ptr)  # type: ignore[operator]

        tracker = SelectionOrderTracker()
        sink = _ComSelectionEventsSink(dialog_ptr, tracker)
        advise = _vtable_fn(
            dialog_ptr, 7, ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD)
        )
        if advise(dialog_ptr, sink.ptr, ctypes.byref(cookie)) == S_OK:  # type: ignore[operator]
            advised = True

        if _dry_run:
            return []

        show = _vtable_fn(dialog_ptr, 3, ctypes.c_long, wintypes.HWND)
        show_hr = show(dialog_ptr, hwnd)  # type: ignore[operator]
        if show_hr == HRESULT_CANCELLED:
            return []
        if show_hr != S_OK:
            raise _Win32DialogFallbackError(f"IFileOpenDialog::Show falhou: {show_hr}")

        get_results = _vtable_fn(dialog_ptr, 27, ctypes.c_long, ctypes.POINTER(ctypes.c_void_p))
        results_ptr = ctypes.c_void_p()
        if get_results(dialog_ptr, ctypes.byref(results_ptr)) != S_OK or not results_ptr.value:  # type: ignore[operator]
            return []
        try:
            raw_paths = _shell_item_array_to_paths(results_ptr)
        finally:
            _com_release(results_ptr)

        return tracker.reconcile(raw_paths)
    finally:
        if advised and dialog_ptr.value:
            with contextlib.suppress(Exception):
                unadvise = _vtable_fn(dialog_ptr, 8, ctypes.c_long, wintypes.DWORD)
                unadvise(dialog_ptr, cookie)  # type: ignore[operator]
        _com_release(folder_item_ptr)
        _com_release(dialog_ptr)
        if should_uninit:
            _ole32.CoUninitialize()


def _filters_to_qt_string(filters: Sequence[tuple[str, str]]) -> str:
    parts = []
    for name, pattern in filters:
        qt_pat = " ".join(p.strip() for p in pattern.split(";") if p.strip())
        parts.append(f"{name} ({qt_pat})")
    return ";;".join(parts)


def open_files_in_selection_order(
    parent: QWidget | None,
    title: str,
    initial_dir: str,
    filters: Sequence[tuple[str, str]],
) -> list[str]:
    """Abre o diálogo nativo de seleção de arquivos preservando a ordem em que foram clicados."""
    if _IS_WIN32:
        hwnd = int(parent.winId()) if parent is not None else 0
        try:
            return _open_files_win32_ordered(hwnd, title, initial_dir, filters)
        except _Win32DialogFallbackError:
            pass
        except Exception:
            pass

    files, _ = QFileDialog.getOpenFileNames(
        parent,
        title,
        initial_dir,
        _filters_to_qt_string(filters),
    )
    return list(files)
