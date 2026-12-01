# Ca expected do người review lập độc lập

R1 vẫn WAITING_REVIEW, **27/11/2026 chưa có người review hoặc ca reviewed**. Sao chép [mẫu](independent-case-template.json) thành tệp mới; lập 20–30 ca trước khi xem kết quả engine/generator. M5 chuẩn bị [25 ô trống](../../evaluation/review-packet/r1-25-blank-cases.json); mỗi tệp một spec, dùng nhiều tệp để bao gồm cả fixed/percentage. Không điền expected bằng cách chạy sản phẩm. Các ví dụ trong `examples/` là synthetic phục vụ kỹ thuật, không thay bộ reviewed này.

1. Ghi reviewer, ngày, origin và giả định; mô tả spec đầy đủ theo `promotion-app-0.1`.
2. Điền giao dịch, expected decision/reward và phép tính/lý do bằng tay. Bao gồm ca min `gt/gte`, cap, HALF_UP/FLOOR, zero/missing/false, timezone, usage và false kèm unknown.
3. Giữ `review_status=pending` cho tới khi người review xác nhận. Review số học không đồng nghĩa review nghiệp vụ campaign.
4. Sau khi hoàn tất, kỹ thuật đưa các ca vào test và dẫn tên bộ/hạn chế tại HANDOFF và M1/M5. Không công khai expected qua static route.

`python -m evaluation prepare-review` tạo lại các template trống; luôn sao chép sang tên tệp riêng trước khi điền. `python -m evaluation run` audit JSON dưới `data/review/`, bỏ template; chỉ chấm tệp có reviewer thật, reviewed_at có timezone, origin/review_scope, spec hợp lệ, ca reviewed và phép tính/lý do. Đây là kiểm tra metadata được cung cấp, không phải tự xác thực danh tính hay cấp review. Review số học không tự biến nguồn công khai pending thành gold.

[Packet R2](../../evaluation/review-packet/public-source-review.json) có 12 URL/câu hỏi cần mở nguồn và duyệt từng field. Mẫu [holdout mới](../../evaluation/review-packet/fresh-holdout-template.json) chỉ là biểu mẫu, không phải tập đã niêm phong. Corpus train/validation/test hiện có đều đã dùng regression; cần ca mới thật, nhãn độc lập và hash niêm phong trước lượt đánh giá đầu để được gọi là holdout. Xem [evaluation](../../topic/evaluation.md) để nạp checklist/session thật; chưa có người làm thì không điền danh tính hoặc số phút giả.
