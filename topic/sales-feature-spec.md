# Đặc tả tính năng Trợ lý bán hàng

**Implementation bổ sung 28/11:** [audit và freshness.1](sales-progress-audit-2026-11-28.md) sửa lỗi P0 F01/F05/S5: input customer/staff đã commit nhưng chưa derive phải làm lựa chọn/quote cũ stale; server chặn tạo/xác nhận quote đến khi phân tích xong. Auth/replay đã commit giữ ưu tiên, draft AI không làm fact khách, no-op analysis không đổi tiền. [198+7 test, 111 DOM/HTTP](../evaluation/results/sales-freshness/report.json); đây là evidence kỹ thuật mới, không đổi 36 expected/review/status hoặc cổng model/browser/online.

**Thiết kế cập nhật ngày 27/11/2026, chưa phải kết quả nghiệm thu.** Đọc [nghiên cứu nhu cầu](sales-research.md) cho căn cứ, [sales-assistant](sales-assistant.md) cho F01–F13 và [implementation](sales-local-implementation.md) cho phần nền đã chạy. Hợp đồng dưới đây là **đích phát triển**, chưa khẳng định các trường/API đã tồn tại.

**Bổ sung cải tiến cùng ngày:** [bảy mốc còn lại](sales-improvement-roadmap.md) và [prompt triển khai](sales-milestone-prompts.md). Mục 13 bên dưới làm rõ invalidation, idempotency, gap và thiết lập shop; không thêm các phần P1 này vào cổng P0 mặc định.

**Hiện hành sau S6 local · 28/11:** [coverage 36 dòng tới kết quả test](../evaluation/results/sales-s6/coverage-execution.json), [report/phạm vi](sales-s6-evaluation.md): 30 technical đầy đủ, 2 partial SF12/SF36, 4 P1 F10 chưa triển khai, 0 reviewed; không đổi input/expected/review gốc. 188+7 test/104 DOM và 12 synthetic mới/49 assertion đã chạy. Model thật/reviewer/browser/người ngoài/container/online còn mở; các cập nhật mốc trước phía dưới là snapshot lịch sử, không thay trạng thái hiện hành.

**Implementation mốc 1:** [contract 0.2/importer/migration](sales-workflow-contract.md) đã chạy kỹ thuật; [coverage](../evaluation/sales-workflow/coverage.md) giữ đủ 36 ca với inputs/expected độc lập output, gaps và mốc phụ trách. 0/36 ca hành vi 0.2 đã nghiệm thu, review vẫn pending; 109+7 unit/data và 29 DOM/HTTP nền không thay các ca dưới đây.

**Cập nhật implementation S2 28/11:** [tư vấn UI/API](sales-s2-consultation.md) đã qua kỹ thuật trên synthetic (133+7 test, 43 DOM/HTTP gồm hồi quy); coverage hiện 10 technical pass chờ review, 3 partial, 23 chưa triển khai, 0 reviewed pass. Phần quote của SF04, input no-match gốc SF12 và fault/release SF36 vẫn giữ gap. Không dùng cập nhật này để gọi toàn bộ F01–F13 hoặc 36 ca đã reviewed.

## 1. MVP có thể hoàn thành

Implementation hiện tại được chốt riêng tại [biên bản 0.3](sales-local-implementation.md), có acceptance phần nền; tài liệu này vẫn là contract đích, **36 ca chưa mặc nhiên được chạy hoặc duyệt**. Không dùng counts unit/DOM thay các ca hành vi bên dưới.

Một shop, một ngành demo, một người bán dùng copilot trong bàn làm việc. Nhân viên nhập/paste tin khách có role/source rõ; AI soạn đề xuất, người bán duyệt. Đây là cách triển khai MVP được khuyến nghị. Webchat khách độc lập giữ trong tầm nhìn; nếu triển khai cần session/permission riêng, không chia sẻ workspace token của người bán.

