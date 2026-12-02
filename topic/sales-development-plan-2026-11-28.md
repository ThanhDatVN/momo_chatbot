# Kế hoạch phát triển sau review · 28/11/2026

## Chốt hồ sơ và bản online · 02/12/2026

Đã triển khai https://momo-contest-production.up.railway.app từ nhánh GitHub `deploy/contest-2026-12-01`, chỉ dùng Railway Free và Space ZeroGPU miễn phí. Có volume SQLite, khóa cửa hàng hư cấu cho BGK, một lượt AI mới qua HTTPS và kiểm giữ dữ liệu/quyền/nháp qua restart/redeploy. Lỗi redeploy chọn Dockerfile local đã sửa bằng ghim `Dockerfile.free` trong service settings và biến build. [Bằng chứng](../evaluation/results/cloud-free-2026-12-02.json), [hướng triển khai](../deploy/cloud/FREE-DEPLOY.md).

Guide 1 A4 và slide 8 trang đã cập nhật URL, truy cập và thông tin đội dreamer/TD26-YPAQAT. Video 02:56 không âm thanh, phụ đề gắn trong hình; tệp Drive tải không đăng nhập khớp byte với MP4 đã duyệt. Bộ hiện hành vẫn ở [nop-bai](../output/ban-nop-2026-12-01/nop-bai/); không tạo thêm thư mục output theo ngày.

Ưu tiên còn lại: chốt source/hash/Git, gắn PDF/PDF/ZIP vào đúng Form bằng tài khoản đăng ký và lưu biên nhận. Không coi đóng gói là đã nộp. Sau nộp giữ nguyên bài/video/sản phẩm đến hết 11/12/2026. Restore trên host, nghiệm thu người bán và đo hiệu quả chưa đóng; giữ 30 full kỹ thuật / 2 partial / 4 F10 chưa làm / 0 reviewed thật. Các khối ngày trước phía dưới là lịch sử.

## Bản nộp sau kiểm duyệt giao diện · 01/12/2026

Theo hướng dẫn nộp bổ sung do người dùng cung cấp, các tệp đã đạt giới hạn 1 MB/10 MB/100 MB tương ứng guide/slide/source. Trước nộp cần chốt URL public và tài khoản BGK trong guide, đồng thời tải MP4 02:56 lên Drive của đội, kiểm quyền xem bằng liên kết và dùng link tệp. Không dùng link localhost hoặc bản video 16 phút ở trường video demo.

Đã hoàn thành phạm vi media/tài liệu local: video ngắn 02:56, phụ lục 16:00 đủ 59 lối mở và phụ đề, hướng dẫn 1 A4, mô tả 8 trang, source ZIP hiện hành. Luồng thường ẩn công cụ kịch bản và chính sách có phần đọc rõ ràng. 7 bộ DOM/HTTP liên quan qua, gói nguồn được kiểm hash và boot trên DB mới. [Bộ hồ sơ riêng có thể dọn](../output/ban-nop-2026-12-01/README.md).

Bước tiếp theo là URL HTTPS và AI hoạt động độc lập laptop, kiểm từ mạng ngoài/restart/restore, xác nhận đội và quyền, rồi nghiệm thu với người bán thật. Đóng gói local chưa đóng các gate bên ngoài hoặc tự tăng human reviewed. Giữ 30 full kỹ thuật / 2 partial / 4 F10 chưa làm / 0 reviewed thật.

## Bổ sung demo và giới thiệu · 01/12/2026

Ưu tiên theo yêu cầu mới: chuẩn bị dữ liệu để mở ngay, chạy demo, tài liệu vận hành và video giới thiệu. Bộ demo riêng đã có 59 lối mở/52 workspace hư cấu, 5 vai trò, dữ liệu pending/reviewed giả lập và lịch sử sửa giá; không tính dữ liệu này thành review người thật. [Hướng dẫn](../.runtime/output-archive-2026-12-01/demo-2026-12-01/HUONG-DAN.md), [kịch bản](../.runtime/output-archive-2026-12-01/demo-2026-12-01/KICH-BAN.md), [kiểm chạy](../.runtime/output-archive-2026-12-01/demo-2026-12-01/checks.json). 40 ca đầu vào gốc được giữ nguyên; 8 ca chăm sóc được thêm case/task bằng thao tác service thủ công, chưa là triển khai F10 tự trích.

