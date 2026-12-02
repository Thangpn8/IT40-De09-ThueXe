# Kế hoạch hoàn thiện: Đăng nhập và Quản lý người dùng

Tài liệu này là kế hoạch, chưa chứa mã. Nội dung dựa trên mã nguồn hiện tại: `app.py`, `ui.js`, `index.html`, `reset_password.py`, `test_app.py` và `docs/NGHIEP-VU.md` (yêu cầu R01).

Luồng xử lý chi tiết sau khi áp dụng các yêu cầu nằm ở [LUONG-DANG-NHAP-QUAN-LY-NGUOI-DUNG.md](LUONG-DANG-NHAP-QUAN-LY-NGUOI-DUNG.md) và [luong-dang-nhap.puml](luong-dang-nhap.puml).

## 1. Hiện trạng

| Hạng mục | Hiện trạng | Vị trí |
| --- | --- | --- |
| Đăng nhập | Có. Mật khẩu băm PBKDF2-SHA256 (600.000 vòng) kèm salt. Phiên 8 giờ lưu trong bảng `sessions`, cookie HttpOnly + SameSite=Strict, có token CSRF cho các thao tác ghi. | `app.py` route `/api/login` |
| Vai trò | 3 vai trò cố định `admin`, `staff`, `viewer`, ràng buộc bằng `CHECK` trong bảng `users`. | `app.py` SCHEMA |
| Tài khoản demo | `admin/admin123`, `staff/staff123`, `viewer/view123`, tạo khi chạy `--demo`. | `app.py` `DEMO`, `reset_password.py` |
| Quản lý người dùng | **Chưa có**: không có API, không có giao diện. Đổi mật khẩu chỉ bằng dòng lệnh `reset_password.py`. | README mục "Giới hạn" |
| Phân quyền dữ liệu | Mọi tài khoản đã đăng nhập đều nhận toàn bộ khách, phiếu và xe qua `/api/data`. Chỉ chặn ghi theo vai trò. | `app.py` `all_data` |
| Liên kết user và khách | **Không có**. Bảng `users` và `customers` độc lập. Cột `rentals.uid` là nhân viên lập phiếu, không phải khách thuê. | `app.py` SCHEMA |
| Giới hạn đăng nhập sai | **Chưa có**, có thể dò mật khẩu không giới hạn. | `app.py` `/api/login` |
| Quyền thêm, sửa xe | Chỉ `admin`. | `app.py` route `vehicles` |

## 2. Yêu cầu

### Yêu cầu 1. Thêm mục menu "Quản lý người dùng" và tính năng tương ứng

**Giao diện**
- Thêm nút `data-tab="users"` vào `<nav>` ở `index.html`. Chỉ hiện với `admin`. Với vai trò khác thì ẩn mục menu, và `render()` không cho vào tab này.
- Màn hình danh sách người dùng gồm: tên đăng nhập, vai trò, khách liên kết (với `customer`), trạng thái (hoạt động hoặc bị khóa), thao tác.
- Các thao tác: thêm người dùng, đổi vai trò (chỉ áp dụng cho nhân viên và quản trị, xem quy tắc bên dưới), đặt lại mật khẩu, khóa hoặc mở khóa. Không có thao tác xóa (xem Yêu cầu 5).
- Tái dùng các hàm sẵn có: `form()`, `input()`, `select()`, `table()`, `openModal()`, `toast()`.

**API (`app.py`)**

| Phương thức và đường dẫn | Mục đích |
| --- | --- |
| `GET /api/users` | Danh sách người dùng (không trả `salt`, `digest`) |
| `POST /api/users` | Tạo người dùng |
| `POST /api/users/{id}` | Đổi vai trò, khóa hoặc mở khóa |
| `POST /api/users/{id}/password` | Đặt lại mật khẩu (admin) |

