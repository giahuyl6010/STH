"""Windows focus-lock helpers for Jail and Parent study modes.

Provides:
- KeyboardLocker: Low-level WH_KEYBOARD_LL hook blocking Alt+Tab, Alt+F4,
  Alt+Esc, Ctrl+Esc, and Windows keys while a locked session is active.
  Automatically unhooks on stop(), timer expiry, or process exit.
- Monitor enumeration & SecondaryMonitorCurtains: Covers secondary displays
  with dark topmost borderless windows during locked sessions.
- reclaim_focus(hwnd): Gently pulls the Study Helper window back to foreground.
"""
import atexit
import ctypes
from ctypes import wintypes
import os
import threading
import tkinter as tk

IS_WINDOWS = os.name == 'nt'

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
LLKHF_ALTDOWN = 0x20

VK_TAB = 0x09
VK_CONTROL = 0x11
VK_LCONTROL = 0xA2
VK_RCONTROL = 0xA3
VK_SHIFT = 0x10
VK_LSHIFT = 0xA0
VK_RSHIFT = 0xA1
VK_ESCAPE = 0x1B
VK_F4 = 0x73
VK_LWIN = 0x5B
VK_RWIN = 0x5C

SW_SHOW = 5
SW_RESTORE = 9

if IS_WINDOWS:
    _user32 = ctypes.windll.user32
    _kernel32 = ctypes.windll.kernel32

    class KBDLLHOOKSTRUCT(ctypes.Structure):
        _fields_ = [
            ('vkCode', wintypes.DWORD),
            ('scanCode', wintypes.DWORD),
            ('flags', wintypes.DWORD),
            ('time', wintypes.DWORD),
            ('dwExtraInfo', ctypes.c_size_t),
        ]

    HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)

    _user32.SetWindowsHookExW.argtypes = [ctypes.c_int, HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    _user32.SetWindowsHookExW.restype = wintypes.HHOOK
    _user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    _user32.CallNextHookEx.restype = ctypes.c_ssize_t
    _user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    _user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    _user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
    _user32.GetAsyncKeyState.restype = ctypes.c_short
    _user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    _user32.PostThreadMessageW.restype = wintypes.BOOL

    class MONITORINFO(ctypes.Structure):
        _fields_ = [
            ('cbSize', wintypes.DWORD),
            ('rcMonitor', wintypes.RECT),
            ('rcWork', wintypes.RECT),
            ('dwFlags', wintypes.DWORD),
        ]

    MONITORENUMPROC = ctypes.WINFUNCTYPE(
        wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM
    )
else:
    _user32 = None
    _kernel32 = None


def should_block_key(vk_code, alt_down, ctrl_down, shift_down=False):
    """Pure decision helper (easy to unit test without installing a hook)."""
    # Block Windows keys
    if vk_code in (VK_LWIN, VK_RWIN):
        return True
    # Block Alt+Tab, Alt+F4, Alt+Esc
    if alt_down and vk_code in (VK_TAB, VK_F4, VK_ESCAPE):
        return True
    # Block Ctrl+Esc
    if ctrl_down and vk_code == VK_ESCAPE:
        return True
    return False


class KeyboardLocker:
    """Thread-isolated WH_KEYBOARD_LL keyboard locker with guaranteed unhook."""

    def __init__(self):
        self._lock = threading.Lock()
        self._thread = None
        self._thread_id = None
        self._hook = None
        self._proc = None  # Keep ctypes callback alive while hooked
        self._active = False
        self._ready = threading.Event()
        atexit.register(self.stop)

    @property
    def active(self):
        return self._active

    def start(self):
        if not IS_WINDOWS:
            return False
        with self._lock:
            if self._active:
                return True
            self._ready.clear()
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()
        self._ready.wait(timeout=2.0)
        return self._active

    def stop(self):
        if not IS_WINDOWS:
            return
        with self._lock:
            tid = self._thread_id
            self._active = False
        if tid and _user32:
            try:
                _user32.PostThreadMessageW(tid, WM_QUIT, 0, 0)
            except Exception:
                pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.5)
        self._thread = None
        self._thread_id = None

    def _run_loop(self):
        self._thread_id = _kernel32.GetCurrentThreadId()

        def _callback(n_code, w_param, l_param):
            try:
                if n_code >= 0 and self._active and w_param in (WM_KEYDOWN, WM_SYSKEYDOWN):
                    info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
                    vk = info.vkCode
                    alt_down = bool(info.flags & LLKHF_ALTDOWN)
                    ctrl_down = bool(_user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
                    if should_block_key(vk, alt_down, ctrl_down):
                        return 1
            except Exception:
                pass
            return _user32.CallNextHookEx(self._hook, n_code, w_param, l_param)

        self._proc = HOOKPROC(_callback)
        hmod = _kernel32.GetModuleHandleW(None)
        hook = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, hmod, 0)
        if not hook:
            # Fallback with NULL module handle (works in Python subprocesses on Win10/11)
            hook = _user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._proc, 0, 0)
        self._hook = hook
        self._active = bool(hook)
        self._ready.set()

        if not hook:
            return

        msg = wintypes.MSG()
        try:
            while _user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                _user32.TranslateMessage(ctypes.byref(msg))
                _user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self._hook:
                try:
                    _user32.UnhookWindowsHookEx(self._hook)
                except Exception:
                    pass
            self._hook = None
            self._active = False
            self._proc = None


