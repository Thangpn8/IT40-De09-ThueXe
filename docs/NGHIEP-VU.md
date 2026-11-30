# Hồ sơ kỹ thuật tham khảo — Đề 09

**Tên đề tài khi nộp:** Phát triển phần mềm quản lý cho thuê phương tiện VeloGo cho [tên đơn vị thực tế] theo Công nghệ Phần mềm.

**Trạng thái:** Tài liệu mẫu cho mã nguồn; chưa khảo sát đơn vị thực tế, chưa đối chiếu mẫu báo cáo chính thức của lớp. Không điền tên, địa chỉ, kết quả khảo sát hoặc phân công giả vào báo cáo.

## R — Khảo sát và yêu cầu

Đầu vào: đề bài, phỏng vấn chủ cửa hàng/nhân viên, quan sát một lượt đặt–giao–trả, phiếu mẫu đã ẩn dữ liệu nhạy cảm. Câu hỏi: đơn giá chốt khi nào, nhận sớm có được không, xử lý trùng lịch và giao muộn thế nào, đặt cọc cần đối chiếu ra sao, ai ký phiếu? Đầu ra: danh sách yêu cầu có mã, sơ đồ nghiệp vụ hiện tại, mô tả đơn vị (tên và địa chỉ kiểm chứng), bảng so sánh hệ thống liên quan dựa trên nguồn đã kiểm tra. Tiêu chí: đơn vị xác nhận quy tắc và mẫu phiếu; không đánh giá đối thủ nếu chưa kiểm chứng.

- R01: Đăng nhập phiên riêng; quản trị/nhân viên/chỉ xem; quyền kiểm tra tại máy chủ.
- R02: Quản trị thêm/sửa xe, mã duy nhất, loại, đơn giá, tình trạng; ngừng xe qua trạng thái để giữ lịch sử.
- R03: Quản trị và nhân viên thêm/sửa hồ sơ khách, mã duy nhất.
- R04: Lập phiếu, xác nhận ngày, chốt đơn giá, kiểm tra xung đột lịch dưới thao tác đồng thời.
- R05: Giao xe, hủy trước giao hoặc nhận trả; tính kết quả quyết toán.
- R06: Tra cứu/lọc phiếu, thống kê, in A4 bằng trình duyệt; dùng trên máy tính và điện thoại.

## A — Phân tích nghiệp vụ

Đầu vào: R01–R06 và phiếu thực tế. Đầu ra: use case, quy tắc nghiệp vụ, ngoại lệ. Tiêu chí: mỗi yêu cầu có vai trò, luồng chính/ngoại lệ và điều kiện nghiệm thu.

1. Nhân viên chọn xe, khách, khoảng ngày và cọc. Khoảng thuê `[ngày nhận, ngày trả)` không tính ngày trả; 1–365 ngày, ngày nhận không ở quá khứ. Hai khoảng xung đột nếu `bắt đầu cũ < kết thúc mới` và `kết thúc cũ > bắt đầu mới`. Hai khoảng chạm biên được phép; tại lúc giao, một xe không thể có hai lượt đang thuê.
2. Phiếu mới ở `Đã đặt`, lưu đơn giá tại thời điểm đặt. Nếu chưa giao và muốn đổi lịch: hủy rồi tạo phiếu khác. Phiếu đặt quá ngày không tự hủy; nhân viên xử lý thủ công.
3. Chỉ giao xe trong khoảng ngày đặt. Không đặt mới cho xe bảo trì/ngừng khai thác hoặc quá hạn trả. Không chuyển xe sang bảo trì/ngừng khai thác khi còn phiếu đặt/đang thuê.
4. Trả xe: tiền cơ bản = số ngày kế hoạch × đơn giá; trả sớm không giảm. Tiền trễ = số ngày sau ngày trả kế hoạch × đơn giá. Tổng = tiền cơ bản + tiền trễ + phí phát sinh. Còn thu = max(0, tổng − cọc); hoàn cọc = max(0, cọc − tổng). Hủy giải phóng lịch; hạch toán cọc khi hủy nằm ngoài demo.
5. In phiếu gồm mã phiếu, xe, khách, thời gian dự kiến/thực tế, đơn giá, tiền cọc, các khoản quyết toán khi đã trả và chỗ ký. Không phải hóa đơn thuế hoặc chứng từ ngân hàng.

## D — Thiết kế

Đầu vào: use case, quy tắc và mẫu biểu. Đầu ra: `use-cases.puml`, `classes.puml`, `booking-sequence.puml`, lược đồ SQLite trong `app.py`, giao diện web. Tiêu chí: mỗi yêu cầu truy ra dữ liệu, quyền và luồng xử lý. Máy chủ kiểm tra quyền trước khi ghi; đối với lịch, `BEGIN IMMEDIATE` tuần tự hóa giao dịch tạo phiếu với kiểm tra trùng. Chỉ mục duy nhất theo xe khi `out` bảo vệ điều kiện đang giao. Tiền lưu dạng số nguyên VND; mốc ngày dùng múi giờ UTC+7.

## I — Lập trình và quản lý phiên bản

Đầu vào: thiết kế. Đầu ra: mã Python, HTML/CSS/JS, data mẫu, hướng dẫn cài và kiểm thử. Tiêu chí: mở ứng dụng mới trên một máy, đăng nhập được, chạy được luồng đặt–giao–trả và in, dữ liệu vẫn còn sau khi khởi động lại. Nhóm tự ghi commit/nhánh theo người thực hiện; không ghi nhận phân công hoặc đóng góp chưa có.

## T — Kiểm thử và đánh giá

Đầu vào: mã, yêu cầu, dữ liệu mẫu. Đầu ra: log kiểm thử, biên bản nghiệm thu và danh sách lỗi. Tiêu chí: các nhóm kiểm thử chính đều đạt; thử thủ công trên máy thật và lưu minh chứng.

- R01: chặn truy cập chưa đăng nhập, mật khẩu sai, hết hiệu lực sau đăng xuất, chặn ghi sai quyền và thiếu CSRF.
- R02–R03: thêm/sửa, chặn trùng mã và chặn bảo trì xe còn lịch đặt.
- R04: kiểm tra ngày quá khứ/xe bảo trì, hai phiên đặt trùng chỉ một thành công, chấp nhận hai lịch chạm biên.
- R05: chặn trả trước giao, chặn giao ngoài lịch, hủy giải phóng lịch, trả xe tính tiền phát sinh và hoàn phần cọc thừa.
- R06 (thủ công): mở giao diện ở chiều rộng khoảng 390 px, kiểm tra bảng cuộn ngang, thử tìm/lọc và in giấy A4 hoặc lưu PDF. Chưa thay thế nghiệm thu trên thiết bị/máy in thật.

## Kế hoạch đề xuất

- Tuần 1: xác minh đơn vị, khảo sát, so sánh hệ thống, chia nhóm RAI/DT theo quy định và duyệt yêu cầu.
- Tuần 2: hoàn thiện use case, UML, quy tắc, dữ liệu và giao diện giấy/màn hình.
- Tuần 3: tích hợp tính năng, phân quyền, demo và ca kiểm thử đồng thời.
- Tuần 4: nghiệm thu trên thiết bị thật, rà soát hồ sơ, đóng gói ZIP. Ghi tên thành viên và ít nhất một công việc I/T có minh chứng cho mỗi người. Căn theo lịch nộp thực tế của lớp.

Trước khi nộp: đối chiếu mẫu giảng viên, bổ sung khảo sát và nguồn tham khảo đã kiểm chứng, phân công/commit thật; đặt lặp hàng tiêu đề các bảng dài trong báo cáo Word.
