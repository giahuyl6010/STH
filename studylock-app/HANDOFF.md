# Bàn giao Study Helper cho Claude

## Hiện trạng

Đây là bản thử nghiệm Python/Tkinter độc lập. Source StudyLock gốc trong Downloads và EXE trên Desktop chưa được sửa. Tài liệu Spec Kit nằm ở thư mục `studylock-plan` cùng cấp với `studylock-app`.

## Tệp chính

- `study_helper.py` — giao diện và điều phối.
- `session.py` — trạng thái phiên, đồng hồ, tạm dừng và tiếp tục.
- `storage.py` — lưu JSON, kiểm tra lịch sử và thống kê.
- `catalog.py` — danh mục shortcut chỉ đọc.
- `test_*.py` — kiểm thử logic.
- `README.md` — cách chạy và giới hạn.

## Kiểm chứng

Python 3.15.3 đã chạy thành công 8 bài kiểm thử với `python -B -m unittest discover -v`. Cú pháp các tệp Python đã được kiểm tra. Giao diện chưa được kiểm thử tương tác trên Windows.

## Phần cần thiết kế tiếp

Parent mode được đề xuất cho việc xác nhận dừng phiên sớm với sự đồng thuận của người học và phụ huynh. Jail mode được đề xuất cho phiên tập trung tự nguyện, có hai cảnh báo khi chọn và khi bắt đầu. Phiên tự kết thúc khi hết giờ và luôn có lối thoát khẩn cấp dễ dùng.

Giới hạn ở trạng thái và điều khiển trong ứng dụng. Không khóa hệ điều hành, cưỡng chế đóng ứng dụng khác hoặc thay đổi cấu hình mạng. Giữ nhạc và UniKey hoạt động. Các yêu cầu này cần được đối chiếu với `spec.md` và nguyên tắc dự án trước khi triển khai.

## Việc tiếp theo

1. Rà soát đặc tả và xác nhận trải nghiệm thoát khẩn cấp.
2. Thiết kế trạng thái phiên cho các chế độ, kiểm thử bằng đồng hồ giả.
3. Kiểm tra hai cảnh báo, tự kết thúc và các trường hợp hủy thao tác.
4. Chạy toàn bộ kiểm thử và thử giao diện trên Windows.

Chức năng Parent/Jail chưa có trong mã hiện tại. Không coi các mục này là đã hoàn thành.
