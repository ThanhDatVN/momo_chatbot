# Trợ lý bán hàng cho cửa hàng bán lẻ nhỏ

**Tiến độ implementation mới nhất 28/11:** [bảng đủ 7 mốc, bugfix và cổng còn mở](sales-progress-audit-2026-11-28.md). S1–S5 đã chạy local và có bản sửa freshness.1 (198 Python/7 data/111 DOM): không dùng quote cũ khi còn tin chưa phân tích. S6 external gates và S7 PREPARED_INCOMPLETE giữ nguyên; archive chưa chứa bản sửa. Coverage 30 full/2 partial/4 F10 chưa làm/0 reviewed; model thật/browser/người ngoài/online chưa đạt. Các khối nghiên cứu và snapshot dưới đây không thay trạng thái hiện hành này.

**Định hướng cập nhật 27/11/2026 theo yêu cầu người dùng.** Sản phẩm mở rộng sang tư vấn, hỗ trợ chốt đơn và chăm sóc khách hàng. Bộ kiểm chứng ưu đãi hiện có trở thành **một module**. Người dùng đã chọn phân khúc **cửa hàng bán lẻ nhỏ**; ngành hàng cụ thể chưa chốt. Phụ kiện điện thoại là đề xuất cho demo, không phải lựa chọn đã được người dùng xác nhận.

Các tính năng dưới đây là thiết kế và giả thuyết cần kiểm tra. Đã có scaffold `app/sales` qua đọc code ngày 27/11; **chưa nghiệm thu bộ tính năng sales hoàn chỉnh**. M0–M7 và kết quả kỹ thuật trước đây thuộc module ưu đãi. Không thay server/DB local trong lần nghiên cứu này. [Nghiên cứu sâu](sales-research.md) sở hữu bằng chứng; [đặc tả hoàn thiện](sales-feature-spec.md) sở hữu hành vi/data/trạng thái/36 ca nhận. Bảng F01–F13 ở đây giữ ưu tiên và phạm vi.

## 1. Sản phẩm cần hoàn thành công việc gì

**Cập nhật implementation sau bản nghiên cứu:** app 0.3.0 đã chạy acceptance phần nền: 93 test Python + 7 dữ liệu, 21 Sales DOM/HTTP scenarios. [Biên bản code thực có và phần còn thiếu](sales-local-implementation.md) phân biệt keyword draft/line totals/task nhập tay với F01–F13 đích; không đánh dấu S0–S7 hoặc 36 ca đã xong. Các mô tả scaffold/chưa chạy trong bản nghiên cứu bên trên là quan sát trước lần acceptance này.

**Giúp một cửa hàng nhỏ biến yêu cầu của khách thành một phương án mua phù hợp, một báo giá kiểm tra được và một đơn nháp rõ ràng; sau đó theo sát việc cần xử lý cho khách.** Chủ shop thấy dữ liệu và hành động đề xuất trước khi xác nhận. Khách mua hàng có thể tự hỏi/so sánh trong webchat; trường hợp thiếu thông tin hoặc cần ngoại lệ chuyển nhân viên kèm ngữ cảnh.

Đơn vị giá trị là một cuộc tư vấn được xử lý tới bước tiếp theo có căn cứ: biết cần hỏi gì, chọn hàng nào, giá cuối bao nhiêu, điều kiện nào còn thiếu và ai xử lý tiếp. Không lấy số lượng câu trả lời hoặc số tính năng làm kết quả kinh doanh.

## 2. Căn cứ nhu cầu và bối cảnh cạnh tranh

Các nguồn được mở/đối chiếu ngày 27/11/2026. Đây là bằng chứng nhà cung cấp công bố về nhu cầu/chức năng; chưa phải khảo sát độc lập cửa hàng mục tiêu của đội.

