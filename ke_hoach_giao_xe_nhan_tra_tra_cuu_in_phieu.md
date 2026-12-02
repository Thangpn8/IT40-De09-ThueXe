# Kế hoạch hoàn thiện: Giao xe; Nhận trả và quyết toán; Xem, tra cứu và in phiếu

Luồng xử lý chi tiết và sơ đồ tuần tự tương ứng nằm ở `LUONG-GIAO-XE-NHAN-TRA-TRA-CUU-IN-PHIEU.md` và `luong-giao-tra-in-phieu.puml`.

## 1. Hiện trạng

| Hạng mục | Hiện trạng | Vị trí |
| --- | --- | --- |
| Giao xe | Đã có route `POST /api/rentals/{id}/handover` chuyển trạng thái phiếu từ đã đặt sang đang thuê cho `admin` và `staff`. Chưa chuẩn hóa đầy đủ thông tin biên bản giao thực tế (tình trạng xe lúc giao, số công-tơ-mét/phụ kiện, xác nhận/thu tiền cọc khi giao đối với phiếu khách tự đặt có `deposit = 0`, người thực hiện giao và nhật ký). | `app.py`, `ui.js` |
| Nhận trả và quyết toán | Đã có route `POST /api/rentals/{id}/return` cho `admin` và `staff`. Cần chuẩn hóa quy tắc tính phí trả trễ, phụ phí hư hỏng/thiếu phụ kiện, công thức quyết toán (thu thêm hoặc hoàn cọc), tùy chọn chuyển xe sang bảo trì nếu hư hỏng nặng và khóa chỉnh sửa sau khi đã quyết toán. | `app.py`, `ui.js` |
| Xem và tra cứu phiếu | Dữ liệu tải qua `GET /api/data` và đã tách lọc theo vai trò (`customer` chỉ nhận phiếu có `cid = u.cid` và bỏ `operator`). Cần chuẩn hóa tìm kiếm đa tiêu chí (mã phiếu, khách, xe, trạng thái, quá hạn trả, khoảng ngày) và API xem chi tiết `GET /api/rentals/{id}` có chặn truy cập chéo (IDOR). | `app.py` `all_data`, `ui.js` |
| In phiếu và đa thiết bị | Cần chuẩn hóa mẫu in theo từng trạng thái phiếu (đặt xe, giao xe, nhận trả & quyết toán, đã hủy), định dạng `@media print` cho khổ giấy A4/A5, hiển thị tốt trên máy tính, điện thoại và máy in theo Ràng buộc 1.2 của đề bài. | `ui.js`, `style.css`, `index.html` |
| Nhật ký thao tác nghiệp vụ | Bảng `audit_log` mới ghi các sự kiện tài khoản/đăng nhập; chưa ghi sự kiện giao xe và nhận trả quyết toán để phục vụ đối soát. | `app.py` `audit_log` |

## 2. Yêu cầu thiết kế chi tiết

### Phần A. Chức năng Giao xe

#### Yêu cầu 1. Xác nhận giao xe và ghi nhận biên bản giao thực tế

**Giao diện (`ui.js`)**
- Nút **"Giao xe"** chỉ hiển thị với vai trò `admin` và `staff` đối với phiếu đang ở trạng thái **Đã đặt (`booked`)**. Ẩn hoàn toàn với `viewer` và `customer`.
- Khi bấm "Giao xe", mở hộp thoại (`openModal()`, `form()`) hiển thị thông tin tóm tắt phiếu (mã phiếu, khách thuê, xe, ngày nhận – ngày trả dự kiến, tiền thuê dự kiến) và các trường nhập:
  - Thời điểm giao thực tế (mặc định giờ hiện tại theo UTC+7, cho phép hiển thị rõ).
  - Tiền đặt cọc thực thu (`deposit`): điền sẵn giá trị cọc trên phiếu; với phiếu do khách tự đặt (`deposit = 0`), nhân viên nhập số tiền cọc thực thu lúc giao xe (cho phép bằng 0 nếu miễn cọc).
  - Số công-tơ-mét lúc giao (`odo_out`, tùy chọn số nguyên không âm) và tình trạng xe / phụ kiện bàn giao (`handover_note`, ví dụ: "Đầy đủ 2 mũ bảo hiểm, khóa, xe không trầy xước").
