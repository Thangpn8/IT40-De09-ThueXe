# Review RAI: Giao xe, Nhận trả và Quyết toán (R05)

Dự án: VeloGo, Đề 09, Nhập môn Công nghệ Phần mềm
Phạm vi: yêu cầu R05 trong `docs/NGHIEP-VU.md` và phần code tương ứng (`app.py`, `ui.js`, `test_app.py`, `docs/*.puml`).
RAI hiểu theo tài liệu: **R** (Yêu cầu), **A** (Phân tích), **I** (Lập trình). File này chỉ đánh giá và lập kế hoạch, chưa sửa code.

---

## 1. Hiện trạng tóm tắt

| Thành phần | Hiện có | Vị trí |
| --- | --- | --- |
| Yêu cầu | Một dòng R05: "Giao xe, hủy trước giao hoặc nhận trả; tính kết quả quyết toán." | `docs/NGHIEP-VU.md` |
| Quy tắc | Mục A.3 (chỉ giao trong khoảng đặt), A.4 (công thức tiền), A.5 (nội dung phiếu in) | `docs/NGHIEP-VU.md` |
| Trạng thái phiếu | `booked → out → done`, `booked → cancelled` | `app.py`, hàm `move()` (dòng ~107–118) |
| Quyết toán | Tính lúc đọc dữ liệu, không lưu: `base`, `total`, `due`, `refund` | `app.py`, hàm `all_data()` (dòng ~120–128) |
| Giao diện | Nút Giao xe / Nhận trả / Hủy; khi trả chỉ nhập một ô "Phí phát sinh" | `ui.js`, dòng ~69–76 |
| Kiểm thử | 1 luồng đặt–giao–trả (cọc > tổng), chặn trả trước giao, chặn giao trước ngày, hủy giải phóng lịch | `test_app.py` |
| UML | Use case gộp "Nhận trả và quyết toán"; chỉ có sequence cho đặt xe; lớp `Rental` chỉ có ngày giao/trả | `docs/*.puml` |

Điểm tốt nên giữ: kiểm tra quyền ở máy chủ, CSRF, `BEGIN IMMEDIATE` chống trùng lịch, chỉ mục duy nhất chặn một xe có hai lượt `out`, đơn giá chốt lúc đặt, tiền lưu số nguyên VND, công thức quyết toán rõ ràng.

---

## 2. Những điểm cần cải thiện

Mức ưu tiên: **Cao** = ảnh hưởng tính đúng/đủ của nghiệp vụ hoặc điểm báo cáo; **TB** = nên có; **Thấp** = mở rộng nếu còn thời gian.

### 2.1. R — Yêu cầu