**Quy tắc nghiệp vụ**
- Chỉ `admin` được gọi các API trên. Máy chủ kiểm tra quyền, giống cách `vehicles` đang làm.
- Tên đăng nhập: duy nhất, 3–40 ký tự, chỉ gồm chữ, số, `_`, `.`. Mật khẩu 6–200 ký tự, cùng quy tắc với `reset_password.py`.
- **Đổi vai trò:**
  - Chỉ đổi được vai trò của tài khoản đang là `staff` hoặc `admin`, và chỉ đổi giữa hai vai trò đó (nâng `staff` lên `admin`, hoặc hạ `admin` xuống `staff`).
  - Tài khoản `customer` không được đổi vai trò và không được đổi khách liên kết. Khách liên kết chỉ được gán khi tạo tài khoản.
  - Tài khoản `viewer` cũng không được đổi vai trò (quy tắc ở trên chỉ nêu `staff` và `admin`; cần xác nhận lại nếu muốn nâng `viewer`).
  - Không cho admin tự hạ quyền của chính mình. Luôn còn ít nhất một admin hoạt động.
  - Sau khi đổi vai trò, xóa các phiên của tài khoản đó để giao diện và quyền được nạp lại.
- Admin tạo được tài khoản ở mọi vai trò. Khách hàng cũng có thể tự đăng ký (Yêu cầu 10).
- Đặt lại mật khẩu hoặc khóa tài khoản thì xóa các phiên của tài khoản đó (`DELETE FROM sessions WHERE uid=?`), như `reset_password.py` đang làm.
- Mật khẩu chỉ ghi dưới dạng băm, không bao giờ trả về qua API.

### Yêu cầu 2. Thêm vai trò `customer` và tài khoản `customerA`

**Dữ liệu**
- Mở rộng ràng buộc vai trò thành `('admin','staff','viewer','customer')`.
- Thêm cột `users.cid INTEGER REFERENCES customers(id)`. Với `customer` thì bắt buộc có giá trị, với các vai trò khác thì để `NULL`. Đây là liên kết cần thiết để làm Yêu cầu 3.
- **Mỗi khách chỉ có một tài khoản:** tạo chỉ mục duy nhất `CREATE UNIQUE INDEX ... ON users(cid) WHERE cid IS NOT NULL`. Khi tạo mà khách đã có tài khoản thì trả 409.
- **Chú ý di chuyển CSDL:** SQLite không sửa được `CHECK` bằng `ALTER TABLE`, và `CREATE TABLE IF NOT EXISTS` sẽ không áp dụng lược đồ mới cho file `velogo.sqlite3` đã có. Cần một bước di chuyển: đổi tên bảng cũ, tạo bảng mới, chép dữ liệu, xóa bảng cũ, thực hiện trong một giao dịch và giữ nguyên `id` để `rentals.uid` và `sessions.uid` không hỏng. Nếu bỏ qua bước này thì chỉ chạy được trên CSDL mới.

**Dữ liệu mẫu**
- Thêm người dùng `customerA` / `customerA123`, vai trò `customer`, liên kết khách `KH-001` (Nhóm demo A).
- Cập nhật ở 3 nơi để đồng bộ: `DEMO` trong `app.py`, `DEMO_PASSWORDS` và `choices` trong `reset_password.py`, bảng tài khoản trong `README.md`.
- Với CSDL demo đã có: khi khởi động với `--demo`, nếu chưa có `customerA` và có khách `KH-001` thì tự thêm tài khoản, không xóa dữ liệu cũ.

**Quyền của `customer`**
- Được xem phiếu của mình, in phiếu của mình và **tạo phiếu thuê cho chính mình** (Yêu cầu 11).
- Không được giao xe, nhận trả xe, hủy phiếu, thêm hoặc sửa khách, thêm hoặc sửa xe. Các thao tác này chỉ dành cho `admin` và `staff`.
- Không thấy cột "Người lập" (tên nhân viên nội bộ).
- Máy chủ cần tách quyền ghi thành hai nhóm thay cho kiểm tra `u['role']=='viewer'` hiện tại: nhóm xử lý phiếu và quản lý danh mục (`admin`, `staff`) và nhóm tạo phiếu (`admin`, `staff`, `customer`).
- Hàm `writer()` trong `ui.js` đang là `role!=='viewer'`, cần tách tương ứng để `customer` chỉ thấy nút "+ Tạo phiếu", không thấy "Thêm khách", "Sửa", "Giao xe", "Nhận trả xe", "Hủy phiếu".
- Thêm nhãn `customer: 'Khách hàng'` vào bảng `role` ở `ui.js`.

