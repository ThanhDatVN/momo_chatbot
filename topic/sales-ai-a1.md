# A1 · Trợ lý AI local trong Bán hàng

**Hiện hành A1.5 · 30/11:** http://127.0.0.1:51413/sales-consult; `python scripts/start_sales_ai_policy_demo.py`, DB riêng `.runtime/sales-ai-policy-demo.sqlite3`. [Hồi quy](../evaluation/results/sales-ai-policy/checks.json), [model chính sách](../evaluation/results/sales-ai-policy/real-final/checks.json), [model bán hàng](../evaluation/results/sales-ai-policy/real-regression/checks.json).

Ghi câu hỏi như **“Chính sách đổi trả thế nào?”**, **“Bảo hành thế nào?”** hoặc **“Phí ship bao nhiêu?”** rồi tạo nháp AI. Khung **Đối chiếu chính sách** hiện nguyên văn nguồn có liên quan, điều kiện/ngoại lệ đầy đủ, phiên bản và các mốc hiệu lực. Không chia/cắt nguồn để chọn riêng phần có lợi. Câu hỏi chính sách được ưu tiên trước câu hỏi mua hàng không liên quan; khách đã dừng vẫn không bị hỏi tiếp.

Intent hiện lấy từ tin customer/staff mới nhất bằng một tập cụm từ hữu hạn. Khi hỏi tiếp, ghi rõ chủ đề chính sách để dùng khung này; duy trì đối thoại policy qua nhiều tin không nhắc chủ đề và triage trong thanh công việc chính còn là phần tiếp theo. Ưu tiên chính sách trong lát này áp dụng cho nháp AI.

Trạng thái **áp dụng chưa được xác minh** luôn được giữ riêng với trạng thái nguồn. Nguồn approved chỉ được đưa vào nếu không nằm ngoài hiệu lực; không đủ để kết luận ca khách đủ điều kiện. Có nhiều nguồn cùng hiệu lực thì hiện từng nguồn và báo cần xác định phạm vi, không tự chọn version. Nguồn chưa duyệt, đã hết hạn, chưa tới hiệu lực, trống hoặc chưa đưa đủ vào ngữ cảnh được báo rõ. Tối đa sáu policy card trong một lượt, mỗi card giữ nguyên văn; nguồn quá dài bị bỏ nguyên khối và đánh dấu chưa đủ, không dùng đoạn cắt như bản chính sách đầy đủ.

Nháp dùng mẫu có căn cứ và yêu cầu đối chiếu điều kiện; không tự hứa đổi/hoàn tiền/bảo hành. Model tóm tắt câu hỏi và vẫn có thể diễn đạt sai, nên người bán cần đọc lại. `policy_review` do code dựng, không nhận eligibility hay đề xuất nhu cầu mới từ model trong ca này. Người bán có thể sửa nháp rồi xác nhận trước copy như cũ; không gửi tin hoặc thực hiện giao dịch.

Để dùng chính sách đã duyệt: tạo/chọn cửa hàng của bạn tại **Dữ liệu**, nhập nguyên văn và mốc hiệu lực, đối chiếu nguồn rồi duyệt bằng quyền phù hợp; trở lại Bán hàng trong cùng cửa hàng để hỏi. Starter giả lập có nguồn pending và không thể được tự nâng thành nguồn owner-reviewed; ca đó phải báo chưa có nguồn đủ điều kiện. Các approval trong kiểm thử là fixture hoặc thao tác giả lập trên cửa hàng kiểm thử riêng, không là nghiệm thu shop/người bán thật.

Nguồn sửa sau khi tạo nháp làm nháp cũ stale; bản snapshot cũ vẫn đọc được. Hạn nháp bị cắt ở thời điểm nguồn hết hiệu lực hoặc một nguồn tương lai bắt đầu hiệu lực, kể cả khi lúc tạo chưa có policy card khả dụng. Trước copy vẫn đọc lại server để kiểm nguồn/hạn. Đổi cửa hàng/ca xóa phần chính sách đang hiển thị.

```powershell
python scripts/check_sales_ai.py --output-dir evaluation/results/NEW_POLICY_CHECK --revision sales-0.3.0-ai-a1.5
python scripts/check_sales_ai_policy_model.py --output-dir evaluation/results/NEW_REAL_POLICY_CHECK
python scripts/check_sales_ai_policy_regression.py --output-dir evaluation/results/NEW_REAL_REGRESSION
```

