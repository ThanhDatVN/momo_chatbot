# Nghiên cứu nhu cầu và định vị Trợ lý bán hàng

**Đối chiếu 27/11/2026.** Phân khúc đã chọn là cửa hàng bán lẻ nhỏ; phụ kiện điện thoại là ngành demo đề xuất. Tài liệu giữ bằng chứng và kết luận nghiên cứu. [Đặc tả](sales-feature-spec.md) giữ hành vi/dữ liệu/ca nghiệm thu. [Kế hoạch cải tiến](sales-improvement-roadmap.md) cập nhật thứ tự và dự toán phát triển còn lại; [bộ prompt](sales-milestone-prompts.md) dùng cho hội thoại mới.

## 1. Phát hiện thay đổi cách định vị với MoMo

[JD Team Leader – Product của MoMo](https://momo.careers/jobs/team-leader-product-17006) mô tả **Moni Merchant**, trợ lý AI cho người bán, bao gồm doanh thu, khách hàng, báo cáo và hỗ trợ vận hành. JD nêu adoption, engagement, retention, task success rate. Đây là căn cứ định hướng sản phẩm; không xác nhận quyền tích hợp, độ phủ triển khai hoặc tính năng cụ thể mà đội có thể truy cập.

**Suy luận của đội:** nên chứng minh một tác vụ bán hàng hoàn thành tốt và dễ dùng cho chủ shop. Định vị đề xuất là một luồng tư vấn–báo giá–đơn nháp–chăm sóc có dữ liệu kiểm tra được, có thể trình bày như một use case bổ trợ merchant assistant. Chưa gọi sản phẩm là plugin Moni hay tích hợp MoMo thật. Tránh mở thêm thuế/kế toán/tài chính vào MVP.

## 2. Bằng chứng về vấn đề và giới hạn áp dụng

Mức nguồn: **D** = mô tả trực tiếp của nhà cung cấp/nhà sản xuất; **R** = nghiên cứu gốc về UX; **H** = giả thuyết cần kiểm tra. Nguồn D cho biết một vấn đề/chức năng đã được ghi nhận, không cung cấp tỷ lệ xảy ra ở shop mục tiêu. Nghiên cứu R ở thị trường khác không dùng làm thống kê Việt Nam.

| ID / mức | Vấn đề hoặc ràng buộc có căn cứ | Bằng chứng | Hành vi sản phẩm đề xuất |
|---|---|---|---|
| P01 · D | Tin nhắn/đơn phân tán, quá tải và nhập đơn thủ công dễ sai | [Sapo Social](https://help.sapo.vn/tong-quan-ve-kenh-ban-hang-social-mang-xa-hoi) | Một hồ sơ hội thoại gắn nhu cầu, lựa chọn, báo giá và việc đang chờ |
| P02 · D | Có hội thoại chưa phản hồi, có dấu hiệu mua chưa tạo đơn, đơn chưa đẩy vận chuyển | [Sapo cảnh báo đơn rơi](https://help.sapo.vn/cau-hinh-canh-bao-don-roi-trong-chat-omniai) | Danh sách việc có lý do, người phụ trách và trạng thái thay vì một nhãn “khách nóng” |
| P03 · R | Chi phí phát sinh và không thấy tổng tiền trước là các lý do bỏ giỏ | [Baymard cart research](https://baymard.com/blog/cart-abandonment-rate) | Hiển thị tổng tiền và phần còn chưa biết sớm; ngân sách tính cả phí đã xác định |
| P04 · R | Một phần người bỏ giỏ chỉ đang xem/chưa sẵn sàng mua | Cùng nghiên cứu Baymard, khảo sát người mua online Mỹ | Cho lưu lựa chọn, trả lời đúng nhu cầu; không mặc định mọi ca cần nhắc dồn hoặc giảm giá |
| P05 · R | Chính sách đổi trả và thời gian giao ảnh hưởng quyết định | Cùng nghiên cứu Baymard | Cho xem điều kiện liên quan ngay ở tư vấn/báo giá; chưa có SLA thì không hứa ngày giao |
| P06 · D | AI phản hồi giá sản phẩm có thể chưa xử lý bảng giá/khuyến mãi | [Sapo setup](https://help.sapo.vn/them-moi-kich-ban-chatbot-ai), [tips](https://help.sapo.vn/cac-meo-toi-uu-khi-thiet-lap-chatbot-ai) | Tách câu trả lời AI khỏi phép tính quote bằng code; chỉ kết luận trong phiên bản/phạm vi đã kiểm tra |
| P07 · D | Bán khi hết hàng phụ thuộc cấu hình; thông tin thiếu khác với tồn bằng 0 | Sapo setup có tùy chọn bán âm; tips mô tả mặc định khác | Nguồn tồn có thời điểm; demo mặc định không preorder; unknown cần xác nhận, không giả còn hàng |
| P08 · D | Draft order có thể chưa giữ hàng; giá khóa/mở là chính sách riêng | [Shopify draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/create-draft) | Kiểm tra lại trước tạo đơn nháp, ghi chưa giữ hàng; không hứa giữ giá nếu shop chưa có cơ chế đó |
| P09 · D | Cùng đầu USB-C không bảo đảm cùng giao thức/khả năng | [USB-IF nomenclature](https://www.usb.org/sites/default/files/usb_type-c_language_product_and_packaging_guidelines_20230320.pdf) | Compatibility theo facts/rule có nguồn; thiếu dữ liệu thì hỏi thêm, không suy từ tên/công suất |
| P10 · D | Chất lượng trả lời phụ thuộc dữ liệu sản phẩm/chính sách đủ và đúng | [Shopify suggested replies](https://help.shopify.com/en/manual/inbox/chat-settings-and-appearance/suggested-replies) | Ghi knowledge gaps, chuyển đúng người, bổ sung kiến thức qua duyệt |
| P11 · R | Tự tra cứu/truy tìm đơn là nhu cầu quan trọng sau mua | [Baymard self-service 2026](https://baymard.com/research-articles/accounts-and-self-service-ux-research-2026) | Ca hỗ trợ gắn đúng đơn/nguồn trạng thái; chưa nối vận chuyển thì giữ trạng thái thực có |
| P12 · D | AI hỗ trợ cần nhận ra ca phải chuyển người và cung cấp ngữ cảnh | [Gorgias AI Agent](https://docs.gorgias.com/en-US/ai-agent-explained-497772), [handover summary](https://updates.gorgias.com/publications/helpdesk-2-0-is-live) | Case có lý do bàn giao, điều đã làm và điều chưa giải quyết |

Baymard phân biệt lý do chỉ xem hàng với trở ngại checkout; số liệu gốc không phải dữ liệu bán qua chat tại Việt Nam. Đội dùng để chọn tình huống kiểm thử, không lấy tỷ lệ toàn cầu nhân doanh thu shop. Tips Sapo và setup có mô tả khác nhau về tồn: cần giữ điều kiện cấu hình, không khái quát thành lỗi của toàn sản phẩm.

## 3. Giả thuyết chưa được chứng minh ở shop mục tiêu

| Giả thuyết | Cách kiểm tra có thể làm |
|---|---|
| Người bán hay quên lời hứa báo lại hàng/giá | Nhờ shop mô tả các ca gần đây, xem lịch sử có quyền dùng, thử task có nguồn; chưa có thì chỉ ghi giả thuyết F10 |
| Hỏi ít nhưng đúng giúp tư vấn nhanh hơn | Cùng scenario, so số lượt hỏi cần thiết/câu hỏi thừa và quyết định cuối với baseline |
| Revalidate quote giảm báo giá hết hiệu lực | Cài sự kiện đổi giá/tồn/policy trong scenario; đo hệ thống phát hiện và có yêu cầu xác nhận lại |
| Một bàn làm việc giảm công chuyển giữa chat và bảng giá | Đo phiên tác vụ có thời gian/công sửa; chưa có người thật thì chỉ technical task completion |

Chưa có cuộc phỏng vấn hoặc phiên người dùng mới được ghi nhận trong workspace. Không chuyển bốn giả thuyết này thành pain point có tần suất đã đo.

## 4. Đối thủ đã làm tới đâu

Chỉ so chức năng công bố; chưa benchmark tài khoản thật, chưa có cơ sở nói họ không có chức năng ngoài tài liệu đã đọc.

| Hệ thống / nguồn | Đã công bố | Quyết định cho đội |
|---|---|---|
| Sapo AI, hai tài liệu setup/tips ở P06 | Kiến thức sản phẩm, tư vấn, handoff, cấu hình theo tình huống; tài liệu ghi giới hạn giá khuyến mãi | Kiểm chứng phép tính promo là điểm có thể đo, không tuyên bố Sapo luôn tính sai |
| [Gorgias Shopping Assistant discounts](https://updates.gorgias.com/publications/shopping-assistant-now-leverages-your-stores-automatic-discounts-1) | Đồng bộ ưu đãi tự động, dùng ngữ cảnh giỏ/hàng để nhắc ưu đãi | Gợi ý voucher/đủ ngưỡng không phải mới; đo tổng phải trả và không ép thêm món không cần |
| Gorgias AI Agent và Helpdesk 2.0 ở P12 | Tư vấn trước mua, hỗ trợ sau mua, hành động trên đơn, xác minh người hỏi, summary khi chuyển người | Handoff và tác vụ trên đơn là nền thị trường, không dùng làm tuyên bố độc quyền |
| Shopify draft orders ở P08 | Draft, phí/discount, giữ tồn tùy chọn và khóa giá | Dùng semantics rõ ràng cho bản demo, không giả rằng draft tự giữ hàng |
| [Shopify Sidekick](https://help.shopify.com/en/manual/ai-powered-tools/sidekick) | Thao tác trên dữ liệu shop, review trước áp dụng | AI có human review là thiết kế phổ biến; cần chứng minh công sửa/độ đúng ở nhiệm vụ cụ thể |

Định vị được đề xuất: **bộ trợ lý cho một ca bán hàng có thể kiểm tra và bàn giao**, tập trung tiếng Việt, ràng buộc dữ liệu, tổng tiền và thay đổi trước chốt. Đây là lựa chọn cạnh tranh hẹp, không phải tuyên bố phát minh mới hay thay toàn bộ POS/CRM.

## 5. Sáu quyết định hoàn thiện ý tưởng

1. **Giữ người bán ở trung tâm MVP:** copilot cho nhân viên, có nhập/paste tin khách và xem lịch sử. Webchat khách trực tiếp là đường mở rộng; nếu làm phải có session/quyền riêng, không đưa seller token cho khách. Đây là khuyến nghị để giảm đường triển khai.
2. **Câu hỏi có mục đích:** ưu tiên thông tin thay đổi quyết định chọn hàng/tổng tiền; không hỏi lại điều đã biết và không thu địa chỉ chi tiết khi mới so hàng.
3. **Không có lựa chọn phù hợp cũng là kết quả hữu ích:** hiển thị constraint nào chặn và đề xuất một thay đổi cho khách cân nhắc; không âm thầm nới ngân sách hoặc compatibility.
4. **Báo giá là một đối tượng có trạng thái:** tách known/unknown, tính tiền bằng code, có căn cứ và kiểm tra lại trước xác nhận. Bản trước vẫn đọc được nhưng không thành báo giá hiện hành.
5. **Chăm sóc kết thúc ở một bước thực tế:** trả lời có nguồn, xin dữ kiện cần thiết hoặc tạo ca giao người cụ thể. Task lời hứa là P1 lite, không mặc định đã cam kết/gửi tin.
6. **Dữ liệu thiếu trở thành việc cải thiện shop:** mỗi gap có owner, field/source và đề xuất cần bổ sung; chỉ kiến thức đã duyệt được tái dùng. Không học trực tiếp chính sách từ lời khách hoặc output AI.

## 6. Nguồn dữ liệu khả thi cho demo

Phụ kiện điện thoại vẫn là đề xuất ngành demo. [Apple iPhone 15 specs](https://support.apple.com/en-mide/111831) có đầu nối và điều kiện sạc cụ thể; USB-IF có nghĩa giao thức/đầu nối. Có thể biên soạn một ma trận nhỏ theo model/use case từ facts đó. Nguồn công khai không tự cấp quyền phân phối ảnh/toàn văn; đây chưa phải dữ liệu inventory shop.

Giá, tồn, ship và policy shop giả lập phải tự tạo, có version và nhãn synthetic. Tối thiểu ban đầu 12–20 SKU đủ thuộc tính để chạy luồng; chỉ mở lên 30–50 khi đã có test. Thêm nhiều SKU không thay chất lượng labels hoặc khả năng tư vấn. Chưa có facts compatibility thì thu hẹp câu trả lời thay vì cho LLM tự điền.

Không cần mua corpus hội thoại; scenario tự biên soạn theo ràng buộc và expected rõ trước khi model trả lời. Không cần fine-tune, churn model, điểm mua hàng hoặc phân tích cảm xúc để làm F01/F02/F11.

## 7. Quan sát code tại lần nghiên cứu này

Đã đọc `app/sales/models.py`, `assistant.py`, `service.py`, `api.py` và wiring ở `app/main.py`. Bảng dưới ghi khoảng trống chức năng đích. Bản nền sau đó đã có [nghiệm thu app 0.3.0/UI sales-experience-0.1](sales-local-implementation.md): 93 test ứng dụng, 7 dữ liệu, 21 DOM/HTTP; chưa chứng minh đủ F01–F13/36 ca. Lần nghiên cứu bổ sung và chia mốc này chỉ sửa tài liệu, không sửa ứng dụng/server/DB.

| Đã có ở mức code | Khoảng trống so với ý tưởng |
|---|---|
| Product name/category/description/price/stock/source note, catalog version | Chưa có facts theo field/variant, compatibility rules, validity của từng nguồn |
| Rules tìm từ khóa/lọc giá đơn vị, adapter AI đề xuất draft/retry/cache/quota | Chưa có hồ sơ nhu cầu nhiều lượt; budget chưa là tổng giỏ có phí; kiểm tra ID không kiểm tra đúng mọi claim trong văn bản |
| `order()` tạo draft, cộng line totals, kiểm tra giá và stock đã biết | Chưa có quote object, phí giao/ưu đãi tích hợp, expiry, idempotency key hay xác nhận lại quote |
| Followup thủ công, customer và policy strings | Chưa có commitment trích từ message có role/evidence, hỗ trợ gắn đúng order/policy version và handoff packet |
| Workspace token, optimistic version, persistent store | Chưa có bằng chứng phân quyền/session cho webchat khách hoặc đánh giá sales end-to-end |

Trạng thái chính xác là **nền Sales đã nghiệm thu local, chức năng workflow đích còn thiếu**. Các report ưu đãi và counts unit/DOM không tự là benchmark Sales đầy đủ. Không đánh dấu S2–S5 DONE từ việc có tên module/API.

## 8. Bước nghiên cứu tiếp theo có giá trị cao

Ưu tiên một shop thật nếu tiếp cận được: lấy 5–10 ca họ nhớ gần đây có quyền chia sẻ, mô tả cách xử lý hiện tại và điểm mất công; chỉ lấy trường cần, ẩn định danh trước khi dùng nghiên cứu. Chạy cùng tác vụ bằng checklist và bản thử, ghi công sửa và lỗi. Đội/người dùng tự liên hệ; chưa gửi tin cho bên ngoài trong lần này.

Nếu chưa có shop, dùng scenario đã chốt để nghiệm thu kỹ thuật, giữ kết luận ở mức đó. Không dành hạn ngắn còn lại cho khảo sát lớn hoặc dựng tỷ lệ doanh nghiệp từ hội thoại synthetic.

## 9. Nghiên cứu bổ sung cho cải tiến sản phẩm

Các nguồn chính thức dưới đây được mở lại ngày **27/11/2026**. Cột quyết định là thiết kế của đội. Tài liệu nhà cung cấp xác nhận khả năng/điều kiện của sản phẩm đó; chưa chứng minh tần suất vấn đề tại shop mục tiêu hoặc hiệu quả của dự án.

| Bằng chứng | Ý nghĩa cho dự án | Quyết định cải tiến |
|---|---|---|
| [JD Moni Merchant](https://momo.careers/jobs/team-leader-product-17006) nêu trợ lý hữu ích/dễ tiếp cận cho người bán, cùng adoption, engagement, retention và task success | Mức hoàn thành công việc và khả năng dùng hằng ngày phù hợp hơn số tính năng | Chọn một ca bán hàng trọn vòng và đo lỗi/công sửa; không mở thêm compliance vì JD có đề cập |
| [Sapo Chatbot setup](https://help.sapo.vn/them-moi-kich-ban-chatbot-ai) có chế độ đề xuất để nhân viên sửa/gửi; bán hết hàng phụ thuộc cấu hình; FAQ, preview và handoff đã có | Copilot và sân thử là mẫu sử dụng đã hiện diện tại thị trường Việt Nam | Bản đầu giữ người bán duyệt, demo mặc định không bán âm, tạo workspace thử riêng |
| [Gorgias chuẩn bị kiến thức bán hàng](https://docs.gorgias.com/en-US/best-practices-prepare-shopping-assistant-for-sales-conversations-1123832) yêu cầu catalog cập nhật, kiến thức giá/kích thước/bảo hành; thiếu knowledge thì chuyển đội | Chất lượng catalog/policy là dependency vận hành, không chỉ câu prompt | Gap phải dẫn về field/câu nguồn và owner; thông tin bổ sung phải review trước dùng chung |
| [Gorgias điều khiển gợi ý](https://docs.gorgias.com/en-US/control-which-products-shopping-assistant-recommends-2439361) cho promote/exclude/block; promote không đảm bảo được chọn khi có món phù hợp hơn | Người bán có mục tiêu hàng hóa nhưng vẫn cần đáp ứng nhu cầu khách | P1 đặt ưu tiên sau hard constraints; hàng loại khỏi proactive khác hàng bị block; không sao chép rule bắt buộc ảnh vào demo |
| [Sidekick memory](https://help.shopify.com/en/manual/ai-powered-tools/sidekick/memory) có xem, sửa và bỏ thông tin nhớ | Người dùng cần kiểm tra và điều chỉnh điều trợ lý nhớ | Thẻ nhu cầu theo ca có evidence/correction; không xây trí nhớ suy đoán liên khách hoặc ngầm học sở thích |
| [Sidekick skills](https://help.shopify.com/en/manual/ai-powered-tools/sidekick/skills) lưu hướng dẫn tái sử dụng cho tác vụ thường lặp | Các thao tác lặp có thể cấu hình nhỏ, không cần huấn luyện lại | P1 giọng shop/mẫu trả lời riêng facts và policy; MVP không cần một framework skill/agent |
| [Shopify AI best practices](https://help.shopify.com/en/manual/ai-powered-tools/best-practices) yêu cầu xem kết quả trước chấp nhận, nêu ví dụ làm nổi field AI đã điền | Review dễ hơn khi thấy đúng phần thay đổi | Highlight slot proposal và diff quote, không bắt người bán đọc lại mọi đoạn để tìm thay đổi |
| [W3C status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html) giải thích thông báo thay đổi cho công nghệ hỗ trợ mà không lấy focus; [focus not obscured](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html) yêu cầu phần tử focus không bị che hoàn toàn | Loading/lưu/lỗi và sticky tray là phần cần kiểm tra trực quan/bàn phím | Live status phù hợp, giữ focus/draft, test zoom/mobile; chưa tuyên bố đạt toàn bộ WCAG |

**Kết luận thiết kế:** bổ sung thẻ nhu cầu sửa được, lý do chọn/loại, diff trước xác nhận và phiếu bàn giao vào P0. Dùng state/nguồn sẵn có để làm queue/gap; commitment lite, so giỏ, ưu tiên hàng và giọng shop theo thứ tự sau P0. Đây là cách làm sâu cùng một ca bán hàng trong nguồn lực một người kỹ thuật; chưa phải tính năng độc quyền so với các nền tảng trên.

Mỗi ý tưởng có dependency và tiêu chí nhận trong [kế hoạch cải tiến](sales-improvement-roadmap.md#2-các-tính-năng-đã-hoàn-thiện-thiết-kế). Giữ bốn giả thuyết ở mục 3 để kiểm tra với shop; không đổi mô tả tính năng của nhà cung cấp thành thống kê nhu cầu doanh nghiệp.