### Yêu cầu 3. Khách chỉ thấy thông tin của chính mình ở Phiếu thuê và Khách hàng

**Lọc ở máy chủ (bắt buộc)**
- Sửa `all_data(c)` để nhận thêm thông tin người dùng. Với `customer`:
  - `customers`: chỉ trả bản ghi có `id = u.cid`.
  - `rentals`: thêm điều kiện `WHERE r.cid = u.cid`, và bỏ trường `operator`.
  - `vehicles`: chỉ trả các xe đang `ready`, đủ để khách chọn xe khi tạo phiếu (Yêu cầu 11). Xe bảo trì hoặc ngừng hoạt động không trả ra. Tên và mã xe của từng phiếu vẫn có trong `rentals`.
- Chỉ lọc ở giao diện thì chưa đủ, vì người dùng có thể gọi `/api/data` trực tiếp và thấy dữ liệu của khách khác.
- Chặn truy cập chéo ở mọi API theo mã phiếu hoặc mã khách, trả 403 hoặc 404 nếu không thuộc về khách đó.

**Giao diện**
- Menu của `customer` chỉ có "Phiếu thuê" và "Khách hàng". Ẩn "Tổng quan" và "Đội xe".
- Tab "Phiếu thuê" và "Khách hàng" hiện đúng dữ liệu đã lọc từ máy chủ.
- Màn hình Khách hàng của `customer` chỉ có một dòng, hiển thị dạng thẻ "Thông tin của tôi" thay cho bảng tìm kiếm, không có nút thêm hoặc sửa.
- Sau đăng nhập, `openApp()` chuyển `customer` về tab "Phiếu thuê" thay vì `overview`.

### Yêu cầu 4. Người dùng tự đổi mật khẩu

**Giao diện**
- Thêm nút "Đổi mật khẩu" cạnh nút "Đăng xuất" ở thanh trên (`.account`), cho mọi vai trò.
- Biểu mẫu gồm: mật khẩu hiện tại, mật khẩu mới, nhập lại mật khẩu mới. Dùng `form()` sẵn có.

**API**
- `POST /api/me/password` với `{old, new}`.

**Quy tắc nghiệp vụ**
- Kiểm tra mật khẩu hiện tại đúng (dùng `hmac.compare_digest`). Sai thì trả 401 với thông báo "Mật khẩu hiện tại không đúng".
- Mật khẩu mới dài 6–200 ký tự và khác mật khẩu cũ.
- Sau khi đổi: xóa mọi phiên khác của tài khoản đó, giữ phiên hiện tại.
- Ghi nhật ký (Yêu cầu 6).

### Yêu cầu 5. Khóa và mở khóa tài khoản

- Thêm cột `users.active INTEGER NOT NULL DEFAULT 1`.
- Tài khoản khóa (`active=0`) không đăng nhập được. Khi người dùng nhập **đúng mật khẩu** của tài khoản bị khóa, máy chủ trả 403 với thông báo "Tài khoản đã bị khóa, vui lòng liên hệ quản trị viên". Khi nhập sai mật khẩu vẫn trả thông báo chung "Sai tài khoản hoặc mật khẩu". Nhờ vậy người không biết mật khẩu không dò ra được tài khoản nào bị khóa.
- Phiên đang có của tài khoản bị khóa mất hiệu lực ngay: câu lệnh kiểm tra phiên trong `route` thêm điều kiện `u.active=1`, đồng thời xóa phiên khi khóa.
- **Không xóa người dùng**, chỉ khóa. Lý do: `rentals.uid` tham chiếu `users(id)`, xóa nhân viên đã lập phiếu sẽ vi phạm khóa ngoại và mất lịch sử.
- Không cho admin khóa chính mình và không cho khóa admin hoạt động cuối cùng.
- Giao diện: cột "Trạng thái" trong Yêu cầu 1 và nút "Khóa" / "Mở khóa" cho mỗi dòng.