Đây là kiểm nguồn và hỗ trợ đối chiếu thủ công. Bộ quyết định điều kiện theo ngày mua/tình trạng/hóa đơn/ngoại lệ, đánh giá độ hiểu policy tổng quát, người bán và visual vẫn còn mở. Các phần bên dưới là snapshot lịch sử.

**Kiểm chứng A1.5:** 352 Python +7 data, 183 DOM/HTTP và recovery/restart/replay qua. Model policy 8/8 ca nguồn/nháp +UI qua; bộ model bán hàng giữ 10/10 trích và 12/12 preview, tổng 33 call cuối/API phí 0. [Bàn giao](../evaluation/results/sales-ai-policy/delivery-checks.json) ghi phạm vi nguồn/guard có kiểm soát. Tóm tắt tự do ở ca future/oversized còn nhầm trạng thái nguồn; packet nguồn và nháp ràng buộc đúng, nhưng không chấm toàn bộ lời diễn giải là đạt. Việc sửa tóm tắt và kiểm thực với người bán/visual còn mở.

## Snapshot kiểm đủ nhu cầu A1.4 · 30/11

**Hiện hành A1.4 · 30/11:** http://127.0.0.1:52090/sales-consult; `python scripts/start_sales_ai_stability_demo.py`, DB riêng `.runtime/sales-ai-stability-demo.sqlite3`. [Hồi quy](../evaluation/results/sales-ai-stability/checks.json), [model lặp](../evaluation/results/sales-ai-stability/repeated-final/checks.json), [regression model](../evaluation/results/sales-ai-stability/real-regression/checks.json).

Ca còn fallback được tái hiện: trong 8 lần cũ có ba lần model bỏ loại hàng/chức năng và chỉ trả các mục ngân sách. Tiền 100.000đ vẫn đúng, nhưng thiếu mục khiến hệ thống dùng rules. Contract mới dùng các khóa riêng và bắt buộc đầy đủ field có trong nguồn; server vẫn kiểm giá trị và evidence, không tự điền phần thiếu. Tám lượt mới trên tám DB riêng đã trả đủ, không lấy từ cache; đây là phép đo ca cố định, không chứng minh độ chính xác tổng quát.

Nếu model vẫn thiếu mục, nhãn ca báo **AI còn thiếu mục… đang dùng quy tắc**, kèm tên mục cần đối chiếu. Đề xuất sai căn cứ báo cần kiểm bằng chứng. Kiểu/số tiền/ID vẫn phải qua kiểm tra; duplicate key JSON bị từ chối. Chỉ cache local proposal đầy đủ và có căn cứ, nên lần thử lại chủ động không bị giữ ở một kết quả thiếu. Mỗi thao tác vẫn chỉ có một call local, không có retry ngầm để chọn kết quả đẹp.

Phần `proposal_updates` nghiệp vụ và history cũ giữ dạng canonical có source span/constraint/correction. Thay đổi là wire contract của model local và thông báo; API bán hàng, source-bound replies, giá/báo giá và quyền hiện hành giữ ranh giới trước đó. Các phần A1.3/A1.2 bên dưới là snapshot.

Model regression A1.4 đã qua 10/10 ca trích, 12/12 preview và UI thực; 24 call trong bộ này, cộng 8 call đo lặp trên DB mới. API phí 0. Các ca giữ đúng trạng thái chưa rõ cũng được tính theo kỳ vọng, không có nghĩa model hiểu được tiền lóng hoặc tự xác minh mọi nhu cầu. Tóm tắt và policy vẫn cần người bán đọc lại; chưa nghiệm thu human/visual hay độ ổn định trên một tập câu nói rộng.

```powershell
python scripts/check_sales_ai.py --output-dir evaluation/results/NEW_STABILITY_CHECK --revision sales-0.3.0-ai-a1.4
python scripts/check_sales_ai_stability_model.py --output-dir evaluation/results/NEW_REPEAT_CHECK
python scripts/check_sales_ai_stability_suite.py --output-dir evaluation/results/NEW_REAL_REGRESSION
```

## Snapshot tiền bằng chữ A1.3 · 30/11