Phân khúc cửa hàng bán lẻ nhỏ đã được người dùng chọn. Ngành phụ kiện điện thoại còn là đề xuất. Bắt đầu 12–20 SKU đầy đủ thuộc tính và vài model/use case; mở tới 30–50 sau khi luồng qua kiểm tra.

| Cụm công việc | Feature IDs | Định nghĩa hoàn thành |
|---|---|---|
| Hiểu nhu cầu và chọn hàng | F01, F02 | Nhớ dữ kiện đã xác nhận, hỏi thông tin quyết định còn thiếu, shortlist 2–3 lựa chọn đúng constraint hoặc giải thích không có |
| Báo giá rõ và chốt nháp | F04, F05, F06 | Tổng hàng–phí–giảm đúng code; quote có trạng thái/version; kiểm tra lại trước lưu order draft |
| Chăm sóc và bàn giao | F09 | Tra policy/đơn có quyền, ghi thiếu gì và giao việc cho người; không tự hứa hoàn/giao hàng |
| Phần nổi bật thêm khi P0 ổn | F10 lite | Từ lời hứa của người bán đề xuất task có nguồn, người duyệt, thời hạn đã làm rõ và trạng thái |

F03 kiểm tra tương thích ở miền nhỏ phục vụ F02; không cần một compatibility engine cho mọi thiết bị. F07 giỏ thay thế, F11 queue và F12 gap có thể phát triển trên cùng state khi còn thời gian. F08 margin/F13 chủ động chăm lại rộng giữ P2.

## 2. Hợp đồng dữ liệu chung

Starter đã chuẩn bị riêng ở [data/sales](../data/sales/README.md); [data plan](sales-data-plan.md) ánh xạ từng lớp với nguồn/cách sinh/demo. Đây là dữ liệu phát triển, không có nghĩa schema/services đích đã hỗ trợ đủ. Public facts và workflow synthetic tách riêng, labels chỉ cho evaluator.

Schema mới đề xuất `sales-workflow-0.2`, có migration/adapter cho scaffold `sales-workspace-0.1`. Không đổi `promotion-app-0.1` hoặc report/replay ưu đãi cũ để chứa trường sales.

| Đối tượng | Trường tối thiểu và ý nghĩa |
|---|---|
| `CatalogFact` | sku/variant, field, typed value, source ID/locator, observed_at, review status. Unknown khác false/0; thuộc tính quyết định mua phải có nguồn/giả định được shop duyệt |
| `OfferSnapshot` | sku, unit price, available quantity hoặc unknown, price/stock version, observed_at. Giá demo/tồn demo gắn synthetic |
| `Message` | conversation ID, sender role, text, received_at có timezone, source ID. Draft AI chưa gửi không được coi là lời khách/người bán đã xác nhận |
| `NeedProfile` | slots với value/status/evidence message IDs, hard constraints, preferences, conflicts, revised_at. Sửa dữ kiện giữ lịch sử |
| `Recommendation` | candidate IDs, passed/failed/unknown constraints, fact refs, câu hỏi còn thiếu; không chỉ một reply tự do |
| `PolicyVersion` | phạm vi, nội dung/điều kiện có cấu trúc khi cần, effective interval, nguồn, người duyệt. Case cũ gắn phiên bản lúc phát sinh nếu có |
| `Quote` | lines, currency, discount basis, phí/tax policy, coupon/reference version, totals hoặc unknown, input versions, expiry, status/limitations |
| `OrderDraft` | quote ID/hash, snapshot lines/totals/policy versions, confirmation actor/time, idempotency key; stock_reserved=false và payment chưa kết nối |
| `SupportCase` | khách/đơn trong workspace, issue, evidence, đã xử lý gì, thiếu gì, next action, owner, status |
| `CommitmentTask` | source message/span/role, action, owner, due time/window hoặc needs clarification, customer/case link, reviewer, status |