### Yêu cầu 6. Nhật ký đăng nhập và thao tác quản trị

**Dữ liệu**
- Bảng mới `audit_log(id, ts, actor_uid, actor_name, action, target, detail)`.
- `actor_uid` có thể rỗng (đăng nhập thất bại với tên không tồn tại). `actor_name` luôn có để tra cứu.

**Sự kiện cần ghi**

| `action` | Khi nào |
| --- | --- |
| `login_ok`, `login_fail` | Đăng nhập thành công hoặc thất bại |
| `login_locked` | Một khóa đăng nhập bị tạm khóa vì sai quá số lần cho phép (Yêu cầu 9) |
| `register` | Khách tự đăng ký tài khoản (Yêu cầu 10) |
| `logout`, `logout_all` | Đăng xuất một thiết bị hoặc mọi thiết bị |
| `password_change` | Người dùng tự đổi mật khẩu |
| `password_reset` | Admin đặt lại mật khẩu cho người khác |
| `user_create`, `user_update` | Admin tạo người dùng hoặc đổi vai trò |
| `user_lock`, `user_unlock` | Admin khóa hoặc mở khóa |

- Tuyệt đối không ghi mật khẩu, băm mật khẩu hoặc token vào nhật ký.

**Giao diện và API**
- Trong tab "Quản lý người dùng" thêm mục con "Nhật ký", chỉ `admin` thấy.
- `GET /api/audit?limit=100` trả các bản ghi mới nhất trước. Hiển thị thời gian theo giờ Việt Nam (UTC+7).
- Nhật ký chỉ đọc, không có API sửa hoặc xóa.

### Yêu cầu 7. Quản lý phiên: thời gian còn lại và đăng xuất mọi thiết bị

- `/api/login` và `/api/me` trả thêm `expires_at` (mốc hết phiên, giây Unix).
- Thanh trên hiển thị thời gian còn lại của phiên, ví dụ "Phiên còn 7 giờ 12 phút".
- Thêm nút "Đăng xuất mọi thiết bị" cho chính mình: `POST /api/logout-all` xóa toàn bộ phiên của tài khoản, kể cả phiên hiện tại, rồi chuyển về màn hình đăng nhập.
- Phiên vẫn cố định 8 giờ, không tự gia hạn.

### Yêu cầu 8. Thông báo khi phiên hết hạn

- Hiện `api()` trong `ui.js` chỉ chuyển thẳng về màn hình đăng nhập khi gặp 401. Bổ sung: khi đang đăng nhập (`user` có giá trị) mà nhận 401 thì hiển thị thông báo "Phiên đã hết hạn hoặc bị đăng xuất, vui lòng đăng nhập lại" trên màn hình đăng nhập.
- Không hiển thị thông báo này khi 401 đến từ chính lần đăng nhập sai mật khẩu; trường hợp đó vẫn dùng thông báo lỗi do máy chủ trả về.

### Yêu cầu 9. Giới hạn số lần đăng nhập sai

