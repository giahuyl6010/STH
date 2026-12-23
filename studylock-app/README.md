# Study Helper — bản thử nghiệm

Chạy trên Windows với Python có Tkinter bằng lệnh `python study_helper.py` trong thư mục này.

Chạy kiểm thử bằng `python -B -m unittest discover -v`.

## Đã có

- Bộ đếm học, tạm dừng, tiếp tục và kết thúc.
- Lịch sử và tổng hợp theo ngày, tuần, có thể xóa lịch sử.
- Chọn ứng dụng nhạc nếu tìm thấy tệp thực thi, hoặc chọn đường dẫn thủ công.
- Danh mục shortcut có tìm kiếm và lưu lựa chọn.
- Tùy chọn sáng/tối và âm báo.
- Parent mode: dừng sớm cần mật khẩu (lưu dạng băm PBKDF2 có muối). Hết giờ tự kết thúc.
- Jail mode: hai cảnh báo (khi chọn, khi bắt đầu), không nút dừng/tạm dừng, khóa cài đặt trong phiên, tự kết thúc khi hết giờ. Sau phiên tự về chế độ Thường.
- Thoát khẩn cấp bằng phím tắt Ctrl+Shift+E (không có nút trên giao diện), dùng được mọi chế độ, một lần xác nhận. Phím được nhắc trong hai cảnh báo Jail.
- Lịch sử ghi thêm chế độ và trạng thái kết thúc (xong / dừng sớm / thoát khẩn cấp).

Dữ liệu nằm trong `%LOCALAPPDATA%\study_helper.json` trên Windows. Nếu tệp không đọc được, ứng dụng ngừng ghi để tránh ghi đè dữ liệu cũ.

- Chọn ứng dụng để khóa (mọi chế độ): lúc bắt đầu và mỗi ~5 giây, nếu ứng dụng đã chọn đang mở thì hiện danh sách và hỏi có đóng không. Đóng nhẹ nhàng (taskkill không /F), không ép; app còn việc chưa lưu sẽ tự hỏi lưu. Chọn "Không" thì không hỏi lại trong phiên đó. UniKey, ứng dụng nhạc đã chọn, Explorer, Python... được bảo vệ, không bao giờ bị đề nghị đóng. Danh mục hiện nhãn "đang chạy" / "được bảo vệ".
- Jail: cửa sổ Study Helper toàn màn hình, luôn trên cùng, tự lấy lại focus nếu rời sang ứng dụng khác. Không ép ứng dụng nhạc lên toàn màn hình (xem Giới hạn).

## Giới hạn

Danh mục chỉ phục vụ xem và chọn. Chức năng đóng ứng dụng khác chưa có (và Parent/Jail chỉ khóa điều khiển trong chính ứng dụng, không khóa Windows). Đóng cửa sổ ứng dụng giữa phiên vẫn thoát được và phiên đó không được lưu; chưa có phục hồi phiên sau sự cố. Các ứng dụng web cài qua trình duyệt có thể cần hỗ trợ riêng. Kiểm thử tự động bao phủ logic phiên, lưu dữ liệu và danh mục. `python ui_flow_smoke.py` kiểm tra luồng điều khiển giao diện bằng Tk giả (không thay thế thử thật). Giao diện cần được kiểm tra tương tác trên Windows.

Chưa thử trên Windows: đọc đích của shortcut bằng PowerShell, `tasklist`/`taskkill`, toàn màn hình/topmost. Danh mục chưa lấy từ danh sách ứng dụng đã cài (chỉ Desktop, Start Menu, tệp thêm tay). Ứng dụng Store có thể không tách được tên tiến trình chính xác.
Jail không ép ứng dụng nhạc lên toàn màn hình: làm vậy sẽ làm phím tắt thoát khẩn cấp mất tác dụng (phím chỉ nhận khi cửa sổ Study Helper có focus) và đi ngược nguyên tắc dự án. Nhạc vẫn chạy nền; dùng phím media của bàn phím để chỉnh.
