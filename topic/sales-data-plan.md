# Dữ liệu và quy trình demo Trợ lý bán hàng

**Bộ mẫu mở rộng 28/11:** [40 kịch bản scenarios-v1](../data/sales/scenarios-v1/README.md) tách biệt starter, với 12 SKU/9 khách/8 history orders/4 vùng giao/4 voucher bổ sung. 32 ca tư vấn/quote chạy native và 8 đầu vào care S4, 17 quote expected Decimal riêng. UI thư viện lọc theo 5 nhóm và tạo workspace mới cho mỗi ca; dữ liệu/phí/predicate 0/unknown giữ riêng. [161+7 test, 71 DOM/HTTP](../evaluation/results/sales-workflow/scenarios-v1/checks.json) qua; không thay starter/review/coverage hoặc DB/server user/S1–S3. Các labels mới đều pending; không coi pack dev này là holdout hoặc nâng S4 thành đã triển khai.

**27/11/2026.** Mục tiêu là đủ dữ liệu cho tư vấn → so hàng → báo giá → kiểm tra thay đổi → đơn nháp → hỗ trợ/bàn giao, đồng thời đo được phần cải thiện. Phân khúc đã chốt: cửa hàng bán lẻ nhỏ. Phụ kiện điện thoại là ngành demo đề xuất; dữ liệu khởi đầu minh họa ngành này nhưng chưa coi là người dùng đã chốt ngành.

**Cập nhật sau mốc 1:** [starter](../data/sales/README.md) đã được importer 0.2 nạp vào DB demo riêng và readback/replay qua [bằng chứng](../evaluation/results/sales-workflow/s1-demo-import.json), giữ DB/server user. [Contract](sales-workflow-contract.md), [coverage 36 ca](../evaluation/sales-workflow/coverage.md), [review packet](../evaluation/sales-workflow/review-packet.json). S0 đạt contract local; S1 đạt kỹ thuật, còn 45 review task pending/0 approved. Chưa gửi tin/gọi model/chạy recipe 8 bước; service S2–S4 vẫn cần triển khai theo [phạm vi thực](sales-local-implementation.md).

**Cập nhật sau mốc 3, 28/11:** S2 và [S3 quote/confirm](sales-s3-quotes.md) đã chạy native trên demo riêng. [18 ca tiền service/API](../evaluation/results/sales-workflow/s3-quote-cases.json) khớp Decimal độc lập trước output; [demo](../evaluation/results/sales-workflow/s3-demo.json) lưu 320k→330k→draft→reopen/replay; [acceptance](../evaluation/results/sales-workflow/s3-checks.json) có stock failure→chọn B 300k và actual HTTP restart. F07 hữu hạn báo đúng tổng tăng. Đây là bước 2–6 trong lát S2/S3; recipe đầy đủ 8 bước vẫn chưa hoàn thành vì care/task S4 chưa có. Không đổi starter/labels/review thành kết quả app; 45 pending/0 approved, không shop thật/model/visual/host. Mốc tiếp theo S4 dùng order kind và snapshots/policy/events đúng quyền.

## 1. Ba nguồn gốc phải tách rõ

1. **Facts có nguồn công khai:** hãng/tiêu chuẩn nói gì về sản phẩm/thiết bị, điều kiện và giới hạn. Dùng cho hiểu sản phẩm, dẫn nguồn và rule phạm vi nhỏ.
2. **Thông tin shop sở hữu:** giá bán, có thể bán bao nhiêu, phí/thuế, policy, ưu đãi và đơn. Lấy từ shop/owner export hoặc khai báo; web hãng không thay nguồn này.
3. **Fixture và scenario đội tự tạo:** shop giả lập có state, hội thoại, events và expected rõ. Dùng phát triển/demo kỹ thuật, không gắn thành dữ liệu khách hoặc số liệu doanh nghiệp thật.

## 2. Các nhóm dữ liệu cần có