Điều kiện bàn giao đợt này: các thẻ mở đúng hồ sơ/báo giá; 59 lối mở và API có xác thực qua; tiền đối chiếu fixture độc lập; phân quyền có kiểm chặn server; DB backup toàn vẹn; tài liệu A4 được render/xem lại; video dùng hình ứng dụng chạy thật, kiểm khung hình/chữ/thời lượng và ghi rõ tình trạng âm thanh. Chưa hoàn tất điều kiện nào thì ghi đúng vào manifest thay vì nâng trạng thái toàn dự án.

**Đã hoàn tất phạm vi demo local:** [bàn giao](../.runtime/output-archive-2026-12-01/demo-2026-12-01/delivery-checks.json) qua; video 02:45/9 cảnh thật/không âm thanh đã giải mã toàn bộ và phát thử; ZIP 19 tệp đã kiểm, không chứa DB hoặc khóa runtime. 59 HTTP + 59 bootstrap và 21 test scenario/access qua. Việc quay/xem này là kiểm bởi agent, không phải nghiệm thu người dùng hoặc người bán thật.

Sau gói demo: đo công sửa và tỷ lệ hoàn thành với người bán thật; cải thiện diễn giải policy future/oversized và dữ liệu ngoài grammar; thiết kế bộ xét điều kiện có kiểm thử trước khi tự kết luận quyền lợi; tiếp tục R4d và F10 theo mức ưu tiên đã thống nhất. Giữ 30 full kỹ thuật / 2 partial / 4 F10 chưa làm / 0 reviewed thật; S6 external/S7 bên ngoài còn mở.

Kế hoạch hiện hành thay thứ tự công việc và dự toán còn lại của lộ trình S0–S7 cũ. Giữ các mốc cũ làm lịch sử nghiệm thu, không làm lại toàn bộ. Người dùng yêu cầu cập nhật kế hoạch và bắt đầu phát triển sau review ngày 28/11.

## Mục tiêu và hiện trạng

Trợ lý cho người bán tại một shop nhỏ: chọn hàng theo nhu cầu → báo đúng tổng tiền → tạo đơn nháp → bàn giao đủ ngữ cảnh. Phụ kiện điện thoại là miền demo hiện có. Đo thời gian xử lý, công sửa, báo giá đúng và cam kết thiếu căn cứ; chưa có bằng chứng tăng doanh số.

Review chạy lại 198 Python + 7 data + 111 DOM/HTTP, đều qua; probe mới phát hiện ngân sách 100k bị hiểu thành giá tham khảo 350k và tạo được nháp 220k/240k/300k. Câu phủ định sạc nhanh cũng bị hiểu ngược. [Evidence review](../tmp/project-review-2026-11-28/review-summary.json), [probe trước sửa](../tmp/project-review-2026-11-28/probe-results.json). Không dùng test qua để bỏ qua lỗi ngoài bộ mẫu.

Coverage gốc giữ 30 full technical / 2 partial / 4 F10 chưa làm / 0 reviewed. S6 chưa có model thật, human review, browser/người ngoài và online; S7 PREPARED_INCOMPLETE, archive trước bản freshness. R2 ngày 29/11 đã khép kín đường nhập/chỉnh/review và dùng dữ liệu shop trong cùng workflow ở kiểm thử local; chưa onboarding hay nghiệm thu một shop thật. Màn hình legacy giữ riêng để bảo toàn dữ liệu cũ.

## Thứ tự triển khai và điều kiện nhận

**Điều chỉnh ưu tiên sau phản hồi “chưa thấy AI ở đâu” · 29/11:** demo hiện tại chưa chạy model thật (`provider_configured=false`); luồng bán hàng mặc định dùng rules. Adapter AI hiện có chủ yếu đề xuất slot nhu cầu có evidence, chưa tạo thành trải nghiệm trợ lý hội thoại/soạn phản hồi trong workflow chính. Các số test kỹ thuật bên dưới không chứng minh giá trị AI.