| # | Vấn đề | Vì sao cần sửa | Đề xuất | Ưu tiên |
| --- | --- | --- | --- | --- |
| R-1 | R05 gộp 4 chức năng (giao, nhận trả, quyết toán, hủy) vào một dòng | Không truy vết được yêu cầu → use case → test; khó chấm tiêu chí nghiệm thu | Tách thành R05.1 Giao xe, R05.2 Nhận trả xe, R05.3 Quyết toán, R05.4 Hủy phiếu đặt; mỗi mục có vai trò, tiền điều kiện, hậu điều kiện, tiêu chí nghiệm thu | Cao |
| R-2 | Không có yêu cầu ghi nhận tình trạng xe khi giao và khi trả (km, nhiên liệu, trầy xước, giấy tờ, phụ kiện) | Đây là căn cứ chính để tính phí hư hỏng và giải quyết tranh chấp | Thêm yêu cầu "biên bản giao nhận" với danh mục kiểm tra tối thiểu | Cao |
| R-3 | Phí phát sinh chỉ là một con số, không có lý do | Không giải thích được khoản thu cho khách, không thống kê được | Yêu cầu phí phát sinh gồm nhiều dòng: loại phí (hư hỏng, nhiên liệu, vệ sinh, khác), số tiền, ghi chú | Cao |
| R-4 | Không ghi ai giao xe, ai nhận trả (chỉ lưu người lập phiếu) | Thiếu trách nhiệm giải trình; phiếu in có chỗ ký "nhân viên xử lý" nhưng hệ thống không biết là ai | Yêu cầu lưu người thực hiện và thời điểm cho từng thao tác | Cao |
| R-5 | Chưa có yêu cầu về xác nhận đã thu/đã hoàn tiền | Quyết toán chỉ là con số tính ra, không biết thực tế đã thu đủ chưa | Thêm trạng thái thanh toán (chưa thu / đã thu đủ / đã hoàn cọc) và hình thức (tiền mặt, chuyển khoản) – chỉ ghi nhận, không tích hợp thanh toán | TB |
| R-6 | Chưa có quy tắc cho cọc khi hủy | Tài liệu ghi "nằm ngoài demo", nhưng đây là câu hỏi khảo sát quan trọng | Đưa vào danh sách câu hỏi khảo sát; ghi rõ quy tắc nếu đơn vị có | TB |
| R-7 | Chưa có yêu cầu cho khách không đến nhận xe (no-show) và giao muộn | Phiếu đặt quá ngày nằm mãi ở "Đã đặt" | Yêu cầu xử lý: cho phép hủy với lý do "khách không đến", hoặc giao muộn nhưng vẫn tính theo lịch đặt | TB |
| R-8 | Chưa có yêu cầu về trạng thái xe sau khi trả (cần kiểm tra/bảo trì) | Xe hỏng vẫn được đặt tiếp ngay | Khi trả có tùy chọn chuyển xe sang "Bảo trì" | Thấp |
| R-9 | Đơn vị tính trễ chỉ theo ngày, không có ân hạn theo giờ | Thực tế cửa hàng thường cho trễ vài giờ hoặc tính nửa ngày | Câu hỏi khảo sát; nếu chưa xác minh thì giữ theo ngày và ghi rõ giả định | Thấp |

**Câu hỏi khảo sát gợi ý cho đơn vị thực tế** (bổ sung vào mục R):
1. Khi giao xe cửa hàng kiểm tra những gì? Có biên bản giấy không? Có chụp ảnh không?
2. Phí phát sinh thường gặp là những loại nào? Ai quyết định mức phí hư hỏng?
3. Trả trễ tính thế nào: theo ngày, theo giờ, có ân hạn không?
4. Trả sớm có được giảm tiền không?
5. Khách hủy trước ngày nhận thì cọc xử lý ra sao? Khách không đến thì sao?
6. Nếu tổng tiền lớn hơn cọc, khách thanh toán phần còn lại lúc nào và bằng hình thức nào?
7. Ai ký biên bản giao, biên bản trả? Có cần chữ ký hai bên không?

### 2.2. A — Phân tích

| # | Vấn đề | Đề xuất | Ưu tiên |
| --- | --- | --- | --- |
| A-1 | Use case "Nhận trả và quyết toán" gộp hai việc; không có đặc tả use case (luồng chính, luồng thay thế, ngoại lệ) | Viết đặc tả dạng bảng cho UC Giao xe, UC Nhận trả xe, UC Quyết toán, UC Hủy phiếu: tác nhân, tiền/hậu điều kiện, luồng chính, ngoại lệ, quy tắc áp dụng | Cao |
| A-2 | Chưa có sơ đồ trạng thái phiếu thuê | Thêm `rental-states.puml` (state diagram): Đã đặt → Đang thuê → Đã trả (→ Đã quyết toán nếu làm R-5); Đã đặt → Đã hủy; nhánh Quá hạn | Cao |
| A-3 | Chỉ có sequence cho đặt xe | Thêm sequence cho Giao xe và Nhận trả + quyết toán (kiểm tra trạng thái, khóa giao dịch, ghi biên bản, tính tiền) | Cao |
| A-4 | Quy tắc quyết toán chỉ có công thức, không có ví dụ số | Lập bảng quyết toán với 5–6 tình huống: trả đúng hạn, trả sớm, trả trễ 2 ngày, có phí hư hỏng, tổng > cọc (còn thu), tổng < cọc (hoàn cọc), tổng = cọc. Bảng này dùng lại làm ca kiểm thử | Cao |
| A-5 | Bảng ngoại lệ chưa đầy đủ | Liệt kê ngoại lệ có mã: giao ngoài khoảng đặt, xe đang bảo trì, xe còn lượt khác đang `out`, trả phiếu chưa giao, trả hai lần, hủy phiếu đã giao, phí âm/quá lớn, người xem cố thao tác | TB |
| A-6 | Sơ đồ lớp: `Rental` thiếu thuộc tính cho người thực hiện, biên bản, khoản phí | Thêm lớp `HandoverRecord` (hoặc `ConditionCheck`) và `Charge`; thêm `handedBy`, `returnedBy` vào `Rental` | TB |
| A-7 | Ma trận truy vết R → UC → quy tắc → test chưa có cho R05 | Thêm bảng truy vết riêng cho R05.1–R05.4 | TB |