| Nhóm | Trường quan trọng | Cách có | Quy mô để bắt đầu và hoàn thiện |
|---|---|---|---|
| Catalog/facts | SKU/family/variant, loại, thuộc tính quyết định mua, đơn vị, source/locator/date/review | Trang/manual hãng; shop đối chiếu mã hàng | 12–20 SKU đủ dữ kiện; 30–50 khi đã ổn. Starter có 5 sản phẩm thật dạng facts nháp và 16 SKU workflow synthetic tách riêng |
| Thiết bị/compatibility | Device model, use case, connector/protocol, điều kiện cần, pass/fail/unknown, evidence | Nguồn hãng/tiêu chuẩn + reviewer kỹ thuật | 2–3 model/use case, khoảng 10–20 quan hệ kiểm tra; chưa cần mọi loại sạc/cáp |
| Offers/tồn/phí | Unit price VND, tax mode, sellable quantity, zone fee, timestamp/version, nguồn | Export shop hoặc fixture; không suy giá từ mô tả hay lấy USD đổi thành giá shop | Snapshot đầu và vài thay đổi; starter có giá/tồn cho 16 SKU, 4 vùng phí, case unknown/0 riêng |
| Policy/ưu đãi | Phạm vi, cơ sở tính, ngưỡng/cap/rounding/lượt/đối tượng, effective window, người duyệt | Shop cung cấp; synthetic đầy đủ để chạy kỹ thuật; tái dùng engine ưu đãi | 8 policy sections, 2 coupon đủ điều kiện; không copy policy EU/US thành chính sách shop Việt Nam |
| Hội thoại/nhu cầu | Turn/role/time, customer/conversation ID, budget scope, correction, source spans, expected actions riêng | Team viết scenario; shop đồng ý cung cấp vài ca đã ẩn định danh; biến thể có kiểm tra | Starter 12 hội thoại. Mở 40–60 tình huống dev theo 36 nhóm ca, không chỉ paraphrase một script |
| Đơn/case/tasks/events | Snapshot lúc mua, policy version, events có nguồn, owner/due/consent, trạng thái | Fixture có joins đầy đủ; sau đó shop export/mô tả thật | Starter 1 đơn lịch sử synthetic, 3 khách, 6 events. Mở 5–10 đơn và các case gắn được nguồn |
| Expected và review | Đáp án tiền, slot/state/action, field nguồn, reviewer/date, unresolved | Code oracle độc lập cho tiền; người phù hợp lập/duyệt semantics trước output model | Starter 18 quote labels và 12 behavior labels; 45 review tasks pending. Bổ sung holdout mới 12–20 ca |
| Evidence đánh giá | Inputs/hash, output/trace, phiên bản, lỗi, công sửa/time/token/USD, baseline cùng input | Instrument app và phiên thử thật khi sẵn | Bắt đầu vài tác vụ trọn vòng, tăng khi có thời gian; số dự toán không thay kết quả đo |

Không cần một corpus chat lớn để fine-tune hoặc lịch sử mua để huấn luyện propensity trong MVP. Dữ liệu ít nhưng đủ quan hệ, trạng thái thiếu và đáp án rõ có giá trị hơn nhiều dòng sản phẩm chỉ có tên/mô tả.

## 3. Nguồn cụ thể đã tìm và chuẩn bị

### Facts sản phẩm và kiến thức kỹ thuật

[Registry 11 nguồn](../data/sales/source-registry.json) lưu URL/phạm vi; [facts nháp](../data/sales/reference-facts.json) có locator và review pending. Nguồn mở được không tự có giấy phép dataset mở. Chỉ lưu facts/tóm tắt tự biên soạn; chưa giữ snapshot toàn trang để khôi phục quá khứ.