**Cập nhật runtime/model · 29/11:** đã cài Ollama CLI `0.40.19` chính thức với CPU/Vulkan, chưa desktop/CUDA; API chỉ bind localhost `127.0.0.1:11434`. Theo yêu cầu “tải bản 4b”, đã tải `qwen3:4b` (4,0B/Q4_K_M, khoảng 2,5 GB), Ollama verify SHA-256 thành công. [Runtime](../evaluation/results/ollama-local-2026-11-29/status.json), [smoke model](../evaluation/results/ollama-qwen3-4b-2026-11-29/smoke.json). 5 inference local/0 API trả phí: 4 ca giới hạn ngắn bị suy nghĩ hết token; ca cuối dùng JSON Schema + `think:false` trả JSON tiếng Việt đúng dạng, có dùng GPU, khoảng 35 token/giây khi sinh. Đây chưa là chất lượng nghiệp vụ hoặc xác nhận chat tự do/tắt suy nghĩ ổn. **Provider trong app chưa cấu hình**. A1 tiếp theo cần tích hợp đường có cấu trúc đã thử, đo load/latency, nhu cầu/câu hỏi/nháp có nguồn trên ca nghiệp vụ; không chỉ bật model rồi chấp nhận fallback thành AI thành công.

**A1 · Phạm vi và điều kiện nhận, trước R4d:** cho thấy trạng thái model rõ ràng; AI đọc hội thoại, đề xuất nhu cầu/câu hỏi làm rõ và soạn câu trả lời dựa trên catalog/policy/báo giá của cùng ca; người bán xem nguồn và sửa nháp trước khi dùng. Code tiếp tục tính tiền/kiểm tồn/điều kiện chốt. Cần tích hợp vào màn hình Bán hàng hiện hành, không chỉ giữ adapter hoặc nút chọn AI rồi fallback âm thầm. Điều kiện nhận: chạy model thật với cấu hình đã có căn cứ, lưu provider/model/call/cost, thử câu diễn đạt ngoài rules, đo chất lượng nháp và lỗi dữ kiện; UI phân biệt được AI thật, rules và lỗi model. Tích hợp/test bằng double chỉ được tính là chuẩn bị kỹ thuật. Không coi A1 đạt toàn bộ điều kiện chỉ vì đã cài runtime/model.

**Cập nhật A1 · 29/11: LOCAL_AI_ASSISTANT_INTEGRATED, QUALITY_PENDING.** [Trợ lý AI đã tích hợp](sales-ai-a1.md), [acceptance](../evaluation/results/sales-ai-a1/checks.json), [UI thật](../evaluation/results/sales-ai-a1/real-final/real-ai-dom.json). Demo mới http://127.0.0.1:62683/sales-consult gọi Qwen3:4b thật, có tóm tắt/câu hỏi/nháp, nguồn và bước xác nhận trước copy. Preview không sửa nghiệp vụ, proposal không tự áp dụng. 292 Python +7 data, 170 DOM/HTTP, recovery 16+20 checkpoint qua. Bốn lượt model trong acceptance cuối cho 2 nháp hoàn chỉnh (gồm UI) và 2 lần chặn nháp lỗi tiền/action; API phí 0. Probe trích slot thêm vẫn fallback vì đề xuất chưa khớp bằng chứng. Đây là tiến độ tích hợp thực, chưa đạt toàn bộ điều kiện chất lượng/human/visual A1.

**A1.2 · Cập nhật chất lượng 30/11:** [hướng dẫn](sales-ai-a1.md), [hồi quy](../evaluation/results/sales-ai-quality/checks.json), [model thật](../evaluation/results/sales-ai-quality/real-grounded/checks.json). Đã đổi trích nhu cầu local sang schema gắn field/giá trị có căn cứ, server lấy span/constraint/correction từ nguyên tin; không để model chọn một phía của mâu thuẫn. Câu hỏi làm rõ/dừng tư vấn và nháp giới thiệu dùng mẫu theo quyết định hiện hành; tiền lấy từ snapshot báo giá còn hiệu lực do code kiểm tra. UI ghi rõ nguồn nội dung; model tạo tóm tắt và đề xuất chờ xác nhận. Lời văn sản phẩm tự do đã thu hẹp sau các probe sai chức năng/giá; không tính chúng thành câu trả lời tốt. Loại đề xuất trùng nhu cầu đã có. Demo riêng http://127.0.0.1:49849/sales-consult; giữ DB và evidence A1.1.

**A1.3 · Tiền bằng chữ và sở thích · 30/11:** [hướng dẫn](sales-ai-a1.md), [hồi quy](../evaluation/results/sales-ai-language/checks.json), [model thật](../evaluation/results/sales-ai-language/real-final/checks.json). Đã thêm grammar có đơn vị cho “hai trăm ngàn”, “một triệu rưỡi”, số ghép triệu/nghìn và linh/lẻ; giữ trần/khoảng/phạm vi, bằng chứng Unicode và kiểm lại báo giá. Không chọn phần hợp lệ từ cụm sai, không đoán đơn vị/slang hoặc đổi ngoại tệ. Dễ bỏ/cất/mang túi là sở thích mềm; phủ định gỡ ưu tiên, quote/câu hỏi cần làm rõ, sở thích màu sắc không bị chấm thành gọn nhẹ. UI có nguồn và sửa ngay cạnh slot; nút thử AI dùng câu tự nhiên mới, gọi cả trích model và preview. Demo riêng http://127.0.0.1:52714/sales-consult; giữ DB/evidence cũ.

