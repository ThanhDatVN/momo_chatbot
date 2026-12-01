# Nhu cầu vận hành và khoảng trống cần kiểm chứng

Cập nhật **26/11/2026**. Nhu cầu của MoMo có bằng chứng công bố; cấu trúc workflow, điểm can thiệp và tác động sản phẩm bên dưới là đề xuất cần kiểm tra với người dùng. JD xác lập công việc và khó khăn được mô tả, không cung cấp tần suất lỗi hoặc mức tiền thất thoát.

## Bằng chứng sát đề tài

| Nguồn | Điều thực sự được nêu | Ý nghĩa đối với sản phẩm |
|---|---|---|
| [MoMo Customer Success nội bộ](https://www.cake.me/companies/momo-mservice/jobs/20338-assosiate-customer-success-specialist-285c1a63edc0a746c51e0638bf9406) | BU cần tự cấu hình; có lỗi cấu hình, kích hoạt sai và nhu cầu giảm hỗ trợ thủ công | Người dùng đầu là operator/BU; đầu ra phải giúp tự sửa và giảm hỏi lại |
| [MoMo Senior QC Engineer](https://momo.careers/jobs/qc-engineer-ii-16259) | Kiểm tra điều kiện, thưởng, giới hạn; rà PRD/BRD, ca biên và chuẩn bị dữ liệu campaign | Cần test chạy được và bộ dữ liệu độc lập, không chỉ nhận xét văn bản |
| [MoMo Promotion and Loyalty](https://vn.linkedin.com/jobs/view/senior-lead-growth-marketing-promotion-loyalty-at-momo-m-service-4491378018) | Quan tâm hiệu quả ngân sách và ảnh hưởng thay đổi chính sách | Báo cáo chênh lệch tiền là hướng trao đổi giá trị; không được thay mô hình chi phí thực bằng giả định |

Các nguồn cùng doanh nghiệp bổ sung góc nhìn, chưa phải xác nhận độc lập từ người dùng. Không tìm thấy tài liệu công khai mô tả đầy đủ schema cấu hình MoMo, quy trình phê duyệt hoặc công cụ kiểm thử hiện có.

## Công việc cần nghiên cứu trong một vòng phát hành

Workflow giả định để phỏng vấn: brief/thể lệ → người phụ trách làm rõ → cấu hình → QA kiểm tra → duyệt → phát hành → xử lý ngoại lệ → thay đổi và kiểm tra lại. Sản phẩm can thiệp trước phát hành và khi sửa cấu hình; không nhận trách nhiệm phát hành hoặc chi tiền.

| Điểm nghẽn | Căn cứ hoặc giới hạn | Can thiệp đề xuất | Cách biết có giá trị |
|---|---|---|---|
| Ý định bị mất khi chuyển thành cấu hình | Liên quan lỗi cấu hình do MoMo nêu | Điều kiện có nguồn, bản tham chiếu duyệt riêng, đối chiếu hành vi | Lỗi quan trọng bắt được, công reviewer sửa |
| Điều kiện rải ở nhiều mục | Quan sát trong thể lệ công khai; chưa đo công sức người vận hành | Lập danh mục điều kiện và phần còn thiếu | Bỏ sót trường/đoạn và thời gian đọc |
| Phải chuẩn bị dữ liệu cho từng campaign | Nhiệm vụ QC công bố | Ca biên, ca đối tượng gần giống, ca thiếu dữ kiện | Thời gian chuẩn bị và khả năng tìm lỗi trên ca mới |
| Số tiền đúng trên ca thường nhưng sai sát trần/ngưỡng | Nhóm lỗi cần kiểm thử; chưa xác nhận tần suất tại MoMo | Phản ví dụ cùng phép tính xác định | Sai số tiền và false pass |
| Sửa một cấu hình làm hỏng ca trước | Nhu cầu regression công bố; rủi ro thiết kế | Lưu ca tái hiện, diff kết quả theo phiên bản | Lỗi hồi quy phát hiện, khả năng tái lập |
| Người vận hành cần nhờ kỹ thuật giải thích | Nhu cầu hỗ trợ được công bố | Giải thích từ trace, gắn đúng điều kiện và field | Khả năng tự hiểu/sửa, số vòng hỏi lại |
| Không biết phần nào chưa được kiểm tra | Hệ quả cần kiểm chứng, không phải sự cố được xác nhận | Coverage và trạng thái thiếu/ngoài phạm vi | Người dùng có nhận ra giới hạn trước quyết định duyệt không |

## Nguồn công khai cho thấy độ phức tạp thực

Ba nhóm điều kiện cần đặc biệt chú ý khi chuẩn bị dữ liệu:

- Thể lệ [Guardian](https://www.momo.vn/tin-tuc/khuyen-mai/giam-them-10-toi-da-100000d-tren-app-guardian-vn-8591) kết hợp giảm có trần, đơn đầu và điều kiện khác. Được phép cộng ưu đãi không xác định đầy đủ thứ tự tính của mọi ưu đãi.
- [Ưu đãi FPT](https://www.momo.vn/tin-tuc/khuyen-mai/thanh-toan-hoa-don-dich-vu-fpt-nhap-ma-mmfpt-giam-9149) có nhánh theo lịch sử và lượng mã. Đọc được số ưu đãi không có nghĩa biết nhánh áp dụng khi thiếu trạng thái kho mã.
- [Thể lệ Bảo hiểm Tai nạn](https://www.momo.vn/tin-tuc/khuyen-mai/mua-bao-hiem-tai-nan-tiet-kiem-hon-9123) phân bố điều kiện ở nhiều mục. Cách diễn đạt điều kiện định danh/liên kết khác nhau cần người phụ trách làm rõ; công cụ không tự phân xử chính sách.

Đây là cấu trúc quan sát được trong tài liệu, không phải cáo buộc chương trình thực thi sai. Các ví dụ lỗi của sản phẩm phải được ghi là cấu hình/kịch bản do đội cài.

## Bằng chứng ngoài MoMo và giải pháp đã có

[Changelog Talon.One tháng 01/2025](https://docs.talon.one/whats-new/2025/01/01) xác nhận đã sửa lỗi liên quan hiệu lực giới hạn ngân sách trong một số tình huống. Đây là bằng chứng loại lỗi tồn tại trong hệ thống ưu đãi thực; không suy mức thiệt hại hoặc áp sang MoMo.

| Năng lực hiện hữu | Nguồn trực tiếp | Hệ quả với tính khác biệt |
|---|---|---|
| Staging, dry-run, revision | [Talon.One staging](https://docs.talon.one/docs/product/campaigns/create-and-manage-campaigns), [revision](https://docs.talon.one/docs/product/campaigns/revise-campaigns) | Một nút chạy thử hoặc lịch sử phiên bản tự nó chưa mới |
| Giải thích coupon không áp dụng | [Coupon Rejection Summary](https://www.talon.one/blog/introducing-coupon-rejection-summary) | Không lấy “AI giải thích lý do” làm lợi thế duy nhất |
| Hỏi dữ liệu campaign bằng AI | [Talon.One MCP](https://docs.talon.one/docs/dev/mcp/overview) | Chat với cấu hình cũng có tiền lệ; chưa thử môi trường hãng |
| AI tạo cấu hình và kiểm tra trước launch | [Voucherify Vincent, 22/04/2026](https://www.voucherify.io/blog/q1-2026-product-update-vincent-and-loyalty-2-0) | Cần bỏ tuyên bố rộng rằng AI preflight là vùng trống; tính năng là công bố của hãng, chưa benchmark trực tiếp |
| Cảnh báo rủi ro cấu hình do AI tạo | [Talon.One AI best practices](https://docs.talon.one/docs/dev/mcp/best-practices) | Có lý do thiết kế lớp kiểm chứng và xác nhận độc lập, thay vì để cùng một model tự tạo rồi tự phê duyệt |

Chưa có bằng chứng MoMo dùng các hãng trên. Chưa chứng minh các hãng thiếu bộ kiểm chứng tương tự. Không tuyên bố “đầu tiên”, “duy nhất”, hoặc tốt hơn sản phẩm chưa thử.

## Giả thuyết khác biệt hẹp của đội

1. Người dùng hiểu được mỗi điều kiện tham chiếu bắt nguồn từ đâu và có thể sửa trước khi kiểm tra.
2. Mỗi phát hiện đưa ra một ca tái hiện được, so kỳ vọng với cấu hình và chỉ field/điều kiện liên quan.
3. Tiền cấp thừa và cấp thiếu được tính lại bằng engine, không phụ thuộc câu trả lời của LLM.
4. Thiếu lịch sử, danh mục, quy tắc làm tròn hoặc phạm vi engine thì báo đúng giới hạn; không gắn nhãn đã an toàn.
5. Đổi cấu hình thì có bộ ca hồi quy và bằng chứng phiên bản để người khác chạy lại.

Từng giả thuyết phải so với checklist/form và LLM đọc văn bản. Nếu không tạo cải thiện quan sát được thì giảm phạm vi hoặc đổi cách can thiệp, không tự cộng thêm tính năng để gọi là khác biệt.

## Khoảng trống quyết định và câu hỏi phỏng vấn

Chưa biết lỗi phổ biến nhất, thời gian review hiện tại, công cụ MoMo đã có và operator có thể xuất cấu hình theo cách nào. Đây là bốn điều ảnh hưởng khả năng triển khai thật.

Nội dung phỏng vấn ngắn đề xuất, chưa thực hiện hoặc gửi liên hệ:

1. Kể lại lần gần nhất cấu hình một ưu đãi: brief đến từ đâu, ai duyệt và ai nhập?
2. Một lần phải hỏi lại/sửa: thiếu thông tin gì, phát hiện ở giai đoạn nào?
3. Công cụ hiện tại đã chặn được loại lỗi nào? Cho xem một ví dụ được phép chia sẻ.
4. Muốn xác nhận cấu hình, anh/chị phải chuẩn bị giao dịch và trạng thái nào?
5. Khi sửa, ca nào bắt buộc chạy lại và bằng chứng duyệt được lưu thế nào?
6. Một báo cáo phản ví dụ cần gì để anh/chị tin và tự sửa được?
7. Có thể dùng bản xuất JSON/form độc lập không, hay cần adapter đặc thù?
8. Điều gì khiến công cụ tăng công kiểm tra thay vì giảm?

Thành viên kế toán kiểm tra được phần tiền và một số logic; nên tìm thêm người làm QA/campaign để kiểm chứng workflow. Nếu chưa có, công bố đánh giá nội bộ và giữ claims ở mức bộ kiểm tra kỹ thuật, không nhận đã chứng minh tiết kiệm cho MoMo.
