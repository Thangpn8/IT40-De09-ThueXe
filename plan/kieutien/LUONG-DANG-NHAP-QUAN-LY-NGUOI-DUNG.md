# Luồng Đăng nhập và Quản lý người dùng (sau khi áp dụng yêu cầu chỉnh sửa)

Tài liệu mô tả hành vi đích để đội dev thực thi. Kế hoạch và danh sách yêu cầu: [KE-HOACH-DANG-NHAP-QUAN-LY-NGUOI-DUNG.md](KE-HOACH-DANG-NHAP-QUAN-LY-NGUOI-DUNG.md). Sơ đồ tuần tự: [luong-dang-nhap.puml](luong-dang-nhap.puml).

## 1. Vai trò và quyền

| Chức năng | admin | staff | viewer | customer |
| --- | :-: | :-: | :-: | :-: |
| Đăng nhập, đăng xuất, đổi mật khẩu của mình, đăng xuất mọi thiết bị | ✓ | ✓ | ✓ | ✓ |
| Tự đăng ký tài khoản (khi chưa đăng nhập) | | | | ✓ (tạo mới vai trò customer) |
| Menu "Tổng quan" | ✓ | ✓ | ✓ | |
| Menu "Phiếu thuê" | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (chỉ phiếu của mình) |
| Menu "Khách hàng" | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (toàn bộ) | ✓ (chỉ hồ sơ của mình) |
| Menu "Đội xe" | ✓ | ✓ | ✓ | |
| Menu "Quản lý người dùng" (gồm Nhật ký) | ✓ | | | |
| Tạo phiếu thuê | ✓ (cho mọi khách) | ✓ (cho mọi khách) | | ✓ (chỉ cho mình) |
| Giao xe, nhận trả xe, hủy phiếu | ✓ | ✓ | | |
| Thêm, sửa khách | ✓ | ✓ | | |
| Thêm, sửa xe | ✓ | ✓ | | |
| Xem và in phiếu | ✓ | ✓ | ✓ | ✓ (phiếu của mình) |

Tài khoản demo sau khi áp dụng:

| Tài khoản | Mật khẩu | Vai trò | Khách liên kết |
| --- | --- | --- | --- |
| admin | admin123 | admin | — |
| staff | staff123 | staff | — |
| viewer | view123 | viewer | — |
| customerA | customerA123 | customer | KH-001 |

Quy tắc chung: máy chủ là nơi quyết định quyền. Giao diện ẩn nút và menu chỉ để dễ dùng, không thay cho kiểm tra ở máy chủ. Quyền ghi chia hai nhóm: nhóm quản lý (`admin`, `staff`) và nhóm tạo phiếu (`admin`, `staff`, `customer`).

## 2. Mô hình dữ liệu liên quan

```
users(id, username UNIQUE, salt, digest,
      role IN ('admin','staff','viewer','customer'),
      cid  -> customers.id  (bắt buộc nếu role='customer', NULL nếu khác; UNIQUE khi khác NULL),
      active DEFAULT 1)
sessions(token PK, uid -> users.id, csrf, expiry)
audit_log(id, ts, actor_uid NULL, actor_name, action, target, detail)
login_attempts(key PK, fails, window_start, locked_until)
   key: 'u:<tên viết thường>' | 'ip:<địa chỉ>' | 'reg:<địa chỉ>'
```

Ràng buộc: mỗi khách tối đa một tài khoản. Không xóa người dùng, chỉ đặt `active=0`.

Hằng số cấu hình đặt đầu `app.py`: `MAX_FAILS=5`, `FAIL_WINDOW=15 phút`, `LOCK_TIME=5 phút`, `MAX_FAILS_IP=20`, `MAX_REGISTER_PER_HOUR=5`, `MAX_BOOKED_PER_CUSTOMER=3`.

## 3. Luồng đăng nhập

