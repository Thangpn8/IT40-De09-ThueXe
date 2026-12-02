# Luồng Giao xe; Nhận trả và quyết toán; Xem, tra cứu và in phiếu

 Kế hoạch chi tiết và danh sách ca kiểm thử: `KE-HOACH-GIAO-XE-NHAN-TRA-TRA-CUU-IN-PHIEU.md`. Sơ đồ tuần tự: `luong-giao-tra-in-phieu.puml`.

## 1. Vai trò và quyền

| Chức năng | admin | staff | viewer | customer |
| --- | :-: | :-: | :-: | :-: |
| Giao xe (`POST /api/rentals/{id}/handover`) | ✓ | ✓ | | |
| Nhận trả và quyết toán (`POST /api/rentals/{id}/return`) | ✓ | ✓ | | |
| Xem và tra cứu danh sách phiếu thuê (`GET /api/data`) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (chỉ phiếu của mình) |
| Xem chi tiết một phiếu (`GET /api/rentals/{id}`) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (chỉ phiếu của mình, ẩn nhân viên) |
| In phiếu (theo trạng thái phiếu) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (chỉ phiếu của mình, ẩn nhân viên) |
| Xem nhật ký giao/nhận trả (`GET /api/audit`) | ✓ | | | |

Quy tắc chung: máy chủ là nơi quyết định quyền và tính toán tài chính. Giao diện chỉ ẩn nút và hiển thị tạm tính để thuận tiện thao tác, không thay thế kiểm tra ở máy chủ. Mọi thao tác ghi (`POST`) đều yêu cầu phiên hợp lệ (`users.active = 1`, `expiry > now`) và header `X-CSRF` khớp với phiên hiện tại.

## 2. Mô hình dữ liệu và trạng thái liên quan

```
rentals(
  id PK, code UNIQUE,
  cid -> customers.id,
  vid -> vehicles.id,
  uid -> users.id,                 -- người lập phiếu (nhân viên hoặc khách)
  start, end,                      -- ngày nhận/trả dự kiến (YYYY-MM-DD)
  daily_rate,                      -- đơn giá/ngày chốt tại thời điểm lập phiếu
  deposit DEFAULT 0,               -- tiền cọc (có thể cập nhật thực thu lúc giao xe)
  status IN ('booked','active','returned','cancelled'),

  -- Nhóm thông tin Giao xe
  handover_at NULL,                -- mốc thời gian giao thực tế (Unix/ISO)
  handover_uid -> users.id NULL,   -- nhân viên thực hiện giao xe
  odo_out NULL,                    -- số công-tơ-mét lúc giao (nếu có)
  handover_note DEFAULT '',        -- tình trạng xe, phụ kiện lúc giao

  -- Nhóm thông tin Nhận trả & Quyết toán
  returned_at NULL,                -- mốc thời gian nhận trả thực tế
  return_uid -> users.id NULL,     -- nhân viên thực hiện nhận trả
  actual_end NULL,                 -- ngày trả thực tế (YYYY-MM-DD)
  odo_in NULL,                     -- số công-tơ-mét lúc trả (nếu có)
  late_days DEFAULT 0,             -- số ngày trả trễ = max(0, actual_end - end)
  late_fee DEFAULT 0,              -- phí trả trễ máy chủ tính
  damage_fee DEFAULT 0,            -- phí hư hỏng / phụ phí phát sinh
  total_amount DEFAULT 0,          -- tổng quyết toán = base_amount + late_fee + damage_fee
  net_due DEFAULT 0,               -- chênh lệch = total_amount - deposit (>0 thu thêm, <0 hoàn cọc)
  return_note DEFAULT ''           -- tình trạng xe lúc trả, lý do phụ phí
)

vehicles(id PK, code UNIQUE, name, ..., state IN ('ready','maintenance','inactive'))
audit_log(id PK, ts, actor_uid, actor_name, action, target, detail)
   action mới: 'rental_handover' | 'rental_return'
```

### Vòng đời trạng thái phiếu thuê

