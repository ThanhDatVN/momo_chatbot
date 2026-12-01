# Dữ liệu cho kiểm chứng cấu hình ưu đãi

**Phạm vi hiện tại:** đây là data plan của module ưu đãi. Toàn bộ dữ liệu cho Trợ lý bán hàng, nguồn/cách sinh/demo/lợi ích ở [sales-data-plan](sales-data-plan.md); [starter và lệnh chạy](../data/sales/README.md). Không thay corpus ưu đãi bằng dữ liệu sales mới.

Mục tiêu là có văn bản nguồn, bản điều kiện được người duyệt xác nhận, cấu hình mock và kịch bản có đáp án độc lập. **Chưa tìm thấy bộ công khai đủ bốn lớp này cho MoMo.** Đội cần biên soạn phần cấu hình/nhãn; không cần dữ liệu giao dịch nội bộ để kiểm tra kỹ thuật trong sandbox.

## Nguồn đầu vào đã đọc

| Nguồn MoMo | Phần dùng được | Điều phải giữ là chưa xác minh | Vai trò dữ liệu |
|---|---|---|---|
| [VPBank](https://www.momo.vn/tin-tuc/khuyen-mai/dac-quyen-khi-thanh-toan-bang-nguon-tien-vpbank-8496) | Giảm tiền cố định, ngưỡng, nguồn tiền, lượt | Nhóm nhận thông báo, mốc giờ chính xác/điều chỉnh sau đăng | Mẫu đơn giản sau duyệt |
| [Guardian](https://www.momo.vn/tin-tuc/khuyen-mai/giam-them-10-toi-da-100000d-tren-app-guardian-vn-8591) | Phần trăm, cap, đơn đầu | Ngân sách còn, rounding và thứ tự cộng các ưu đãi | Mẫu phần trăm sau duyệt |
| [Bảo hiểm Tai nạn](https://www.momo.vn/tin-tuc/khuyen-mai/mua-bao-hiem-tai-nan-tiet-kiem-hon-9123) | Ngưỡng, phần trăm, cap | Diễn giải điều kiện ở nhiều mục, nhóm bị hạn chế | Mẫu hỏi lại/giữ mơ hồ |
| [FPT](https://www.momo.vn/tin-tuc/khuyen-mai/thanh-toan-hoa-don-dich-vu-fpt-nhap-ma-mmfpt-giam-9149) | Nhánh fixed/percentage theo trạng thái | Tồn mã, cơ chế nhánh khi thiếu trạng thái và quy tắc số học chưa nêu | Ca phân nhánh/ngoài phạm vi đầu |
| [MoMoQR SME](https://www.momo.vn/tin-tuc/khuyen-mai/hoan-ngay-10000d-khi-quet-momoqr-9106) | Điều kiện lịch sử, kênh và lượt | Danh mục cửa hàng ngoài, lịch sử người thật | Ca thiếu dữ liệu/negative control |
| [Tích tem Nestlé](https://www.momo.vn/tin-tuc/khuyen-mai/tich-tem-san-qua-hoan-tien-tong-cong-den-135k-9118) | Cấu trúc nhiệm vụ và phụ thuộc danh mục | SKU/store, state nhiều giai đoạn | Ca nhận diện ngoài phạm vi |
| [Giới thiệu Hoàn Tiền Mua Sắm](https://www.momo.vn/tin-tuc/khuyen-mai/gioi-thieu-ban-moi-vao-hoan-tien-mua-sam-nhan-9114) | Sự kiện, vai trò và điều kiện hoàn/hủy | Nhóm không áp dụng, lịch sử và sự kiện chưa có | Ca giữ unknown/ngoài phạm vi |
| [Google Play lần đầu](https://www.momo.vn/tin-tuc/khuyen-mai/lan-dau-thanh-toan-google-play-qua-momo-nhan-ngay-9147) | Fixed/ngưỡng và first-service-use | Giới hạn voucher chung, lịch sử, ngày kết thúc | Mẫu fixed sau duyệt |
| [Con Cưng](https://www.momo.vn/tin-tuc/khuyen-mai/don-tet-cung-con-cung-uu-dai-lon-khi-dung-vi-tra-8454) | Hai coupon có điều kiện khác nhau | Lượt dùng chung và loại trừ sản phẩm | Review phạm vi/limit; chưa kiểm tra tương tác nhiều campaign |
| [Satrafoods](https://www.momo.vn/tin-tuc/khuyen-mai/khai-truong-satrafoods-becamex-binh-duong-giam-30-8618) | Percentage/cap theo điểm bán | Ngưỡng không nêu, rounding/budget | Mẫu phân biệt missing với zero |
| [Khách sạn lần đầu](https://www.momo.vn/tin-tuc/khuyen-mai/lan-dau-dat-khach-san-giam-den-500000d-cho-ban-moi-8443) | Percentage/cap, ngưỡng zero được nêu | First-service-use, rounding, ngày kết thúc | Mẫu đối chiếu với ngưỡng không nêu |
| [Tammi](https://www.momo.vn/tin-tuc/khuyen-mai/chon-momo-thanh-toan-cac-tien-ich-tren-ung-dung-9081) | Percentage/cap và hai loại quyền lợi | Nhóm nhận được quy định ở nhiều mục | Mẫu hỏi lại, không gộp quyền lợi |

Chương trình lịch sử dùng làm tài liệu kiểm tra, không quảng bá như ưu đãi còn hiệu lực. Ngày truy cập và ngày chương trình khác nhau. Một bài được đọc đầy đủ cũng không bảo đảm đủ quy tắc triển khai nội bộ.

## Quyền dùng và phiên bản

Trang công khai không tự có giấy phép dataset mở. Bộ seed chỉ lưu **metadata, sự kiện định lượng và cấu trúc tự biên soạn có nguồn**; không phân phối nguyên bài/ảnh thương hiệu. Người nhập tài liệu tự quyết định quyền dùng tài liệu của họ. Tài sản bên ngoài cần khai báo theo [thể lệ](competition.md).

`source-manifest.json` lưu URL, loại nguồn, ngày đọc và fingerprint tệp nhận được khi tải thành công. Hash toàn HTML có thể đổi do navigation; không đủ chứng minh điều khoản đã đổi hoặc khôi phục văn bản cũ. Muốn tái lập phần hiểu văn bản cần input được phép giữ cùng lượt chạy. Kết quả engine vẫn tái lập từ reference, cấu hình và fixture được xuất.

Các bản [policy seed](../data/policy-seeds.json) là bản chuẩn hóa ban đầu **chờ người kiểm tra**, không phải cấu hình MoMo và không được dùng làm gold đã duyệt. [Sandbox fixture](../data/sandbox-fixture.json) là đặc tả/giao dịch hoàn toàn do đội tạo, có giả định số học rõ để kiểm tra engine; không đại diện cho chương trình thật. Dữ liệu hiện nằm ở `data/` tại gốc dự án.

## Tình trạng dữ liệu đã thực hiện

Đã có **12 nguồn, 9 policy draft và 12 nhiệm vụ review**; chưa có policy được người duyệt xác nhận. [Hướng dẫn dữ liệu](../data/README.md) ghi đường dẫn, schema, cách dùng và tái tạo.

Đã sinh riêng **100 chương trình tổng hợp**, 212 văn bản gồm ca scope, 1.050 candidate và 2.670 giao dịch. Oracle số nguyên được đối chiếu cài đặt Decimal riêng; 7 kiểm thử đã qua. Đây là kiểm tra tính nhất quán dữ liệu trong miền đã định nghĩa, chưa là benchmark nghiệp vụ MoMo hoặc kết quả model. Xem [manifest](../data/generated/v1/manifest.json) và [validation report](../data/generated/v1/validation-report.json).

Thể lệ công khai và corpus tổng hợp không trộn nhãn. Không lấy partial policy còn thiếu thành chương trình đầy đủ bằng mặc định ngầm. Chưa cần dataset lớn hoặc fine-tune để bắt đầu phát triển pipeline.

## Cấu trúc một bộ ca

| Lớp | Nội dung | Nơi phát sinh đáp án |
|---|---|---|
| Tài liệu | Input có phiên bản và locator | Văn bản người dùng có quyền dùng |
| Reference | Điều kiện, phần thiếu, scope, giả định | Người duyệt kiểm tra trước khi xem AI |
| Candidate | Cấu hình đúng, sai hoặc tương đương | Tạo thủ công hoặc mutation có lịch sử |
| Transaction/state | Số tiền, thời điểm, kênh, đối tượng mock, lượt trước đó | Generator theo miền đã định nghĩa |
| Expected | Eligibility, reward, unknown/unsupported, điều kiện liên quan | Phép tính/tình huống độc lập, người duyệt phân xử |

Không sinh cả reference và expected bằng cùng model rồi dùng chúng để chứng minh model đúng. Model có thể đề xuất nhãn, nhưng chưa có người duyệt phải giữ trạng thái chưa xác nhận. Không đưa expected, mutation name, reason đáp án hoặc tổng nhãn vào prompt/retrieval của lượt đánh giá.

## Các họ lỗi nên biên soạn

| Họ | Ví dụ thay đổi do đội cài | Ca phải có |
|---|---|---|
| Biên ngưỡng | `>=` thành `>`, đổi min amount | Dưới/đúng/trên ngưỡng |
| Phần trăm/trần | Bỏ cap, nhầm đơn vị tỷ lệ, cap khác | Chưa chạm/đúng/vượt cap |
| Đối tượng | Bỏ first order, đổi AND/OR | Hợp lệ và người gần giống nhưng không đủ |
| Nguồn/kênh | Bỏ bộ lọc, nhầm ví với nguồn ngân hàng | Đúng/sai/thiếu thuộc tính |
| Thời gian | Mất timezone, sai ngày cuối | Trước/đúng/sau mốc đã duyệt |
| Lượt dùng | Bỏ giới hạn, tăng counter sai | Lượt cuối, lượt sau, chuỗi tuần tự |
| Thiếu dữ kiện | Bỏ rounding, tồn mã hoặc danh mục | Phải hỏi lại/unknown, không báo đạt |
| Điều kiện tương đương | Đổi thứ tự, diễn đạt hoặc cấu trúc không đổi nghĩa | Không bị báo sai chỉ vì khác cú pháp |

Mutation là lỗi cố ý để kiểm tra năng lực phát hiện, không phải tỷ lệ lỗi của MoMo. Một mutation không làm đổi hành vi trong miền kiểm tra là equivalent/out of domain; không ép tính vào mẫu số “lỗi bị bỏ lọt”.

## Quy mô và chia tập thực tế

Nguồn hiện có 12 trang đã đọc phần liên quan và 9 policy draft. Corpus tổng hợp được chia 60/20/20 chương trình cho train/validation/test; chương trình, canonical spec và văn bản giống hệt không giao nhau. Từ vựng và cơ chế vẫn có phần chung; mẫu tổng hợp không thay việc đo trên văn bản thực.

Phần còn thiếu quan trọng là gold thủ công. Bắt đầu bằng 20–30 ca mới do người duyệt viết trước khi xem generator/model; sau đó mở rộng đến 60–100 ca reviewed nếu thời gian cho phép. Các đặc tả tự tạo gắn nhãn tổng hợp; đổi cách trình bày hoặc số tiền không tăng số chương trình nguồn độc lập.

Tách dev và test theo **toàn bộ chương trình/template/họ biến đổi**; không chỉ đổi tên/ngày/số tiền. Với số nguồn ít, giữ ít nhất một họ quy tắc và các ca phức tạp ngoài phạm vi để thử chưa thấy. Ghi rõ nếu mọi loại cấu trúc đã xuất hiện trong phát triển. Không báo tỷ lệ đại diện thị trường từ tập nhỏ tiện lợi.

Test riêng hai trục: hiểu tiếng Việt (văn bản → điều kiện) và thực thi (reference đã duyệt → kết quả). Thêm đánh giá end-to-end để đo công sửa; một engine đúng trên fixture không bù cho bản trích điều kiện sai.

## Những dữ liệu không cần cho phiên bản đầu

Không cần ảnh hóa đơn, sao kê, log SOC, dữ liệu tín dụng, thông tin định danh thật hoặc tập hội thoại nạn nhân. Các bộ đối soát/OCR đã tìm ở giai đoạn chọn đề không thuộc corpus dự án này. Lịch sử lượt dùng và thuộc tính đối tượng được mock rõ, không tuyên bố xác minh điều kiện khách hàng thực.

## Điều kiện hoàn tất dữ liệu

Mỗi ca có nguồn hoặc nhãn tự tạo, reference version, expected và người/ phương pháp xác nhận; trường chưa rõ có nhãn đúng; test giữ riêng không rò đáp án. Chưa có reviewer campaign độc lập thì mô tả kết quả là đánh giá kỹ thuật và review nội bộ. Nguồn dữ liệu có sẵn không thay cho xác nhận sản phẩm hữu ích trong công việc thật.