**Hiện hành A1.3 · 30/11:** http://127.0.0.1:52714/sales-consult; `python scripts/start_sales_ai_language_demo.py`, DB riêng `.runtime/sales-ai-language-demo.sqlite3`. [Hồi quy](../evaluation/results/sales-ai-language/checks.json), [model thật](../evaluation/results/sales-ai-language/real-final/checks.json). Bấm **Tạo ca mẫu để thử AI** để tạo ca với tiền bằng chữ và sở thích dễ bỏ túi; nút chạy trích nhu cầu bằng model và soạn preview. Trên server không bật model, nút không giả lập một kết quả AI thật. Mode/fallback trong ca vẫn được ghi đúng.

Grammar tiền mới nhận các dạng có đơn vị rõ: “hai trăm ngàn”, “một trăm linh năm nghìn”, “một trăm rưỡi nghìn”, “một triệu rưỡi”, “hai triệu ba trăm nghìn”. Hệ số từng nhóm tối đa 999; chưa nhận mọi cấu trúc tiền Việt. “Hai trăm” thiếu đơn vị, “một xị”, range hoặc nhóm số không đủ nghĩa phải chờ làm rõ. Giữ nguyên phân biệt giá hàng/ngân sách, tối đa/khoảng, mỗi món/cả giỏ/cả ship, quote/phủ định và câu nguồn Unicode; không cắt một hậu tố hợp lệ khỏi cụm sai để tự nhận tiền. Không chuyển đổi ngoại tệ.

“Tầm hai trăm ngàn” là ngân sách mềm; “tối đa hai trăm ngàn” là trần cứng. Tầm/tám được đối chiếu với chữ gốc có dấu. Câu trả lời ngắn bằng chữ chỉ thành ngân sách khi hệ thống vừa hỏi ngân sách. Hạ trần bằng chữ vô hiệu báo giá cũ; tiền vẫn được kiểm lại trước xác nhận.

Sở thích dễ bỏ/cất/mang túi được chuẩn hóa thành **Gọn nhẹ · Sở thích**. “Không cần nhỏ gọn” gỡ ưu tiên đó; câu trích dẫn/câu hỏi chưa thành khẳng định nhu cầu. Slot sở thích nay có câu nguồn và nút sửa/xác nhận bên cạnh. Sở thích khác như màu sắc chỉ được chấm khi có thuộc tính tương ứng, không dùng fact compact để kết luận đã đáp ứng màu sắc.

Đây là mở rộng parser và luồng có kiểm chứng. Model thật tạo tóm tắt/đề xuất, grammar chỉ cho tự nhận slot có căn cứ từ parser; không gọi các trường đã được rules ràng buộc là khả năng hiểu ngôn ngữ tổng quát của model. Các ranh giới nháp và lưu trữ A1.2 bên dưới tiếp tục áp dụng; số đo cũ là lịch sử.

```powershell
python scripts/check_sales_ai.py --output-dir evaluation/results/NEW_LANGUAGE_CHECK --revision sales-0.3.0-ai-a1.3
python scripts/check_sales_ai_language_model.py --output-dir evaluation/results/NEW_REAL_LANGUAGE_CHECK
```

**Kết quả A1.3:** 329 Python +7 data, 174 DOM/HTTP qua. Model thật: sáu ca mới đều đúng kỳ vọng, 12 preview và một luồng UI chạy trích/copy qua; 24 call cuối/API phí 0. Toàn bộ trích 9/10, ca `budget_negation` phải dùng rules dự phòng với `proposal_requires_review`; profile giữ đúng 100.000đ/phủ định và preview không sửa nghiệp vụ. Một lượt trước đạt 10/10 không được dùng để che lượt chốt còn fallback. [Delivery](../evaluation/results/sales-ai-language/delivery-checks.json) vì vậy tách kỹ thuật qua với mục tiêu chất lượng model chưa đạt; không là human review/visual/độ ổn định tổng quát.

## Snapshot chất lượng A1.2 · 30/11

**Cập nhật chất lượng 30/11 · `sales-0.3.0-ai-a1.2`:** demo hiện hành http://127.0.0.1:49849/sales-consult; chạy bằng `python scripts/start_sales_ai_quality_demo.py`, DB riêng `.runtime/sales-ai-quality-demo.sqlite3`. Bản A1.1 và evidence cũ bên dưới được giữ làm lịch sử. [Hồi quy mới](../evaluation/results/sales-ai-quality/checks.json), [model thật mới](../evaluation/results/sales-ai-quality/real-grounded/checks.json).