- Sau khi giao thành công: đóng modal, nạp lại `/api/data`, hiển thị `toast("Đã giao xe thành công")` và mở nhanh màn hình chi tiết phiếu để nhân viên có thể bấm **"In phiếu giao xe"**.

**API (`app.py`)**
- `POST /api/rentals/{id}/handover` với `{deposit, odo_out, handover_note}` (yêu cầu phiên hợp lệ + header `X-CSRF`).

**Quy tắc nghiệp vụ**
- Chỉ `admin` và `staff` được gọi; `viewer` và `customer` nhận `403`.
- Phiếu không tồn tại trả `404`. Phiếu không ở trạng thái `booked` (đã giao, đã trả hoặc đã hủy) trả `409` với thông báo "Chỉ có thể giao xe cho phiếu đang ở trạng thái Đã đặt".
- Kiểm tra ràng buộc phương tiện trong cùng giao dịch ghi:
  - Xe gắn với phiếu phải có trạng thái `ready` (nếu đang bảo trì hoặc ngừng hoạt động thì trả `409`).
  - Xe không được nằm trong bất kỳ phiếu nào khác đang ở trạng thái đang thuê (`active`) chưa trả (tránh giao trùng cùng một xe vật lý). Nếu đang bị giữ ở phiếu khác, trả `409` kèm mã phiếu đang giữ xe.
- Kiểm tra dữ liệu đầu vào: `deposit` là số không âm (`>= 0`); `odo_out` nếu nhập phải là số nguyên `>= 0`; `handover_note` tối đa 500 ký tự. Sai trả `400`.
- Cập nhật trong một giao dịch nguyên tử:
  - Chuyển `rentals.status` từ `booked` sang `active` ("Đang thuê").
  - Lưu `handover_at` (thời điểm giao theo máy chủ), `handover_uid = u.id`, `deposit` (giá trị thực thu), `odo_out`, `handover_note`.
  - Ghi nhật ký `audit_log` với `action = 'rental_handover'`, `target = mã phiếu`, `detail` gồm mã xe và tiền cọc thực thu.

---

### Phần B. Chức năng Nhận trả và quyết toán

#### Yêu cầu 2. Nhận trả phương tiện và kiểm tra tình trạng sau thuê

**Giao diện (`ui.js`)**
- Nút **"Nhận trả xe"** chỉ hiển thị với `admin` và `staff` đối với phiếu đang ở trạng thái **Đang thuê (`active`)**. Ẩn với `viewer` và `customer`.
- Khi bấm "Nhận trả xe", mở hộp thoại gồm 2 khối rõ ràng:
  1. **Thông tin nhận xe**: ngày trả thực tế (`actual_end`, mặc định ngày hiện tại theo UTC+7), số công-tơ-mét lúc trả (`odo_in`, hiện kèm `odo_out` để đối chiếu), tình trạng xe lúc trả và ghi chú hư hỏng/phụ kiện (`return_note`), tùy chọn đánh dấu **"Chuyển xe sang bảo trì sau khi trả"** (khi xe bị hư hỏng cần sửa chữa).
  2. **Bảng tạm tính quyết toán trực tiếp** (tự động cập nhật khi thay đổi ngày trả thực tế hoặc phụ phí):
     - Tiền thuê cơ bản (theo lịch phiếu).
     - Số ngày trả trễ và **Phí trả trễ** (`late_fee`).
     - **Phí hư hỏng / phụ phí khác** (`damage_fee`).
     - **Tổng quyết toán** (`total_amount`).
     - **Tiền cọc đã thu** (`deposit`).
     - **Kết quả quyết toán (`net_due`)**: hiển thị nổi bật **"Khách cần thanh toán thêm: X đ"** (nếu `net_due > 0`), **"Hoàn lại khách: Y đ"** (nếu `net_due < 0`), hoặc **"Đã quyết toán đủ (0 đ)"** (nếu `net_due = 0`).

**API (`app.py`)**
- `POST /api/rentals/{id}/return` với `{actual_end, odo_in, damage_fee, return_note, set_maintenance}` (yêu cầu phiên hợp lệ + header `X-CSRF`).

#### Yêu cầu 3. Công thức quyết toán và quy tắc ràng buộc tại máy chủ