| Trạng thái hiện tại | Thao tác hợp lệ | Trạng thái đích | Ghi chú |
| --- | --- | --- | --- |
| `booked` (Đã đặt) | Giao xe | `active` (Đang thuê) | Chỉ `admin`/`staff`; xe phải `ready` và không kẹt phiếu `active` khác |
| `booked` (Đã đặt) | Hủy phiếu | `cancelled` (Đã hủy) | Thuộc phân hệ khác; phiếu hủy không thể giao hoặc trả |
| `active` (Đang thuê) | Nhận trả & quyết toán | `returned` (Đã trả) | Chỉ `admin`/`staff`; chốt số tiền quyết toán bất biến |
| `returned` / `cancelled` | Không có thao tác ghi | Trạng thái kết thúc | Chỉ cho phép xem, tra cứu và in phiếu |

Hằng số cấu hình đặt đầu `app.py`: `LATE_FEE_RATE = 1.0` (hệ số tính phí mỗi ngày trả trễ so với đơn giá ngày; có thể chỉnh để kiểm thử hoặc theo quy định đơn vị), `MAX_NOTE_LEN = 500`.

## 3. Luồng giao xe (Handover)

1. Nhân viên (`staff`) hoặc quản trị viên (`admin`) mở tab **"Phiếu thuê"**, chọn một phiếu đang ở trạng thái **Đã đặt (`booked`)** và bấm **"Giao xe"** (trên dòng bảng hoặc trong hộp thoại chi tiết).
2. Giao diện mở modal xác nhận giao xe, hiển thị sẵn thông tin phiếu (mã phiếu, khách hàng, xe, lịch thuê dự kiến) và điền sẵn `deposit` hiện có của phiếu.
3. Nhân viên kiểm tra phương tiện thực tế, nhập/xác nhận:
   - Tiền cọc thực thu (`deposit`, đặc biệt quan trọng khi phiếu do khách tự đặt có `deposit = 0`).
   - Số công-tơ-mét lúc giao (`odo_out`, tùy chọn).
   - Ghi chú tình trạng xe và phụ kiện bàn giao (`handover_note`).
4. Giao diện gửi `POST /api/rentals/{id}/handover` kèm header `X-CSRF` và thân `{deposit, odo_out, handover_note}`.
5. Máy chủ kiểm tra phiên đăng nhập (`401` nếu hết hạn/không hợp lệ), kiểm tra CSRF và vai trò thuộc `('admin', 'staff')` (`403` nếu là `viewer` hoặc `customer`).
6. Máy chủ kiểm tra định dạng đầu vào: `deposit >= 0`, `odo_out` là số nguyên `>= 0` (nếu có), `handover_note` không vượt quá 500 ký tự. Sai thì trả `400`.
7. Trong một giao dịch ghi nguyên tử (`BEGIN IMMEDIATE`):
   - Tìm phiếu theo `id`. Không thấy thì rollback và trả `404`.
   - Kiểm tra `rental.status == 'booked'`. Nếu khác thì trả `409` ("Chỉ có thể giao xe cho phiếu đang ở trạng thái Đã đặt").
   - Kiểm tra phương tiện `vehicles.state == 'ready'` và không tồn tại phiếu nào khác có cùng `vid` đang ở trạng thái `active`. Vi phạm thì trả `409` kèm lý do cụ thể.
   - Cập nhật phiếu: `status = 'active'`, `handover_at = now`, `handover_uid = u.id`, `deposit`, `odo_out`, `handover_note`.
   - Ghi `audit_log` với `action = 'rental_handover'`, `target = rental.code`, `detail` chứa mã xe và số tiền cọc.
   - `COMMIT`.
8. Máy chủ trả `200` kèm bản ghi phiếu đã cập nhật.
9. Giao diện đóng modal, tải lại `/api/data`, hiện thông báo "Đã giao xe thành công" và mở chi tiết phiếu để nhân viên in **Phiếu giao phương tiện** cho khách ký xác nhận.

## 4. Luồng nhận trả và quyết toán (Return & Settlement)

