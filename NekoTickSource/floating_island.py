"""GPU-accelerated WebView2 Desktop Overlay controller for Neko Tick Dynamic Island.

Renders the EXACT SAME HTML/CSS/JS #dynamicIsland DOM as the In-app Island
(served from /island in the same pywebview process and EdgeChromium runtime).

Transparency & hit-testing:
- WebView2 sets DefaultBackgroundColor = Transparent when transparent=True.
- DwmExtendFrameIntoClientArea(hwnd, MARGINS(-1, -1, -1, -1)) tells DWM to
  composite the GPU swapchain with true per-pixel alpha (zero jagged corners,
  zero Pillow software rendering, zero grey box).
- Lightweight cursor hit-testing toggles WS_EX_TRANSPARENT dynamically:
  inside #dynamicIsland -> interactive; outside (transparent padding/shadow)
  -> clicks pass straight through to desktop apps underneath.
- Uses private ctypes.WinDLL instances and wintypes.POINT/RECT so it never
  collides with desktop_shell.py's ctypes definitions.
"""
import ctypes
from ctypes import wintypes
import os
import threading
import time

IS_WINDOWS = os.name == 'nt'

OVERLAY_W = 472
OVERLAY_H = 246
OVERLAY_TITLE = 'Neko Tick Island'

# Win32 constants
GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOPMOST = 0x00000008

SW_HIDE = 0
SW_SHOWNOACTIVATE = 4
SWP_ASYNCWINDOWPOS = 0x4000

HWND_TOPMOST = wintypes.HWND(-1)
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

if IS_WINDOWS:
    class MARGINS(ctypes.Structure):
        _fields_ = [
            ('cxLeftWidth', ctypes.c_int),
            ('cxRightWidth', ctypes.c_int),
            ('cyTopHeight', ctypes.c_int),
            ('cyBottomHeight', ctypes.c_int),
        ]

    _user32 = ctypes.WinDLL('user32', use_last_error=True)
    _dwmapi = ctypes.WinDLL('dwmapi', use_last_error=True)

    _user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
    _user32.FindWindowW.restype = wintypes.HWND
    _user32.IsWindow.argtypes = [wintypes.HWND]
    _user32.IsWindow.restype = wintypes.BOOL
    _user32.IsWindowVisible.argtypes = [wintypes.HWND]
    _user32.IsWindowVisible.restype = wintypes.BOOL
    _user32.ShowWindowAsync.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.ShowWindowAsync.restype = wintypes.BOOL
    _user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.ShowWindow.restype = wintypes.BOOL
    _user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
    _user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
    _user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
    _user32.GetWindowRect.restype = wintypes.BOOL
    _user32.SetWindowPos.argtypes = [
        wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, wintypes.UINT,
    ]
    _user32.SetWindowPos.restype = wintypes.BOOL
    _user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    _user32.GetCursorPos.restype = wintypes.BOOL
    _user32.GetSystemMetrics.argtypes = [ctypes.c_int]
    _user32.GetSystemMetrics.restype = ctypes.c_int
    _dwmapi.DwmExtendFrameIntoClientArea.argtypes = [wintypes.HWND, ctypes.POINTER(MARGINS)]
    _dwmapi.DwmExtendFrameIntoClientArea.restype = ctypes.c_long


class IslandAPI:
    """JS bridge exposed ONLY to the /island Desktop Overlay window."""

    def __init__(self, controller):
        self._ctrl = controller

    def set_hit_rect(self, x, y, w, h, dpr=1.0):
        self._ctrl.set_hit_rect(x, y, w, h, dpr)
        return True

    def begin_drag(self):
        return self._ctrl.begin_drag()

    def move_drag(self):
        return self._ctrl.move_drag()

    def end_drag(self):
        return self._ctrl.end_drag()