Ca thiếu thông tin dùng đúng câu hỏi do code xác định; model tóm tắt và đề xuất nhu cầu. Ca dừng có lời dừng cố định và không đề xuất tiếp. Ca có lựa chọn dùng lời giới thiệu theo mẫu; nếu có báo giá nháp còn hiệu lực, các khoản tiền/tổng được định dạng từ snapshot do QuoteService kiểm lại, không cho model tự tính. Chưa có lựa chọn đủ dữ kiện thì nháp yêu cầu kiểm tra lại. Giao diện ghi rõ tóm tắt từ model và câu hỏi/nháp theo dữ kiện kiểm tra bằng code. Không coi văn bản cố định là lời văn tự do của AI; người bán vẫn kiểm toàn bộ nháp trước copy.

Các probe thực trước khi siết phạm vi đã cho thấy model có thể nêu tiền ngoài nguồn, hỏi sạc nhanh khi khách mua ốp, hoặc viết “ốp sạc cơ bản/ốp xuất hình”. Guard tiền chặn được một số nháp nhưng không chứng minh đúng nghĩa. A1.2 vì vậy thu hẹp lời văn sản phẩm tự do, giữ model ở tóm tắt/đề xuất; các bản lỗi vẫn nằm trong thư mục evidence, không nâng thành ca chất lượng đạt.

Trích nhu cầu local không yêu cầu model đếm offset hoặc tự chọn hard/preference/correction. Grammar gắn kiểu theo field và ràng buộc các giá trị đã được parser xác minh; server lấy evidence/constraint/correction từ nguyên tin nhắn. Chỉ tự nhận các slot khớp parser, không cho model chọn một phía khi nguồn mâu thuẫn. Giá trị mới ngoài parser vẫn chờ xác nhận của người bán. Đây chưa phải khả năng trích tự động mọi cách nói tự nhiên; ví dụ tiền viết bằng chữ vẫn có thể chưa được tự nhận.

Ollama phải chạy trong phiên người dùng có quyền đọc `C:\Users\thanh\.ollama\models`. Runtime bị sandbox chặn đọc manifest có thể báo không có model dù đã tải; không cần tải lại. CLI vẫn chỉ bind `127.0.0.1:11434`, cloud tắt, không đăng ký tự khởi động. Nếu máy/phiên làm việc đã dừng runtime, mở terminal thường chạy `ollama serve`, sau đó launcher demo ở trên.

```powershell
python scripts/check_sales_ai.py --output-dir evaluation/results/NEW_QUALITY_CHECK
python scripts/check_sales_ai_quality_model.py --output-dir evaluation/results/NEW_REAL_CHECK
```

Runner model yêu cầu thư mục kết quả mới để giữ các lần lỗi, ghi riêng trích slot/nháp/UI, snapshot nghiệp vụ và call ledger giá 0. Không gộp fallback hoặc nháp bị chặn vào số câu trả lời tốt. Các phần mô tả A1.1 dưới đây là bối cảnh triển khai ban đầu; số đo hiện hành xem hai báo cáo mới.

Nghiệm thu model cuối: **4/4 trích nhu cầu, 6/6 preview theo nguồn, một luồng UI tạo/copy**, tổng 11 call Qwen3 thật. [Probe quote riêng](../evaluation/results/sales-ai-quality/real-quote-preview.json) thêm một call cho nháp 330.000đ tiền hàng +20.000đ ship −30.000đ giảm =320.000đ; các số lấy từ snapshot đã được service kiểm tra, không yêu cầu model tính. Preview giữ nguyên document nghiệp vụ, phí API 0. Các ca ngoài parser vẫn có hạn chế đã nêu; đây không phải human review hay visual browser QA.

## Snapshot tích hợp A1.1 · 29/11

Revision `sales-0.3.0-ai-a1.1`, ngày 29/11/2026. Model Qwen3:4b đã nối vào luồng Bán hàng. Người bán có thể yêu cầu tóm tắt ca, câu hỏi làm rõ và nháp trả lời, đọc nguồn, sửa nháp rồi copy sau khi kiểm tra. Đây là bản tích hợp local; chất lượng tư vấn/người dùng thật và visual QA còn mở.

## Chạy và dùng

```powershell
# Nếu Ollama chưa chạy:
ollama serve

# Mở demo AI dùng DB và cổng riêng:
python scripts/start_sales_ai_demo.py
```

