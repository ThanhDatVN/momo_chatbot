# R2 · Dữ liệu cửa hàng trong cùng luồng công việc

Cập nhật 29/11/2026. Revision `sales-0.3.0-data-r2.1`. Phạm vi: một cửa hàng, một giá/tồn cho mỗi sản phẩm, nhập hoặc sửa dữ liệu có nguồn, duyệt rõ ràng, rồi dùng cùng workspace để tư vấn → báo giá → đơn nháp → chăm sóc. Không coi dữ liệu kiểm thử mang origin `shop` là bằng chứng đã thử ở cửa hàng thật.

## Cách chạy và thử

```powershell
python scripts/start_sales_data_demo.py
python scripts/check_sales_data.py
```

Launcher tạo DB `.runtime/sales-data-r2-demo.sqlite3` và cổng riêng, không sửa server/demo đang dùng. Mở URL trả về. `/` và `/sales-data` là điểm vào mới; `/sales-legacy` giữ màn hình cũ, `/promotions` giữ module ưu đãi.

1. Tạo cửa hàng trống với tên và nguồn khai báo. Thuế/phí ban đầu là chưa biết, không tự coi bằng 0.
2. Nhập sản phẩm, thiết bị, khách, chính sách và phí giao qua form hoặc JSON. Mã có sẵn sẽ được sửa; hàng ngoài lô nhập được giữ. Nhấn **Xem trước** rồi **Lưu thay đổi đã xem**.
3. Mở từng bản ghi, đối chiếu giá trị và nguồn, chọn những bản ghi đã kiểm tra. Nhập tên người kiểm tra, đánh dấu đã đối chiếu rồi duyệt. Không có nút tự duyệt toàn bộ khi import.
4. Mở **Bán hàng**. Cửa hàng và khách vừa nhập được dùng ngay. Tên thiết bị ngoài bộ mẫu chỉ được nhận khi khớp tên model trong catalog; có thể xác nhận nhu cầu thủ công nếu chưa rõ.
5. Tính báo giá, xem lại snapshot và xác nhận đơn nháp. Mở **Chăm sóc** để tiếp tục cùng khách/đơn. Đơn nháp chưa là giao dịch mua, nên policy trong care chỉ là tham chiếu, không tự áp quyền đổi trả lúc mua.
6. Sửa giá/tồn/chính sách: bản ghi trở về chờ duyệt, gợi ý và báo giá liên quan cần tính lại. Đơn đã xác nhận giữ snapshot cũ.

Để có báo giá sẵn sàng, cần đủ dữ kiện nhu cầu/tương thích, tồn có thể bán, giá, thuế/phí, vùng giao và bốn chủ đề chính sách: `shipping`, `tax`, `stock`, `payment`. Dữ kiện còn thiếu tiếp tục chặn hoặc yêu cầu làm rõ, dù đã đánh dấu duyệt.

## Contract và API

`sales-shop-data-1` là contract nhập **dữ liệu đầu vào**, tách khỏi bundle synthetic và dữ liệu suy ra. Ví dụ tối thiểu thêm khách:

```json
{
  "format": "sales-shop-data-1",
  "source": "Nguồn và ngày khách cung cấp thông tin",
  "customers": [{
    "id": "customer_01", "name": "Tên khách",
    "phone": null, "email": null, "can_contact": null
  }]
}
```

Các nhóm khác: `shop`, `products`, `devices`, `policies`, `shipping`. UI có form để tạo đúng cấu trúc; schema tại [shop_models.py](../app/sales/shop_models.py). Không nhận `review`, `origin`, quote/order/profile hay idempotency receipt do người nhập tự chèn vào dữ liệu. Không chuyển nguồn public/synthetic/legacy thành shop.