**Kiểm chứng A1.3:** 329 Python +7 data, 174 DOM/HTTP qua; recovery/restart/replay/S6 rules giữ nguyên. Model thật: 6/6 ca mới và 12/12 preview qua, UI thực kiểm cả trích và copy; toàn bộ trích 9/10, một ca `budget_negation` còn fallback nhưng ngân sách/phủ định và nghiệp vụ được giữ đúng. 24 call cuối/API phí 0. [Delivery](../evaluation/results/sales-ai-language/delivery-checks.json) ghi kỹ thuật qua, mục tiêu chất lượng model chưa đạt; không nâng human/visual/độ ổn định tổng quát.

**A1.4 · Chẩn đoán và kiểm đủ đầu ra · 30/11:** [baseline](../evaluation/results/sales-ai-stability/baseline/checks.json) tái hiện 3/8 lần thiếu product_type/use_case, trong khi budget 100k vẫn đúng. Đã đổi wire contract local sang object từng field, bắt buộc các field có trong nguồn, vẫn kiểm toàn bộ giá trị/evidence ở server. Không bổ sung slot thiếu rồi gắn nhãn AI. Cấm duplicate JSON key; chỉ cache local proposal đầy đủ/có căn cứ. Fallback nay chỉ rõ mục thiếu hoặc chưa đủ bằng chứng trên UI, giữ API/lịch sử nghiệp vụ cũ. Demo http://127.0.0.1:52090/sales-consult; [đo lặp sau sửa](../evaluation/results/sales-ai-stability/repeated-final/checks.json) 8/8 trên DB mới, cùng sampling/model, một call/lần; [hồi quy](../evaluation/results/sales-ai-stability/checks.json), [model suite](../evaluation/results/sales-ai-stability/real-regression/checks.json). Đây là kết quả completeness theo grammar có căn cứ, không là độ chính xác ngôn ngữ tổng quát.

**Model regression A1.4:** 10/10 trích, 12/12 preview và UI qua; 24 call bộ ca +8 call đo lặp, API phí 0. Giữ riêng 8 call baseline trước sửa và nguyên evidence A1.3 có fallback. Không dùng test local để nâng số reviewed, visual hay S6/S7 external.

**Hồi quy/bàn giao A1.4:** 338 Python +7 data, 176 DOM/HTTP, recovery/restart/replay/S6 rules qua. [Delivery](../evaluation/results/sales-ai-stability/delivery-checks.json) xác nhận phạm vi local qua, 1.095 tệp cũ giữ nguyên; không thay thế nghiệm thu người bán, visual hoặc chất lượng ngôn ngữ tổng quát.

**A1.5 · Nguồn chính sách và đối chiếu thủ công · 30/11:** [hướng dẫn](sales-ai-a1.md), [hồi quy](../evaluation/results/sales-ai-policy/checks.json), [policy model](../evaluation/results/sales-ai-policy/real-final/checks.json), [model regression](../evaluation/results/sales-ai-policy/real-regression/checks.json). Thêm intent có giới hạn cho đổi trả/bảo hành/giao hàng, ưu tiên trước câu hỏi mua hàng không liên quan. Giữ nguyên văn điều kiện/ngoại lệ cùng version/thời hạn/nguồn; hiện rõ pending/expired/future/nguồn chưa đủ trong context hoặc nhiều nguồn active. Eligibility luôn not_assessed; nháp không tự chốt được đổi/hoàn/bảo hành. TTL cắt ở cả hiệu lực bắt đầu tương lai và hết hạn; copy kiểm lại nguồn. UI có khung đối chiếu, giữ snapshot khi nguồn sửa và xóa khi đổi ca/cửa hàng. Demo riêng http://127.0.0.1:51413/sales-consult; không tự approve starter hoặc đổi lịch sử cũ.