| Nguồn | Điều nguồn trực tiếp hỗ trợ | Hàm ý thiết kế của đội |
|---|---|---|
| [MoMo Doanh Nghiệp](https://www.momo.vn/dtdn) | Quản lý cửa hàng/doanh thu, tương tác khách, nhắn chăm khách quen và phát hành ưu đãi được công bố | Có điểm gắn với merchant; chưa chứng minh MoMo thiếu trợ lý này hay cho đội quyền truy cập dữ liệu/API |
| [Sapo Social](https://help.sapo.vn/tong-quan-ve-kenh-ban-hang-social-mang-xa-hoi) | Nêu quá tải/bỏ sót tin nhắn, sai sót ghi đơn thủ công và thông tin phân tán | Cần một hồ sơ công việc xuyên suốt hội thoại–báo giá–đơn, thay vì chỉ sinh câu trả lời |
| [Sapo cảnh báo đơn rơi](https://help.sapo.vn/cau-hinh-canh-bao-don-roi-trong-chat-omniai) | Đã có cảnh báo chưa phản hồi, có dấu hiệu mua nhưng chưa tạo đơn, đơn chưa đẩy vận chuyển | Nhắc đơn không phải tính năng mới; nên gắn việc cần làm với lý do và bằng chứng cụ thể |
| [Sapo nhắc đơn chưa hoàn tất](https://help.sapo.vn/kiem-tra-don-hang-chua-hoan-tat-va-gui-mail-nhac-khach-hang-hoan-tat-don-hang-website-sapo) | Có nhắc thủ công/tự động với đơn chưa hoàn thành thanh toán | Tránh xây toàn bộ giá trị quanh một lời nhắc chung; chỉ đề xuất phản hồi phù hợp ngữ cảnh và sự đồng ý của khách |
| [Shopify Inbox suggested replies](https://help.shopify.com/en/manual/inbox/chat-settings-and-appearance/suggested-replies) | Câu trả lời dựa dữ liệu shop; thiếu dữ liệu có thể không sinh được; người bán cần kiểm tra tính đúng | Cần trạng thái thiếu dữ liệu, nguồn theo trường và chuyển người phụ trách |
| [Shopify Sidekick](https://help.shopify.com/en/manual/ai-powered-tools/sidekick) | Trợ lý làm việc với dữ liệu cửa hàng, trình thay đổi cho người dùng xem trước khi áp dụng | Copilot thao tác trên dữ liệu/đơn không mới; phạm vi hẹp và khả năng kiểm tra phải tạo khác biệt thực dụng |
| [Sapo chatbot](https://www.sapo.vn/phan-mem-chat-bot.html) | Công bố tư vấn, chốt đơn, CSKH, trả lời sản phẩm/giá/chính sách/trạng thái và chuyển nhân viên | Không định vị tính mới bằng chatbot tiếng Việt, RAG, trả lời 24/7 hay tạo đơn từ chat |

Chưa có số liệu đủ để khẳng định tỷ lệ bỏ đơn, sai báo giá, lời hứa bị quên hoặc mức tăng doanh thu ở phân khúc cụ thể. Các tình huống đó trong thiết kế cần phỏng vấn/thử thật; không chuyển nhận xét marketing thành tần suất lỗi doanh nghiệp.

## 3. Các ý tưởng tính năng và cách làm

P0 là đường hoàn thành bản thi. P1 chỉ thêm sau khi P0 dùng được. P2 là hướng mở rộng, không cam kết trong hạn hiện tại. Mức mới lạ dưới đây là **cách kết hợp đề xuất**, không phải tuyên bố chưa ai làm.

### Tư vấn giúp khách chọn đúng

| ID / ưu tiên | Tính năng | Ví dụ và giá trị | Data/kỹ thuật cần có |
|---|---|---|---|
| F01 · P0 | **Hồ sơ nhu cầu và câu hỏi kế tiếp** | Khách cần sạc nhưng chưa nói thiết bị; hỏi đúng model/nhu cầu thay vì gửi một danh sách dài. Thấy đã biết gì, thiếu gì | Trích structured slots, lưu state, rule chọn câu hỏi theo điều kiện còn thiếu; không cần huấn luyện predictor |
| F02 · P0 | **So sánh 2–3 phương án có lý do** | Chỉ rõ phương án nào đúng ngân sách/nhu cầu, phương án nào chưa đủ dữ kiện hoặc có đánh đổi | Catalog có nguồn, lọc typed constraints trước; AI giải thích các kết quả code đã chọn. Chưa có dữ liệu tương thích thì không kết luận chắc |
| F03 · P1 | **Kiểm tra món đi kèm có phù hợp** | Sạc–cáp–thiết bị hoặc phụ kiện đúng phiên bản; phát hiện cần thêm một thành phần để sử dụng | Ma trận quy tắc nhỏ do đội kiểm tra từ tài liệu hãng; không suy chỉ từ tên sản phẩm hay công suất danh nghĩa |

### Bán hàng với báo giá có thể đối chiếu

| ID / ưu tiên | Tính năng | Ví dụ và giá trị | Data/kỹ thuật cần có |
|---|---|---|---|
| F04 · P0 | **Báo giá cuối có điều kiện rõ** | Tách tiền hàng, phí giao, giảm giá, tổng trả; hỏi dữ kiện voucher còn thiếu. Không nói giá chắc chắn nếu phí hoặc điều kiện chưa biết | Quote service mới + engine ưu đãi hiện có; giá/tồn/phí có version. Engine cũ chưa tính SKU/ship/tổng đơn |
| F05 · P0 | **Chốt đơn nháp và kiểm tra lại trước xác nhận** | Khách đã chọn nhưng giá/tồn/voucher đổi: báo phần thay đổi và xin xác nhận lại; không dùng báo giá cũ | Quote snapshot/hash, thời hạn hiệu lực, revalidation, order state và idempotency. Cần code mới |
| F06 · P0 · tái sử dụng | **Thiết lập và kiểm chứng ưu đãi** | Chủ shop duyệt một chính sách, kiểm tra cấu hình, xem ca cấp thừa/thiếu; lúc báo giá dùng policy đã duyệt | Giữ module M0–M7; thao tác cấu hình ở màn quản trị, không bắt khách mua đọc schema hoặc chạy preflight |
| F07 · P1 | **Giỏ thay thế theo tổng tiền** | Khách thấy đắt: so phương án ít tốn hơn hoặc món thay thế phù hợp. Thêm món để đủ voucher chỉ gợi ý khi tổng phải trả/nhu cầu thật có lợi và khách chọn | Tính tổng từng giỏ bằng code, một ưu đãi/giỏ; không tự xếp chồng, không tự thêm hàng, không gọi đó là tối ưu toàn cục |
| F08 · P2 | **Kiểm tra mức giảm theo biên đóng góp** | Nhắc chủ shop khi giá sau giảm thấp hơn mức đã đặt | Giá vốn/phí do shop cung cấp, không suy từ giá bán. Chưa có cost thì không có kết luận lợi nhuận; không đưa vào MVP |

### Chăm sóc theo việc thực sự còn thiếu

| ID / ưu tiên | Tính năng | Ví dụ và giá trị | Data/kỹ thuật cần có |
|---|---|---|---|
| F09 · P0 | **Bàn giao kèm ngữ cảnh** | Khách hỏi đổi sản phẩm: nhân viên nhận nhu cầu, món/đơn liên quan, điều đã trả lời, bằng chứng chính sách và việc chưa rõ | Tóm tắt có source message IDs; policy retrieval + ticket. Chuyển ca không tự chấp thuận đổi/hoàn |
| F10 · P1 nổi bật | **Theo dõi việc đã hứa với khách** | “Chiều báo lại mẫu còn hàng” trở thành task có giờ, người phụ trách, trạng thái và câu chat gốc. Đến hạn nhắc người bán | AI đề xuất commitment; nhân viên xác nhận; scheduler/task list nhỏ. Đây là giả thuyết giá trị cần thử, chưa có số liệu tần suất |
| F11 · P1 | **Danh sách cuộc bán đang mắc ở đâu** | Chưa rõ model, chưa trả phí ship, thiếu địa chỉ, khách chờ báo hàng: mỗi thẻ có một việc tiếp theo và bản nháp trả lời | State/rule có bằng chứng hội thoại; không gắn “80% sẽ mua” hoặc suy cảm xúc chắc chắn khi chưa có model/data đánh giá |
| F12 · P1 | **Phát hiện chỗ thiếu trong dữ liệu shop** | Nhiều câu hỏi chưa trả lời vì thiếu bảo hành/kích thước: gom thành danh sách cần chủ shop bổ sung | Unknown logs + nhóm câu hỏi + nội dung đề xuất chờ duyệt; không tự biến lời khách thành chính sách mới |
| F13 · P2 | **Chăm sau bán theo mốc phù hợp** | Bản nháp hướng dẫn dùng, kiểm tra đã nhận hàng hoặc nhắc mua lại khi có cơ sở/khách đồng ý | Order events và opt-in; không gửi tự động đại trà, chưa có dữ liệu không suy chu kỳ tiêu dùng |

Khác biệt nên tập trung để đo: **hồ sơ nhu cầu có cấu trúc + báo giá được kiểm tra lại + việc tiếp theo có bằng chứng**. Ba phần nối nhau tạo một công việc hoàn chỉnh; từng tính năng riêng lẻ không được quảng bá là độc quyền.

## 4. MVP và trải nghiệm đề xuất

Một shop, một ngành hàng, bắt đầu 12–20 SKU đủ thuộc tính, mở tới 30–50 khi luồng ổn. MVP được khuyến nghị là copilot cho người bán, nhập/paste tin khách có role/source; webchat khách độc lập là phần mở rộng cần session/quyền riêng. Ngành demo phụ kiện điện thoại vẫn là đề xuất. Nếu compatibility khó xác nhận, thu hẹp danh mục/điều kiện thay vì thêm suy đoán.

**P0 gồm F01, F02, F04, F05, F06, F09.** F10 là phần thêm đầu tiên nếu còn thời gian vì có thể làm gọn thành task đề xuất chờ người bán xác nhận. F11/F12 có thể phát triển từ state/unknown logs sau đó.

Luồng: khách nêu nhu cầu → hỏi thông tin còn thiếu → lọc/so hàng → tính báo giá → xác nhận đơn nháp → xem trạng thái/đặt câu hỏi sau bán hoặc chuyển nhân viên. Trong bàn làm việc người bán có catalog/policy, hội thoại, đơn nháp, task và tab ưu đãi. Không bắt shop cấu hình nhiều agent hoặc biểu đồ trước khi dùng.

### Tình huống demo tổng hợp

Khách cần bộ sạc trong ngân sách 350.000 đồng, chưa nói model máy. Trợ lý hỏi thêm trước, rồi so hai phương án có dữ liệu phù hợp. Một giỏ giả lập có tiền hàng 330.000, ship 20.000, voucher 10% cap 30.000: giảm 30.000, tổng 320.000; nếu chưa biết điều kiện voucher thì tổng giảm chỉ là có điều kiện. Trước tạo đơn, dữ liệu tồn/giá thay đổi làm hệ thống yêu cầu xác nhận lại. Khách hỏi đổi hàng: hiển thị policy liên quan hoặc bàn giao; người bán hứa báo lại thì task được đề xuất.

Mọi số tiền, tồn kho và hội thoại trong ví dụ là synthetic; chưa có bằng chứng tương thích thật hoặc đơn/payment đã phát sinh. Không quay tình huống dựng thành footage sản phẩm đã chạy.

## 5. Dữ liệu cần bổ sung

**Cập nhật S1:** [starter](../data/sales/README.md) có nguồn/facts nháp và workflow synthetic đã import vào demo riêng bằng [contract/importer 0.2](sales-workflow-contract.md), xem [evidence](../evaluation/results/sales-workflow/s1-checks.json). Chưa human review hoặc chạy recipe 8 bước; 45 task pending, 0 approved. Bảng dưới giữ nhu cầu đích, không phải tất cả đã có dữ liệu thật.

| Data mới | Cách có và giới hạn | Mục tiêu bản đầu |
|---|---|---|
| Catalog có thuộc tính | Thông số từ tài liệu/trang hãng chính thức, URL/ngày/hash và facts tự biên soạn; không phát tán toàn văn/ảnh chưa có quyền. Giá/tồn demo do đội tạo, gắn synthetic | Bắt đầu 12–20 SKU đủ dữ liệu; 30–50 sau nghiệm thu; vài cặp compatibility đã kiểm tra |
| Giá/tồn/phí giao | Fixture/version tự tạo hoặc shop đồng ý cung cấp; thay đổi theo sự kiện demo | Có ca đủ/thiếu/hết hàng/đổi giá; không gọi là kho thời gian thực MoMo |
| Policy shop | Bảo hành, đổi trả, giao hàng, thanh toán do đội tự soạn cho shop giả lập, người duyệt kiểm tra | 8–12 mục rõ, có điều kiện/ngoại lệ/điểm cần chuyển người |
| Hội thoại tư vấn/hỗ trợ | Team viết 50–80 tình huống có scenario spec; LLM chỉ hỗ trợ biến thể nếu cần. Nhãn quyết định/tiền độc lập, reviewer thật khi có | Dev và holdout mới tách theo tình huống/nhu cầu, không chỉ đổi câu chữ |
| Giỏ/báo giá/đơn/event/task | Sinh từ catalog và policy fixture, expected bằng code/phép tính độc lập | Test state transition, stale quote, duplicate confirm, missing data và handoff |
| Dữ liệu ưu đãi | Tái sử dụng corpus/module hiện có, giữ public seed pending | Không gọi benchmark ưu đãi là benchmark sales |

Không cần mua data hoặc fine-tune để bắt đầu. Chưa có dữ liệu khách thật thì không huấn luyện churn/propensity, không ước tính conversion thật. Tên/địa chỉ/số điện thoại demo là hư cấu. Hội thoại/đơn giữa khách phải được cô lập; dữ liệu cá nhân không vào index chung.

## 6. Kỹ thuật và tái sử dụng

Tái sử dụng FastAPI, SQLite, version/hash, quota/cache và model adapter hiện có sau khi đọc code. Thêm catalog repository, conversation state, retrieval, quote/order service và task/handoff service. Namespace/schema sales tách khỏi `promotion-app-0.1` để không đổi nghĩa các report/replay cũ.

AI đọc nhu cầu, đề xuất câu hỏi, diễn giải so sánh, soạn phản hồi và trích task. Code sở hữu filter/rules, tiền, tồn, trạng thái đơn, version, quyền và thao tác ghi. Catalog nhỏ có thể bắt đầu bằng FTS/tag + filter typed; chưa cần một vector DB hay nhiều agent. Trả dữ liệu có cấu trúc để UI render giá/số lượng trực tiếp; không để LLM tự thay tổng tiền bằng một câu văn.

Module ưu đãi có hai cách dùng: người bán preflight cấu hình; quote service gọi `evaluate` trên policy đã duyệt và dữ kiện giao dịch. Không chạy so reference–candidate cho mọi tin nhắn. Engine hiện chưa có giỏ đa SKU, shipping, stock reservation, payment hoặc đơn; phải thêm/lượng giá riêng.

MVP tạo **đơn nháp**, không giả xử lý thanh toán thật. Nếu bổ sung thanh toán MoMo khi có tài khoản/cấu hình phù hợp, kết quả phải theo giao tiếp server và kiểm tra chữ ký, order/amount như [tài liệu IPN](https://developers.momo.vn/v3/vi/docs/payment/api/result-handling/notification/). Ảnh chuyển khoản hoặc lời khách nói không tự thành trạng thái đã thanh toán. Có tài liệu public không đồng nghĩa đã có merchant credentials.

## 7. Kế hoạch mở rộng có giới hạn

**Kế hoạch cập nhật sau nền app 0.3.0/UI sales-experience-0.1:** [bảy mốc và lịch dự toán](sales-improvement-roadmap.md#5-bảy-mốc-phát-triển-còn-lại), [bảy prompt độc lập](sales-milestone-prompts.md). Nguồn này thay bảng dự toán 52 giờ trước đây: **48 giờ kỹ thuật + 6 giờ dự phòng = 54 giờ còn lại**, điều chỉnh sau đọc code mốc 1; không cộng với công đã làm hoặc khung module ưu đãi.

| Trạng thái S hiện tại | Việc còn lại theo mốc thực hiện |
|---|---|
| S0 DONE_LOCAL_CONTRACT; S1 TECHNICAL_DONE_REVIEW_PENDING | Mốc 1 đã qua kỹ thuật: [contract](sales-workflow-contract.md), importer/API/CLI/UI/demo riêng, backup/readback migration, coverage 36 dòng; [109+7 test, 29 DOM/HTTP](../evaluation/results/sales-workflow/s1-checks.json). 45 review task vẫn pending, 0 human approved |
| S2 TECHNICAL_DONE_MODEL_REVIEW_PENDING | [Mốc 2 đã chạy UI/API](sales-s2-consultation.md): hội thoại/profile nhiều lượt, correction/history, một câu hỏi, shortlist có constraint/nguồn, typed proposal/fallback. [133+7 test, 43 DOM/HTTP](../evaluation/results/sales-workflow/s2-checks.json); model thật/reviewer/browser/host còn chờ |
| S3 TECHNICAL_DONE_REVIEW_BROWSER_PENDING | [Mốc 3 đã chạy](sales-s3-quotes.md): quote đủ phí/voucher, unknown, need constraints, snapshot/expiry/diff/revalidate/atomic idempotent confirm, F07 hữu hạn; [156+7 test, 18 Decimal service/API, 58 DOM/HTTP và HTTP restart](../evaluation/results/sales-workflow/s3-checks.json). Review/visual/model/host vẫn mở |
| S4 TECHNICAL_DONE_REVIEW_BROWSER_PENDING | [Mốc 4 đã chạy UI/API](sales-s4-care.md): order/policy/event có nguồn và quyền, case/handoff/assign/wait/resolve/reopen, replay/rollback/restart; [176+7 test, 85 DOM/HTTP](../evaluation/results/sales-workflow/s4-checks.json). Phần thêm: task thủ công và gap review cơ bản. F10 extraction chưa làm; review/model/visual/host còn mở |
| S5 TECHNICAL_DONE_REVIEW_BROWSER_PENDING | [Mốc 5](sales-s5-journey.md): Hôm nay/ca/primary action → nhu cầu/lựa chọn/quote/diff/confirm → care/handoff/task, retry/reload/409/quota và góc thử riêng; [183+7 test/104 DOM/HTTP](../evaluation/results/sales-workflow/s5-checks.json). Visual/model/reviewer/host vẫn mở |
| S6 LOCAL_EVALUATION_DONE_EXTERNAL_GATES_PENDING | [S6](sales-s6-evaluation.md)/[runbook](sales-s6-runbook.md): 188+7 test/104 DOM, 36 dòng tới test IDs, 12 ca mới/49 check, baseline cùng packet, candidate HTTP/restart/restore. Model/reviewer/browser/người ngoài/container/online vẫn mở; có đầu vào cụ thể cho S7 |
| S7 PREPARED_INCOMPLETE | [Bộ bài Sales](sales-s7-submission.md): guide 1 A4/slide 9 trang đã render, README/khai báo/source ZIP/manifest; acceptance source giải nén, replay và HTTP/recovery local. MP4/URL/model/review/browser/người ngoài/host recovery thiếu; chưa READY/SUBMITTED, artifact ưu đãi cũ giữ nguyên |

Provider/host/reviewer mở sớm từ mốc 1; không đợi tới UI xong. Một kỹ thuật 10h/ngày, ngân sách API khoảng 5 USD toàn dự án; không phụ thuộc API xã hội, GPU thường trực hoặc cloud chưa có. Cách cắt P1, lịch tới hạn và gate xem ở kế hoạch cập nhật; chưa đánh dấu mốc mới DONE từ việc nghiên cứu.

## 8. Cần chứng minh trong đánh giá mới

- Khách được hỏi đủ thông tin quan trọng; không gợi ý hàng không đáp ứng ràng buộc đã biết. So sánh với retrieval + trả lời trực tiếp và nhân viên/checklist trên cùng input.
- Giá/discount/ship/tổng khớp oracle; stale quote bị kiểm tra lại; thiếu điều kiện không thành giá cam kết.
- Không hứa giao/bảo hành/đổi trả vượt dữ liệu; chuyển nhân viên đúng lúc, kèm source và phần chưa rõ.
- Nếu có task: trích đúng việc/người/giờ, không tự coi đề xuất là lời hứa đã được shop xác nhận.
- Truy cập dữ liệu đúng khách; cùng hành động confirm không sinh đơn trùng; thay chính sách không làm report cũ được coi là còn hiệu lực.
- Đo số tác vụ hoàn thành, công sửa, thời gian, latency/token/USD thật. Không lấy tỷ lệ hoàn thành scenario tổng hợp làm tỷ lệ tăng chuyển đổi ở cửa hàng thật.

Cần phỏng vấn/thử với ít nhất một chủ shop hoặc nhân viên phù hợp nếu tiếp cận được: họ đang tư vấn ở đâu, hay phải hỏi lại gì, thường mắc ở bước nào, dữ liệu nào có sẵn, có chấp nhận AI tạo đơn nháp và phần nào bắt buộc người duyệt. Đây là việc cần làm, chưa diễn ra.