**Quy tắc**
- Mỗi tên đăng nhập được phép sai tối đa **5 lần** trong **15 phút**. Lần sai thứ 5 kích hoạt khóa tạm **5 phút**.
- Trong thời gian khóa tạm, mọi lần đăng nhập vào tên đó đều bị từ chối với 429 và thông báo "Đăng nhập sai quá nhiều lần, vui lòng thử lại sau N phút", kể cả khi nhập đúng mật khẩu. Máy chủ gửi kèm header `Retry-After`.
- Áp dụng cả cho tên đăng nhập không tồn tại, để không lộ tên nào có thật.
- Thêm giới hạn theo địa chỉ IP: tối đa **20** lần đăng nhập sai trong 15 phút từ một IP, vượt thì cũng bị 429, nhằm chặn việc thử nhiều tên khác nhau.
- Đăng nhập thành công thì xóa bộ đếm của tên đó.
- Khóa tạm này khác với khóa tài khoản ở Yêu cầu 5: tự hết hiệu lực, không đổi `users.active`, và không ảnh hưởng đến các phiên đã đăng nhập.
- Các hằng số (5 lần, 15 phút, 5 phút, 20 lần) đặt thành hằng ở đầu `app.py` để chỉnh và để kiểm thử.

**Dữ liệu**
- Bảng mới `login_attempts(key PRIMARY KEY, fails, window_start, locked_until)`. `key` có dạng `u:<tên viết thường>`, `ip:<địa chỉ>` hoặc `reg:<địa chỉ>` (dùng cho Yêu cầu 10). Dọn các dòng hết hạn mỗi lần đăng nhập.

**Giao diện**
- Màn hình đăng nhập hiển thị đúng thông báo từ máy chủ, kể cả số phút còn phải chờ.

**Nhật ký**
- Ghi `login_fail` cho mỗi lần sai và `login_locked` khi bắt đầu khóa tạm.

### Yêu cầu 10. Khách hàng tự đăng ký tài khoản

**Giao diện**
- Màn hình đăng nhập có liên kết "Đăng ký tài khoản khách hàng".
- Biểu mẫu gồm: tên đăng nhập, mật khẩu, nhập lại mật khẩu, tên hiển thị (lưu thành tên khách), loại khách (Nhóm / cá nhân, Tổ chức, Khác).
- Đăng ký thành công thì quay về màn hình đăng nhập với thông báo "Đăng ký thành công, vui lòng đăng nhập".

**API**
- `POST /api/register` với `{username, password, name, kind}`. Không cần đăng nhập và không cần CSRF (chưa có phiên).

**Quy tắc nghiệp vụ**
- Tài khoản tạo ra luôn có vai trò `customer`. Máy chủ bỏ qua hoặc từ chối mọi trường `role` hoặc `cid` do client gửi.
- Trong cùng một giao dịch, máy chủ tạo **một hồ sơ khách mới** trong bảng `customers` (mã tự sinh theo dạng `KH-006`, số tiếp theo) và tài khoản liên kết với hồ sơ đó. Khách tự đăng ký **không** được chọn liên kết vào hồ sơ khách có sẵn, vì như vậy bất kỳ ai cũng chiếm được hồ sơ và phiếu của người khác.
- Tên đăng nhập và mật khẩu theo cùng quy tắc ở Yêu cầu 1. Trùng tên đăng nhập thì trả 409.
- Chống lạm dụng: tối đa 5 lượt đăng ký thành công hoặc thất bại mỗi giờ từ một IP (khóa `reg:<ip>` ở Yêu cầu 9), vượt thì trả 429.
- Ghi nhật ký `register`.
- Hồ sơ khách mới ban đầu chưa có phiếu nào. Nhân viên có thể sửa tên và loại của hồ sơ này như các khách khác.
- Admin vẫn tạo được tài khoản `customer` cho một hồ sơ khách có sẵn (ví dụ `customerA` liên kết `KH-001`), và hồ sơ đó chỉ được có một tài khoản.

### Yêu cầu 11. Khách hàng được tạo phiếu thuê cho chính mình

**Giao diện**
- Tab "Phiếu thuê" của `customer` có nút "+ Tạo phiếu".
- Biểu mẫu tạo phiếu của `customer` không có ô chọn khách (mặc định là khách của chính mình) và không có ô tiền cọc. Danh sách xe là các xe đang `ready` từ `/api/data`. Phần tạm tính tiền giữ nguyên.
- Sau khi tạo xong, mở chi tiết phiếu như hiện nay.