1. Người dùng nhập tên đăng nhập và mật khẩu, giao diện gọi `POST /api/login`.
2. Máy chủ kiểm tra định dạng dữ liệu (tên 1–40 ký tự, mật khẩu 1–200 ký tự). Sai thì trả 400.
3. **Kiểm tra giới hạn:** đọc `login_attempts` của khóa `u:<tên>` và `ip:<địa chỉ>`. Nếu một trong hai đang khóa (`locked_until > now`) hoặc IP vượt `MAX_FAILS_IP`: trả 429 "Đăng nhập sai quá nhiều lần, vui lòng thử lại sau N phút" kèm `Retry-After`. Bước này chạy trước khi kiểm tra mật khẩu, nên nhập đúng mật khẩu trong lúc bị khóa vẫn bị từ chối.
4. Máy chủ tìm người dùng theo tên. Luôn tính băm mật khẩu, kể cả khi không có người dùng (dùng salt giả), để thời gian phản hồi không lộ việc tài khoản có tồn tại.
5. Nếu không có người dùng hoặc băm không khớp: tăng bộ đếm của `u:<tên>` và `ip:<địa chỉ>`, ghi `login_fail`, trả 401 "Sai tài khoản hoặc mật khẩu". Nếu lần sai này làm bộ đếm của tên đạt `MAX_FAILS`: đặt `locked_until = now + LOCK_TIME` và ghi thêm `login_locked`.
6. Nếu mật khẩu đúng nhưng `active=0`: trả 403 "Tài khoản đã bị khóa, vui lòng liên hệ quản trị viên". Không tạo phiên, ghi `login_fail` kèm ghi chú tài khoản bị khóa. Thông báo này chỉ xuất hiện sau khi mật khẩu đúng nên không giúp kẻ dò mật khẩu.
7. Nếu hợp lệ: xóa bộ đếm `u:<tên>`, xóa phiên cũ của cookie hiện tại và các phiên hết hạn, tạo phiên mới (8 giờ) cùng token CSRF, đặt cookie `velogo` (HttpOnly, SameSite=Strict). Ghi `login_ok`.
8. Phản hồi 200: `{username, role, cid, csrf, expires_at}`.
9. Giao diện lưu thông tin người dùng, tải `/api/data`, dựng menu theo vai trò:
   - `customer`: mở tab "Phiếu thuê".
   - Các vai trò khác: mở tab "Tổng quan".
10. Mỗi yêu cầu sau đó: máy chủ tra phiên theo cookie với điều kiện `expiry > now` và `users.active = 1`. Không hợp lệ thì trả 401. Yêu cầu ghi phải có header `X-CSRF` khớp, nếu không trả 403.

Khi tải lại trang, giao diện gọi `GET /api/me`. Hợp lệ thì vào thẳng ứng dụng, 401 thì hiện màn hình đăng nhập.

## 4. Luồng khách tự đăng ký

1. Ở màn hình đăng nhập, khách chọn "Đăng ký tài khoản khách hàng" và nhập tên đăng nhập, mật khẩu, nhập lại mật khẩu, tên hiển thị, loại khách. Giao diện kiểm tra hai ô mật khẩu khớp nhau trước khi gửi.
2. `POST /api/register` với `{username, password, name, kind}`. Không cần phiên và CSRF.
3. Máy chủ kiểm tra giới hạn theo IP: khóa `reg:<địa chỉ>`, tối đa `MAX_REGISTER_PER_HOUR` lượt mỗi giờ. Vượt thì 429.
4. Kiểm tra dữ liệu: tên đăng nhập 3–40 ký tự gồm chữ, số, `_`, `.`; mật khẩu 6–200 ký tự; tên hiển thị 1–80 ký tự; loại khách thuộc `group`, `company`, `other`. Sai thì 400. Mọi trường `role`, `cid` do client gửi đều bị bỏ qua.
5. Trong một giao dịch ghi:
   - Tạo hồ sơ mới trong `customers` với mã `KH-` cộng số tiếp theo (ví dụ `KH-006`).
   - Tạo `users` với vai trò `customer`, `cid` trỏ đến hồ sơ vừa tạo, `active=1`.
   - Tên đăng nhập trùng thì hủy toàn bộ giao dịch và trả 409, không để lại hồ sơ khách thừa.
