# R4b · Thành viên, quyền và vòng đời khóa workspace

Cập nhật 29/11/2026. Revision `sales-0.3.0-access-r4b.1`. Lát này bổ sung danh tính **do chủ workspace cấp**, phân quyền thao tác, thu hồi/thay khóa và cấp lại chủ shop sau restore. Đây chưa phải đăng nhập SSO hoặc chứng thực danh tính bên ngoài. Tên người được cấp trong test đều giả lập; không nâng số reviewer/shop thật đã nghiệm thu.

## Bắt đầu sử dụng

```powershell
python scripts/start_sales_access_demo.py
python scripts/check_sales_access.py
```

Launcher dùng DB/cổng riêng `.runtime/sales-access-r4b-demo.sqlite3`. Tạo cửa hàng tại **Dữ liệu**, rồi mở **Thành viên và khóa truy cập** dưới dòng ngữ cảnh; hoặc mở `/sales-access`. Có thể dùng workspace workflow đã lưu bằng khóa cũ. Workspace legacy cần chuyển sang workflow có backup trước khi bật thành viên.

1. Điền tên chủ cửa hàng, xác nhận khóa dùng chung sẽ ngừng truy cập, chọn **Bật thành viên và quyền riêng**.
2. Trình duyệt tạo khóa ngẫu nhiên trước POST và gửi SHA-256; server lưu hash. Khóa chủ mới được lưu vào phiên hiện tại. Giữ nội dung mở workspace ở nơi riêng rồi chọn **Tôi đã lưu khóa, ẩn nội dung**.
3. Cấp thành viên với tên, vai trò và ngày hết hạn theo giờ Việt Nam, tối đa 90 ngày. Chỉ giao nội dung khóa cho người được cấp; giao diện sao chép chưa gửi cho ai.
4. Nhân viên mở `/sales-access` trên trình duyệt riêng, nhập mã workspace và khóa. Mỗi workspace lưu một khóa đang dùng trong trình duyệt; dùng trình duyệt riêng để giữ phiên chủ cửa hàng.
5. Chủ shop có thể thu hồi khóa nhân viên hoặc thay bằng khóa mới. Khóa đã thu hồi/hết hạn không truy cập được; key/hash cũ không được tái sử dụng để khôi phục quyền.

Khi chưa bật thành viên, khóa cũ tiếp tục có quyền như trước và review vẫn mang nhãn tự khai. Bật quyền là thao tác rõ ràng của người giữ khóa cũ, không tự chuyển mọi workspace hoặc tạo danh tính cho người dùng.

## Quyền theo thao tác

| Vai trò | Đọc hồ sơ | Tư vấn/quote/đơn nháp/care | Sửa dữ liệu shop | Duyệt dữ liệu/gap | Export | Cấp/thu hồi/thay khóa |
|---|---|---|---|---|---|---|
| Chủ cửa hàng | Có | Có | Có | Có | Có | Có |
| Quản lý dữ liệu | Có | Có | Có | Không | Có | Không |
| Người duyệt | Có | Không | Không | Có | Không | Không |
| Nhân viên bán hàng | Có | Có | Không | Không | Không | Không |
| Chỉ xem | Có | Không | Không | Không | Không | Không |

Quyền được kiểm ở server; nút/ô nhập trên UI cũng giới hạn theo vai trò. Thao tác ghi chưa được phân loại mặc định yêu cầu owner. Đổi giá/tồn qua nút demo vẫn cần quyền sửa dữ liệu; không dùng đường demo để vượt quyền. Bearer sai, hết hạn, thu hồi hoặc thuộc workspace khác trả 404; vai trò đang hợp lệ nhưng không có quyền trả 403.

Phạm vi hiện tại là **toàn bộ dữ liệu trong workspace**, chưa tách khách theo nhân viên hoặc che từng trường thông tin. Vai trò chỉ xem vẫn đọc được hồ sơ và nguồn; hạn chế endpoint export không phải cam kết chống sao chép dữ liệu đã có quyền đọc. Chủ shop vẫn có thể tự duyệt; chưa có quy tắc bắt buộc hai người độc lập.

## Danh tính và lịch sử thao tác

