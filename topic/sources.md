# Nguồn nghiên cứu chương trình và Trợ lý bán hàng

Truy cập/đối chiếu **26/11/2026, GMT+7**. Chỉ giữ nguồn phục vụ chương trình và đề tài đã chọn. JD là nhu cầu công việc; tài liệu hãng là chức năng/rủi ro hãng công bố; changelog xác nhận lỗi hãng đã sửa. Không nguồn nào dưới đây cung cấp số liệu thiệt hại nội bộ MoMo hoặc chứng minh khoảng trống thị trường độc quyền.

## Chương trình

| Nguồn | Phạm vi |
|---|---|
| [Thể lệ chính thức](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf) | Lịch, điều kiện đội, duy trì/đóng băng và tiêu chí; PDF đã đọc, Điều 18 đối chiếu lại |
| [Đề thi](https://techday.momo.vn/topic.html) | Phạm vi và bài nộp; trang động cần JS, các yêu cầu đã có trong tài liệu chương trình; không suy tài nguyên API được cấp |

## Nhu cầu MoMo

| Nguồn | Chủ thể và giới hạn |
|---|---|
| [Customer Success nội bộ, mã 20338](https://www.cake.me/companies/momo-mservice/jobs/20338-assosiate-customer-success-specialist-285c1a63edc0a746c51e0638bf9406) | Công bố MoMo trên Cake; BU tự cấu hình và các khó khăn hỗ trợ, không phải CS cho người bán bên ngoài |
| [Senior QC Engineer, 26-ITC-0053](https://momo.careers/jobs/qc-engineer-ii-16259) | MoMo Careers; công việc QA campaign, chưa có tần suất lỗi thực đo |
| [Growth Marketing Promotion and Loyalty](https://vn.linkedin.com/jobs/view/senior-lead-growth-marketing-promotion-loyalty-at-momo-m-service-4491378018) | Nhà tuyển dụng MoMo trên LinkedIn; ưu tiên hiệu quả ngân sách, không thay schema hoặc sổ chi phí nội bộ |

Các JD không hiện ngày đăng tuyệt đối đáng tin cậy trong phần đã đọc; nhãn crawler/cập nhật tương đối không được coi là ngày đăng.

## Thể lệ làm dữ liệu đầu vào

| Trang MoMo | Ngày đăng quan sát được | Vai trò |
|---|---|---|
| [Ưu đãi nguồn tiền VPBank](https://www.momo.vn/tin-tuc/khuyen-mai/dac-quyen-khi-thanh-toan-bang-nguon-tien-vpbank-8496) | 24/02/2026 | Fixed discount, mẫu lịch sử |
| [Guardian MOMOBEAUTY](https://www.momo.vn/tin-tuc/khuyen-mai/giam-them-10-toi-da-100000d-tren-app-guardian-vn-8591) | 30/03/2026 | Percentage/cap, mẫu lịch sử |
| [Bảo hiểm Tai nạn BHTN247](https://www.momo.vn/tin-tuc/khuyen-mai/mua-bao-hiem-tai-nan-tiet-kiem-hon-9123) | 10/11/2026 trong lần đối chiếu này | Tổng hợp điều kiện và mơ hồ; trước đó có lượt hiển thị ngày tương đối |
| [FPT MMFPT](https://www.momo.vn/tin-tuc/khuyen-mai/thanh-toan-hoa-don-dich-vu-fpt-nhap-ma-mmfpt-giam-9149) | 23/11/2026 | Nhánh phụ thuộc kho mã |
| [MoMoQR SME](https://www.momo.vn/tin-tuc/khuyen-mai/hoan-ngay-10000d-khi-quet-momoqr-9106) | 02/11/2026 | Lịch sử và danh mục ngoài |
| [Tích tem Nestlé](https://www.momo.vn/tin-tuc/khuyen-mai/tich-tem-san-qua-hoan-tien-tong-cong-den-135k-9118) | 09/11/2026 | Cơ chế nhiều giai đoạn ngoài scope đầu |
| [Giới thiệu Hoàn Tiền Mua Sắm](https://www.momo.vn/tin-tuc/khuyen-mai/gioi-thieu-ban-moi-vao-hoan-tien-mua-sam-nhan-9114) | 09/11/2026 | Vai trò/sự kiện/hoàn hủy ngoài scope đầu |
| [Google Play lần đầu](https://www.momo.vn/tin-tuc/khuyen-mai/lan-dau-thanh-toan-google-play-qua-momo-nhan-ngay-9147) | 17/11/2026 | Fixed, ngưỡng và lượt theo toàn chương trình |
| [Con Cưng](https://www.momo.vn/tin-tuc/khuyen-mai/don-tet-cung-con-cung-uu-dai-lon-khi-dung-vi-tra-8454) | 04/02/2026 | Hai coupon, giới hạn chung và loại trừ |
| [Satrafoods](https://www.momo.vn/tin-tuc/khuyen-mai/khai-truong-satrafoods-becamex-binh-duong-giam-30-8618) | 10/04/2026 | Percentage/cap, threshold không nêu |
| [Khách sạn lần đầu](https://www.momo.vn/tin-tuc/khuyen-mai/lan-dau-dat-khach-san-giam-den-500000d-cho-ban-moi-8443) | 30/01/2026 | Threshold zero được nêu; khác missing |
| [Tammi](https://www.momo.vn/tin-tuc/khuyen-mai/chon-momo-thanh-toan-cac-tien-ich-tren-ung-dung-9081) | 14/10/2026 | Điều kiện đối tượng và nhiều quyền lợi |

Đã đọc phần điều kiện liên quan; chưa có license dataset mở cho toàn văn và chưa nhập đủ các danh mục ngoài. Metadata/fingerprint ở [source manifest](../data/source-manifest.json); cấu trúc seed do đội tự biên soạn, chờ duyệt. Chi tiết dùng dữ liệu ở [kế hoạch dữ liệu](data-plan.md).

## Công cụ hiện hữu và rủi ro được hãng công bố

| Nguồn trực tiếp | Phần đã đối chiếu |
|---|---|
| [Talon.One staging và test](https://docs.talon.one/docs/product/campaigns/create-and-manage-campaigns) | Dry requests/sandbox, tiền lệ kiểm tra trước phát hành |
| [Talon.One revisions](https://docs.talon.one/docs/product/campaigns/revise-campaigns) | Thay đổi/test phiên bản và phạm vi entity bị tác động |
| [Talon.One tháng 01/2025](https://docs.talon.one/whats-new/2025/01/01) | Lỗi giới hạn ngân sách đã được hãng công bố sửa, không phải lỗi MoMo |
| [Talon.One AI risks](https://docs.talon.one/docs/dev/mcp/best-practices) | Rủi ro hãng nêu khi dùng AI tạo cấu hình; không khái quát thành mọi AI đều lỗi |
| [Talon.One MCP](https://docs.talon.one/docs/dev/mcp/overview) | Tài liệu hiện ghi closed beta/read-only; không mặc định có quyền dùng |
| [Coupon Rejection Summary](https://www.talon.one/blog/introducing-coupon-rejection-summary) | Bài 11/11/2025, tiền lệ giải thích bằng AI |
| [Voucherify Vincent](https://www.voucherify.io/blog/q1-2026-product-update-vincent-and-loyalty-2-0) | Bài 22/04/2026 nêu cấu hình, validate trước launch; chức năng công bố chưa benchmark |

Không dùng link stacking cũ của Voucherify làm đặc tả: nó chuyển về trang giới thiệu. Không có bằng chứng MoMo sử dụng hai hãng. Chưa thử trực tiếp các môi trường này, nên không khẳng định chất lượng hơn/kém hoặc thiếu tính năng tương đương.

## Kỹ thuật và vận hành

| Nguồn chính thức | Dùng cho quyết định |
|---|---|
| [Hypothesis stateful](https://hypothesis.readthedocs.io/en/latest/stateful.html) | Sinh chuỗi hành động, kiểm tra trạng thái |
| [Hypothesis replay](https://hypothesis.readthedocs.io/en/latest/tutorial/replaying-failures.html) | Lưu/tái hiện ca lỗi; không đồng nghĩa bao phủ mọi input |
| [Z3 Guide](https://microsoft.github.io/z3guide/docs/logic/intro/) | SMT là nâng cấp tùy chọn cho miền được mã hóa |
| [OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) | Schema và lỗi; không bảo đảm đúng nghĩa nghiệp vụ |
| [GPT-4o mini](https://developers.openai.com/api/docs/models/gpt-4o-mini) | Giá văn bản và khả năng model tại thời điểm đọc |
| [OpenAI deprecations](https://developers.openai.com/api/docs/deprecations) | Lịch model; khác giữa deprecated và shutdown |
| [Modal Web Functions](https://modal.com/docs/guide/webhooks) | HTTP app và cold start |
| [Modal pricing](https://modal.com/pricing) | Dự toán tài nguyên; chưa đo chi phí job |

Khi triển khai cần pin phiên bản thư viện/model/prompt và kiểm tra lại giá/khả năng tài khoản. Các thiết kế trong tài liệu là lựa chọn đề xuất của đội dựa trên nguồn này, không phải kiến trúc MoMo được công bố.

## Bổ sung cho Trợ lý bán hàng

Mở/đối chiếu ngày **27/11/2026** cho [định hướng sales](sales-assistant.md). Đây là nguồn nhà cung cấp công bố, chưa phải benchmark của đội hoặc khảo sát đại diện chủ shop Việt Nam.

| Nguồn | Phần được dùng |
|---|---|
| [MoMo Doanh Nghiệp](https://www.momo.vn/dtdn) | Công cụ merchant, chăm khách quen, ưu đãi; điểm gắn hệ sinh thái |
| [Sapo Social](https://help.sapo.vn/tong-quan-ve-kenh-ban-hang-social-mang-xa-hoi) | Pain point tin nhắn/nhập đơn/thông tin phân tán và chức năng đã có |
| [Sapo cảnh báo đơn rơi](https://help.sapo.vn/cau-hinh-canh-bao-don-roi-trong-chat-omniai) | Chưa phản hồi/tạo đơn/đẩy vận chuyển; không nhận nhắc đơn là mới |
| [Sapo nhắc đơn chưa hoàn tất](https://help.sapo.vn/kiem-tra-don-hang-chua-hoan-tat-va-gui-mail-nhac-khach-hang-hoan-tat-don-hang-website-sapo) | Nhắc thanh toán thủ công/tự động đã có |
| [Sapo chatbot](https://www.sapo.vn/phan-mem-chat-bot.html) | Phạm vi tư vấn/CSKH/tạo đơn/handoff hãng công bố |
| [Shopify Inbox suggested replies](https://help.shopify.com/en/manual/inbox/chat-settings-and-appearance/suggested-replies) | Phụ thuộc dữ liệu shop và trách nhiệm kiểm tra câu trả lời |
| [Shopify Sidekick](https://help.shopify.com/en/manual/ai-powered-tools/sidekick) | AI làm việc trên dữ liệu shop, review trước thay đổi |
| [MoMo IPN](https://developers.momo.vn/v3/vi/docs/payment/api/result-handling/notification/) | Xác minh thông báo thanh toán server/chữ ký/order/amount khi có điều kiện tích hợp |

Các ý tưởng câu hỏi kế tiếp, revalidate báo giá và theo dõi việc đã hứa là thiết kế cần đánh giá. Nguồn trên không chứng minh tính độc quyền, tỷ lệ lỗi hoặc doanh thu tăng ở shop mục tiêu.

## Nghiên cứu sâu sales ngày 27/11/2026

Kết luận/giới hạn áp dụng nằm ở [sales-research](sales-research.md); hành vi đề xuất ở [sales-feature-spec](sales-feature-spec.md). Nguồn mới dưới đây đã mở nội dung liên quan; không suy kết quả benchmark của đội từ tài liệu hãng.

| Nguồn chính | Phạm vi được dùng |
|---|---|
| [MoMo Team Leader – Product](https://momo.careers/jobs/team-leader-product-17006) | Moni Merchant, mission/metrics trong JD; không suy rollout/API |
| [Sapo AI tips](https://help.sapo.vn/cac-meo-toi-uu-khi-thiet-lap-chatbot-ai) | Giới hạn giá/kiến thức, dữ liệu cho AI |
| [Sapo setup](https://help.sapo.vn/them-moi-kich-ban-chatbot-ai) | Cấu hình bán âm, handoff, giá khuyến mãi; không khái quát ngoài cấu hình |
| [Baymard cart research](https://baymard.com/blog/cart-abandonment-rate) | Lý do bỏ giỏ, phân biệt đang xem với checkout friction; khảo sát Mỹ, không phải tỷ lệ Việt Nam |
| [Baymard self-service 2026](https://baymard.com/research-articles/accounts-and-self-service-ux-research-2026) | Nhu cầu quản lý/tra cứu đơn trong nghiên cứu UX |
| [Gorgias AI Agent](https://docs.gorgias.com/en-US/ai-agent-explained-497772) | Trước/sau mua, hành động, xác minh/handoff |
| [Gorgias automatic discounts](https://updates.gorgias.com/publications/shopping-assistant-now-leverages-your-stores-automatic-discounts-1) | Dùng ưu đãi theo ngữ cảnh giỏ đã được hãng công bố |
| [Gorgias Helpdesk 2.0](https://updates.gorgias.com/publications/helpdesk-2-0-is-live) | Summary khi chuyển người là tính năng đã có |
| [Shopify draft orders](https://help.shopify.com/en/manual/fulfillment/managing-orders/create-orders/create-draft) | Draft, reservation và price lock là những cơ chế riêng |
| [USB-IF language/features](https://www.usb.org/sites/default/files/usb_type-c_language_product_and_packaging_guidelines_20230320.pdf) | Đầu nối khác giao thức/khả năng; nền cho scope compatibility nhỏ |
| [Apple iPhone 15 specs](https://support.apple.com/en-mide/111831) | Facts theo model, điều kiện thử/cáp/adapter; nguồn demo, không phải catalog/tồn shop |

## Nguồn dữ liệu Sales và cách lấy

[Registry 11 nguồn](../data/sales/source-registry.json) và [facts nháp](../data/sales/reference-facts.json) được chuẩn bị ngày 27/11/2026: trang Apple/Anker, USB-IF và hướng dẫn owner export Sapo/Shopify. [Sales data plan](sales-data-plan.md) ghi field/cách có/quyền dùng/demo; [data card](../data/sales/README.md) ghi phần đã tạo và giới hạn. Nguồn public không có giá/tồn/policy của shop; chưa có owner export, public facts vẫn pending human review.

## Nguồn cho trải nghiệm và tiện ích

Đọc ngày 27/11/2026 cho [sales-experience](sales-experience.md): [Sidekick suggestions](https://help.shopify.com/en/manual/ai-powered-tools/sidekick/pulse) về thẻ hành động theo dữ liệu; [Gorgias recommendations](https://docs.gorgias.com/en-US/how-shopping-assistant-recommends-products-4996877) về ngữ cảnh/kiến thức sản phẩm; [W3C target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) về vùng bấm/khoảng cách. Đây là căn cứ thiết kế, không phải benchmark, chứng nhận accessibility hoặc chứng minh tăng doanh số của đội.

## Nguồn cho cải tiến và các mốc phát triển

Mở/đối chiếu ngày 27/11/2026; phân tích và giới hạn ở [research mục 9](sales-research.md#9-nghiên-cứu-bổ-sung-cho-cải-tiến-sản-phẩm). Các nguồn bổ sung: [Gorgias product controls](https://docs.gorgias.com/en-US/control-which-products-shopping-assistant-recommends-2439361), [sales knowledge preparation](https://docs.gorgias.com/en-US/best-practices-prepare-shopping-assistant-for-sales-conversations-1123832), [Sidekick memory](https://help.shopify.com/en/manual/ai-powered-tools/sidekick/memory), [Sidekick skills](https://help.shopify.com/en/manual/ai-powered-tools/sidekick/skills), [Shopify AI review](https://help.shopify.com/en/manual/ai-powered-tools/best-practices), [W3C status messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html), [focus visibility](https://www.w3.org/WAI/WCAG22/Understanding/focus-not-obscured-minimum.html). Đã đọc lại JD Moni Merchant, Sapo setup và PDF thể lệ chính thức. JSON exam không mở được trong lần này, không dùng nó làm bằng chứng mới. Kế hoạch/dự toán và các tính năng P0/P1 là quyết định của đội, chưa là yêu cầu MoMo giao riêng hoặc kết quả triển khai.