- Chỉ `admin` và `staff` được gọi; `viewer` và `customer` nhận `403`.
- Phiếu không tồn tại trả `404`. Phiếu không ở trạng thái `active` trả `409` ("Chỉ có thể nhận trả phiếu đang thuê").
- Kiểm tra dữ liệu đầu vào:
  - `actual_end` hợp lệ theo định dạng `YYYY-MM-DD`, không được nhỏ hơn ngày bắt đầu thuê (`start`) hoặc ngày giao thực tế. Sai trả `400`.
  - Nếu có cả `odo_out` và `odo_in`: bắt buộc `odo_in >= odo_out`. Sai trả `400`.
  - `damage_fee`: số nguyên `>= 0` (mặc định 0). Nếu `damage_fee > 0` thì bắt buộc `return_note` không được để trống (để giải trình rõ lý do thu phụ phí). Sai trả `400`.
  - `return_note`: tối đa 500 ký tự.
- **Máy chủ tự tính lại toàn bộ số tiền quyết toán** (không tin số tiền tổng do client gửi):
  - `base_amount` = số ngày thuê theo hợp đồng (`days`) × đơn giá ngày của phiếu (`daily_rate`).
  - `late_days` = `max(0, actual_end - end)`.
  - `late_fee` = `late_days × daily_rate × LATE_FEE_RATE` (với hằng số `LATE_FEE_RATE` đặt ở đầu `app.py`, mặc định `1.0` hoặc theo chính sách cơ sở cho thuê, làm tròn đơn vị đồng).
  - `total_amount` = `base_amount + late_fee + damage_fee`.
  - `net_due` = `total_amount - deposit` (dương là thu thêm, âm là hoàn cọc).
- **Xử lý trạng thái xe khi trả**:
  - Mặc định giữ xe ở trạng thái `ready`.
  - Nếu `set_maintenance = true`: chỉ chuyển xe sang `maintenance` khi xe không có phiếu `booked` trùng lịch sắp tới cần cảnh báo — hoặc chuyển sang `maintenance` và trả thêm cờ cảnh báo `warning` nếu còn phiếu đặt trước để nhân viên chủ động xử lý/đổi xe cho khách.
- **Tính bất biến sau quyết toán**:
  - Khi phiếu chuyển sang `returned` ("Đã trả"), lưu cố định `returned_at`, `return_uid = u.id`, `actual_end`, `odo_in`, `late_days`, `late_fee`, `damage_fee`, `total_amount`, `net_due`, `return_note`.
  - Không cho gọi lại `/return` hoặc sửa số tiền quyết toán của phiếu đã trả (gọi lại trả `409`).
- Ghi nhật ký `audit_log` với `action = 'rental_return'`, `target = mã phiếu`, `detail` gồm tổng quyết toán, phụ phí và chênh lệch thu/hoàn.

---

### Phần C. Chức năng Xem, tra cứu và in phiếu

#### Yêu cầu 4. Danh sách, tra cứu và lọc phiếu đa tiêu chí

**Giao diện (`ui.js`)**
- Thanh công cụ tra cứu trên tab **"Phiếu thuê"** gồm:
  - Ô tìm kiếm nhanh theo từ khóa: mã phiếu, tên/mã khách hàng, tên/mã xe, ghi chú (tìm không phân biệt chữ hoa/thường, lọc tức thì).
  - Bộ lọc trạng thái: `Tất cả`, `Đã đặt`, `Đang thuê`, `Quá hạn trả` (phiếu `active` có `today > end`), `Đã trả`, `Đã hủy`.
  - Bộ lọc khoảng ngày: `Từ ngày` – `Đến ngày` (lọc theo ngày nhận dự kiến `start`).
  - Nút **"Xóa bộ lọc"** để đặt lại nhanh và dòng đếm số lượng kết quả (ví dụ: "Hiển thị 4 / 12 phiếu").
- Bảng danh sách hiển thị các cột chính: Mã phiếu, Khách hàng (ẩn cột chọn khách khác với `customer`), Phương tiện, Thời gian thuê, Trạng thái (kèm nhãn cảnh báo **"Quá hạn N ngày"** nếu `active` và `today > end`), Tổng tiền / Tạm tính, Người lập (ẩn với `customer`), Thao tác (Xem chi tiết, In, và các nút thao tác theo vai trò + trạng thái).
- Khi không có bản ghi khớp bộ lọc: hiển thị trạng thái rỗng rõ ràng ("Không tìm thấy phiếu thuê phù hợp").