Server buộc `reviewer` của data review và `actor` của care/gap theo thành viên đã xác thực. Chuỗi tên người gửi trong body không thể ghi đè người thực hiện. Review lưu thêm principal ID và các target/digest đã xem trong receipt; audit nghiệp vụ mới gắn principal ID, credential ID và vai trò tại thời điểm ghi.

Receipt của review và care trong workspace managed còn gắn principal ID, nên hai thành viên trùng tên không thể replay thao tác của nhau bằng cùng key/payload. Các receipt dữ liệu thông thường và xác nhận đơn nháp giữ phạm vi workspace theo contract hiện có; replay trả kết quả cũ và không viết lại tác giả/audit.

Quyền/hiệu lực khóa được kiểm lại bên trong transaction ghi SQLite, bao gồm thao tác tư vấn lưu bằng CAS. Nếu khóa bị thu hồi sau bước kiểm đầu request nhưng trước commit, thay đổi không được ghi. Request đọc đã được cho phép hoặc provider call đã bắt đầu không được cam kết hủy ngay khi thu hồi; chưa có cơ chế hủy các call đang chạy.

Tên/vai trò principal, hash/thời điểm/hạn khóa, receipt và audit cấp quyền giữ lịch sử. Vai trò không sửa trực tiếp trên principal cũ: thu hồi khóa rồi cấp thành viên/quyền mới. Thay khóa thêm credential mới và thu hồi cũ trong cùng transaction. Không có thao tác chỉ thu hồi khóa chủ cuối cùng; phải thay bằng khóa mới. Metadata quyền có version riêng, không làm đổi nhu cầu/snapshot quote hoặc version nghiệp vụ khi chỉ cấp quyền.

Giới hạn local: 100 principal, 500 credential, 1.200 mutation receipt/workspace. Vượt giới hạn báo lỗi; chưa có lưu trữ/compaction tự động. Cần giải quyết lịch sử trước dùng dài hạn, đặc biệt các workspace đã gần đầy trước khi dự kiến restore/rekey.

## Mất phản hồi và lưu khóa

Enable/grant/rotate/revoke lưu mã thao tác và khóa mới trên trình duyệt trước POST. Mất phản hồi/reload dùng **Đối chiếu và thử lại cùng thao tác**; backend replay không tạo người hoặc khóa thứ hai. Khi thay chính khóa owner mà phản hồi bị mất, UI có thể đối chiếu bằng khóa thay thế đã lưu. Yêu cầu được server xác nhận chưa ghi do validation/version bị từ chối có thể bỏ để sửa; kết quả chưa rõ do lỗi mạng không bị tự bỏ.

Pending và handoff lưu theo workspace cùng fingerprint của khóa phiên. Đổi sang khóa thành viên khác không tự hiện nội dung khóa đã cấp từ phiên owner. Browser storage vẫn là tài sản riêng của người sử dụng trình duyệt; cơ chế này không thay việc dùng trình duyệt riêng hoặc bảo vệ máy của chủ shop.

Server không trả lại khóa gốc từ hash. Nội dung handoff được giữ cục bộ tới khi người dùng xác nhận đã lưu; không cấp/thay khóa tiếp để ghi đè một handoff chưa xác nhận. Quyền gắn với người giữ khóa: ai được chia sẻ khóa có thể thao tác dưới thành viên đó. Không coi tên trong UI là xác minh người thật hoặc chống chia sẻ khóa.

Token ở browser storage và file recovery là dữ liệu riêng. Không đưa vào URL, screenshot, output ZIP hoặc log. Đường tạo credential nhận hash; API quản lý chỉ trả credential ID/metadata, không hash hoặc plaintext. API caller tự tạo khóa cần dùng bí mật ngẫu nhiên đủ mạnh; browser UI tạo 32 byte ngẫu nhiên.

## API và chuyển đổi

| API dưới `/api/sales/{wid}/access` | Hành vi |
|---|---|
| `GET /me` | Danh tính, vai trò, quyền và version truy cập hiện tại |
| `GET` | Owner xem danh sách thành viên/khóa và audit, không có secret/hash |
| `POST /enable` | Khóa chung hiện tại bật owner riêng; CAS version nghiệp vụ; root cũ chỉ còn replay đúng receipt enable |
| `POST /grants` | Owner cấp manager/reviewer/seller/viewer, key hash và hạn trong 90 ngày |
| `POST /revoke` | Owner thu hồi khóa, giữ audit |
| `POST /rotate` | Owner thay credential, giữ principal và thời hạn của credential đó |

