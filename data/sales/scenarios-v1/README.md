# Thư viện kịch bản Sales mở rộng v1

**28/11/2026 · 40 kịch bản hoàn toàn giả lập.** Bộ mới tách khỏi `starter-v1`; không sửa starter, review thật hoặc DB/server đang dùng. Dùng ngành demo phụ kiện hiện có, không thêm claim hãng thật hoặc mở rộng phạm vi compatibility.

| Dữ liệu bổ sung | Số lượng | Tổng trong mỗi workspace mẫu |
|---|---:|---:|
| Kịch bản | 40 | 32 tư vấn/quote + 8 đầu vào S4 |
| SKU synthetic | 12 | 28 offers; chỉ scope của ca được bật bán |
| Khách synthetic, không phone/email | 9 | 12 khách |
| Đơn lịch sử synthetic | 8 | 9 đơn, có policy/event origin rõ |
| Vùng giao | 4 | 8 vùng, có 0 và unknown riêng |
| Voucher shop | 4 | 6 voucher |

Trong 40 ca có 17 fixture tiền đối chiếu bằng Decimal độc lập. Đây là dev/demo đã biết, **không phải holdout hoặc human-reviewed gold**. Review mới vẫn pending/0 approved; 45 review task starter giữ nguyên.

## Thử trong giao diện

```powershell
python scripts/start_sales_samples_demo.py
```

Mở URL `/sales-consult` được in ra → **Thư viện 40 kịch bản mẫu** → lọc nhóm → chọn ca → **Tạo bản mẫu mới**. Mỗi lần tạo dùng workspace/secret mới, không reset ca trước. Mẫu tư vấn được service S2 phân tích từ hội thoại; chọn phương án để tính quote bằng S3. Form lấy preset vùng/voucher/ngữ cảnh **giả lập**, giữ predicate chưa biết và không tick hộ chấp thuận policy synthetic. Người bán phải chủ động chọn dùng fixture khi muốn chạy quote kỹ thuật.

URL đã mở cho bộ này: http://127.0.0.1:56958/sales-consult. DB `.runtime/sales-samples-demo.sqlite3`, metadata `.runtime/sales-samples-server.json`. Chạy script start để lấy URL hiện hành; `--fresh` mở server mới và giữ tiến trình trước. Server user 8000 và S1–S3 được giữ.

Mỗi ca có hướng dẫn bước tiếp theo. Một số ca cần hỏi/xác minh thay vì được tạo nháp. Ca hết hàng/sai model có thể xem phương án bị loại, cùng lý do. Scope catalog theo ca chỉ là thiết lập demo, không có nghĩa các SKU khác thực sự hết hàng. Bộ 12 SKU mới vẫn có trong catalog để xem nguồn.

Nhóm **Chăm sóc · đầu vào S4** chỉ nạp hội thoại/đơn lịch sử, không tự chạy tư vấn hoặc tạo case. Có lời khách, staff commitment và assistant draft riêng; policy `returns_v1` lúc mua được giữ dù hiện đã có `returns_v2`. Chưa có luồng care/handoff/hoàn tiền hoặc event hãng vận chuyển. Thời hạn/owner mơ hồ được giữ trong tin gốc để S4 xử lý sau.

## Danh sách tình huống

| Nhóm | ID và nội dung |
|---|---|
| Nhu cầu · 8 | `need_model` thiếu thiết bị; `need_scope` thiếu phạm vi budget; `multi_turn` bổ sung nhiều lượt; `correct_model` sửa C→L; `lower_budget` hạ ngân sách; `owns_cable` đã có cáp; `stop_sales` khách muốn dừng; `conflicting_model` model mâu thuẫn |
| Tương thích · 6 | `lightning_pair` bộ cho L; `unknown_connectors` thiếu facts đầu nối; `video_unknown` xuất hình chưa xác minh; `fast_charge_unknown` sạc nhanh chưa xác minh; `wrong_case` ốp sai model; `right_case` ốp đúng model |
| Tiền/ưu đãi · 14 | `pickup` phí 0; `far_shipping` ship 45k; `shipping_unknown` thiếu phí; `member_yes/no/unknown` ba trạng thái hội viên; `wrong_channel`; `used_voucher`; `threshold_30` ngưỡng 320k; `rounding` giá 0 và làm tròn; `tax_unknown`; `extra_fee` phí 9.999đ; `quantity_two`; `quantity_short` vượt tồn |
| Thay đổi dữ liệu · 4 | `price_changes` tăng giá sau quote; `stock_changes` hết hàng trước confirm; `expired_coupon` coupon hết hạn; `stock_unknown` tồn chưa quản lý |
| Chăm sóc, đầu vào S4 · 8 | `care_missing_order`; `care_no_carrier`; `care_old_policy`; `care_refund`; `care_warranty`; `staff_promise`; `draft_not_promise`; `no_contact_internal` |

SKU mới có sạc Mini/Tiết kiệm/Du lịch, cáp ngắn/dài/C–Lightning/60k, ốp C/L, pin mẫu và sạc giá 0. Giá, tồn, khách và giao dịch đều synthetic; pin/video/sạc nhanh không được gọi là đã tương thích chỉ vì có cổng USB-C.

## Tệp, API và tái tạo

- [inputs/scenarios.json](inputs/scenarios.json): hội thoại theo role/time, scope, override fixture, preset và gợi ý thao tác; không có đáp án.
- [inputs/catalog.json](inputs/catalog.json), [customers](inputs/customers.json), [shipping](inputs/shipping.json), [promotions](inputs/promotions.json), [orders](inputs/historical-orders.json): dữ liệu đầu vào chung.
- [labels/behavior.json](labels/behavior.json): assertions/expected tiền riêng cho evaluator, pending human review. Runtime và API không đọc tệp này.
- [manifest.json](manifest.json): số lượng/hash/generator/provenance. Runtime chỉ đọc allowlist sáu tệp `inputs`, không đọc manifest/labels.

`GET /api/sales/imports/scenarios` trả danh sách; `GET /api/sales/imports/scenarios/{id}` trả bundle và metadata input. Nạp qua preview/importer hiện có; derived profile/quote/order draft chỉ do service tạo. Bundle chứa 13 hội thoại: 12 starter và 1 ca được chọn; các ca có scope khác mở bằng workspace riêng.

```powershell
python data_tools/build_sales_scenarios.py
python scripts/check_sales_scenarios.py
```

Builder chỉ ghi thư mục generated này, không DB hoặc `starter-v1`. Lưu review của người thật ngoài generated pack, chẳng hạn `data/sales/reviews/`, để không bị builder ghi đè. Coupon có cửa sổ fixture cụ thể đến trước 04/12/2026; ca expired kết thúc trước 28/11. Test tiền dùng clock 28/11 đã khai, demo server dùng clock thật và không giữ ưu đãi hết hạn.

Evidence: [161 Python + 7 dữ liệu, 71 DOM/HTTP](../../../evaluation/results/sales-workflow/scenarios-v1/checks.json), [32 native cases/17 quotes](../../../evaluation/results/sales-workflow/scenarios-v1/native-cases.json), [13 ca UI thư viện](../../../evaluation/results/sales-workflow/scenarios-v1/scenarios-dom.json). Starter/reviews/DB/server user và S1–S3 giữ hash; stage coverage không tăng chỉ vì thêm data. DOM không thay visual browser QA. Không gọi model/API trả phí, gửi tin, giữ tồn hoặc thanh toán.