1. Nhân viên (`staff`) hoặc quản trị viên (`admin`) chọn một phiếu đang ở trạng thái **Đang thuê (`active`)** và bấm **"Nhận trả xe"**.
2. Giao diện mở modal nhận trả, hiển thị thông tin phiếu (ngày dự kiến trả `end`, `odo_out`, tiền thuê cơ bản, tiền cọc `deposit`) và để sẵn `actual_end` là ngày hiện tại (UTC+7).
3. Khi nhân viên nhập/điều chỉnh `actual_end`, `odo_in`, `damage_fee`, `return_note` hoặc tích chọn **"Chuyển xe sang bảo trì sau khi trả"** (`set_maintenance`):
   - Giao diện tính tạm ngay số ngày trễ, phí trả trễ, tổng quyết toán và làm nổi bật số tiền **cần thu thêm** hoặc **cần hoàn lại khách**.
4. Nhân viên xác nhận, giao diện gửi `POST /api/rentals/{id}/return` kèm header `X-CSRF` và thân `{actual_end, odo_in, damage_fee, return_note, set_maintenance}`.
5. Máy chủ kiểm tra phiên (`401`), CSRF và vai trò thuộc `('admin', 'staff')` (`403` nếu không đủ quyền).
6. Máy chủ kiểm tra dữ liệu đầu vào (`400` nếu sai):
   - `actual_end` đúng định dạng `YYYY-MM-DD`, không nhỏ hơn `rental.start` (và không nhỏ hơn ngày giao thực tế).
   - Nếu cả `odo_out` và `odo_in` đều có giá trị: bắt buộc `odo_in >= odo_out`.
   - `damage_fee` là số nguyên `>= 0`; nếu `damage_fee > 0` thì bắt buộc `return_note` không rỗng.
   - `return_note` tối đa 500 ký tự.
7. Trong một giao dịch ghi nguyên tử (`BEGIN IMMEDIATE`):
   - Tìm phiếu theo `id` (`404` nếu không tồn tại).
   - Kiểm tra `rental.status == 'active'` (`409` nếu phiếu đang `booked`, `cancelled` hoặc đã `returned`).
   - Máy chủ tự tính toàn bộ số liệu quyết toán (bỏ qua mọi trường tổng tiền do client gửi):
     - `days` = số ngày thuê theo hợp đồng (`(end - start).days + 1` hoặc theo quy ước tính ngày thống nhất với hàm `book()`).
     - `base_amount` = `days × daily_rate`.
     - `late_days` = `max(0, (actual_end - end).days)`.
     - `late_fee` = `round(late_days × daily_rate × LATE_FEE_RATE)`.
     - `total_amount` = `base_amount + late_fee + damage_fee`.
     - `net_due` = `total_amount - deposit`.
   - Cập nhật phiếu sang `status = 'returned'` cùng đầy đủ các trường quyết toán (`returned_at`, `return_uid`, `actual_end`, `odo_in`, `late_days`, `late_fee`, `damage_fee`, `total_amount`, `net_due`, `return_note`).
   - Nếu `set_maintenance = true`: cập nhật `vehicles.state = 'maintenance'` cho xe của phiếu; đồng thời kiểm tra nếu xe còn phiếu `booked` trong tương lai thì gắn chuỗi cảnh báo `warning` vào phản hồi để nhân viên chủ động sắp xếp đổi xe.
   - Ghi `audit_log` với `action = 'rental_return'`, `target = rental.code`, `detail` gồm `total_amount`, `late_fee`, `damage_fee`, `net_due`.
   - `COMMIT`.
8. Máy chủ trả `200` kèm bản ghi phiếu đã quyết toán (và `warning` nếu có).
9. Giao diện đóng modal, tải lại `/api/data`, hiển thị thông báo quyết toán thành công (kèm cảnh báo bảo trì nếu có) và mở chi tiết phiếu để in **Phiếu nhận trả và quyết toán**.

## 5. Luồng xem và tra cứu phiếu thuê