Mở URL được launcher in ra. Thanh **Trợ lý AI cho người bán** hiển thị đúng trạng thái model. Chọn **Tạo ca mẫu để thử AI** để tạo một workspace giả lập riêng, ghi hội thoại qua service hiện hành rồi yêu cầu model soạn nháp. Không thay workspace/DB cũ. Nút này ghi rõ dữ liệu mẫu; kiểm tra bằng model thật không biến catalog giả lập thành dữ liệu shop đã duyệt.

Với cửa hàng đã chọn trên demo này, ghi tin khách hoặc chọn một ca có tin, sau đó bấm **Tóm tắt và soạn nháp bằng AI**. AI chỉ đọc tin đã được lưu; nội dung đang gõ chưa ghi không được đưa vào prompt. Người bán vẫn có thể đổi ca trong lúc chờ.

- Đọc **AI hiểu nhu cầu**, **Câu hỏi làm rõ** và mở **Nguồn để đối chiếu**. Nguồn AI đã dẫn được đánh dấu; các dữ kiện khác đã cung cấp cho model cũng có trong bản xem.
- Đề xuất nhu cầu chưa thay đổi hồ sơ. **Mở form xác nhận nhu cầu** chỉ điền form hiện hành; người bán phải đối chiếu tin khách, nhập lý do rồi tự lưu xác nhận. Nháp AI không được tự trở thành facts của khách.
- Sửa ô nháp theo cách muốn trả lời. Mỗi lần sửa bỏ dấu xác nhận đã kiểm tra. Tích xác nhận rồi **Copy nháp đã kiểm tra**; ứng dụng không gửi tin ra ngoài.
- Khi ca/catalog/policy/quote đổi, nguồn đổi hoặc nháp hết hạn, copy và nút xác nhận đề xuất bị chặn. Ngay trước copy, client đọc lại trạng thái server, kể cả khi tab này chưa tải lại. Chỉnh nháp trong lúc chờ kiểm tra cũng cần xác nhận lại.

Nháp sửa được giữ trong trình duyệt theo workspace/ca/khóa và lượt tạo. Đổi khách không mở nháp của ca trước. Mất phản hồi giữ mã thao tác để lấy lại cùng kết quả; không tự tạo thêm lượt inference. Nháp nguyên bản và nguồn được lưu trên server; phần người bán đang sửa nằm ở browser. Không coi checkbox trong test tự động là một người dùng thật đã nghiệm thu.

## Model, nguồn và các điều kiện chặn

Launcher chỉ bật `qwen3:4b` đã tải, pin digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. Backend A1 chỉ gọi `http://127.0.0.1:11434`, kiểm metadata GGUF local và từ chối cloud/remote alias. Không dùng OpenAI key hoặc provider trả phí. Các launcher/test thường vẫn không tự bật model.

Nếu tự cấu hình server local, đặt cả `PROMOTION_SALES_AI_MODEL=qwen3:4b` và `PROMOTION_SALES_AI_DIGEST` đúng digest trên. Demo mới dùng `.runtime/sales-ai-a1-demo.sqlite3`; các server cũ giữ backend cũ, nên dùng URL demo AI mới. Đây chưa phải hướng dẫn chạy Ollama trên host khác hoặc trong Docker; backend của lát này cố định localhost.

Prompt chỉ gồm vài tin customer/staff gần nhất được giữ nguyên, nhu cầu hiện tại và các source card được chọn. Không đưa contact fields của khách, khách khác, Bearer, API key hoặc `assistant_draft` vào prompt. Tin quá dài được báo lỗi thay vì cắt cụm từ làm mất phủ định/trần ngân sách. Một số bản ghi có thể bị bỏ khỏi ngữ cảnh do giới hạn; UI ghi rõ việc này.

Hàng chưa vượt các kiểm tra cần thiết không được đưa vào như một lựa chọn đã xác nhận. Giá mỗi món vẫn là tham khảo. Tổng phải trả chỉ lấy từ báo giá được service kiểm tra lại trên bản sao dữ liệu; không tạo/sửa quote trong lúc soạn AI. Policy chưa duyệt hoặc ngoài kỳ hiệu lực không được dùng làm nguồn chính sách. Các nguồn được sao chép vào snapshot nháp để vẫn đọc được sau khi nguồn hiện hành thay đổi.