class WebViewIslandWindow:
    """Manages a single transparent EdgeChromium overlay window for Dynamic Island."""

    def __init__(self, get_snapshot=None, on_command=None, on_move=None, url=''):
        self._get_snapshot = get_snapshot
        self._on_command = on_command
        self._on_move = on_move
        self._url = url
        self._window = None
        self._hwnd = None
        self._configured_hwnd = None
        self._stop_evt = threading.Event()
        self._thread = None

        # Saved window top-left position in screen coords
        self._pos_x = None
        self._pos_y = None
        self._visible = False
        self._last_topmost_t = 0.0

        # Hit-rect inside viewport in physical pixels relative to window top-left
        self._hit_lock = threading.Lock()
        self._hit_rect = (76, 12, 304, 52)  # safe default compact pill box
        self._click_through = False

        # Drag state
        self._drag_ctx = None

    def set_initial_anchor(self, x, y):
        if x is not None and y is not None:
            self._pos_x = int(x)
            self._pos_y = int(y)

    def create_window(self, webview_mod):
        """Create the secondary pywebview window before webview.start()."""
        if not IS_WINDOWS or not self._url:
            return None
        if self._pos_x is None or self._pos_y is None:
            sw = _user32.GetSystemMetrics(0)
            self._pos_x = max(0, (sw - OVERLAY_W) // 2)
            self._pos_y = 14
        api = IslandAPI(self)
        self._window = webview_mod.create_window(
            OVERLAY_TITLE,
            self._url,
            js_api=api,
            x=int(self._pos_x),
            y=int(self._pos_y),
            width=OVERLAY_W,
            height=OVERLAY_H,
            frameless=True,
            transparent=True,
            on_top=True,
            shadow=False,
            focus=False,
            resizable=False,
            hidden=True,
            easy_drag=False,
        )
        return self._window

    def start(self):
        if not IS_WINDOWS:
            return
        if self._thread and self._thread.is_alive():
            return
        self._stop_evt.clear()
        self._thread = threading.Thread(target=self._watch_loop, name='WebViewIslandWatch', daemon=True)
        self._thread.start()

    def stop(self):
        self._stop_evt.set()
        win = self._window
        if win:
            try:
                win.destroy()
            except Exception:
                pass
            self._window = None
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=1.2)
        self._thread = None

    def set_visible(self, visible):
        """Thread-safe async visibility update (never blocks WinForms UI thread)."""
        flag = bool(visible)
        self._visible = flag
        hwnd = self._get_hwnd()
        if not hwnd or not IS_WINDOWS:
            return
        try:
            if flag:
                self._ensure_hwnd_styled()
                _user32.ShowWindowAsync(hwnd, SW_SHOWNOACTIVATE)
                _user32.SetWindowPos(
                    hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS,
                )
            else:
                _user32.ShowWindowAsync(hwnd, SW_HIDE)
        except Exception:
            pass

    def bring_to_top(self):
        if not self._visible or not IS_WINDOWS:
            return
        hwnd = self._get_hwnd()
        if hwnd:
            try:
                _user32.SetWindowPos(
                    hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                    SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS,
                )
            except Exception:
                pass

    def _get_hwnd(self):
        if not IS_WINDOWS:
            return None
        if self._hwnd and _user32.IsWindow(self._hwnd):
            return self._hwnd
        self._hwnd = _user32.FindWindowW(None, OVERLAY_TITLE)
        return self._hwnd

    def _ensure_hwnd_styled(self):
        hwnd = self._get_hwnd()
        if not hwnd or hwnd == self._configured_hwnd:
            return
        try:
            # Extend DWM frame across entire client area for true GPU alpha composition
            margins = MARGINS(-1, -1, -1, -1)
            _dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))

            # Hide from Taskbar & Alt+Tab completely (clear WS_EX_APPWINDOW, set WS_EX_TOOLWINDOW)
            ex = _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            new_ex = (ex & ~WS_EX_APPWINDOW) | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TOPMOST
            _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, new_ex)
            _user32.SetWindowPos(
                hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED | SWP_ASYNCWINDOWPOS,
            )
            self._configured_hwnd = hwnd
        except Exception:
            pass

    def set_hit_rect(self, x, y, w, h, dpr=1.0):
        scale = float(dpr or 1.0)
        pad = 3
        with self._hit_lock:
            self._hit_rect = (
                int(float(x) * scale) - pad,
                int(float(y) * scale) - pad,
                int(float(w) * scale) + pad * 2,
                int(float(h) * scale) + pad * 2,
            )

    def _set_click_through(self, hwnd, enabled):
        if enabled == self._click_through:
            return
        try:
            ex = _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
            if enabled:
                new_ex = ex | WS_EX_TRANSPARENT
            else:
                new_ex = ex & ~WS_EX_TRANSPARENT
            _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, new_ex)
            self._click_through = enabled
        except Exception:
            pass

    def _clamp_pos(self, x, y, w, h):
        vx = _user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        vy = _user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        vw = _user32.GetSystemMetrics(SM_CXVIRTUALSCREEN) or _user32.GetSystemMetrics(0)
        vh = _user32.GetSystemMetrics(SM_CYVIRTUALSCREEN) or _user32.GetSystemMetrics(1)
        nx = max(vx - w // 3, min(vx + vw - (w * 2) // 3, int(x)))
        ny = max(vy - 6, min(vy + vh - 64, int(y)))
        return nx, ny

    def begin_drag(self):
        hwnd = self._get_hwnd()
        if not hwnd or not IS_WINDOWS:
            return False
        pt = wintypes.POINT()
        rect = wintypes.RECT()
        _user32.GetCursorPos(ctypes.byref(pt))
        _user32.GetWindowRect(hwnd, ctypes.byref(rect))
        self._set_click_through(hwnd, False)
        self._drag_ctx = {
            'hwnd': hwnd,
            'ox': pt.x - rect.left,
            'oy': pt.y - rect.top,
            'w': rect.right - rect.left,
            'h': rect.bottom - rect.top,
        }
        return True

    def move_drag(self):
        ctx = self._drag_ctx
        if not ctx or not IS_WINDOWS:
            return False
        pt = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        nx, ny = self._clamp_pos(pt.x - ctx['ox'], pt.y - ctx['oy'], ctx['w'], ctx['h'])
        self._pos_x = nx
        self._pos_y = ny
        _user32.SetWindowPos(ctx['hwnd'], HWND_TOPMOST, nx, ny, 0, 0, SWP_NOSIZE | SWP_NOACTIVATE)
        return True

    def end_drag(self):
        ctx = self._drag_ctx
        self._drag_ctx = None
        if ctx and self._on_move and self._pos_x is not None and self._pos_y is not None:
            self._on_move(int(self._pos_x), int(self._pos_y))
        return True

    def _watch_loop(self):
        while not self._stop_evt.is_set():
            snap = self._get_snapshot() if self._get_snapshot else {}
            want_visible = bool(snap.get('detached', False))

            if want_visible != self._visible:
                self.set_visible(want_visible)

            hwnd = self._get_hwnd()
            if hwnd:
                self._ensure_hwnd_styled()
                if not self._visible and _user32.IsWindowVisible(hwnd):
                    # pywebview edgechromium forces form.Show() during initial transparent navigation
                    _user32.ShowWindowAsync(hwnd, SW_HIDE)
                if self._visible:
                    # Smart click-through on invisible shadow/padding area outside #dynamicIsland
                    if self._drag_ctx is not None:
                        self._set_click_through(hwnd, False)
                    else:
                        pt = wintypes.POINT()
                        rect = wintypes.RECT()
                        if _user32.GetCursorPos(ctypes.byref(pt)) and _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                            lx = pt.x - rect.left
                            ly = pt.y - rect.top
                            with self._hit_lock:
                                hx, hy, hw, hh = self._hit_rect
                            inside = (hx <= lx <= hx + hw) and (hy <= ly <= hy + hh)
                            self._set_click_through(hwnd, not inside)

                    now = time.monotonic()
                    if now - self._last_topmost_t > 0.45:
                        self.bring_to_top()
                        self._last_topmost_t = now
                    time.sleep(0.025)
                else:
                    time.sleep(0.12)
            else:
                time.sleep(0.12)


# Backward-compatible alias
FloatingIslandWindow = WebViewIslandWindow