**Phân quyền dữ liệu và API xem chi tiết (`app.py`)**
- Duy trì lọc chặt ở máy chủ trong `GET /api/data`:
  - `admin`, `staff`, `viewer`: nhận toàn bộ phiếu kèm `operator`, `handover_by`, `return_by`.
  - `customer`: chỉ nhận phiếu có `r.cid = u.cid`, **loại bỏ hoàn toàn** `operator`, `handover_by`, `return_by` (không lộ tên nhân viên nội bộ).
- Bổ sung (hoặc chuẩn hóa) `GET /api/rentals/{id}` để xem chi tiết đầy đủ một phiếu:
  - Chưa đăng nhập trả `401`.
  - Không tồn tại trả `404`.
  - Nếu vai trò là `customer` và `rental.cid != u.cid`: trả `403` (hoặc `404` để không lộ mã phiếu tồn tại), tuyệt đối chặn truy cập chéo.
  - Phản hồi của `customer` cũng không chứa trường `operator`, `handover_by`, `return_by`.

#### Yêu cầu 5. Xem chi tiết phiếu thuê

- Bấm vào một dòng hoặc nút **"Xem"** sẽ mở hộp thoại chi tiết phiếu (`openModal()`) trình bày mạch lạc theo 4 khối:
  1. **Thông tin phiếu**: mã phiếu, trạng thái hiện tại, ngày lập, người lập (chỉ hiện với `admin`/`staff`/`viewer`).
  2. **Khách hàng & Phương tiện**: mã & tên khách, loại khách; mã, tên, loại xe và đơn giá/ngày.
  3. **Lịch trình & Bàn giao**: ngày nhận – trả dự kiến; thời điểm giao thực tế, `odo_out`, ghi chú giao (nếu đã giao); thời điểm trả thực tế, `odo_in`, ghi chú trả (nếu đã trả).
  4. **Chi tiết tài chính & Quyết toán**: tiền thuê cơ bản, tiền cọc, phí trả trễ, phí hư hỏng, tổng quyết toán và số tiền còn phải thu / hoàn lại.
- Chân hộp thoại hiển thị đúng các nút theo ngữ cảnh: **"In phiếu"** (mọi vai trò có quyền xem phiếu đó), **"Giao xe"** (`admin`/`staff` khi `booked`), **"Nhận trả xe"** (`admin`/`staff` khi `active`), **"Hủy phiếu"** (`admin`/`staff` khi `booked`).

#### Yêu cầu 6. In phiếu chuyên nghiệp và tương thích đa thiết bị

- Đáp ứng Ràng buộc 1.2 của đề bài (*hoạt động trên đa thiết bị: máy tính, điện thoại, máy in*).
- Nút **"In phiếu"** có mặt ở cả dòng bảng danh sách và hộp thoại chi tiết phiếu (khả dụng cho `admin`, `staff`, `viewer` với mọi phiếu; khả dụng cho `customer` với phiếu của chính mình).
- **Cơ chế in (`ui.js` + `style.css`)**:
  - Dựng vùng in riêng (`#print-area`) từ dữ liệu chi tiết phiếu và gọi `window.print()`.
  - Trong `style.css`, khai báo `@media print`:
    - Ẩn toàn bộ khung giao diện web (`nav`, `.account`, bộ lọc, nút thao tác, modal nền, toast).
    - Chỉ hiển thị `#print-area` với nền trắng, chữ đen sắc nét, cỡ chữ tối thiểu `11pt`, bảng có đường viền rõ ràng và `break-inside: avoid` để không bị cắt đôi chữ ký hoặc bảng kê khi qua trang.
    - Khai báo `@page { size: A4; margin: 15mm; }` tương thích tốt khi in ra máy in giấy hoặc lưu thành PDF trên cả máy tính và điện thoại.
- **Tiêu đề và nội dung mẫu in thích ứng theo trạng thái phiếu**:

| Trạng thái phiếu | Tiêu đề mẫu in | Khối nội dung đặc thù |
| --- | --- | --- |
| `booked` (Đã đặt) | PHIẾU XÁC NHẬN ĐẶT THUÊ PHƯƠNG TIỆN | Lịch dự kiến, đơn giá, tiền tạm tính, tiền cọc đã đặt (nếu có). |
| `active` (Đang thuê) | PHIẾU GIAO PHƯƠNG TIỆN | Thời điểm giao thực tế, `odo_out`, tình trạng xe & phụ kiện lúc giao, tiền cọc thực thu, 2 ô ký tên (Bên giao – Bên thuê). |
| `returned` (Đã trả) | PHIẾU NHẬN TRẢ VÀ QUYẾT TOÁN | Thời điểm giao & trả thực tế, `odo_out`/`odo_in`, bảng kê đầy đủ (tiền thuê, phí trả trễ, phí hư hỏng, tổng quyết toán, cọc, thu thêm/hoàn lại), 2 ô ký tên (Bên nhận – Bên thuê). |
| `cancelled` (Đã hủy) | PHIẾU THUÊ PHƯƠNG TIỆN (ĐÃ HỦY) | Nhãn trạng thái **ĐÃ HỦY** rõ ràng ở đầu phiếu, thông tin đặt ban đầu để lưu hồ sơ. |

- Mọi mẫu in đều ghi **thời gian in theo giờ Việt Nam (UTC+7)** ở chân trang. Với `customer`, mẫu in không in tên đăng nhập nhân viên nội bộ.
- **Tương thích màn hình di động (Responsive)**:
  - Trên màn hình nhỏ (`<= 768px`), thanh bộ lọc tự động xếp gọn theo hàng/cột, bảng danh sách hỗ trợ cuộn ngang mượt hoặc thẻ tóm tắt, hộp thoại giao xe / nhận trả / xem chi tiết chiếm trọn chiều ngang hợp lý và không bị tràn nút bấm.

## 3. Các bước thực hiện đề xuất

Bảng lộ trình bàn giao cho nhóm lập trình (RAI: Trà Hữu Minh, Hoàng Thanh) và phối hợp kiểm thử (DT: Nguyễn Ngọc):

| Bước | Công việc | Tệp ảnh hưởng |
| --- | --- | --- |
| 1 | Di chuyển CSDL (`PRAGMA user_version`): bổ sung các cột giao xe (`handover_at`, `handover_uid`, `odo_out`, `handover_note`) và nhận trả quyết toán (`returned_at`, `return_uid`, `actual_end`, `odo_in`, `late_days`, `late_fee`, `damage_fee`, `total_amount`, `net_due`, `return_note`) vào bảng `rentals`; đặt hằng số `LATE_FEE_RATE` ở đầu `app.py`. | `app.py` |
| 2 | Hoàn thiện API `POST /api/rentals/{id}/handover`: kiểm tra quyền, trạng thái `booked`, xe `ready` và không bị kẹt ở phiếu `active` khác, lưu cọc thực thu + biên bản giao, ghi `audit_log` (`rental_handover`). | `app.py` |
| 3 | Hoàn thiện API `POST /api/rentals/{id}/return`: kiểm tra quyền, trạng thái `active`, kiểm tra ngày trả & `odo_in`, tự tính lại phí trả trễ/tổng quyết toán/thu thêm-hoàn cọc, xử lý tùy chọn `set_maintenance`, khóa sửa sau trả, ghi `audit_log` (`rental_return`). | `app.py` |
| 4 | Chuẩn hóa `GET /api/data` và bổ sung `GET /api/rentals/{id}`: trả đầy đủ trường giao/nhận/quyết toán; lọc theo `u.cid` và ẩn trường nhân viên với `customer`; chặn truy cập chéo trả `403`/`404`. | `app.py` |
| 5 | Cập nhật giao diện tab "Phiếu thuê": thanh tìm kiếm + bộ lọc trạng thái (gồm Quá hạn trả) + lọc khoảng ngày + đếm kết quả + trạng thái rỗng; modal Giao xe; modal Nhận trả có bảng tạm tính tự động; modal Xem chi tiết 4 khối. | `index.html`, `ui.js`, `style.css` |
| 6 | Xây dựng mẫu in `#print-area` theo 4 trạng thái phiếu và quy tắc CSS `@media print` (khổ A4/A5) cùng responsive cho điện thoại. | `index.html`, `ui.js`, `style.css` |
| 7 | Bổ sung đầy đủ các ca kiểm thử tự động (Mục 4) và chạy `python -m unittest -v`; thực hiện kiểm thử thủ công giao diện, điện thoại và in ấn. | `test_app.py` |
| 8 | Cập nhật tài liệu phân tích – thiết kế và hướng dẫn sử dụng (Mục 5). | `docs/*`, `README.md` |

## 4. Kế hoạch và kịch bản kiểm thử (Pha T)