JSON Schema gắn kiểu/enum của giá trị nhu cầu với từng field, tối đa một đề xuất mỗi nháp. Quote của đề xuất phải là toàn bộ tin khách mới nhất đã cung cấp, tối đa 500 ký tự; tin dài hơn không tạo đề xuất nhu cầu tự động. Server kiểm kiểu, ID nguồn, ID thiết bị/vùng giao và câu trích thực tế. Quy tắc R1 vẫn kiểm ngân sách/phủ định trên câu gốc; đề xuất ngoài khả năng quy tắc phải chờ người bán xác nhận.

Server chặn một số mức tiền ngoài dữ kiện đã cấp, tổng cuối khi chưa có quote, và các khẳng định giao dịch chưa được chứng minh. **Các kiểm tra này không chứng minh mọi câu văn của model đúng nghĩa hoặc đủ điều kiện áp dụng.** Người bán phải đọc lại toàn bộ cam kết, giá/tồn/tương thích, đặc biệt ở policy nhiều điều kiện. Code hiện hành vẫn tính tiền và kiểm transition; AI không giữ tồn, ghi nhận thanh toán, hoàn tiền hoặc duyệt nguồn.

## Lưu trữ và vận hành

`sales_ai_requests` giữ receipt theo workspace + nonce, gắn principal ID. Hai người trùng tên không replay thao tác của nhau. Claim đang xử lý được trả 202; receipt hoàn tất/lỗi không được UPDATE/DELETE qua thao tác thông thường. Phiên bản nghiệp vụ không đổi khi chỉ tạo nháp. Khóa bị thu hồi trong lúc model chạy bị kiểm lại trước khi trả/lưu kết quả.

Mỗi lượt có call ledger trong DB local của demo: model/digest, hash prompt/schema, token, latency, usage và charge 0. Không ghi thêm vào ledger trả phí cũ. Failed/timeout cũng được ghi trạng thái. Giới hạn hiện hành: 2.000 request/workspace, tối đa 1.024 output tokens, timeout local 90 giây, lease 180 giây, nháp tối đa 15 phút và không vượt hạn nguồn policy/quote đã dùng. Đây chưa có archival/compaction; R4d cần tính cả các receipt này.

Backup/verify kiểm cả receipt AI và liên kết workspace/conversation/call. Restore giữ nháp cũ để đọc nhưng vẫn khóa inference theo recovery hold. Không có thao tác bỏ hold trong lát A1. AI draft không thay thế lịch sử nghiệp vụ R4c; các bản nghiệp vụ/quote/order cũ giữ nguyên.

## Kiểm chứng và phần tiếp tục

```powershell
# Hồi quy dùng test double, không gọi model thật:
python scripts/check_sales_ai.py

# Chạy Qwen3 thật với dữ liệu/cổng/DB tạm:
python scripts/check_sales_ai_model.py
```

[Hồi quy](../evaluation/results/sales-ai-a1/checks.json), [model thật](../evaluation/results/sales-ai-a1/real-final/checks.json), [UI/HTTP với model thật](../evaluation/results/sales-ai-a1/real-final/real-ai-dom.json). Ca UI thật tạo/copy nháp thành công. Trong ba probe API bổ sung, một ca nói tự nhiên tạo được nháp; hai ca bị chặn vì tiền không có nguồn hoặc khẳng định thanh toán. Không gọi cả ba ca là ba câu trả lời AI tốt. Ca 350k/trần 100k vẫn giữ đúng profile/code và dữ liệu nghiệp vụ khi nháp bị chặn.

Nút trích nhu cầu AI cũ vẫn có thể về rules khi đề xuất chưa khớp bằng chứng. [Probe thực](../evaluation/results/sales-ai-a1/real-final/need-proposal.json) đã ghi nhận fallback này; không nhận đã giải quyết chất lượng trích slot tự động. Đường soạn nháp A1 có kiểm tra nguồn và xác nhận thủ công riêng.

Tiếp theo A1: sửa các lỗi tiền/điều kiện trong nháp, đo thêm cách diễn đạt độc lập, hoàn thiện trích nhu cầu và trường hợp thiếu dữ liệu, thử người bán thật và visual browser. Nghiệm thu hiện tại không nâng 36 coverage gốc, SF12/SF36, số human reviewed, S6 external gates hoặc S7. Các gói S6/S7 cũ chưa rebuild. Xem [kế hoạch](sales-development-plan-2026-11-28.md) và [HANDOFF](../HANDOFF.md) trước khi tiếp tục R4d/R5.
