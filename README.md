# Neko Tick (v1.2.0)

> Ứng dụng desktop hỗ trợ tập trung học tập trên Windows với giao diện **Liquid Glass** (Edge WebView2), trình phát nhạc nội bộ + **Dynamic Island** đồng bộ trong/ngoài cửa sổ, và 3 chế độ khóa phiên học (**Thường**, **Parent**, **Jail**).  
> **Publisher:** HG Vibecode Finalboss

---

## Tính năng chính

1. **Phiên học tập trung (`Phiên học`)**
   - Đồng hồ đếm ngược vòng tròn, nhập/tăng giảm **Giờ / Phút / Giây** trực tiếp, nút preset nhanh (`15′`, `25′`, `45′`, `60′`, `90′`).
   - **3 chế độ bảo vệ phiên:**
     - **Thường:** Tự do tạm dừng / tiếp tục / kết thúc sớm.
     - **Parent:** Phủ toàn màn hình, khóa phím tắt chuyển cửa sổ, yêu cầu mật khẩu PBKDF2 để dừng sớm.
     - **Jail:** Tập trung sâu — cảnh báo 2 bước (kèm đếm ngược 3 giây ở bước 2 và âm thanh cảnh báo), che kín đa màn hình, khóa `Alt+Tab` / `Alt+F4` / `Win` / `Ctrl+Esc`, tự thu hồi focus cho tới khi hết giờ.
   - Đồng hồ Python độc lập (`monotonic`), đảm bảo tự mở khóa khi hết giờ kể cả khi UI bị chậm.

2. **Trình phát nhạc nội bộ & Dynamic Island (`Nghe nhạc`)**
   - Quét thư mục nhạc trên máy (`.mp3`, `.wav`, `.ogg`, `.m4a`, `.flac`), tự gom album theo thư mục con, đọc metadata & ảnh bìa (`mutagen`).
   - **Kéo thả trực tiếp** một hoặc nhiều file nhạc vào tab `Nghe nhạc` để lưu vào thư mục nhạc và chuyển sang bài cuối cùng vừa thả (trạng thái dừng).
   - **Nền gradient động** đổi màu theo ảnh bìa album đang xem.
   - Nút **`Mở thư mục`** (mở Windows Explorer tới thư mục nhạc) và **`↻ Làm mới`** (cập nhật bài/album mới mà vẫn giữ nguyên album đang đứng và bài đang phát).
   - **Dynamic Island 2 chế độ (Single Source of Truth):**
     - **In-app Island:** Thanh nổi Liquid Glass thu gọn/mở rộng, đĩa xoay, sóng EQ, tua nhạc, âm lượng, yêu thích, phát ngẫu nhiên.
     - **Desktop Overlay:** Bấm nút tách (`↗`) để đưa nguyên bản Dynamic Island ra ngoài Desktop (WebView2 GPU transparent + `DwmExtendFrameIntoClientArea`), kéo thả tự do, ẩn khỏi Taskbar/Alt+Tab, click xuyên vùng trong suốt, luôn nổi trên cùng trong mọi chế độ, và bấm (`↙`) để ghim lại vào app.

3. **Lịch sử & Thống kê (`Lịch sử`)**
   - Thống kê thời gian học hôm nay, 7 ngày qua (kèm biểu đồ cột), tổng số phiên, và dòng thời gian chi tiết.
   - Lưu cục bộ tại `%LOCALAPPDATA%\study_helper.json`.

4. **Cá nhân hóa (`Cài đặt`)**
   - **Giao diện tối / sáng**, bật/tắt **Hiệu ứng chuyển động**, song ngữ **Tiếng Việt / English**.
   - **5 hình nền động:** `Aurora`, `Waves`, `Stardust`, `Pulse`, `Static`.
   - **6 màu giao diện:** `Ocean`, `Sakura`, `Emerald`, `Sunset`, `Violet`, `Gold`.
   - **Âm thanh:** Chuông hoàn thành, âm lượng tổng, chọn **Thư mục nhạc**.
   - **Khóa phiên học:** Thiết lập / đổi mật khẩu Parent.

5. **Khay hệ thống (System Tray)**
   - Bấm `×` trên cửa sổ chính để thu gọn xuống khay hệ thống (nhạc và phiên học vẫn tiếp tục chạy).
   - Chuột phải biểu tượng khay → **Mở Neko Tick** hoặc **Thoát**.

---

---

## Yêu cầu & Cài đặt chạy từ mã nguồn

- **Hệ điều hành:** Windows 10 / 11 (có sẵn Microsoft Edge WebView2 Runtime).
- **Python:** 3.10 trở lên.