**API và quy tắc**
- Dùng lại `POST /api/rentals`. Với `customer`, máy chủ **bỏ qua `cid` trong nội dung gửi lên** và luôn dùng `u.cid`, nên khách không thể đặt phiếu thay người khác.
- Tiền cọc của phiếu do khách tạo luôn bằng 0. Việc thu cọc do nhân viên xử lý ngoài hệ thống, vì ứng dụng chưa quản lý giao dịch cọc.
- Giữ nguyên toàn bộ kiểm tra hiện có: ngày nhận không ở quá khứ, thuê 1–365 ngày, xe `ready`, không trùng lịch, xe không quá hạn trả.
- Mỗi khách tối đa **3** phiếu ở trạng thái "Đã đặt" cùng lúc. Vượt thì trả 409 "Bạn đã có quá nhiều phiếu chưa giao". Quy tắc này chống việc giữ chỗ hàng loạt khi khách tự đặt.
- `rentals.uid` ghi mã tài khoản khách. Với nhân viên, cột "Người lập" hiển thị tên đăng nhập của khách. Khách không thấy cột này.
- Giao xe, nhận trả và hủy phiếu vẫn chỉ do `admin` và `staff` thực hiện. Khách muốn hủy phiếu phải nhờ nhân viên.

### Yêu cầu 12. Nhân viên được thêm và sửa đội xe

- Hiện chỉ `admin` được thêm, sửa xe. Đổi thành `admin` và `staff` đều được.
- Máy chủ: điều kiện `key=='vehicles' and u['role']!='admin'` trong `route` đổi thành kiểm tra vai trò thuộc `admin` hoặc `staff`. Các quy tắc hiện có của `save` giữ nguyên (không chuyển xe sang bảo trì hoặc ngừng khi còn phiếu đặt hoặc đang thuê, mã xe duy nhất).
- Giao diện: nút "+ Thêm xe" và "Sửa" ở tab "Đội xe" hiện với `admin` và `staff` thay vì chỉ `admin` (các chỗ `user.role==='admin'` trong `ui.js`).
- `viewer` và `customer` vẫn không có quyền thêm, sửa xe.

## 3. Các bước thực hiện đề xuất

| Bước | Công việc | Tệp ảnh hưởng |
| --- | --- | --- |
| 1 | Di chuyển CSDL: vai trò `customer`, cột `cid` (duy nhất), cột `active`, bảng `audit_log`, bảng `login_attempts` | `app.py` |
| 2 | Thêm tài khoản `customerA` vào dữ liệu mẫu và công cụ đặt lại mật khẩu | `app.py`, `reset_password.py`, `README.md` |
| 3 | API quản lý người dùng (danh sách, tạo, đổi vai trò, đặt lại mật khẩu, khóa) kèm các quy tắc bảo vệ admin | `app.py` |
| 4 | Tách quyền ghi theo nhóm vai trò; lọc dữ liệu theo khách trong `all_data`; cho `staff` quản lý xe; cho `customer` tạo phiếu với `cid` ép theo tài khoản và giới hạn 3 phiếu | `app.py` |
| 5 | Giới hạn đăng nhập sai và thông báo tài khoản bị khóa | `app.py` |
| 6 | API đăng ký tài khoản khách (`/api/register`) kèm giới hạn theo IP | `app.py` |
| 7 | Ghi nhật ký và API `GET /api/audit` | `app.py` |
| 8 | API tự đổi mật khẩu, đăng xuất mọi thiết bị, `expires_at` | `app.py` |
| 9 | Giao diện: menu "Quản lý người dùng" (gồm Nhật ký); ẩn tab và nút theo vai trò; form đăng ký; form tạo phiếu cho khách; quyền xe cho staff; đổi mật khẩu; đồng hồ phiên; thông báo hết phiên | `index.html`, `ui.js`, `style.css` |
| 10 | Viết kiểm thử (mục 4) và chạy `python -m unittest -v` | `test_app.py` |
| 11 | Cập nhật tài liệu (mục 5) | `docs/*`, `README.md` |