**Kiểm chứng A1.5:** 352 Python +7 data, 183 DOM/HTTP, recovery/restart/replay/S6 rules qua. Policy model 8/8 ca nguồn/nháp +UI, regression 10/10 trích +12/12 preview qua, 33 call cuối/API phí 0. [Delivery](../evaluation/results/sales-ai-policy/delivery-checks.json) qua với scope rõ, giữ 1.193 tệp cũ; tóm tắt tự do còn lỗi ở hai ca và không có human/visual/eligibility acceptance.

**Việc tiếp theo của A1:** sửa tóm tắt policy còn nhầm trạng thái nguồn: model ở ca future/oversized có lúc gọi chưa hiệu lực/thiếu context là chưa duyệt và nhắc câu hỏi mua hàng. Packet/nháp theo code vẫn đúng, nhưng không được gọi toàn bộ lời tóm tắt là đạt. Tiếp đó giữ ngữ cảnh follow-up/triage chính sách trong luồng chính, đo công đối chiếu/sửa với người bán và mở rộng intent có căn cứ. Nếu cần kết luận eligibility phải xây điều kiện có cấu trúc và bằng chứng từng ca; hiện vẫn manual. Giữ diagnostics/ranh giới nháp, đo cold load riêng, visual và shop thật; R4d sau chất lượng A1, chưa nâng S6/S7 external hoặc reviewed.

**Kiểm chứng A1.2:** 309 Python +7 data, 171 DOM/HTTP; recovery 16 thường +20 managed, restart/replay/S6 rules qua. Model thật có 4/4 ca trích, 6/6 preview, UI và quote preview riêng, 12 call nghiệm thu cuối/API phí 0. [Delivery](../evaluation/results/sales-ai-quality/delivery-checks.json) qua, giữ hash 830 tệp cũ; người bán/visual/độ chính xác tổng quát vẫn chưa nghiệm thu.

| Lát công việc | Phạm vi bắt buộc | Điều kiện nhận | Trạng thái ban đầu |
|---|---|---|---|
| R1 · Đúng nhu cầu trước báo giá | Ngân sách gắn đúng cụm từ; nhiều số/phủ định/mơ hồ; evidence đúng; không cắt câu nguồn để đổi nghĩa; vô hiệu kết quả cũ sai sau nâng cấp | Câu giá 350k/trần 100k cho budget 100k và chặn đơn vượt trần; không cần sạc nhanh không thành fast; mơ hồ hỏi lại và chặn confirm; API/UI/reload/replay qua; không đổi đơn đã xác nhận | TECHNICAL_DONE · 209+7 test, 117 DOM/HTTP; visual/model/review còn mở |
| R2 · Một luồng dữ liệu cửa hàng | Thống nhất cửa hàng đang chọn; service có version cho khách/catalog/policy của workflow; nhập dữ liệu shop có provenance/review; onboarding một cửa hàng | Tạo cửa hàng → nhập hàng → thêm khách → tư vấn/quote/care trong cùng workspace; sửa dữ liệu làm quote stale; auth/retry/backup khi migration; không tự duyệt policy | LOCAL_TECHNICAL_DONE · 221+7 test, 127 DOM/HTTP; onboarding shop thật còn mở |
| R3 · Giao diện cho người bán | Một điều hướng Hôm nay/Bán hàng/Chăm sóc/Dữ liệu; ca tập trung hội thoại–nhu cầu–lựa chọn/báo giá; nguồn và sửa nhanh bên cạnh nhu cầu; góc demo riêng; tách JS theo trách nhiệm | Giữ khách/ca/form khi chuyển trang; chỉ hỏi điều kiện voucher liên quan; browser 1440/768/390/360, zoom/phím/focus; ghi rõ nếu chưa visual QA | LOCAL_IMPLEMENTED_VISUAL_PENDING · 221+7 test, 137 DOM/HTTP qua; browser host và quyền native chưa khả dụng |
| R4 · Kiểm chứng ngoài dữ liệu mẫu và vận hành | Model thật có ledger/pin; bộ cách diễn đạt độc lập; reviewer/shop thử; HTTPS; quota tạo workspace/request; backup/restore trên host | Báo cáo tử/mẫu, lỗi và công sửa thật; không có lỗi chốt sai ngân sách; nguồn/policy được người phù hợp duyệt; truy cập mạng ngoài và recovery thực; SF12/SF36 chỉ nâng trạng thái khi có chứng cứ | R4a runtime/recovery, R4b access, R4c LOCAL_HISTORY_DONE + plan đối soát chỉ đọc; R4d archival ca/thu gọn access/apply đối soát và model/shop/reviewer/host thật còn mở |
| R5 · Phát hành đồng bộ | Build gói mới sau các bản sửa; kiểm source giải nén/online; README/guide/slide/MP4/manifest cùng version | Không secrets/runtime/labels; video thật và URL hoạt động; hash đúng; gói không mang lỗi P0 đã biết; đội tự nộp và giữ biên nhận | BLOCKED_BY_RELEASE_GATES, không phải trạng thái goal |