Không cần thu số điện thoại/địa chỉ chi tiết để so sản phẩm. Với phí theo khu vực, hỏi vùng giao đủ để áp rule; địa chỉ hoàn chỉnh chỉ khi tạo đơn có nhu cầu. Quyền đọc customer/order nằm ở server, không dựa câu “tôi là khách A” trong chat. Scaffold hiện có chủ yếu là seller workspace, chưa chứng minh shopper identity/session.

## 3. F01 — Hồ sơ nhu cầu và câu hỏi kế tiếp

**Trigger:** tin mới hoặc khách sửa yêu cầu. Input gồm tin hiện tại, các facts khách đã xác nhận và snapshot catalog liên quan. AI đề xuất slot updates; validator/state service quyết định cập nhật.

Ví dụ slot: loại hàng/use case, model thiết bị, món đã có, ngân sách tổng, số lượng, ưu tiên, khu vực giao/nhận tại shop khi cần tính phí. Nguồn của mỗi value phải trỏ về tin khách hoặc thao tác xác nhận của nhân viên. Không lấy câu AI đề xuất làm fact.

Quy tắc chọn câu hỏi bằng code:

1. Có mâu thuẫn ảnh hưởng quyết định → hỏi xác nhận mâu thuẫn trước.
2. Thiếu điều kiện làm một món có thể không dùng được → hỏi model/use case hoặc dữ liệu liên quan.
3. Thiếu điều kiện khiến chưa so ngân sách/tổng tiền được → hỏi budget scope/ship zone phù hợp giai đoạn.
4. Đủ để chọn → trả shortlist, không hỏi tiếp chỉ để hoàn thành biểu mẫu.

Mặc định một câu chính mỗi lượt; tối đa hai nếu liên quan chặt và cần cùng lúc. Không bắt buộc hỏi lại ngân sách nếu đã biết, không hỏi địa chỉ khi khách mới tìm hiểu. “Khoảng 350k” là preference range chưa chốt; “tối đa 350k cả ship” là hard constraint rõ. Chưa rõ thì giữ trạng thái, không tự thêm tolerance.

**Ví dụ synthetic:** khách đã nói iPhone 15, có cáp, ngân sách tối đa 350.000 cả ship; trợ lý không gợi mua thêm cáp và chỉ hỏi khu vực giao nếu phí chưa xác định. Nếu khách sửa thành model khác, selection/quote phụ thuộc model phải tính lại.

**Nghiệm thu:** giữ đúng correction, không hỏi trùng, không mất hard constraint, biết dừng hỏi và biết chuyển người khi catalog không đủ. Không cần predictor “khả năng mua” hoặc tối ưu information gain bằng model được huấn luyện.

## 4. F02/F03 — Chọn hàng và giải thích đánh đổi

Candidate pipeline: active/availability policy → hard constraints → compatibility facts/rules → budget nếu tính được → preferences. Rule có kết quả `pass`, `fail`, `unknown`; unknown không biến thành pass.

Chỉ dùng keyword matching để retrieval, không coi điểm trùng từ khóa là độ phù hợp đầy đủ. Ranking minh bạch: lọc hard constraints trước; preference score đơn giản có lý do; tie-break ổn định theo tổng tiền biết được rồi SKU. Không gọi là lựa chọn tốt nhất toàn thị trường.

Hai nhóm đầu ra: **đáp ứng dữ kiện đã kiểm tra** và **cần xác nhận thêm**. Item hết hàng không xuất hiện như mua ngay; item unknown stock có thể cho nhân viên xem nhưng không hứa có sẵn. Demo mặc định không bán âm/preorder; nếu shop muốn thêm, phải có policy/status riêng.

Mỗi thẻ hiển thị đáp ứng nhu cầu nào, điểm đánh đổi, giá có phạm vi và nguồn facts cần thiết. LLM chỉ diễn giải các lý do đã cấp; giá/tồn/quote render từ dữ liệu server. Kiểm tra ID hợp lệ không đủ để đảm bảo một câu văn AI đúng mọi nội dung; các claim quan trọng phải cấu trúc/gắn fact hoặc chờ người duyệt.