6. Ghi nhật ký `register`, trả 201.
7. Giao diện đưa về màn hình đăng nhập kèm thông báo "Đăng ký thành công, vui lòng đăng nhập". Người dùng đăng nhập theo luồng mục 3.

Người tự đăng ký **không thể** liên kết vào hồ sơ khách có sẵn. Việc gán một hồ sơ có sẵn cho một tài khoản chỉ do admin làm khi tạo người dùng (mục 6.2).

## 5. Luồng hiển thị dữ liệu theo vai trò (`GET /api/data`)

| Vai trò | `customers` | `rentals` | `vehicles` |
| --- | --- | --- | --- |
| admin, staff, viewer | Tất cả | Tất cả, có `operator` | Tất cả |
| customer | Chỉ bản ghi có `id = u.cid` | Chỉ phiếu có `cid = u.cid`, không có `operator` | Chỉ xe có `state = 'ready'` (để chọn khi tạo phiếu) |

Màn hình của `customer`:
- "Phiếu thuê": danh sách phiếu của mình, xem chi tiết và in. Có nút "+ Tạo phiếu". Không có nút "Giao xe", "Nhận trả xe", "Hủy phiếu".
- "Khách hàng": thẻ "Thông tin của tôi", không có nút thêm hoặc sửa.
- Không có tab "Tổng quan" và "Đội xe".

## 6. Luồng quản lý người dùng (chỉ admin)

Mọi API dưới đây trả 403 nếu người gọi không phải admin.

### 6.1 Xem danh sách
`GET /api/users` trả: `id, username, role, cid, customer_code, customer_name, active`. Không bao giờ trả `salt` hoặc `digest`.

### 6.2 Tạo người dùng
1. Admin bấm "+ Thêm người dùng", nhập tên đăng nhập, mật khẩu, vai trò.
2. Nếu vai trò là `customer`: bắt buộc chọn khách. Danh sách chọn chỉ gồm khách chưa có tài khoản.
3. `POST /api/users` với `{username, password, role, cid}`.
4. Máy chủ kiểm tra:
   - Tên đăng nhập 3–40 ký tự, chỉ chữ, số, `_`, `.`. Trùng thì 409.
   - Mật khẩu 6–200 ký tự.
   - `customer` phải có `cid` tồn tại (400 nếu thiếu). Khách đã có tài khoản thì 409. Vai trò khác `customer` thì `cid` phải rỗng.
5. Ghi người dùng với `active=1`, ghi nhật ký `user_create`. Phản hồi 201 với `{id}`.

### 6.3 Đổi vai trò
1. `POST /api/users/{id}` với `{role}`.
2. Chỉ chấp nhận khi tài khoản đích đang là `staff` hoặc `admin`, và vai trò mới là `staff` hoặc `admin`:
   - Đích là `customer` hoặc `viewer`: trả 409 (không được đổi vai trò).
   - Vai trò mới ngoài `staff` và `admin`: trả 400.
3. Không cho admin tự hạ quyền của chính mình, và không cho hạ admin hoạt động cuối cùng. Trả 409.
4. Khách liên kết (`cid`) không bao giờ được đổi sau khi tạo. Mọi trường `cid` trong yêu cầu đổi vai trò bị từ chối.
5. Thành công: xóa mọi phiên của tài khoản đó để nạp lại quyền, ghi `user_update`.

### 6.4 Khóa và mở khóa
1. `POST /api/users/{id}` với `{active: 0}` hoặc `{active: 1}`.
2. Chặn: admin tự khóa mình, hoặc khóa admin hoạt động cuối cùng. Trả 409.
3. Khi khóa: xóa mọi phiên của tài khoản. Ghi `user_lock` hoặc `user_unlock`.
4. Người dùng bị khóa khi đăng nhập đúng mật khẩu sẽ thấy "Tài khoản đã bị khóa, vui lòng liên hệ quản trị viên" (mục 3, bước 6).