### 4.1 Kiểm thử chức năng Giao xe (`HO`)

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| HO-01 | `staff` hoặc `admin` gọi `POST /api/rentals/{id}/handover` với phiếu `booked`, xe `ready`, dữ liệu hợp lệ | `200`; phiếu chuyển sang `active`; lưu `handover_at`, `handover_uid`, `deposit`, `odo_out`, `handover_note`; có dòng `rental_handover` trong `audit_log` |
| HO-02 | `staff` giao xe cho phiếu do `customerA` tự đặt (ban đầu `deposit = 0`) và nhập `deposit = 500000` | `200`; `rentals.deposit` cập nhật thành `500000` |
| HO-03 | `viewer` hoặc `customer` gọi `POST /api/rentals/{id}/handover` | `403`; trạng thái phiếu không đổi |
| HO-04 | Gọi giao xe cho phiếu không tồn tại (`id = 99999`) | `404` |
| HO-05 | Gọi giao xe cho phiếu đã ở trạng thái `active`, `returned` hoặc `cancelled` | `409`; trạng thái phiếu không đổi |
| HO-06 | Gọi giao xe khi xe đang ở trạng thái bảo trì/ngừng hoạt động, hoặc xe đang thuộc một phiếu `active` khác chưa trả | `409`; từ chối giao trùng xe |
| HO-07 | Gửi `deposit < 0` hoặc `odo_out < 0` hoặc `handover_note` quá 500 ký tự | `400`; dữ liệu không đổi |
| HO-08 | Gọi `POST /api/rentals/{id}/handover` thiếu hoặc sai header `X-CSRF` | `403` |

### 4.2 Kiểm thử chức năng Nhận trả và quyết toán (`RT`)

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| RT-01 | `staff` hoặc `admin` trả xe đúng hạn (`actual_end <= end`), không hư hỏng (`damage_fee = 0`), `deposit < base_amount` | `200`; phiếu chuyển `returned`; `late_days = 0`, `late_fee = 0`, `total_amount = base_amount`, `net_due = total_amount - deposit > 0`; ghi `rental_return` vào `audit_log` |
| RT-02 | Trả xe trễ 2 ngày (`actual_end = end + 2`), không hư hỏng | `200`; `late_days = 2`, `late_fee = 2 × daily_rate × LATE_FEE_RATE`, `total_amount` và `net_due` tính đúng theo máy chủ |
| RT-03 | Trả xe có tiền cọc lớn hơn tổng quyết toán (`deposit > total_amount`) | `200`; `net_due < 0` (thể hiện số tiền phải hoàn lại khách) |
| RT-04 | Trả xe có phụ phí hư hỏng `damage_fee = 200000` kèm `return_note` hợp lệ | `200`; `total_amount` cộng thêm `200000`, lưu `return_note` |
| RT-05 | Gửi `damage_fee > 0` nhưng `return_note` rỗng hoặc toàn khoảng trắng | `400`; yêu cầu nhập lý do phụ phí |
| RT-06 | Gửi `actual_end` trước ngày bắt đầu thuê, hoặc `odo_in < odo_out`, hoặc `damage_fee < 0` | `400` |
| RT-07 | Client cố tình gửi kèm `total_amount = 0` trong body `POST /api/rentals/{id}/return` | Máy chủ bỏ qua giá trị từ client, tự tính đúng `total_amount` và `net_due` |
| RT-08 | Gọi nhận trả cho phiếu đang `booked`, `cancelled` hoặc đã `returned` (gọi lại lần 2) | `409`; không ghi đè quyết toán đã chốt |
| RT-09 | `viewer` hoặc `customer` gọi `POST /api/rentals/{id}/return` | `403` |
| RT-10 | Trả xe với `set_maintenance = true` | `200`; phiếu chuyển `returned`, xe chuyển trạng thái bảo trì (và trả `warning` nếu xe còn phiếu `booked` sắp tới) |