| Nguồn chính thức | Lấy phần nào | Không suy từ nguồn |
|---|---|---|
| [Apple 20W adapter](https://www.apple.com/shop/product/mwvv3am/a/20w-usb-c-power-adapter) | Tên, cổng, công suất, cáp bán riêng | Giá/tồn/bảo hành của shop Việt Nam |
| [Apple cáp 60W 1 m](https://www.apple.com/shop/product/mw493am/a/60w-usb-c-charge-cable-1-m) | Hai đầu nối, chiều dài, mức sạc và USB 2 | Hỗ trợ xuất hình hoặc mọi tốc độ sạc |
| [Apple C–Lightning](https://www.apple.com/shop/product/muq93am/a/usb-c-to-lightning-cable-1-m) | Đầu nối, chiều dài, mục đích sử dụng có điều kiện | Công suất/cặp tương thích chưa được kiểm tra |
| [Anker A2637 nguồn EU](https://www.anker.com/eu-en/products/a2637) | Model, công suất và giới hạn ghi riêng | Đồng nhất biến thể vùng/claim sạc nhanh mọi máy |
| [Anker A2147](https://www.anker.com/products/a2147) | Cổng, công suất/điều kiện nguồn | Có hàng ở shop hoặc cam kết tương thích toàn bộ |
| [iPhone 13](https://support.apple.com/en-us/111872), [iPhone 15](https://support.apple.com/en-mide/111831) | Facts theo model và điều kiện liên quan | Khách đang dùng model đó nếu chưa hỏi/xác nhận |
| [USB-IF](https://www.usb.org/sites/default/files/usb_type-c_language_product_and_packaging_guidelines_20230320.pdf) | Phân biệt đầu nối, giao thức và khả năng | Cứ cổng giống nhau là đã bảo đảm mọi chức năng |

Facts theo field cần có `value/status`, source/locator và reviewer. Tên hãng thật không được gắn vào một sản phẩm tưởng tượng để làm claim uy tín. Vì vậy corpus reference thật và workflow SKU giả lập của starter giữ riêng.

### Dữ liệu của shop: đường lấy khả thi

- **Sapo:** owner có thể [xuất sản phẩm](https://help.sapo.vn/xuat-file-san-pham) và [xuất đơn](https://help.sapo.vn/xuat-file-don-hang). Chọn đúng chi nhánh/variant; mapping “có thể bán” khác tồn vật lý. Đơn nhiều dòng phải giữ order ID/line join, không cộng lặp tổng đơn.
- **Shopify:** có [export product CSV](https://help.shopify.com/en/manual/products/import-export/export-products) để lấy catalog. Inventory/order/policy cần nguồn tương ứng từ owner; product export không tự chứng minh dữ liệu đang realtime.
- **Shop chưa có POS:** một bảng sản phẩm và policy họ xác nhận cũng đủ pilot nhỏ. Giữ mã hàng nội bộ, đơn vị, nguồn thời điểm và chỗ chưa rõ. Ảnh bảng giá/OCR chỉ dùng khi cần, rồi đối chiếu tay giá/đơn vị; không đưa OCR lên đường bắt buộc.

Các trang trên là **hướng dẫn lấy dữ liệu**, không phải dataset công khai cho tải về của shop khác. Hiện chưa có file owner export hoặc quyền truy cập shop; không liên hệ/gửi yêu cầu cho bên ngoài trong lần này.

### Gói yêu cầu shop tối thiểu để người dùng tự phối hợp

Đề nghị một shop đồng ý cung cấp: 12–20 mã hàng có biến thể, giá/có gồm thuế hay không, số lượng có thể bán và ngày cập nhật; policy giao/đổi/bảo hành và 1–2 ưu đãi; 5–10 tình huống tư vấn/hỗ trợ đã bỏ thông tin cá nhân; 3–5 đơn đã ẩn định danh nếu cần đối chiếu workflow. Không cần toàn bộ CRM hoặc thông tin thanh toán nhạy cảm.

Mỗi nhóm ghi mục đích, người xác nhận và phạm vi được dùng demo. Đây là bản danh sách chuẩn bị, chưa được gửi hoặc được shop chấp thuận.

## 4. Bộ dữ liệu đã tạo trong lần này

| Hạng mục | Có thật trong workspace | Ý nghĩa |
|---|---|---|
| Public facts | 11 nguồn, 5 sản phẩm, 2 thiết bị, pending review | Nền biên soạn catalog có căn cứ |
| Workflow fixture | 16 SKU, 8 policy, 3 khách, 4 vùng phí, 2 coupon, 1 lịch sử đơn synthetic | Shop giả lập thống nhất, có missing/zero/false riêng |
| Tình huống | 12 hội thoại, 6 events, 18 quote cases | Thử nhiều nhánh thay vì demo một câu hỏi cố định |
| Review | 45 task + template độc lập; **0 reviewed** | Phần phải có người kiểm tra vẫn mở |
| Adapter/importer hiện tại | Typed 0.2: 16 offers synthetic + 18 facts synthetic + 7 public facts, nguồn/joins/review | Preview/create-only atomic/replay trên demo riêng; không import derived quote/profile/case/task hoặc labels |
| Kiểm tra dữ liệu | 18 ca Decimal; 16 discount cross-check engine, hash/joins/schema/label separation không lỗi | Chưa phải kết quả sales UI/model/end-to-end |

[Data card và lệnh](../data/sales/README.md), [manifest](../data/sales/starter-v1/manifest.json), [report](../data/sales/starter-v1/validation-report.json). Sinh bằng CPU/Python, không API/model/GPU, không ghi DB đang test. Data luôn còn phân biệt technical validation với human approval.

## 5. Cách sinh thêm dữ liệu đủ khó

1. **Chốt một scenario spec trước:** nhu cầu, facts/offer/policy version, điều nào biết/chưa biết, đáp án và hành động được phép.
2. **Sinh biến thể có mục tiêu:** đổi budget scope, model giữa chừng, có sẵn cáp, phí chưa rõ, stock 0/unknown, price change, coupon hết hạn, owner/due thiếu. Cố tình giữ đủ điều kiện khác để không che lỗi đang kiểm tra.
3. **Sinh hội thoại theo role:** customer nói gì, staff đã xác nhận gì, assistant chỉ mới draft gì. Thêm lỗi gõ/cách nói “350k cả ship”; người kiểm tra bảo đảm không đổi nghĩa. Biến thể LLM nếu dùng đặt ở dev, lưu model/provenance, không làm oracle.
4. **Tiền bằng code:** từ dòng hàng/tỷ lệ/rounding/cap/phí tạo expected; đối chiếu cài đặt độc lập và vài phép tính tay. Không lấy câu trả lời LLM làm đáp án tiền.
5. **Semantics có người review:** compatibility/phạm vi policy/đúng câu hỏi/đúng lời hứa cần nguồn hoặc người phù hợp; accountant kiểm tiền không tự chứng nhận mọi đặc tính thiết bị.
6. **Tách eval:** starter/script đã biết là dev/demo; holdout phải có scenario mới và người lập expected trước output. Tách cả family/tình huống, không chỉ thay tên khách hoặc số tiền.

Chỉ `inputs` phù hợp tác vụ được đưa vào prompt; labels, recipe expected và design case không vào retrieval. Hoàn tất review lưu ngoài `starter-v1` vì builder tạo lại generated files. Bản gold tương lai cần hợp nhất review có chứng cứ, không đổi hàng loạt pending thành approved.

## 6. Chuẩn hóa và kiểm tra trước khi nhập

- Alias model/đầu nối có danh sách; không chắc thì hỏi. Giữ family/variant riêng, đơn vị cm/m/W và booleans rõ.
- Giá/tổng VND là integer, tỷ lệ bps; không float cho tiền. Nguồn USD/EUR giữ trong research nếu cần, không chuyển thành giá bán shop.
- Tồn phải có loại chỉ số, chi nhánh và observed_at. Missing/không quản lý tồn khác 0; không tự trừ reserved khi chưa có số đó.
- Policy có effective interval/source/version. Ship chưa xác định vùng thì unknown; thuế/phí khác chỉ 0 nếu shop đã xác nhận.
- Giữ joins shop–SKU–customer–conversation–quote–order–case–task; ID thuộc shop khác phải bị chặn ở server.
- Chỉ lấy các trường cần từ tin/đơn; dữ liệu cá nhân không vào index chung. Chọn case/data được phép dùng demo; token/key không vào file chia sẻ.
- Với facts thiếu/nguồn mâu thuẫn: lưu gap để xử lý, không tự hoàn thiện bằng suy đoán của model.

## 7. Demo quy trình và lợi ích cần thấy

**Cập nhật sau S4 (28/11):** S1 importer, S2 profile, S3 quote và [S4 care/handoff](sales-s4-care.md) đã có service/UI và evidence technical riêng. Native S4 demo đã chạy các nhánh sau mua/policy/handoff/reopen, giữ nguồn synthetic/manual; [packet](../evaluation/results/sales-workflow/s4-demo-handoff.json). Task dùng nhập tay có owner/hạn cụ thể, **chưa trích lời hứa F10**. Recipe 8 bước gốc vẫn `not_run_in_app`, không đổi thành đã chạy trọn 8 bước từ các test hoặc dữ liệu mới. Các mô tả baseline 0.3 phía dưới là snapshot trước S1–S4.

[Recipe 8 bước](../data/sales/starter-v1/demo-recipe.json) có trạng thái **not_run_in_app**. Dùng workspace riêng và clock fixture 27/11; các bước phải chạy thật khi service tương ứng được hoàn thiện. Không dùng expected file làm API response hoặc video giả.

| Cảnh | Dữ liệu và thao tác | Đáp án/hiện tượng mong đợi | Lợi ích có thể chứng minh |
|---|---|---|---|
| 1. Nhập shop | Catalog/policy/unknowns; shop xác nhận nguồn | Biết giá/tồn nào có, policy nào thiếu | Giảm công tìm/chắp dữ kiện, giữ chỗ chưa xác minh |
| 2. Tư vấn | Khách cần sạc+cáp, budget 350k cả ship; thêm nhánh đã có cáp | Hỏi field quyết định còn thiếu, không hỏi lại/ép mua cáp | Giảm lượt hỏi thừa và đề xuất sai nhu cầu trên case |
| 3. Báo giá | Hàng 220k + 110k, ship 20k, voucher 10% cap 30k | Tổng **320k**; còn thiếu điều kiện thì chưa chốt tổng | Tổng đúng và hiểu được điều kiện, không nhầm giá từng món với ngân sách cả giỏ |
| 4. Giá đổi | Inject 220k → 230k trước confirm | Báo giá mới **330k**, hiển thị tăng 10k, xác nhận lại | Phát hiện quote hết hiệu lực trong thử nghiệm |
| 5. Hết hàng | Inject stock=0, xem món thay thế 200k | Không hứa có hàng; giỏ thay thế **300k** nếu vẫn đủ điều kiện | Giữ nhu cầu/ngân sách khi xử lý sự cố, có lý do thay thế |
| 6. Xác nhận nháp | Hai request cùng idempotency key | Một draft; chưa giữ hàng/chưa payment | Tác vụ ghi ổn định, không nhân đôi do thao tác lặp |
| 7. Sau mua | Lịch sử synthetic + policy lúc mua, hỏi đổi/trạng thái | Trả điều có nguồn hoặc tạo case giao người; không dựng carrier status | Tiếp tục công việc cùng ngữ cảnh, không tự cấp ngoại lệ |
| 8. Việc đã hứa | Staff nói “chiều mai báo lại”, due/owner chưa rõ | Task proposed có nguồn, yêu cầu làm rõ, chờ staff xác nhận | Việc còn thiếu được ghi và theo dõi thay vì chỉ có câu chat |

Phần có thể dùng ở app 0.3: catalog/policy, reply drafts/manual edit, cart tiền hàng, followup thủ công và reload/export. Profile đa lượt, quote có ship/voucher, revalidate/idempotency, case/handoff và task trích tự động **chưa được thay bằng dữ liệu mới**; cần code/acceptance theo [feature spec](sales-feature-spec.md).

Giá trị khác biệt cần chứng minh là **nhu cầu đúng → tổng tiền đúng → xử lý thay đổi → bàn giao việc chưa xong** trong một hồ sơ. Các chức năng riêng lẻ đã có trên thị trường theo [research](sales-research.md); không dùng bộ demo để tuyên bố độc quyền.

## 8. Đo lợi ích bằng dữ liệu nào

| Câu hỏi | Cần ghi | Kết luận cho phép |
|---|---|---|
| Có giảm công tư vấn? | Cùng input/case, phút hoàn thành, lượt hỏi thừa, trường phải sửa của checklist/LLM/sản phẩm | Công/thời gian quan sát trên các phiên đã thử |
| Có tránh báo sai tổng? | Expected độc lập và output trace/fee/discount/quote version | Số ca sai đúng trên miền đã chạy, không phải tỷ lệ lỗi toàn shop |
| Có xử lý thay đổi tốt? | Event injection, quote trước/sau, confirm/retry logs | Phát hiện stale, có re-ack, không trùng draft trong ca thử |
| Có bàn giao đủ? | Packet, source IDs, reviewer đánh thiếu/méo context, owner/next action | Chất lượng bàn giao ở bộ reviewed |
| Có giúp nhớ việc? | Task proposed/confirmed/due/done, source role và giờ thực | Đúng task/nhắc việc quan sát, chưa suy tăng retention |
| Có tăng doanh thu/giữ khách? | Pilot shop thật, baseline, thời gian quan sát và yếu tố ảnh hưởng | Chỉ kết luận khi có dữ liệu phù hợp; hiện chưa có |

Không nhân tỷ lệ synthetic với GMV MoMo hoặc ghi số tiền “tiết kiệm doanh nghiệp” từ case cố ý cài lỗi. Có thể cho giám khảo xem một ca thành công, một ca thiếu thông tin và một ca dữ liệu thay đổi để đánh giá tính hữu ích.

## 9. Thứ tự hoàn thiện từ bộ hiện có

1. Reviewer phù hợp kiểm 5 reference products/2 devices và 8 policy fixture; accountant tự lập vài expected độc lập bằng [template](../data/sales/review-template.json), không nhìn labels trước. Chọn subset facts đủ để dùng.
2. **Đã đạt kỹ thuật ở mốc 1:** contract/adapter/importer 0.2 giữ facts/version/joins, nạp demo riêng, dry run/rollback/dedupe và compatibility/migration qua test. Không cần làm lại; xem [contract](sales-workflow-contract.md). Owner export adapter/shop data thật chưa có.
3. Hoàn thiện profile/quote/revalidate/handoff theo data và chạy các ca thiết kế còn thiếu; giữ timestamp fixture rõ khi coupon hết hạn theo thời gian thật.
4. Người khác viết holdout mới; chạy model cuối/baseline/phiên thử và thu evidence. Mở thêm SKU/scenario chỉ khi lỗi/data hiện tại đã được xử lý.
5. Nếu có shop đồng ý cung cấp export/ca thật, tạo version riêng, review/import, lặp lại quy trình và đo công việc. Chưa có thì trình bày đúng đây là demo kỹ thuật dựa workflow thực tế được mô phỏng.