### 6.5 Đặt lại mật khẩu
1. `POST /api/users/{id}/password` với `{password}` (6–200 ký tự).
2. Cập nhật salt và băm mới, xóa mọi phiên của tài khoản đó, xóa bộ đếm sai và khóa tạm của tên đó (`u:<tên>`). Ghi `password_reset`.
3. Admin tự thông báo mật khẩu mới cho người dùng ngoài hệ thống. Phản hồi không trả lại mật khẩu.

### 6.6 Xem nhật ký
`GET /api/audit?limit=100` trả các bản ghi mới nhất trước. Giao diện hiển thị thời gian theo UTC+7, đặt trong mục con "Nhật ký" của tab "Quản lý người dùng". Chỉ đọc, chỉ admin thấy.

## 7. Luồng tạo phiếu thuê của khách

1. Khách ở tab "Phiếu thuê" bấm "+ Tạo phiếu". Biểu mẫu chỉ có: xe (trong danh sách xe `ready`), ngày nhận, ngày trả, và phần tạm tính tiền. Không có ô chọn khách và không có ô tiền cọc.
2. `POST /api/rentals` với `{vid, start, end}`.
3. Máy chủ thấy vai trò `customer` thì:
   - Bỏ qua mọi `cid` trong nội dung, dùng `u.cid`.
   - Đặt `deposit = 0`.
   - Đếm phiếu "Đã đặt" của khách. Nếu đã đủ `MAX_BOOKED_PER_CUSTOMER` thì trả 409 "Bạn đã có quá nhiều phiếu chưa giao".
4. Áp dụng các kiểm tra sẵn có của `book()`: ngày nhận không ở quá khứ, thuê 1–365 ngày, xe `ready`, không trùng lịch, xe không quá hạn trả. Lỗi trả 400 hoặc 409 như với nhân viên.
5. Thành công: tạo phiếu `booked`, `rentals.uid` là tài khoản khách, trả 201. Giao diện mở chi tiết phiếu.
6. Giao xe, nhận trả và hủy phiếu vẫn do nhân viên hoặc admin xử lý. Nhân viên thấy tên đăng nhập của khách ở cột "Người lập".

## 8. Luồng thêm và sửa xe của nhân viên

- `staff` và `admin` thấy nút "+ Thêm xe" và "Sửa" ở tab "Đội xe". `viewer` không thấy.
- `POST /api/vehicles` (thêm) và `POST /api/vehicles/{id}` (sửa): máy chủ cho phép `admin` và `staff`, từ chối vai trò khác với 403.
- Quy tắc của `save` giữ nguyên: mã xe duy nhất, không chuyển xe sang bảo trì hoặc ngừng khi còn phiếu đặt hoặc đang thuê.

## 9. Luồng của người dùng thường (mọi vai trò)

### 9.1 Tự đổi mật khẩu
1. Bấm "Đổi mật khẩu" ở thanh trên, nhập mật khẩu hiện tại, mật khẩu mới, nhập lại mật khẩu mới. Giao diện kiểm tra hai ô mật khẩu mới khớp nhau trước khi gửi.
2. `POST /api/me/password` với `{old, new}`.
3. Máy chủ: mật khẩu hiện tại sai thì 401. Mật khẩu mới ngoài 6–200 ký tự hoặc trùng mật khẩu cũ thì 400.
4. Thành công: cập nhật băm, xóa mọi phiên khác của tài khoản (giữ phiên hiện tại), ghi `password_change`.

### 9.2 Đăng xuất
- `POST /api/logout`: xóa phiên hiện tại, xóa cookie, ghi `logout`.
- `POST /api/logout-all`: xóa mọi phiên của tài khoản, kể cả phiên hiện tại, ghi `logout_all`. Giao diện quay về màn hình đăng nhập.

### 9.3 Phiên hết hạn
- Thanh trên hiển thị thời gian còn lại tính từ `expires_at`.
- Khi một yêu cầu nhận 401 trong lúc đang đăng nhập (phiên hết hạn, bị đăng xuất từ nơi khác, bị khóa, bị đổi quyền): giao diện đóng hộp thoại, quay về màn hình đăng nhập và hiển thị "Phiên đã hết hạn hoặc bị đăng xuất, vui lòng đăng nhập lại".