### 5.1 Tải danh sách và lọc theo vai trò (`GET /api/data`)
1. Sau khi đăng nhập hoặc sau mỗi thao tác ghi, giao diện gọi `GET /api/data`.
2. Máy chủ trả danh sách `rentals` đã sắp xếp mới nhất trước và lọc theo vai trò:
   - `admin`, `staff`, `viewer`: toàn bộ phiếu, bao gồm `operator`, `handover_by`, `return_by`.
   - `customer`: chỉ các phiếu thỏa `r.cid = u.cid`, loại bỏ `operator`, `handover_by`, `return_by`.

### 5.2 Tra cứu và lọc tại giao diện
1. Người dùng nhập từ khóa vào ô tìm kiếm (khớp theo mã phiếu, tên/mã khách, tên/mã xe, ghi chú; không phân biệt hoa thường) và/hoặc chọn bộ lọc trạng thái (`Tất cả`, `Đã đặt`, `Đang thuê`, `Quá hạn trả`, `Đã trả`, `Đã hủy`) và khoảng ngày (`Từ ngày` – `Đến ngày`).
2. Giao diện lọc dữ liệu tức thì trên bộ dữ liệu đã được máy chủ cấp quyền, cập nhật bảng kết quả và dòng đếm "Hiển thị X / Y phiếu".
3. Phiếu đang `active` có `today > end` tự động hiển thị nhãn cảnh báo **"Quá hạn N ngày"**.
4. Nếu không có phiếu phù hợp, hiển thị thông báo rỗng kèm nút **"Xóa bộ lọc"**.

### 5.3 Xem chi tiết phiếu và chặn truy cập chéo (`GET /api/rentals/{id}`)
1. Người dùng bấm vào một phiếu hoặc nút **"Xem"**.
2. Giao diện gọi `GET /api/rentals/{id}` (hoặc kết hợp dữ liệu mới nhất từ máy chủ để đảm bảo tính đồng bộ khi nhiều nhân viên cùng thao tác).
3. Máy chủ kiểm tra phiên (`401`), tìm phiếu (`404`). Nếu người gọi là `customer` và `rental.cid != u.cid`, trả `403` (chặn truy cập chéo).
4. Máy chủ trả `200` với đầy đủ thông tin phiếu, lịch trình giao/nhận và bảng kê quyết toán (lược bỏ trường nhân viên nội bộ nếu là `customer`).
5. Giao diện mở modal chi tiết 4 khối và chỉ bật các nút thao tác phù hợp với vai trò + trạng thái hiện tại.

## 6. Luồng in phiếu và hiển thị đa thiết bị

1. Người dùng (mọi vai trò có quyền xem phiếu đó) bấm **"In phiếu"** từ dòng bảng danh sách hoặc từ modal chi tiết phiếu.
2. Giao diện lấy thông tin chi tiết mới nhất của phiếu (đảm bảo bản in khớp hoàn toàn với dữ liệu đã lưu trên máy chủ).
3. Giao diện chọn tiêu đề và bố cục mẫu in tương ứng với `rental.status`:
   - `booked`: **PHIẾU XÁC NHẬN ĐẶT THUÊ PHƯƠNG TIỆN**.
   - `active`: **PHIẾU GIAO PHƯƠNG TIỆN** (hiện thông tin giao xe, tiền cọc thực thu, 2 ô ký tên Bên giao – Bên thuê).
   - `returned`: **PHIẾU NHẬN TRẢ VÀ QUYẾT TOÁN** (hiện đầy đủ lịch giao/trả, bảng kê tài chính, số tiền thu thêm hoặc hoàn cọc, 2 ô ký tên Bên nhận – Bên thuê).
   - `cancelled`: **PHIẾU THUÊ PHƯƠNG TIỆN (ĐÃ HỦY)**.
