# Cuộc thi MoMo Tech Contest 2026

Nguồn quy định: [thể lệ chính thức](https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf), [đề thi](https://techday.momo.vn/topic.html) và [JSON nội dung đề thi do trang chính thức tải](https://techday.momo.vn/content/exam.json). **Đã tải/đối chiếu lại 27/11/2026, GMT+7**; các mốc và định dạng dưới đây vẫn khớp. [Hash và cổng bắt buộc](../evaluation/results/m6-official-requirements.json). Đây là các yêu cầu cần giữ khi triển khai đề tài đã chọn.

**Đối chiếu mới nhất 28/11/2026 cho Sales S7:** PDF thể lệ và exam JSON đều HTTP 200, [hash/định dạng/hạn chính thức](../evaluation/results/sales-s7/official-requirements.json) khớp các yêu cầu bên dưới. Bộ Sales [S7 PREPARED_INCOMPLETE](sales-s7-submission.md): guide 1 A4/slide 9 trang/source ZIP riêng; MP4/URL/model/review/browser/host vẫn thiếu. Artifact ưu đãi cũ chỉ lưu trữ. Registration đã qua hạn 27/11; chưa có bằng chứng đội đã đăng ký, không tự suy diễn tư cách hoặc submit thay đội.

## Đề bài và hướng sản phẩm

**Imagine the Future Workspace — Human Centered. AI Powered.** Xây sản phẩm ứng dụng AI thay đổi cách đội ngũ fintech làm việc và tạo giá trị cho người dùng. Phạm vi người dùng cho phép cá nhân, người bán, doanh nghiệp và đội vận hành.

Định hướng sản phẩm cập nhật 27/11: **Trợ lý bán hàng cho cửa hàng bán lẻ nhỏ**, hỗ trợ tư vấn, bán hàng và chăm sóc khách; kiểm chứng ưu đãi là một module. Thuộc chủ đề **Trợ lý AI**; xem [product brief](product-brief.md). Sản phẩm cần hoạt động trực tuyến để ban giám khảo tự dùng; AI tạo giá trị cốt lõi trong công việc. Đây là quyết định của đội, không phải tên đề tài BTC giao riêng.

## Tiêu chí chấm

Điều 18 có ba tiêu chí: **sáng tạo**, **chất lượng và mức độ hoàn thiện**, **tiềm năng tác động**. Không có trọng số công khai trong bản thể lệ đã đọc. Các chỉ số kiểm thử của đội là bằng chứng sản phẩm, không phải rubric bổ sung của BTC.

## Lịch và điều kiện duy trì

| Mốc | Giờ Việt Nam |
|---|---|
| Đóng đăng ký và nhận câu hỏi làm rõ | 27/11/2026, 23:59:59 |
| Hạn nộp bài | 03/12/2026, 23:59:59 |
| Công bố 5 đội chung kết | 08/12/2026 |
| Chung kết trực tiếp tại TP.HCM | 11/12/2026 |

Điều 10 yêu cầu duy trì truy cập và hoạt động sản phẩm đến hết TechDay, không cập nhật bài thi sau hạn nộp. Thiết kế hosting/model cần đáp ứng thời gian này; tài khoản cá nhân trên máy local không thay sản phẩm trực tuyến.

Tại 27/11/2026, hạn đăng ký là hôm nay; chưa có xác nhận đăng ký hoặc nộp trong workspace. Không coi artifact local, URL localhost hoặc cấu hình deploy là đã đáp ứng yêu cầu online. Đội tự đối chiếu email/kênh chính thức; chưa gửi form hoặc chấp nhận điều khoản thay đội.

## Thành phần bài nộp

| Thành phần | Yêu cầu cần giữ |
|---|---|
| Hướng dẫn sử dụng | PDF tối đa 1 trang A4; có URL, tài khoản thử nếu cần |
| Mã nguồn | ZIP; README hướng dẫn chạy, công nghệ và khai báo tài sản/thư viện/công cụ AI có sẵn |
| Slide | PDF tối đa 10 trang; dùng cho chung kết, không sửa sau khi nộp |
| Video | MP4 tối đa 3 phút; quay sản phẩm đang chạy thật |

S7 Sales hiện chỉ có **bản chuẩn bị**: PDF hướng dẫn 1 A4, slide 9 trang, source ZIP/khai báo/hash đã kiểm riêng. Chưa có URL công khai hoặc MP4 footage thật, nên chưa đủ bộ để nộp. Slide 8 trang/gói M7 ưu đãi là lịch sử. [Checklist và phân biệt chuẩn bị/nộp](submission-checklist.md), [kế hoạch duy trì](sales-s7-submission.md#runbook-duy-trì-truy-cập-bản-chốt).

## Điều kiện đội và tài sản

Đội 2–3 người, mỗi người một đội; thí sinh là sinh viên đại học/cao đẳng ở Việt Nam, quốc tịch Việt Nam, 18–23 tuổi tại thời điểm đăng ký. Điều 5 loại trừ người đang làm việc/thực tập cho MoMo và công ty thành viên theo các hình thức nêu trong thể lệ. Thành viên tự đối chiếu điều kiện cá nhân.

Điều 11–13 yêu cầu sử dụng tài nguyên đúng quyền/phạm vi và khai báo tài sản có sẵn. Với đề tài này: dẫn nguồn thể lệ khuyến mãi, khai báo dữ liệu mô phỏng/cấu hình do đội tạo và các công cụ AI. Không có căn cứ mặc định được cấp API, cấu hình campaign hoặc dữ liệu giao dịch nội bộ MoMo.

## Các điểm không dùng làm giả định triển khai

Chưa có trọng số chấm hoặc tài nguyên riêng dành cho đội được xác nhận. Giữ kiến trúc hoạt động độc lập với hệ thống nội bộ; nếu BTC làm rõ điều kiện mới thì cập nhật yêu cầu trước khi đóng băng bài nộp.