## 10. Bảng tổng hợp API

| Phương thức, đường dẫn | Vai trò được gọi | Thành công | Lỗi chính |
| --- | --- | --- | --- |
| `POST /api/login` | Chưa đăng nhập | 200 | 400, 401, 403 (tài khoản khóa), 429 |
| `POST /api/register` | Chưa đăng nhập | 201 | 400, 409, 429 |
| `GET /api/me` | Mọi vai trò | 200 | 401 |
| `POST /api/logout` | Mọi vai trò | 200 | 401, 403 |
| `POST /api/logout-all` | Mọi vai trò | 200 | 401, 403 |
| `POST /api/me/password` | Mọi vai trò | 200 | 400, 401, 403 |
| `GET /api/data` | Mọi vai trò (đã lọc theo vai trò) | 200 | 401 |
| `POST /api/rentals` | admin, staff, customer | 201 | 400, 403, 409 |
| `POST /api/rentals/{id}/handover`, `/return`, `/cancel` | admin, staff | 200 | 403, 404, 409 |
| `POST /api/vehicles`, `/api/vehicles/{id}` | admin, staff | 201, 200 | 400, 403, 404, 409 |
| `POST /api/customers`, `/api/customers/{id}` | admin, staff | 201, 200 | 400, 403, 404, 409 |
| `GET /api/users` | admin | 200 | 401, 403 |
| `POST /api/users` | admin | 201 | 400, 403, 409 |
| `POST /api/users/{id}` | admin | 200 | 400, 403, 404, 409 |
| `POST /api/users/{id}/password` | admin | 200 | 400, 403, 404 |
| `GET /api/audit` | admin | 200 | 401, 403 |

## 11. Di chuyển CSDL và dữ liệu mẫu

1. Dùng `PRAGMA user_version` để biết CSDL đã di chuyển chưa.
2. Với CSDL cũ: mở kết nối riêng với `PRAGMA foreign_keys=OFF`, bắt đầu một giao dịch, tạo `users_new` theo lược đồ mới, chép dữ liệu cũ giữ nguyên `id` (`cid=NULL`, `active=1`), xóa `users` cũ, đổi tên `users_new` thành `users`, tạo chỉ mục duy nhất trên `cid`, tạo `audit_log` và `login_attempts`, chạy `PRAGMA foreign_key_check`, rồi commit và đặt `user_version`.
3. Khi chạy với `--demo`: nếu chưa có `customerA` và có khách `KH-001` thì thêm `customerA` liên kết `KH-001`. Không xóa dữ liệu hiện có.
4. `reset_password.py` được bổ sung `customerA` vào danh sách tài khoản demo.

## 12. Tiêu chí hoàn thành

- Mọi ca kiểm thử trong mục 4 của kế hoạch đều đạt, và `python -m unittest -v` chạy xanh.
- Đăng nhập `customerA` chỉ thấy phiếu và hồ sơ của `KH-001`, tạo được phiếu cho chính mình, và không thao tác được giao, trả, hủy. Gọi trực tiếp `/api/data` cũng không lộ dữ liệu khách khác.
- Khách tự đăng ký được, tạo phiếu được, nhưng không thể đăng ký vai trò khác `customer` hay chiếm hồ sơ khách có sẵn.
- Sai mật khẩu 5 lần thì bị khóa tạm kể cả khi nhập đúng ngay sau đó. Tài khoản bị khóa nhập đúng mật khẩu thì thấy thông báo "Tài khoản đã bị khóa".
- Nhân viên thêm và sửa được xe.
- Admin tạo người dùng, đổi vai trò giữa `staff` và `admin`, khóa và đặt lại mật khẩu từ giao diện, và mọi thao tác xuất hiện trong nhật ký.
- Một CSDL demo cũ vẫn chạy được sau khi di chuyển, không mất xe, khách và phiếu.