## 4. Kiểm thử cần bổ sung

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| UM-01 | `staff` và `viewer` gọi `GET /api/users` | 403 |
| UM-02 | `admin` tạo người dùng trùng tên | 409 |
| UM-03 | `admin` tự hạ quyền hoặc khóa chính mình, hoặc khóa admin cuối cùng | Bị từ chối |
| UM-04 | Đặt lại mật khẩu thì phiên cũ của tài khoản đó | 401 ở lần gọi tiếp theo |
| UM-05 | Tài khoản bị khóa nhập sai mật khẩu | 401 "Sai tài khoản hoặc mật khẩu" |
| UM-06 | `GET /api/users` | Không có `salt` hoặc `digest` trong phản hồi |
| UM-07 | Khóa tài khoản đang đăng nhập | Phiên đó nhận 401 ở lần gọi tiếp theo |
| UM-08 | Tài khoản bị khóa nhập đúng mật khẩu | 403 "Tài khoản đã bị khóa" |
| RL-01 | `admin` nâng `staff` lên `admin`, hạ `admin` (không phải cuối cùng) xuống `staff` | 200, phiên của tài khoản đó bị xóa |
| RL-02 | `admin` đổi vai trò hoặc khách liên kết của tài khoản `customer` | 409, dữ liệu không đổi |
| RL-03 | `admin` đổi vai trò của tài khoản `viewer` | 409 |
| RL-04 | `admin` đổi vai trò của `staff` thành `customer` hoặc `viewer` | 400 |
| CU-01 | Đăng nhập `customerA/customerA123` | 200, vai trò `customer` |
| CU-02 | `customerA` gọi `/api/data` | `customers` chỉ có `KH-001`; `vehicles` chỉ gồm xe `ready`; mọi phiếu có `cid` của `KH-001`; không có `operator` |
| CU-03 | `customerA` gọi `POST /api/vehicles`, `/customers`, `/users`, và `POST /api/rentals/{id}/handover`, `/return`, `/cancel` | 403 |
| CU-04 | Tạo `customerB` liên kết `KH-002`, đăng nhập và gọi `/api/data` | Chỉ thấy dữ liệu `KH-002`, không thấy phiếu của `KH-001` |
| CU-05 | Tạo `customer` không có `cid` | 400 |
| CU-06 | Tạo tài khoản `customer` thứ hai cho `KH-001` | 409 |
| BK-01 | `customerA` gửi `POST /api/rentals` với `cid` của `KH-002` | 201, phiếu thuộc `KH-001` |
| BK-02 | `customerA` tạo phiếu có gửi `deposit` khác 0 | Phiếu có `deposit = 0` |
| BK-03 | `customerA` có 3 phiếu "Đã đặt", tạo phiếu thứ 4 | 409 |
| BK-04 | `customerA` tạo phiếu trùng lịch hoặc xe không `ready` | 409 như nhân viên |
| VH-01 | `staff` gọi `POST /api/vehicles` (thêm) và `POST /api/vehicles/{id}` (sửa) | 201 và 200 |
| VH-02 | `viewer` và `customer` gọi `POST /api/vehicles` | 403 |
| PW-01 | Đổi mật khẩu với mật khẩu cũ sai | 401, mật khẩu không đổi |
| PW-02 | Đổi mật khẩu đúng khi đang có hai phiên | Phiên hiện tại còn dùng được, phiên kia nhận 401; đăng nhập bằng mật khẩu mới thành công |
| PW-03 | Mật khẩu mới trùng mật khẩu cũ hoặc ngắn hơn 6 ký tự | 400 |
| LK-01 | Đăng nhập sai 5 lần liên tiếp cùng một tên, rồi đăng nhập đúng | Lần thứ 6 nhận 429 kèm `Retry-After`, dù mật khẩu đúng |
| LK-02 | Sai 5 lần với tên không tồn tại | 429 như tên có thật |
| LK-03 | Sai 4 lần rồi đăng nhập đúng, sau đó sai thêm 4 lần | Bộ đếm được xóa sau lần đúng, không bị khóa |
| LK-04 | Hết thời gian khóa tạm (dùng hằng số nhỏ khi test) | Đăng nhập đúng được lại |
| LK-05 | 20 lần sai bằng các tên khác nhau từ một IP | 429 theo IP |
| RG-01 | Đăng ký với dữ liệu hợp lệ | 201; có hồ sơ khách mới mã tiếp theo và tài khoản `customer` liên kết; đăng nhập được |
| RG-02 | Đăng ký trùng tên đăng nhập | 409, không tạo hồ sơ khách thừa |
| RG-03 | Đăng ký có gửi `role: "admin"` hoặc `cid` của khách khác | Tài khoản vẫn là `customer` với hồ sơ mới của chính mình, hoặc bị từ chối với 400 |
| RG-04 | Đăng ký với mật khẩu ngắn, tên đăng nhập sai định dạng, tên hiển thị rỗng | 400 |
| RG-05 | Đăng ký lần thứ 6 trong một giờ từ cùng IP | 429 |
| RG-06 | Người vừa đăng ký gọi `/api/data` | Chỉ thấy hồ sơ của mình, không có phiếu nào |
| AU-01 | Đăng nhập đúng, sai, bị khóa tạm, đăng ký, đổi mật khẩu, khóa tài khoản | Mỗi sự kiện có một dòng trong `audit_log`; không dòng nào chứa mật khẩu |
| AU-02 | `staff` gọi `GET /api/audit` | 403 |
| SS-01 | `POST /api/logout-all` khi có hai phiên | Cả hai phiên nhận 401 |
| SS-02 | `/api/me` | Có `expires_at` lớn hơn thời điểm hiện tại |
| UI-01 (thủ công) | Đăng nhập từng vai trò | Menu và nút hiển thị đúng vai trò; `customer` chỉ có "Phiếu thuê" và "Khách hàng", có nút "+ Tạo phiếu" nhưng không có nút giao, trả, hủy; `staff` có nút "+ Thêm xe" |
| UI-02 (thủ công) | Để phiên hết hạn hoặc đăng xuất từ thiết bị khác rồi thao tác | Hiện thông báo phiên hết hạn trên màn hình đăng nhập |
| UI-03 (thủ công) | Đăng ký từ màn hình đăng nhập, rồi tạo phiếu | Đăng ký, đăng nhập và tạo phiếu thành công; thông báo khóa tạm hiện đúng số phút |

