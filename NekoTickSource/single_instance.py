"""Chỉ cho một Neko Tick chạy; lần mở sau sẽ gọi cửa sổ đang ẩn hiện lên."""
import ctypes
import os
import threading
from ctypes import wintypes

_ERROR_ALREADY_EXISTS = 183
_handles = []  # giữ handle sống đến khi app thoát


def acquire():
    """True nếu đây là bản đầu tiên. False: đã báo bản đang chạy hiện cửa sổ."""
    if os.name != 'nt':
        return True
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    k.CreateEventW.restype = wintypes.HANDLE
    k.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
    k.CreateMutexW.restype = wintypes.HANDLE
    k.SetEvent.argtypes = [wintypes.HANDLE]
    event = k.CreateEventW(None, False, False, 'Local\\NekoTick.Show')
    ack = k.CreateEventW(None, False, False, 'Local\\NekoTick.Ack')
    mutex = k.CreateMutexW(None, False, 'Local\\NekoTick.SingleInstance')
    if ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)
        k.SetEvent(event)
        k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        if k.WaitForSingleObject(ack, 4000) == 0:
            print('Neko Tick đang chạy rồi, đã gọi cửa sổ cũ lên.')
            return False
        # Bản cũ không trả lời: vẫn chặn, nhưng phải báo cho người dùng biết
        ctypes.windll.user32.MessageBoxW(
            None,
            'Neko Tick đang chạy rồi nhưng không phản hồi.\n'
            'Mở Task Manager, tắt NekoTick.exe (hoặc python.exe) rồi mở lại.',
            'Neko Tick', 0x30)
        return False
    _handles.extend([k, event, mutex, ack])
    return True


def watch(on_show):
    """Chạy ngầm, gọi on_show() mỗi khi có người mở app thêm lần nữa."""
    if not _handles:
        return
    k, event, ack = _handles[0], _handles[1], _handles[3]
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]

    def loop():
        while k.WaitForSingleObject(event, 0xFFFFFFFF) == 0:
            try:
                on_show()
                k.SetEvent(ack)
            except Exception:
                pass

    threading.Thread(target=loop, daemon=True).start()


def release():
    """Gọi khi cửa sổ đã đóng, để tiến trình còn sót không chặn lần mở sau."""
    if _handles:
        k, mutex = _handles[0], _handles[2]
        k.CloseHandle.argtypes = [wintypes.HANDLE]
        k.CloseHandle(mutex)