def get_secondary_monitors():
    """Return list of (x, y, width, height) tuples for every non-primary monitor."""
    if not IS_WINDOWS or not _user32:
        return []
    monitors = []

    def _cb(hmon, _hdc, _lprc, _lparam):
        info = MONITORINFO()
        info.cbSize = ctypes.sizeof(MONITORINFO)
        if _user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
            is_primary = bool(info.dwFlags & 1)  # MONITORINFOF_PRIMARY
            if not is_primary:
                r = info.rcMonitor
                monitors.append((r.left, r.top, r.right - r.left, r.bottom - r.top))
        return True

    try:
        _user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(_cb), 0)
    except Exception:
        pass
    return monitors


class SecondaryMonitorCurtains:
    """Covers all secondary monitors with dark topmost borderless windows."""

    def __init__(self):
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._thread = None
        self._root = None

    def start(self):
        rects = get_secondary_monitors()
        if not rects:
            return
        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_evt.clear()
            self._thread = threading.Thread(target=self._run, args=(rects,), daemon=True)
            self._thread.start()

    def stop(self):
        self._stop_evt.set()
        root = self._root
        if root:
            try:
                root.after(0, root.destroy)
            except Exception:
                pass
        if self._thread and self._thread is not threading.current_thread():
            self._thread.join(timeout=1.5)
        self._thread = None
        self._root = None

    def _run(self, rects):
        try:
            root = tk.Tk()
            self._root = root
            root.withdraw()
            windows = []
            for x, y, w, h in rects:
                win = tk.Toplevel(root)
                win.overrideredirect(True)
                win.attributes('-topmost', True)
                win.configure(bg='#070b14')
                win.geometry(f'{w}x{h}+{x}+{y}')
                lbl = tk.Label(
                    win,
                    text='Đang trong chế độ tập trung',
                    fg='#4c607a',
                    bg='#070b14',
                    font=('Segoe UI Semibold', 16),
                )
                lbl.place(relx=0.5, rely=0.5, anchor='center')
                win.protocol('WM_DELETE_WINDOW', lambda: None)
                windows.append(win)

            def _poll():
                if self._stop_evt.is_set():
                    try:
                        root.destroy()
                    except Exception:
                        pass
                    return
                for w in windows:
                    try:
                        w.attributes('-topmost', True)
                        w.lift()
                    except Exception:
                        pass
                root.after(500, _poll)

            root.after(500, _poll)
            root.mainloop()
        except Exception:
            pass
        finally:
            self._root = None


def reclaim_focus(hwnd):
    """Bring the given Win32 window to the foreground if another window took focus."""
    if not IS_WINDOWS or not hwnd or not _user32 or not _kernel32:
        return False
    try:
        if not _user32.IsWindow(hwnd):
            return False
        fg = _user32.GetForegroundWindow()
        if fg == hwnd:
            return True
        fg_tid = _user32.GetWindowThreadProcessId(fg, None) if fg else 0
        my_tid = _kernel32.GetCurrentThreadId()
        attached = False
        if fg_tid and fg_tid != my_tid:
            attached = bool(_user32.AttachThreadInput(my_tid, fg_tid, True))
        try:
            _user32.ShowWindow(hwnd, SW_SHOW)
            _user32.BringWindowToTop(hwnd)
            _user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                _user32.AttachThreadInput(my_tid, fg_tid, False)
        return True
    except Exception:
        return False