4. Nếu người dùng là `customer`, giao diện lược bỏ thông tin tên đăng nhập nhân viên nội bộ khỏi mẫu in.
5. Giao diện điền mẫu in vào vùng `#print-area` (kèm thời gian in theo UTC+7) và gọi `window.print()`.
6. Trình duyệt áp dụng quy tắc CSS `@media print` trong `style.css`: ẩn toàn bộ thanh điều hướng, bộ lọc, nút bấm và hộp thoại web; chỉ in sạch sẽ `#print-area` theo khổ giấy A4/A5, giữ nguyên bảng và khung chữ ký không bị ngắt đôi.
7. Trên điện thoại và máy tính bảng, giao diện web tự co giãn theo breakpoint responsive (`<= 768px`), người dùng vẫn có thể bấm "In phiếu" để xuất PDF hoặc gửi tới máy in mạng.

## 7. Bảng tổng hợp API

| Phương thức, đường dẫn | Vai trò được gọi | Thành công | Lỗi chính |
| --- | --- | --- | --- |
| `POST /api/rentals/{id}/handover` | admin, staff | 200 | 400 (dữ liệu sai), 401, 403 (sai quyền/CSRF), 404, 409 (sai trạng thái phiếu hoặc xe đang bận/bảo trì) |
| `POST /api/rentals/{id}/return` | admin, staff | 200 | 400 (ngày/odo/phụ phí sai hoặc thiếu lý do), 401, 403, 404, 409 (không ở trạng thái đang thuê) |
| `GET /api/data` | Mọi vai trò (đã lọc theo vai trò) | 200 | 401 |
| `GET /api/rentals/{id}` | Mọi vai trò (`customer` chỉ phiếu của mình) | 200 | 401, 403 (truy cập chéo), 404 |
| `GET /api/audit` | admin | 200 | 401, 403 |

## 8. Di chuyển CSDL và dữ liệu mẫu

1. Tiếp nối cơ chế `PRAGMA user_version` trong `app.py` để nâng cấp an toàn cho tệp `velogo.sqlite3` đã có.
2. Trong bước di chuyển, kiểm tra danh sách cột hiện có của bảng `rentals` (`PRAGMA table_info(rentals)`) và bổ sung các cột còn thiếu (`handover_at`, `handover_uid`, `odo_out`, `handover_note`, `returned_at`, `return_uid`, `actual_end`, `odo_in`, `late_days`, `late_fee`, `damage_fee`, `total_amount`, `net_due`, `return_note`) với giá trị mặc định an toàn (`NULL` hoặc `0` / `''`).
3. Đối với các phiếu đã có trạng thái `returned` trong dữ liệu cũ (nếu có), tự động điền giá trị quyết toán cơ bản (`total_amount`, `net_due`) để màn hình xem chi tiết và in phiếu không bị trống số liệu.
4. Dữ liệu demo (`--demo`) nên có sẵn đủ 4 trạng thái phiếu (`booked`, `active` — gồm 1 phiếu quá hạn trả, `returned` đã quyết toán và `cancelled`) để phục vụ kiểm thử nhanh cả 3 chức năng.

## 9. Tiêu chí hoàn thành

- Toàn bộ ca kiểm thử tự động nhóm `HO`, `RT`, `VW` trong `KE-HOACH-GIAO-XE-NHAN-TRA-TRA-CUU-IN-PHIEU.md` đều đạt khi chạy `python -m unittest -v`.
- Không thể giao trùng một xe đang ở phiếu `active`, không thể giao/trả sai trạng thái phiếu, và không thể sửa quyết toán sau khi phiếu đã `returned`.
- Máy chủ luôn tự tính lại phí trả trễ, tổng quyết toán và chênh lệch thu thêm/hoàn cọc; bắt buộc có ghi chú khi thu phí hư hỏng.
- `customerA` xem, tra cứu và in được phiếu của `KH-001` (không lộ thông tin nhân viên nội bộ) và bị chặn `403` khi gọi trực tiếp phiếu của khách khác.
- Bản in phiếu sạch, đúng mẫu cho cả 4 trạng thái, hiển thị tốt khi in giấy/xuất PDF trên máy tính và điện thoại.
- Mọi thao tác giao xe và nhận trả đều xuất hiện trong `audit_log` để quản trị viên đối soát.