**Không có sản phẩm phù hợp:** trả constraint chặn có chứng cứ. Có thể đề xuất người dùng cân nhắc một thay đổi, ví dụ chọn nhận tại shop hoặc bỏ một preference. Không tự tăng budget, đổi model hoặc gợi hàng incompatible để có kết quả.

Compatibility chỉ xác nhận yêu cầu cụ thể: đầu nối, giao thức, chức năng cần và giới hạn đã biết. Không suy sạc nhanh/truyền hình từ chữ USB-C; kiến thức kỹ thuật có căn cứ ở [research](sales-research.md#2-bằng-chứng-về-vấn-đề-và-giới-hạn-áp-dụng). Nếu chỉ xác minh sạc cơ bản thì không quảng bá đã xác minh mọi chức năng.

## 5. F04/F06 — Báo giá và ưu đãi

Quote service là **code mới**, gọi engine ưu đãi hiện có trên reference đã duyệt; LLM không tính giá. Bản đầu một voucher shop/quote, áp toàn bộ tiền hàng theo policy synthetic rõ ràng. Voucher theo SKU/ngành hàng, sponsor khác, stacking hoặc cashback khác discount giữ ngoài miền tới khi có contract. Không lấy ưu đãi MoMo công khai chưa duyệt thành voucher shop có quyền cấp.

Với policy demo xác nhận giá hàng đã gồm thuế và giảm trên tiền hàng:

```text
items_subtotal = sum(unit_price * quantity)
discount = promotion_engine(approved_policy, approved_basis, context)
payable = items_subtotal - discount + shipping_fee
```

Tất cả VND nguyên, theo rounding/cap đã duyệt. Thuế/phí khác chỉ bằng 0 khi policy xác nhận đã bao gồm/không thu; missing không tự thành 0. Cơ sở tính voucher không tự gồm ship. Chưa có quy tắc nguồn tiền/đối tượng/lượt thì giữ chưa xác định, không ép eligible.

| Trạng thái quote | Điều kiện | Hiển thị/hành động |
|---|---|---|
| `ready_for_draft` | Đã có giá/phí/basis/policy, constraint bắt buộc đã giải quyết trong snapshot | Xem tổng và tạo đơn nháp; ghi chưa giữ hàng/chưa thanh toán |
| `needs_clarification` | Thiếu giá, phí, điều kiện hoặc không tính được ưu đãi định chọn | Hiện phần biết được và câu hỏi/việc còn thiếu; chưa hứa tổng cuối |
| `stale` | Hết hạn hoặc có thay đổi đầu vào liên quan | So bản cũ/mới, yêu cầu xác nhận lại trước tạo nháp |
| `blocked` | Không có policy được duyệt, cơ chế ngoài miền, input hỏng hoặc hard constraint đã biết vi phạm như thiếu tồn/vượt budget | Có thể xem số tiền đã tính được cùng lý do, nhưng chặn confirm draft tới khi người dùng xử lý/xác nhận phương án mới |

Nếu discount chưa rõ nhưng hàng/ship đã biết, có thể hiển thị tổng chưa dùng voucher. Muốn dùng tổng đó làm quote chính thức, người dùng chọn rõ **không áp voucher** và tạo version mới; không tự đổi unknown thành ineligible. Thu hẹp scope phải giữ trên report.

**Ví dụ synthetic:** hàng 220.000 + 110.000 = 330.000, ship 20.000, voucher 10% cap 30.000 → discount 30.000, payable 320.000. Nếu thiếu ship, không hiển thị 300.000 là tổng cuối. Ngân sách 350.000 cả ship phải so với payable đủ điều kiện, không chỉ giá từng SKU.

## 6. F05 — Xác nhận nháp và báo thay đổi

Trước xác nhận, server đọc lại version giá/tồn/policy, eligibility inputs, quote expiry và quantity. Snapshot cũ được giữ để giải thích thay đổi. Chính sách demo là báo giá không khóa giá: nếu thay đổi liên quan thì tạo quote mới, trả delta và yêu cầu xác nhận lại; không silently áp thay đổi hoặc dùng giá cũ.

Khóa giá hoặc giữ hàng là nghiệp vụ khác. MVP giữ `stock_reserved=false`; quote còn hạn không đảm bảo có hàng lúc giao. Không tự trừ tồn cho mọi draft hoặc gọi draft là order paid. Nếu sau này cần reservation, phải có transaction/expiry/release riêng; không nằm trong test concurrency production hiện tại.

`POST confirm-draft` đề xuất nhận quote ID/version và idempotency key. Cùng key + cùng payload trả cùng order; cùng key khác payload trả conflict. Server kiểm tra + lưu draft trong một thao tác store phù hợp để tránh hai request vượt bước kiểm tra; optimistic version chỉ là một phần, không tự thay idempotency.

Order draft lưu snapshot, confirmation actor/time, amount basis và limitations. UI có thể sửa thành quote/draft version mới; không sửa ngầm lịch sử. Người dùng xác nhận nháp không có nghĩa đã xác nhận thanh toán, giao hàng hoặc gửi tin cho khách.

## 7. F07 — Phương án thay thế theo tổng tiền

P1: khi khách chủ động muốn giảm tổng tiền, so tối đa vài giỏ hữu hạn dùng SKU đã xác minh. Giữ hard constraints; loại món không cần. Hiển thị total cũ/mới, phí/discount và phần đánh đổi. “Đạt ngưỡng voucher” không tự là “tiết kiệm”.

Case synthetic: giỏ gốc 280.000 + ship 20.000 = 300.000. Thêm món 60.000 để nhận giảm 30.000: tổng mới 330.000; hệ thống phải nói tăng 30.000, không gọi tiết kiệm. Giỏ không có món thay thế phù hợp thì báo không tìm được trong tập đã xét. Không tối ưu toàn cục hoặc dạy model tự giải bài toán tiền.

## 8. F09 — Chăm sóc theo đơn và policy

**Implementation 28/11, mốc 4:** [F09 đã qua kỹ thuật UI/API](sales-s4-care.md), [evidence S4](../evaluation/results/sales-workflow/s4-checks.json). 6 care P0 SF25–SF30 đạt technical synthetic, còn review/visual/model/host. Thêm task nội bộ thủ công và gap review cơ bản SF35; **chưa F10 extraction**, SF31–SF34 không tính pass. Coverage hiện hành 30 technical/2 partial/4 chưa làm/0 reviewed, không thay expected hoặc review gốc.

Phân loại tối thiểu: hỏi thông tin/chính sách, hỏi trạng thái đơn, đổi/trả/bảo hành, cần gặp nhân viên. Không cần sentiment score để quyết định có hỗ trợ hay không.

1. Lấy đúng customer/order trong workspace có quyền; thiếu mã đơn thì hỏi, không liệt kê đơn của người khác.
2. Trả trạng thái từ order/event nguồn có timestamp. Chưa nối carrier thì nói dữ liệu hiện có, không tự sáng tạo “đang giao”.
3. Lấy policy phù hợp sản phẩm/thời điểm theo dữ liệu lưu. Thiếu phiên bản lúc mua hoặc cần ngoại lệ → tạo case cho người xử lý, không tự áp policy mới để từ chối quyền lợi cũ.
4. Đưa câu trả lời/việc tiếp theo có nguồn; chỉ kết luận điều kiện thông thường trong miền đã xác minh. Đổi/hoàn/phê duyệt bồi thường vẫn là hành động riêng có người xác nhận.

Handoff packet: mục tiêu/vấn đề, customer/order IDs có quyền, facts và nguồn, điều đã trao đổi/làm, unknowns, lý do chuyển, next action, owner/status. Phân biệt khách yêu cầu gì với shop đã đồng ý gì. Không tự đóng case vì AI viết được một đoạn trả lời.

MVP case lifecycle đề xuất: `new → assigned → waiting_customer hoặc waiting_shop → resolved`; cho reopen với lý do. Tình huống chỉ có manual events phải gắn nguồn đó; không hiển thị như event vận chuyển tự động.

## 9. F10/F11/F12 — Theo sát việc còn thiếu

**F10 lite:** AI đề xuất task chỉ từ lời người bán đã nói/nhân viên xác nhận, có role và span nguồn. Câu “shop nhớ gọi em chiều nay nhé” là **yêu cầu của khách**, chưa phải lời shop hứa. Câu draft chưa gửi cũng chưa là cam kết.

Task lifecycle: `proposed → confirmed → done hoặc cancelled`, có trạng thái quá hạn suy từ due/clock. Owner/due thiếu thì yêu cầu bổ sung; “chiều mai” theo timestamp tin và Asia/Saigon nhưng không tự gán giờ 14:00. Có thể giữ time window để người bán chọn/duyệt. Khách từ chối liên hệ không ngăn task nội bộ kiểm tra hàng, nhưng ngăn coi đó là quyền gửi follow-up ra ngoài. MVP chỉ nhắc trong bàn làm việc.

**F11:** queue rule-based theo tình trạng rõ: chưa phản hồi, thiếu dữ kiện quan trọng, quote stale, chờ shop, task quá hạn. Ưu tiên có lý do/age/owner; không gắn xác suất mua hoặc đánh giá khách khó tính. “Đã biết giá nhưng chưa chốt” chưa tự là ca thất bại cần giảm giá.

**F12:** gap record gồm câu hỏi/source IDs, field thiếu hoặc policy conflict, số lần quan sát nội bộ, owner và trạng thái. Có thể gom câu giống nhau; `proposed → reviewed → published` trước khi đưa vào kiến thức chung. Một lời khách hoặc câu AI trả không được tự thành policy. Số lần synthetic không được báo là tần suất nhu cầu thị trường.

## 10. Giao diện và kiến trúc gọn

Một bàn làm việc với hội thoại ở trái, thẻ nhu cầu/lựa chọn/báo giá ở giữa, việc cần xử lý ở phải; trên mobile chuyển tab theo tác vụ. Nút chính: **Soạn trả lời, Tính báo giá, Tạo đơn nháp, Chuyển người xử lý, Hẹn xử lý**. Tab ưu đãi nâng cao chứa reference/config/witness cũ. Khách không cần thấy hash/schema/trace engine; người bán mở chi tiết khi kiểm tra.

API/service đích: conversation + slot updates; recommendations; quote create/revalidate; confirm draft; support case/handoff; task propose/confirm/complete. Đặt trong namespace sales hiện có qua version/adapter sau khi đọc code; chưa có yêu cầu tạo một backend khác.

AI chỉ trả proposal typed có evidence; server chọn dữ liệu, tính toán và thực thi transition. Model không có SQL/code/action tự do. Catalog 12–50 SKU bắt đầu bằng FTS/tags + typed filtering; vector retrieval chỉ khi đo thấy cần. Một model adapter dùng lại, không xây nhiều agent.

Mỗi lượt dùng profile/state và phần catalog/policy cần thiết, không đưa toàn bộ lịch sử/khách vào prompt. Cache proposal theo input/data/model/prompt/schema; confirmation/revalidation luôn dùng dữ liệu mới, không dùng cache cũ để quyết định. Model lỗi vẫn xem/sửa dữ liệu và tính quote bằng code được; UI gắn rõ manual/rules/test double/AI thật.

Ngân sách API toàn dự án khoảng 5 USD: giữ ledger/quota chung, không dùng một quota mới làm vượt tổng; ghi cost/latency thật. Chưa có provider thì test double chỉ kiểm tra integration. Không cần GPU thường trực hoặc fine-tune để đạt scope này.

## 11. Danh mục 36 ca nghiệm thu cần xây

Đây là **ca thiết kế chưa chạy**, không phải gold đã human review. Đủ để biên soạn fixtures dev; holdout cần người khác viết mới, không lấy nguyên bảng công khai này rồi gọi chưa thấy.

| Nhóm | Ca phải có |
|---|---|
| 01–06 · Nhu cầu | Tin đầu thiếu model; đã có budget không hỏi lại; khách sửa model; budget cả ship; câu AI chứa fact giả không vào profile; khách chỉ xem và muốn dừng |
| 07–12 · Lựa chọn | Hard constraint fail; compatibility unknown; đã có cáp không gợi thêm; hết hàng; unknown stock không hứa có; không có lựa chọn phải nêu constraint chặn |
| 13–18 · Tiền | Fixed threshold; percentage cap/rounding; ship unknown; missing voucher predicate; giá bán đã gồm thuế được xác nhận; thêm hàng đạt voucher nhưng tổng cao hơn |
| 19–24 · Quote/đơn | Giá đổi; tồn đổi; coupon/policy hết hiệu lực; quote hết hạn; double confirm cùng key; cùng key payload khác hoặc hai request cùng version |
| 25–30 · Chăm sóc | Mã đơn sai; truy cập chéo khách/workspace; không có carrier event; policy lúc mua khác hiện tại; yêu cầu hoàn cần người xử lý; reopen giữ context |
| 31–36 · Task/gap/lỗi | Lời khách yêu cầu chưa là lời shop hứa; draft chưa gửi; due mơ hồ/timezone; task nội bộ khác quyền liên hệ; gap cần duyệt; provider timeout/quota không làm mất draft |

Expected tiền tính độc lập bằng integer/Decimal/phép tính reviewer; expected semantics do người lập kiểm tra trước khi xem output. Với scope compatibility nhỏ, từng cặp có fact nguồn và reviewer; không dùng model tự chấm. Các ca R1 ưu đãi cũ vẫn chờ đúng người duyệt.

## 12. Đo giá trị và cổng phát hành

| Chỉ số | Cách đo có thể làm |
|---|---|
| Hoàn thành tác vụ đúng | Số scenario đạt toàn bộ điều kiện / số scenario áp dụng, tách tư vấn/quote/care |
| Câu hỏi hữu ích | Hỏi đúng field cần thiết, hỏi thừa/trùng, bỏ sót field bắt buộc; không chỉ thưởng ít câu |
| Ràng buộc và nguồn | Số item vi phạm hard constraint, unknown bị trình bày như chắc, claim không có fact; báo tử/mẫu |
| Quote chính xác | Amount/fee/discount/total khớp oracle, thiếu dữ kiện đúng trạng thái, stale được phát hiện |
| Công người bán | Trường/câu phải sửa và thời gian trọn tác vụ trên cùng input với checklist hoặc LLM baseline |
| Handoff/task | Thiếu/méo context, nhầm request với promise, owner/due sai, task được xác nhận/tái mở |
| Vận hành | Latency/token/USD thật, duplicate drafts, isolation, khôi phục và lỗi provider |

Giữ cùng thông tin đầu vào/độ khó cho các baseline, không rò expected. Demo synthetic chỉ chứng minh khả năng kỹ thuật trong miền; không suy tác động conversion/GMV. Các chỉ số adoption/retention cần người dùng và thời gian quan sát thật, không dựng từ unit test.

Cổng P0: không lỗi tiền/constraint/claim trọng yếu quan sát trên bộ reviewed đã chạy; quote thiếu/stale không thành ready; không trùng đơn do confirm lặp; không lộ dữ liệu chéo; người bán hoàn thành một vòng có model phục vụ thật khi có provider. Nếu chỉ có test double/manual thì ghi đúng phạm vi và giữ cổng model mở. Cổng online/browser/storage và bài nộp vẫn cần bằng chứng riêng.

## 13 Làm rõ hợp đồng cho các cải tiến

### Thay đổi nhu cầu và kết quả phụ thuộc

Lưu nguồn và lịch sử sửa slot. Model/use case, hard budget, số lượng, món đã có hoặc vùng giao thay đổi phải xét lại recommendation/quote có phụ thuộc. Bản cũ vẫn đọc được nhưng không dùng để confirm như còn hiệu lực. Không dùng riêng workspace version làm version kinh doanh: thêm task/đổi giọng câu trả lời không tự là đổi giá. MVP có thể invalidate bảo thủ theo các version dữ liệu liên quan, nhưng cần ghi rõ lý do.

Thẻ so sánh trả structured reasons/fact refs; lý do từ LLM không được vượt facts cấp vào. Kết quả no-match chỉ nói ràng buộc chặn trong catalog đã xét; thiếu thông số không được kết luận chắc là không tương thích. Giữ hai trạng thái fail và unknown riêng cả trong copy text.

### Replay xác nhận và tính nguyên tử

Idempotency key có scope workspace/operation và payload hash chuẩn hóa. Sau kiểm quyền, **tra kết quả cùng key trước khi từ chối vì expected_version cũ**: replay cùng payload trả đúng order snapshot đã tạo, không tạo lại dù quote sau đó hết hạn. Cùng key khác payload trả conflict, không sửa đơn cũ. Không đưa token hoặc timestamp retry không liên quan vào payload hash.

Hành động mới phải kiểm quote chưa dùng, expiry, data versions, constraints và quyền, rồi lưu order/quote-confirmation/idempotency/audit trong một transaction hoặc CAS commit nguyên tử. Hai key khác nhau không được tạo hai order từ cùng một quote; xử lý theo một quy tắc rõ và kiểm concurrency. Không làm chuỗi check/save ở client hoặc ghi idempotency sau khi order đã commit riêng.

API draft cũ cần semantics tương thích rõ; không cho lách cổng quote mới bằng endpoint cũ. Các bản nháp lịch sử có nhãn legacy/tổng tiền hàng, không tự nâng thành ready quote đủ phí.

### Dữ liệu thiếu và thiết lập shop

Gap thực phát sinh gồm entity/field, câu hỏi/evidence, dependency đang bị chặn, count nội bộ, owner/status. Checklist field trống hiện có chưa thay thế gap log. Bổ sung chỉ được publish qua reviewer phù hợp; giá/tồn do shop sở hữu, không lấy từ web hãng hoặc lời khách.

P1 ưu tiên hàng chỉ áp sau hard constraints; phân biệt không chủ động gợi ý với block toàn bộ theo thiết lập shop được xác nhận. Thiết lập giọng chỉ đổi cách diễn đạt, không đổi facts, tiền hay policy. Cache phải đổi khi cấu hình liên quan thay đổi. Không cần thêm một framework agent/skill.

Góc thử dùng workspace demo mới, seed/event có provenance synthetic và scope riêng. Preview không ghi; import lỗi không để dữ liệu nửa chừng. Expected/labels không được đưa vào runtime hoặc phản hồi như kết quả đã tính.

## 14 Thứ tự triển khai và bàn giao

[Bảy mốc còn lại](sales-improvement-roadmap.md#5-bảy-mốc-phát-triển-còn-lại) thay dự toán cũ: S0/S1 → S2 → S3 → S4 → S5 → S6 → S7, 48 giờ kỹ thuật + 6 giờ dự phòng. Mỗi mốc có một lát UI/API và evidence, không dồn toàn bộ UI về cuối. [Prompt](sales-milestone-prompts.md) yêu cầu đọc code/report hiện hành và giữ DB/server người dùng.

Chưa đưa live multi-channel, reservation phân tán, tự hoàn tiền, thuế, propensity, gửi tự động hoặc fine-tune vào phạm vi. Lần nghiên cứu này chỉ cập nhật thiết kế/kế hoạch; không tạo bằng chứng runtime mới.