### 2.3. I — Lập trình (chỉ ghi nhận, chưa sửa)

| # | Vấn đề trong code | Vị trí | Ảnh hưởng | Hướng xử lý sau này | Ưu tiên |
| --- | --- | --- | --- | --- | --- |
| I-1 | Không lưu người giao và người nhận trả | `move()` chỉ cập nhật `status`, `handed`, `returned` | Không truy được trách nhiệm | Thêm cột `handed_by`, `returned_by` | Cao |
| I-2 | Phí phát sinh là một số nguyên `extra`, không có lý do | `move()`, `ui.js` form trả xe | Phiếu in không giải thích được khoản phí | Thêm bảng `charges(rental_id, kind, amount, note)` hoặc tối thiểu cột `extra_note` | Cao |
| I-3 | Không có biên bản tình trạng xe | Không có cột/bảng | Thiếu căn cứ khi tranh chấp | Thêm cột km/nhiên liệu/ghi chú khi giao và khi trả | Cao |
| I-4 | Kết quả quyết toán không được lưu, chỉ tính khi đọc | `all_data()` | Nếu sau này đổi công thức, số liệu phiếu cũ thay đổi theo; không có "chốt sổ" | Lưu `total`, `due`, `refund` tại thời điểm trả | TB |
| I-5 | Màn hình trả xe không xem trước số tiền trước khi xác nhận | `ui.js` hàm `actions()` | Nhân viên xác nhận mà không thấy còn thu/hoàn cọc bao nhiêu | Hiển thị tạm tính (cơ bản, trễ, phí, tổng, còn thu/hoàn) ngay trong hộp xác nhận | TB |
| I-6 | Hủy phiếu không có lý do, không lưu người hủy | `move()` nhánh `cancel` | Không phân biệt khách hủy, no-show hay nhập sai | Thêm `cancel_reason`, `cancelled_by` | TB |
| I-7 | Ngày giao/trả chỉ lưu theo ngày | `handed`, `returned` dạng `YYYY-MM-DD` | Không hỗ trợ được ân hạn theo giờ nếu R-9 được xác nhận | Chỉ làm nếu khảo sát yêu cầu | Thấp |
| I-8 | Trả xe không cho chuyển xe sang bảo trì | `move()` nhánh `return` | Xe hỏng có thể được đặt tiếp | Tùy chọn `vehicle_state` khi trả | Thấp |

**Thiếu kiểm thử cho R05** (`test_app.py`):

| Ca kiểm thử còn thiếu | Liên quan |
| --- | --- |
| Trả trễ: phí trễ = số ngày trễ × đơn giá | A-4 |
| Tổng > cọc: `due` > 0, `refund` = 0 | A-4 |
| Tổng = cọc: cả `due` và `refund` bằng 0 | A-4 |
| Trả sớm vẫn tính đủ tiền cơ bản | A-4 |
| Trả hai lần, hủy phiếu đã giao, giao phiếu đã hủy → 409 | A-5 |
| Phí phát sinh âm hoặc không phải số → 400 | A-5 |
| Tài khoản `viewer` gọi giao/trả/hủy → 403 | R01 + R05 |
| Giao xe khi xe đang bảo trì → 409 | A-5 |