| API | Hành vi |
|---|---|
| `POST /api/sales/shops/{key}` | Tạo trống nguyên tử, token do caller tạo, replay cùng payload |
| `GET /api/sales/{id}/data` | Dữ liệu cùng version, hash từng bản ghi để duyệt |
| `POST .../data/preview` | Validate schema và joins, không ghi; trả digest gắn version và nội dung |
| `POST .../data/commit` | Token + version + digest + idempotency key; sửa và receipt trong cùng transaction |
| `POST .../data/review` | Danh sách bản ghi + hash + version + reviewer + xác nhận đã đối chiếu |
| `GET /api/sales/{id}/export` | Bản sao hiện trạng, có dữ liệu khách riêng tư |
| `POST .../workflow/migrate` | Migration cũ vẫn explicit, CAS và backup trong SQLite; giữ provenance legacy |

Nguồn mỗi lần sửa lưu locator, thời điểm ghi và SHA-256 của payload. Bản ghi giữ source IDs trước đó để các tham chiếu lịch sử còn kiểm tra được; giá/tồn/chính sách/phí tăng version. Review được gắn với nội dung cụ thể; sửa xong phải duyệt lại. Snapshot quote và đơn không bị viết lại bởi editor.

Một danh sách `sales.workflow.sessions` và `sales.workflow.active` dùng xuyên Dữ liệu/Bán hàng/Chăm sóc. Form và preview lưu riêng theo workspace. Thao tác tạo/import/review lưu key trước POST để có thể retry; backend replay trước kiểm version cũ. Nếu cửa hàng thay đổi ở tab khác, trang Dữ liệu báo rõ tab hiện tại còn làm với cửa hàng nào.

## Kiểm chứng và giới hạn

**LOCAL_TECHNICAL_DONE:** 221 Python +7 data, 127 DOM/HTTP (12 Python +10 DOM mới); restart S3/S4, 2 replay ưu đãi và S6 12/12 ca/49 assertion đều qua. 387 tệp bảo vệ giữ hash. [Acceptance tự động](../evaluation/results/sales-data-r2/checks.json), [test API mới](../tests/test_sales_shop_data.py), [hành trình DOM/HTTP mới](../tests/shop_data_dom.cjs). Runner dùng DB/cổng tạm, kiểm regression, restart, replay ưu đãi và S6; giữ hash evidence/data/core/runtime cũ. DOM là jsdom nối HTTP thật, không thay cho visual browser QA.

Demo riêng đã mở tại http://127.0.0.1:57666/sales-data. Dùng launcher ở trên nếu URL này không còn chạy.

- Chưa có import thực của một shop, reviewer độc lập hoặc kiểm danh tính người duyệt. Quyền hiện tại là Bearer workspace, tên reviewer do người thao tác khai báo. Production cần identity/role/quota/backup ở R4.
- Chưa có khôi phục toàn workspace từ file upload, nhiều chi nhánh hoặc editor chương trình ưu đãi. Export/migration backup hiện có không thay thế diễn tập recovery trên host.
- Giới hạn contract hiện hữu: tối đa 60 offers, 200 khách, 300 sources, 16 source IDs/bản ghi; vượt giới hạn trả lỗi, không âm thầm cắt lịch sử. Cần chính sách lưu lịch sử trước vận hành dài hạn.
- Chức năng sạc nhanh/video vẫn cần facts đủ; khớp đầu nối chỉ kiểm đường nối sạc cơ bản. Chưa hiểu mọi cách diễn đạt tiếng Việt.
- Chưa visual QA, model thật, người dùng ngoài hoặc online; không có thanh toán, giữ tồn, gửi tin hay F10 mới. Coverage gốc vẫn 30 full technical /2 partial /4 F10 chưa làm /0 reviewed. ZIP/PDF S6–S7 vẫn là archive trước các bản sửa.

Bước tiếp theo: R3 tinh chỉnh luồng người bán, tách JS, kiểm layout/bàn phím ở viewport thực; chuẩn bị R4 với dữ liệu/model/reviewer/host thật. Xem [kế hoạch R1–R5](sales-development-plan-2026-11-28.md).