### 4.3 Kiểm thử Xem, tra cứu và bảo mật dữ liệu (`VW`)

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| VW-01 | `admin`, `staff`, `viewer` gọi `GET /api/rentals/{id}` của bất kỳ phiếu hợp lệ nào | `200`; trả đầy đủ thông tin giao xe, nhận trả, quyết toán và `operator` |
| VW-02 | `customerA` gọi `GET /api/rentals/{id}` của phiếu thuộc `KH-001` | `200`; trả chi tiết phiếu nhưng **không có** `operator`, `handover_by`, `return_by` |
| VW-03 | `customerA` gọi `GET /api/rentals/{id}` của phiếu thuộc `KH-002` (truy cập chéo) | `403` (hoặc `404`); không lộ bất kỳ dữ liệu nào của khách khác |
| VW-04 | Chưa đăng nhập gọi `GET /api/rentals/{id}` | `401` |
| VW-05 | `customerA` gọi `GET /api/data` sau khi nhân viên đã giao và quyết toán một phiếu của `KH-001` | Thấy cập nhật trạng thái và số tiền quyết toán của phiếu đó, vẫn không thấy phiếu của khách khác và không có thông tin nhân viên nội bộ |

### 4.4 Kiểm thử giao diện, tra cứu, in ấn và đa thiết bị (thủ công — `UI` & `PR`)

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| UI-01 | Tra cứu theo mã phiếu, tên khách, tên xe (chữ hoa/thường) kết hợp lọc trạng thái và khoảng ngày | Danh sách lọc chính xác tức thì, hiển thị đúng số lượng kết quả; nút "Xóa bộ lọc" khôi phục toàn bộ |
| UI-02 | Tạo phiếu đang thuê có `end < today` và mở tab "Phiếu thuê" | Phiếu có nhãn cảnh báo quá hạn và xuất hiện khi lọc theo "Quá hạn trả" |
| UI-03 | Thay đổi ngày trả thực tế và phí hư hỏng trong modal Nhận trả xe | Bảng tạm tính tự cập nhật đúng phí trả trễ, tổng quyết toán và dòng "Thu thêm" / "Hoàn lại" |
| UI-04 | Kiểm tra hiển thị nút theo 4 vai trò (`admin`, `staff`, `viewer`, `customer`) | Chỉ `admin`/`staff` thấy nút "Giao xe" và "Nhận trả xe"; mọi vai trò thấy nút "Xem" và "In phiếu" trong phạm vi dữ liệu được phép |
| PR-01 | Bấm "In phiếu" cho lần lượt 4 trạng thái: `Đã đặt`, `Đang thuê`, `Đã trả`, `Đã hủy` | Bản xem trước in (`Print Preview` / xuất PDF) hiện đúng tiêu đề mẫu phiếu, đúng bảng kê quyết toán, có giờ in UTC+7, không dính menu/nút web, không bị cắt bảng hay phần chữ ký |
| PR-02 | Đăng nhập `customerA` và bấm "In phiếu" | In được phiếu của mình; không lộ tên nhân viên lập/giao/nhận nội bộ trên bản in |
| PR-03 | Mở ứng dụng trên màn hình điện thoại (chiều rộng ~375px) và thực hiện tra cứu, mở modal Giao/Nhận trả, xem chi tiết, xuất PDF in | Giao diện không vỡ bố cục, không tràn ngang ngoài ý muốn, các nút bấm dễ thao tác |

## 5. Tài liệu cần cập nhật khi hoàn thành

- `docs/use-cases.puml`: thể hiện đầy đủ các use case "Giao xe", "Nhận trả và quyết toán" (tác nhân `Nhân viên`, `Quản trị`), "Xem, tra cứu và in phiếu" (tác nhân `Quản trị`, `Nhân viên`, `Người xem`, `Khách hàng` — kèm ghi chú phạm vi dữ liệu của khách).
- `docs/classes.puml`: bổ sung các thuộc tính giao xe (`handover_at`, `handover_uid`, `odo_out`, `handover_note`) và quyết toán (`returned_at`, `return_uid`, `actual_end`, `odo_in`, `late_days`, `late_fee`, `damage_fee`, `total_amount`, `net_due`, `return_note`) vào lớp `Rental`, cùng quan hệ ghi `AuditLog`.
- `docs/NGHIEP-VU.md`: cập nhật đặc tả nghiệp vụ cho quy trình giao xe, công thức tính phí trả trễ & quyết toán (thu thêm / hoàn cọc), mẫu biểu in ấn theo 4 trạng thái và bảng ca kiểm thử ở Mục 4.
- `README.md`: cập nhật hướng dẫn sử dụng quy trình giao – nhận trả – quyết toán, hướng dẫn in phiếu / xuất PDF và kịch bản trình diễn kiểm thử.