Lưu ý: test trả trễ cần điều khiển ngày hiện tại (ví dụ cho phép tạo dữ liệu với ngày trong quá khứ trực tiếp trong DB test, hoặc thay thế hàm `today()`), vì API không cho đặt lịch ở quá khứ.

---

## 3. Kế hoạch thực hiện

Thứ tự theo đúng chuỗi R → A → I để mỗi bước có đầu vào từ bước trước. Thời lượng là gợi ý, cần căn theo hạn nộp của lớp.

### Bước 1 — R: Chuẩn hóa yêu cầu R05 (khoảng 2–3 ngày)

- Tách R05 thành R05.1–R05.4 với tiêu chí nghiệm thu đo được (R-1).
- Bổ sung yêu cầu biên bản giao nhận, phí có lý do, người thực hiện (R-2, R-3, R-4).
- Đưa 7 câu hỏi khảo sát ở mục 2.1 vào kế hoạch phỏng vấn đơn vị; ghi rõ giả định cho câu nào chưa có câu trả lời (R-5 đến R-9).
- **Đầu ra:** mục R mới trong `NGHIEP-VU.md`, danh sách câu hỏi khảo sát.
- **Xong khi:** mỗi yêu cầu con có vai trò, điều kiện, tiêu chí nghiệm thu; giả định được đánh dấu rõ.

### Bước 2 — A: Phân tích và mô hình hóa (khoảng 3–4 ngày)

- Viết đặc tả 4 use case (A-1) và bảng ngoại lệ có mã (A-5).
- Lập bảng quyết toán ví dụ số (A-4).
- Vẽ state diagram phiếu thuê, sequence giao xe và nhận trả, cập nhật class diagram và use case diagram (A-2, A-3, A-6).
- Lập ma trận truy vết R05 → UC → quy tắc → ca kiểm thử (A-7).
- **Đầu ra:** mục A cập nhật trong `NGHIEP-VU.md`; file `.puml` mới/cập nhật.
- **Xong khi:** mọi yêu cầu ở Bước 1 truy ra được ít nhất một use case và một ca kiểm thử.

### Bước 3 — I: Lập trình theo phân tích (khoảng 4–5 ngày, làm sau khi chốt Bước 1–2)

Làm theo thứ tự ưu tiên, mỗi phần một nhánh Git riêng:
1. Nhánh `feature/r05-tests`: bổ sung các ca kiểm thử còn thiếu cho logic hiện có (làm trước để có lưới an toàn).
2. Nhánh `feature/r05-audit`: người giao/nhận/hủy và lý do hủy (I-1, I-6).
3. Nhánh `feature/r05-charges`: phí phát sinh có loại và ghi chú, in trên phiếu (I-2).
4. Nhánh `feature/r05-condition`: biên bản tình trạng xe khi giao/trả (I-3).
5. Nhánh `feature/r05-settlement`: xem trước quyết toán, lưu kết quả lúc trả (I-4, I-5).
6. Tùy thời gian: I-7, I-8, trạng thái thanh toán (R-5).
- **Đầu ra:** code + test mới, log `python -m unittest -v`, ảnh chụp màn hình phiếu in.
- **Xong khi:** toàn bộ test đạt, luồng demo trong README chạy được, phiếu in thể hiện đủ khoản phí và người xử lý.

---

## 4. Rủi ro và lưu ý

- Chưa khảo sát đơn vị thực tế: các quy tắc ở R-6, R-7, R-9 chỉ là giả định, phải ghi rõ trong báo cáo, không tự điền kết quả khảo sát.
- Thay đổi schema SQLite: cơ sở dữ liệu demo cũ sẽ không có cột mới; cần hướng dẫn xóa `velogo.sqlite3` hoặc thêm bước nâng cấp schema.
- Giữ phạm vi demo: chỉ ghi nhận thanh toán, không tích hợp cổng thanh toán, không thu CCCD hay thông tin cá nhân thật.
