# VeloGo — Đề số 09: Quản lý cho thuê phương tiện

Dự án mẫu cho học phần Nhập môn Công nghệ Phần mềm. Bối cảnh demo là **Cửa hàng Cho thuê VeloGo (giả định)**. Không dùng tên, địa chỉ hoặc hồ sơ khách có thật. Đề yêu cầu đơn vị thực tế: trước khi nộp, nhóm cần chọn đơn vị, kiểm chứng địa chỉ, quy trình và biểu mẫu, rồi cập nhật báo cáo theo mẫu giảng viên.

## Chạy ứng dụng

1. Cài Python 3.10 trở lên, giải nén và mở Terminal hoặc PowerShell trong thư mục `velogo`.
2. Chạy `python app.py --demo` (dùng `py app.py --demo` nếu Windows không nhận `python`; trên macOS/Linux có thể dùng `python3`). Không cần cài thư viện Python bổ sung.
3. Truy cập http://127.0.0.1:8000 và dùng một tài khoản demo:

| Tài khoản | Mật khẩu | Quyền |
| --- | --- | --- |
| admin | admin123 | Xem, thêm/sửa xe, thêm/sửa khách và xử lý phiếu |
| staff | staff123 | Xem, thêm/sửa khách và xử lý phiếu |
| viewer | view123 | Chỉ xem và in |

Chế độ demo tạo SQLite ở lần đầu: 3 tài khoản, 8 xe, 5 khách giả lập và 8 phiếu với ngày tương đối theo giờ Việt Nam. Khởi động lại không mất dữ liệu. Mật khẩu mặc định chỉ dùng cho bài tập/demo, không dùng cho hệ thống thật. Nếu bạn đã chạy phiên bản cũ, mật khẩu trong cơ sở dữ liệu hiện có không tự thay đổi: dừng ứng dụng rồi chạy `py reset_password.py --demo` để đổi các tài khoản demo đã có sang mật khẩu mặc định ngắn mới mà vẫn giữ nguyên xe, khách và phiếu. Có thể đổi riêng tài khoản bằng `py reset_password.py admin` (tương tự `staff` hoặc `viewer`) và nhập mật khẩu mới ít nhất 6 ký tự hai lần. Nếu muốn xóa toàn bộ dữ liệu demo để tạo mới, dừng ứng dụng, sao lưu rồi xóa `velogo.sqlite3` và các file `-wal`, `-shm` còn sót, sau đó chạy lại lệnh demo.

## Đổi mật khẩu

Dừng ứng dụng bằng Ctrl+C trước khi chạy công cụ đặt lại. `py reset_password.py --demo` đặt lại mật khẩu cho các tài khoản demo đã có và đăng xuất phiên của họ; lệnh này không xóa dữ liệu nghiệp vụ. `py reset_password.py admin` đổi riêng mật khẩu tài khoản admin sang mật khẩu bạn nhập. Mật khẩu tối thiểu 6 ký tự.

## Kịch bản trình diễn nhanh

- Đăng nhập `staff`. Mở **Phiếu thuê**, lọc **Đã đặt**, mở phiếu Hyundai Accent nhận hôm nay → **Giao xe** → **Nhận trả xe** với phí phát sinh 50.000 VND → **In phiếu** (chọn máy in hoặc lưu PDF). Dùng dữ liệu vừa khởi tạo để ngày demo còn phù hợp.
- Mở hai cửa sổ trình duyệt độc lập với tài khoản khác nhau, thử đặt Mitsubishi Xpander cùng khoảng ngày. Chỉ một phiếu thành công; phiếu còn lại báo trùng lịch.
- Đăng nhập `viewer`: không có thao tác cập nhật nhưng vẫn mở và in phiếu.
- Thử màn hình điện thoại trong trình duyệt. Với điện thoại thật trong mạng thử nghiệm tin cậy, chạy `python app.py --demo --host 0.0.0.0`, truy cập `http://<IP-máy-chạy>:8000` và chỉ cho phép cổng 8000 trong mạng riêng nếu cần. Mặc định dùng localhost; không chuyển tiếp cổng, không triển khai ứng dụng demo ra Internet.

## Mã nguồn và kiểm thử

- `app.py`: máy chủ, dữ liệu mẫu, xác thực/phân quyền, nghiệp vụ và SQLite.
- `index.html`, `style.css`, `ui.js`: giao diện responsive, tìm kiếm, biểu mẫu và chế độ in A4.
- `test_app.py`: kiểm thử tích hợp qua HTTP, dùng cơ sở dữ liệu tạm độc lập. Chạy `python -m unittest -v`.
- `docs/NGHIEP-VU.md`: tài liệu R→A→D→I→T, quy tắc, ma trận kiểm thử, mục cần hoàn thiện trước khi nộp.
- `docs/*.puml`: UML dạng PlantUML (use case, lớp và tuần tự).

## Git

Trong thư mục mã nguồn chạy `git init`, `git add .`, rồi `git commit -m "Khoi tao du an VeloGo"`. Mỗi chức năng nên làm trên một nhánh riêng và kiểm thử trước khi hợp nhất. `.gitignore` loại trừ SQLite, môi trường ảo và tệp tạm. Đây là hướng dẫn khởi tạo; gói ZIP không giả lập lịch sử đóng góp của nhóm.

## Giới hạn

Bản demo nội bộ, không xử lý thanh toán/hoàn cọc thật, không thu CCCD hay thông tin liên hệ, chưa có giao diện quản trị tài khoản, không tự hết hạn phiếu đặt. Chỉnh sửa tên/mã danh mục sẽ cập nhật cách hiển thị trên phiếu; đơn giá lúc đặt được giữ nguyên. Không dùng dữ liệu thật hoặc mật khẩu demo trong hệ thống vận hành. Triển khai thật cần HTTPS, lớp phục vụ phù hợp, sao lưu, quy trình tài khoản và rà soát bảo mật.
