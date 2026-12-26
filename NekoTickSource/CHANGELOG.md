# Changelog — Neko Tick

## [1.2.0] — 2026-12-26
**Publisher:** HG Vibecode Finalboss

### Tính năng mới (Added)
- **Dynamic Island Desktop Overlay đồng nhất (WebView2 GPU):**
  - Cho phép tách Dynamic Island ra ngoài Desktop (`↗`) và ghim lại vào ứng dụng (`↙`), dùng chung **1 nguồn HTML/CSS/animation** (`#dynamicIsland` trong `liquid_ui/index.html` và `liquid_ui/style.css`) để ngoại hình và độ mượt giống hệt bản trong app.
  - Hỗ trợ kéo thả tự do trên toàn màn hình (đa màn hình), lưu tọa độ vị trí, ẩn khỏi Taskbar/Alt+Tab (`WS_EX_TOOLWINDOW`, bỏ `WS_EX_APPWINDOW`), click xuyên vùng trong suốt (`WS_EX_TRANSPARENT` động theo hit-rect), và luôn nổi trên cùng trong mọi chế độ (kể cả Parent / Jail).
- **Kéo thả nhạc trực tiếp vào tab Nghe nhạc:**
  - Thả một hoặc nhiều file nhạc (`.mp3`, `.m4a`, `.wav`, `.ogg`, `.flac`) vào cửa sổ khi đang ở tab `Nghe nhạc` để lưu trực tiếp vào thư mục nhạc hiện tại (`POST /api/music/upload`) và tự chuyển sang bài cuối cùng của lần thả ở trạng thái dừng.
  - Thêm nút **`Mở thư mục`** (mở Windows Explorer tới thư mục nhạc) kèm dòng hướng dẫn ngắn bên cạnh.
- **Nền album gradient động theo ảnh bìa:**
  - Tự trích xuất màu chủ đạo từ ảnh bìa album đang xem để chuyển màu nền gradient mượt mà cho danh sách nhạc.
- **Tùy chỉnh hình nền động & màu giao diện:**
  - Thêm 5 kiểu hình nền động (`Aurora`, `Waves`, `Stardust`, `Pulse`, `Static`) và 6 bảng màu (`Ocean`, `Sakura`, `Emerald`, `Sunset`, `Violet`, `Gold`).
- **Cảnh báo Jail mode nâng cấp (song ngữ VI/EN):**
  - Thiết kế hộp thoại cảnh báo đỏ với hiệu ứng viền thở (`jailBreathe`), dải băng vàng-đen chạy chéo liên tục (`tapeScroll`), bộ đếm ngược **3 giây** ở bước 2 trước khi cho phép bấm **`Bắt đầu (2/2)`** / **`Start (2/2)`**, kèm âm thanh cảnh báo Web Audio.

### Thay đổi & Cải thiện (Changed & Improved)
- **Tab Nghe nhạc:** Đổi nút refresh tiếng Việt thành **`↻ Làm mới`**; khi làm mới chỉ cập nhật bài hát và album mới mà vẫn giữ nguyên album đang đứng và bài nhạc đang phát.
- **Tab Cài đặt:** Chuyển mục chọn **Thư mục nhạc** về card **Âm thanh**; tinh gọn mô tả thừa trong phần hiển thị cài đặt.
- **Island ngoài Desktop:** Thu hẹp và làm mềm bóng đổ để không bị vệt mờ chạm mép viewport; bổ sung optimistic UI và rút ngắn chu kỳ đồng bộ xuống `65ms` giúp nút Play/Pause phản hồi tức thì.

### Sửa lỗi (Fixed)
- Sửa lỗi xung đột `ctypes` (`expected LP_POINT` trên `GetCursorPos`) khiến không kéo được cửa sổ chính khi nạp đồng thời `desktop_shell.py` và `floating_island.py`.
- Sửa lỗi cửa sổ Island ngoại lai (nền trắng) tự hiện khi vừa khởi động app lần đầu do `pywebview` ép `form.Show()` lúc nạp URL `transparent=True`.
- Sửa lỗi treo `Not Responding` khi bấm tách Dynamic Island do gọi `win.show()`/`win.hide()` đồng bộ từ HTTP thread (đã chuyển sang `ShowWindowAsync` + `SWP_ASYNCWINDOWPOS`).

---

## [1.0.0]
- Phát hành bản **Neko Tick 1.0.0** đầu tiên với giao diện Liquid Glass, 3 chế độ phiên học (Thường / Parent / Jail), trình phát nhạc local, thống kê lịch sử học tập, song ngữ VI/EN, khay hệ thống và bộ đóng gói PyInstaller + Inno Setup.
