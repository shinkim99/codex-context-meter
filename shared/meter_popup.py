"""Compact Windows meter. An owned window stays over its app without taking focus."""

import ctypes
from ctypes import wintypes
from contextlib import contextmanager
import os
from pathlib import Path
from queue import Empty, SimpleQueue
import subprocess
import time
from threading import Thread
import webbrowser

from meter_panel import headroom, valid_counts


PRODUCTS = {
    "codex": {"codex.exe", "chatgpt.exe"},
    "claude": {"claude.exe", "windowsterminal.exe", "conhost.exe", "code.exe", "wezterm-gui.exe"},
}
TEXT = {
    "en": ("Context", "Waiting for a measurement", "Panel", "Pinned"),
    "ko": ("컨텍스트", "측정 대기", "큰 창", "세션 고정"),
    "both": ("컨텍스트 · Context", "측정 대기 · Waiting", "큰 창 · Panel", "세션 고정 · Pinned"),
}
REMAINING = {"en": "{:,} tokens left", "ko": "남은 토큰 {:,}", "both": "남은 토큰 · Tokens left {:,}"}


class Windows:
    def __init__(self):
        if os.name != "nt":
            raise ValueError("The compact popup requires Windows. Use the browser panel on this platform.")
        self.user = ctypes.WinDLL("user32", use_last_error=True)
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        h = wintypes.HWND
        self._configure(self.user, "GetForegroundWindow", h)
        self._configure(self.user, "GetAncestor", h, h, wintypes.UINT)
        self._configure(self.user, "GetWindowRect", wintypes.BOOL, h, ctypes.POINTER(wintypes.RECT))
        self._configure(self.user, "GetWindowThreadProcessId", wintypes.DWORD, h, ctypes.POINTER(wintypes.DWORD))
        self._configure(self.user, "GetWindowTextW", ctypes.c_int, h, wintypes.LPWSTR, ctypes.c_int)
        self._configure(self.user, "GetWindow", h, h, wintypes.UINT)
        self._configure(self.user, "GetPropW", wintypes.HANDLE, h, wintypes.LPCWSTR)
        self._configure(self.user, "SetPropW", wintypes.BOOL, h, wintypes.LPCWSTR, wintypes.HANDLE)
        self._configure(self.user, "PostMessageW", wintypes.BOOL, h, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
        self._configure(self.user, "IsWindow", wintypes.BOOL, h)
        self._configure(self.user, "IsWindowVisible", wintypes.BOOL, h)
        self._configure(self.user, "IsIconic", wintypes.BOOL, h)
        self._configure(self.user, "GetWindowLongW", wintypes.LONG, h, ctypes.c_int)
        self._configure(self.user, "SetWindowPos", wintypes.BOOL, h, h, ctypes.c_int, ctypes.c_int,
                        ctypes.c_int, ctypes.c_int, wintypes.UINT)
        self._configure(self.user, "SystemParametersInfoW", wintypes.BOOL, wintypes.UINT, wintypes.UINT,
                        ctypes.POINTER(wintypes.RECT), wintypes.UINT)
        self._configure(self.kernel, "OpenProcess", wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
        self._configure(self.kernel, "QueryFullProcessImageNameW", wintypes.BOOL, wintypes.HANDLE,
                        wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))
        self._configure(self.kernel, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
        self._configure(self.kernel, "CreateMutexW", wintypes.HANDLE, wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
        self._configure(self.kernel, "WaitForSingleObject", wintypes.DWORD, wintypes.HANDLE, wintypes.DWORD)
        self._configure(self.kernel, "ReleaseMutex", wintypes.BOOL, wintypes.HANDLE)
        setter = "SetWindowLongPtrW" if ctypes.sizeof(ctypes.c_void_p) == 8 else "SetWindowLongW"
        self.set_long = self._configure(self.user, setter, ctypes.c_ssize_t, h, ctypes.c_int, ctypes.c_ssize_t)

    @staticmethod
    def _configure(library, name, result, *args):
        function = getattr(library, name)
        function.restype, function.argtypes = result, args
        return function

    def windows(self, visible_only=True):
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def visit(handle, _):
            if not visible_only or self.user.IsWindowVisible(handle):
                found.append(handle)
            return True

        self.user.EnumWindows(visit, 0)
        return found

    def pid(self, window):
        process_id = wintypes.DWORD()
        self.user.GetWindowThreadProcessId(window, ctypes.byref(process_id))
        return process_id.value

    def title(self, window):
        text = ctypes.create_unicode_buffer(128)
        self.user.GetWindowTextW(window, text, len(text))
        return text.value

    def executable(self, window):
        process = self.kernel.OpenProcess(0x1000, False, self.pid(window))
        if not process:
            return ""
        try:
            name = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(name))
            if self.kernel.QueryFullProcessImageNameW(process, 0, name, ctypes.byref(size)):
                return Path(name.value).name.lower()
        finally:
            self.kernel.CloseHandle(process)
        return ""

    def owner(self, product):
        foreground = self.user.GetForegroundWindow()
        names = PRODUCTS[product]
        if foreground and self.executable(foreground) in names:
            return foreground
        if product == "claude":
            return None
        matches = [window for window in self.windows() if self.executable(window) in names]
        return matches[0] if len(matches) == 1 else None

    def corners(self, owner):
        rect = wintypes.RECT()
        ok = (self.user.GetWindowRect(owner, ctypes.byref(rect)) if owner else
              self.user.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0))
        if not ok:
            raise OSError("The Windows work area is unavailable.")
        return rect


def property_name(product, session=None):
    product_key = f"OpenContextMeter.Popup.{product}.v1"
    return f"{product_key}.{session}" if session else product_key


def popup_title(product):
    return f"Context Meter Popup — {product}"


@contextmanager
def popup_lock(windows, product):
    kernel = windows.kernel
    lock = kernel.CreateMutexW(None, False, f"Local\\OpenContextMeter.Command.{product}.v1")
    if not lock:
        raise OSError("Windows could not create the popup command lock.")
    try:
        if kernel.WaitForSingleObject(lock, 10000) not in (0, 0x80):
            raise RuntimeError("Another popup command is taking too long.")
        try:
            yield
        finally:
            kernel.ReleaseMutex(lock)
    finally:
        kernel.CloseHandle(lock)


def existing_popup(windows, product, session=None):
    name = property_name(product, session)
    for window in windows.windows(visible_only=False):
        marker = windows.user.GetPropW(window, name)
        if (marker and marker == windows.pid(window) and windows.title(window) == popup_title(product)):
            return window
    return None


def dismiss(windows, product, session=None):
    handle = existing_popup(windows, product, session)
    if not handle:
        return False
    if not windows.user.PostMessageW(handle, 0x0010, 0, 0):  # WM_CLOSE
        raise OSError("Windows did not accept the popup close request.")
    deadline = time.monotonic() + 3
    while windows.user.IsWindow(handle) and time.monotonic() < deadline:
        time.sleep(0.05)
    if windows.user.IsWindow(handle):
        raise RuntimeError("The popup has not closed yet.")
    return True


def close_popup(product, session=None):
    windows = Windows()
    with popup_lock(windows, product):
        return dismiss(windows, product, session)


def start_popup(command, product, session=None):
    windows = Windows()
    with popup_lock(windows, product):
        dismiss(windows, product)
        process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        deadline = time.monotonic() + 5
        while process.poll() is None and time.monotonic() < deadline:
            handle = existing_popup(windows, product, session)
            if handle and windows.pid(handle) == process.pid:
                return
            time.sleep(0.05)
        if process.poll() is None:
            process.terminate()
    raise RuntimeError("The popup did not open. Check Tk with `python -m tkinter`, or use the panel.")


def show_popup(product, language, measure, open_panel, owner, session=None):
    import tkinter as tk

    windows = Windows()
    window = windows.user
    window.SetProcessDPIAware()
    root = tk.Tk()
    root.withdraw()
    root.overrideredirect(True)
    root.title(popup_title(product))
    root.protocol("WM_DELETE_WINDOW", root.destroy)
    if not owner:
        root.attributes("-topmost", True)

    name, waiting, panel_label, pinned = TEXT[language]
    if session:
        name = f"{name} · {pinned}"
    background, foreground = "#22272e", "#f3f5f7"
    surface = tk.Frame(root, background=background, highlightthickness=1, highlightbackground="#424a55")
    surface.pack(fill="both", expand=True)
    values = tk.Label(surface, text=f"{name}   {waiting}", background=background, foreground=foreground,
                      anchor="w", font=("Segoe UI", 9), padx=8)
    values.grid(row=0, column=0, sticky="ew")
    remaining_label = tk.Label(surface, background=background, foreground="#c3cfdb", anchor="w",
                               font=("Segoe UI", 8), padx=8)
    remaining_label.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(0, 2))
    remaining_label.grid_remove()
    surface.columnconfigure(0, minsize=236 if language != "both" else 278, weight=1)
    bar = tk.Canvas(surface, background="#4b535d", height=3, highlightthickness=0)
    bar.grid(row=2, column=0, columnspan=3, sticky="ew", padx=8, pady=(0, 5))
    fill = bar.create_rectangle(0, 0, 0, 3, width=0, fill="#72d3b1")
    panel_result = SimpleQueue()

    def expand_panel():
        panel.configure(state="disabled")

        def open_browser():
            try:
                panel_result.put(webbrowser.open(open_panel()))
            except Exception:
                panel_result.put(False)

        Thread(target=open_browser, daemon=True).start()

    panel = tk.Button(surface, text=panel_label, command=expand_panel, relief="flat", borderwidth=0,
                      background=background, foreground=foreground, font=("Segoe UI", 8), padx=5)
    panel.grid(row=0, column=1, pady=1)
    close = tk.Button(surface, text="×", command=root.destroy, relief="flat", borderwidth=0,
                      background=background, foreground=foreground, font=("Segoe UI", 11), padx=6)
    close.grid(row=0, column=2, padx=(0, 3))
    root.update_idletasks()
    handle = window.GetAncestor(root.winfo_id(), 2)  # GA_ROOT returns Tk's wrapper window.
    if owner:
        windows.set_long(handle, -8, owner)  # GWLP_HWNDPARENT sets a top-level window's owner.
    windows.set_long(handle, -20, window.GetWindowLongW(handle, -20) | 0x08000080)  # No activate, tool window.
    root.deiconify()
    root.update_idletasks()
    handle = window.GetAncestor(root.winfo_id(), 2)
    if owner and window.GetWindow(handle, 4) != owner:  # GW_OWNER
        root.destroy()
        raise OSError("Windows could not attach the popup to the host window.")
    pid = windows.pid(handle)
    if not window.SetPropW(handle, property_name(product), pid) or (
            session and not window.SetPropW(handle, property_name(product, session), pid)):
        root.destroy()
        raise OSError("Windows could not register the popup.")

    def refresh():
        if owner and not window.IsWindow(owner):
            root.destroy()
            return
        try:
            if panel_result.get_nowait():
                root.destroy()
                return
            panel.configure(state="normal")
        except Empty:
            pass
        try:
            data = measure()
            used, capacity = data.get("input"), data.get("capacity")
            if not valid_counts(used, capacity):
                values.configure(text=f"{name}   {waiting}")
                remaining_label.grid_remove()
                bar.coords(fill, 0, 0, 0, 3)
            else:
                ratio = used / capacity
                values.configure(text=f"{name}   {ratio:.1%}   {used:,} / {capacity:,}")
                remaining_label.configure(text=REMAINING[language].format(headroom(data)[0]))
                remaining_label.grid()
                bar.coords(fill, 0, 0, bar.winfo_width() * min(1, ratio), 3)
                bar.itemconfigure(fill, fill="#edb676" if used * 5 >= capacity * 4 else "#72d3b1")
            root.update_idletasks()
            if not owner or not window.IsIconic(owner):
                rect = windows.corners(owner)
                width, height = root.winfo_reqwidth(), root.winfo_reqheight()
                x = max(rect.left, rect.right - width - 12)
                y = min(rect.bottom - height, rect.top + (52 if owner else 12))
                window.SetWindowPos(handle, None, x, y, width, height, 0x0014)
        except Exception:
            values.configure(text=f"{name}   {waiting}")
            remaining_label.grid_remove()
            bar.coords(fill, 0, 0, 0, 3)
        finally:
            root.after(500, refresh)

    refresh()
    root.mainloop()