Các test hiện có (`test_role_and_csrf`, `test_seed`, `test_editing_master_data`) cần rà lại vì `all_data` đổi cách lọc, quyền ghi đổi cách viết, và `staff` nay được sửa xe.

## 5. Tài liệu cần cập nhật khi hoàn thành

- `docs/use-cases.puml`: thêm tác nhân "Khách hàng" (xem phiếu và hồ sơ của mình, tạo phiếu cho mình, tự đăng ký), use case "Quản lý người dùng" cho Quản trị, "Quản lý xe" cho cả Nhân viên, và đổi tên use case "Đăng nhập" thành "Đăng nhập và Quản lý người dùng" cho khớp phân công nhóm.
- `docs/classes.puml`: thêm thuộc tính `cid`, `active` cho lớp người dùng, quan hệ 1–1 với khách hàng, lớp nhật ký và lớp lượt đăng nhập sai.
- `docs/NGHIEP-VU.md`: bổ sung các yêu cầu mới (R07 trở đi) tương ứng Yêu cầu 1–12 và các ca kiểm thử mục 4. Mục R02 hiện ghi "Quản trị thêm/sửa xe" cần đổi thành quản trị và nhân viên.
- `README.md`: cập nhật bảng tài khoản (thêm `customerA`), bảng quyền, mục "Giới hạn" (hiện còn ghi "chưa có giao diện quản trị tài khoản") và kịch bản trình diễn.