R1/R2 đạt kỹ thuật local; R3 visual còn mở. [R4a runtime/recovery](sales-ops-r4.md), [R4b thành viên/quyền/recovery owner](sales-access-r4b.md), [R4c lịch sử/nguồn/plan đối soát](sales-history-r4c.md), [acceptance hiện hành](../evaluation/results/sales-history-r4c/checks.json). R4c lưu history cùng transaction, giữ nguồn hiện hành gọn khi sửa nhiều lần và cho đọc snapshot cũ; không mở model hoặc nâng cap để né giới hạn.

Nghiệm thu R4c local: **269 Python +7 data, 158 DOM/HTTP**, recovery 16+20 checkpoint, restart S3/S4, 2 replay và S6 12/12 ca/49 assertion qua; 629 tệp bảo vệ và source giữ hash. Các số này không thay bằng chứng bên ngoài còn thiếu.

**Sau A1, tiếp tục R4d:** (1) archival ca đã đóng, giữ snapshot, receipt/replay và quyền đọc; (2) thu gọn metadata access nhưng vẫn chặn key reuse và giữ tác giả; (3) quy trình áp dụng đối soát với ledger/billing thực trước khi có thể bỏ recovery hold. Điều kiện nhận: restore/replay được cả hồ sơ đã lưu trữ, không làm sống lại khóa thu hồi, không mất nguồn hoặc thay snapshot, và không tự tiêu ngân sách sau restore. Chưa có thao tác apply/unlock; plan R4c luôn chỉ đọc. Đồng thời chuẩn bị model/shop/reviewer/host thực. R4b là danh tính do owner cấp, chưa SSO hoặc chứng thực bên ngoài. Visual R3 hoàn tất khi browser khả dụng; không nâng SF12/SF36/reviewed theo test local. Chưa mở F10, giọng shop, ưu tiên hàng, tích hợp mạng xã hội, payment hoặc tồn kho thật.

## Mốc mục tiêu

- 28–29/11: đóng R1 bằng test độc lập và kiểm hồi quy; bắt đầu R2.
- 29–30/11: hoàn thành lát nhập/chỉnh dữ liệu và hành trình R2, xử lý UX cản trở ở R3.
- 01/12: R3 và thử R4 với model/reviewer/browser; ghi lỗi thực tế và sửa P0.
- 02/12: xác minh host/recovery, quay demo, build/check R5; đóng băng tính năng khi điều kiện nhận đạt.
- 03/12: kiểm truy cập và gói cuối; đội hoàn thành nộp trước 23:59:59 GMT+7. Duy trì truy cập tới hết 11/12 theo thể lệ đã đối chiếu trong review.

Đây là mục tiêu, không phải cam kết thời gian hay chứng cứ đã hoàn thành. Ước lượng lại từng lát sau kiểm code; không tiếp tục dùng tổng 54 giờ cũ như khối lượng còn lại. Nếu thiếu đầu vào model/host/reviewer, tiếp tục phần độc lập và báo thiếu, không thay bằng synthetic rồi nhận đã đạt.

## Quy tắc triển khai

- Giữ FastAPI/SQLite/frontend hiện có; không đổi framework hoặc thêm vector DB/microservices chỉ để làm mới kiến trúc.
- Model đề xuất ngữ nghĩa; code tính tiền và kiểm quyền/transition. Hard constraint mơ hồ phải hỏi lại, không tự hạ xuống sở thích hay mất ràng buộc.
- Không mở rộng quyền từ import synthetic sang shop thật bằng cách bỏ guard đơn thuần: R2 cần contract/review/provenance và phép thử riêng.
- Test trên DB/cổng tạm; không reset/migrate/restart server người dùng. Không sửa generated starter, review thật hoặc evidence/archive cũ.
- Evidence mới lưu từng lát, có lỗi trước sửa và kết quả sau sửa; không thay đổi 36 expected gốc để làm test qua. Không gọi test double là model thật.
- Cập nhật HANDOFF/README/roadmap sau mỗi lát đã kiểm. Gói S6/S7 cũ vẫn là archive cho đến khi build/check mới.