Các mutation có idempotency key và expected access version; auth luôn đứng trước replay. Metadata nằm trong bảng `sales_access`, tách khỏi tài liệu workflow để API đọc nghiệp vụ không trả credential hashes. Giữ tương thích các workspace cũ đến khi owner chọn bật; không có endpoint tắt quyền để làm sống lại khóa chung cũ.

## Phục hồi workspace đã quản lý quyền

Lệnh backup/verify/restore R4a tiếp tục dùng được. Với workspace đã bật thành viên, restore sẽ **khóa truy cập và thu hồi toàn bộ credential trong bản sao**, tránh làm sống lại khóa đã thu hồi hoặc thay sau thời điểm backup. Khóa chung cũ cũng không mở được workspace đã bật quyền.

Điều này áp dụng khi snapshot có metadata managed. Backup được lấy trước lúc bật thành viên vẫn phục hồi theo đường legacy R4a; không thể tự biết thay đổi quyền sau snapshot. Operator cần bật quyền/thay khóa trước khi mở bản legacy phục hồi ra host. Phục hồi local không là bằng chứng đã xử lý mọi sự kiện ngoài snapshot hoặc quy trình recovery trên host.

Sau khi restore vào path mới, trước khi mở phục vụ, operator chạy local:

```powershell
python -m app.access_recovery --database .runtime/recovered-new.sqlite3 --workspace WORKSPACE_ID --name "Tên chủ cửa hàng phục hồi" --token-file private-backups/recovery-owner.key
```

Chỉ nhận workspace đang khóa sau restore và **file khóa mới**. CLI không in secret, không ghi đè file đã có và từ chối lưu vào thư mục static. Trên POSIX file được tạo mode 0600; Windows dùng ACL kế thừa của thư mục, cần chọn thư mục riêng được bảo vệ. Nếu transaction thất bại, chỉ file mới của thao tác đó bị bỏ. Đọc file riêng để mở `/sales-access`; các khóa cũ tiếp tục bị thu hồi, chủ phục hồi cấp lại nhân viên theo nhu cầu.

Audit ghi một principal owner mới, giữ nguyên danh tính/lịch sử cũ. Người chủ mới không được dùng tên cũ để replay mutation care gắn actor cũ; đọc case và tiếp tục bằng thao tác mới. Confirm đơn nháp đã tồn tại và data receipt được đối chiếu theo contract hiện có, không viết lại snapshot. Model recovery hold vẫn còn; cấp lại owner không mở ngân sách API. Xem [R4a](sales-ops-r4.md) cho đối soát billing và ranh giới dữ liệu sau snapshot.

## Kiểm chứng và phần còn mở

[Acceptance](../evaluation/results/sales-access-r4b/checks.json), [test quyền API](../tests/test_sales_access.py), [ca UI/HTTP](../tests/workspace_access_dom.cjs), [managed recovery drill](../evaluation/results/sales-access-r4b/managed-recovery-drill.json). Test dùng DB/cổng tạm và người/khóa giả lập. Không cấp quyền thật hoặc thay khóa của workspace người dùng đang dùng.

**LOCAL_ACCESS_DONE:** 255 Python +7 data, 150 DOM/HTTP (16 Python/8 DOM mới); 14 checkpoint recovery thường và 17 managed, restart S3/S4, 2 replay và S6 12/12 ca/49 assertion đều qua. 548 tệp bảo vệ giữ hash trong acceptance, source không đổi. [Bàn giao](../evaluation/results/sales-access-r4b/delivery-checks.json). Demo cuối dùng http://127.0.0.1:49233/sales-access; tạo cửa hàng ở Dữ liệu hoặc mở bằng khóa được cấp.

Các phần tiếp tục R4: chính sách lưu lịch sử và giới hạn contract, đăng nhập/chứng thực người dùng khi cần triển khai thực, quy trình đối soát/mở model, shop/reviewer/model/host thật. Visual R3 còn mở; S6/S7 archive chưa rebuild. Coverage gốc 30 full/2 partial/4 F10 chưa làm/0 reviewed giữ nguyên.
