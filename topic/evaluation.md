# Đánh giá độ đúng và giá trị công việc

**Phạm vi sau thay đổi 27/11:** kết quả/benchmark trong tài liệu này thuộc module ưu đãi. Cần bộ scenario và đánh giá mới cho tư vấn, quote/đơn nháp và handoff theo [sales-assistant](sales-assistant.md#8-cần-chứng-minh-trong-đánh-giá-mới); không dùng điểm regression ưu đãi làm độ đúng của toàn Trợ lý bán hàng.

Kế hoạch và kết quả đo cho [sản phẩm đã chọn](product-brief.md). Các mục tiêu dưới đây do đội đặt, không phải yêu cầu hoặc trọng số BTC. **27/11/2026: M5 IN_PROGRESS** — đã đo engine/tìm lỗi trên synthetic regression; chưa có model thật, người review, baseline checklist/LLM hoặc phiên người dùng thật.

Trạng thái hiện có và lệnh đã chạy ở [HANDOFF](../HANDOFF.md). Pipeline dữ liệu qua kiểm tra không thay cho M5 đánh giá sản phẩm. Schema và bốn run status ở [contract](implementation-contract.md); phải kiểm tra riêng `inconclusive` khi run chưa đủ kết luận, tránh unknown thành pass.

## Kết quả chạy M5 ngày 27/11/2026

[Báo cáo JSON](../evaluation/results/m5/report.json), [kiểm tra kỹ thuật](../evaluation/results/m5-checks.json), [manifest artifact](../evaluation/results/m5/artifact-manifest.json). Runner gọi `verify` với hai spec rồi mới dùng nhãn/oracle để chấm. Sinh ca không nhận tên mutation, loại nhãn hoặc witness đáp án. Oracle Decimal riêng đối chiếu cả giao dịch gốc và các ca engine thực thi. Không thay schema, engine, extractor hoặc frontend.

| Phép đo synthetic đã chạy | Train | Validation | Test đã dùng regression | Tổng |
|---|---:|---:|---:|---:|
| Candidate thực thi | 630 | 210 | 210 | 1.050 |
| Lỗi đã có witness độc lập: phát hiện / lỗi | 510/510 | 169/169 | 170/170 | **849/849** |
| Control tương đương: báo nhầm / control | 0/120 | 0/40 | 0/40 | **0/200** |
| `no_mismatch_found_in_scope` | 100 | 32 | 32 | 164 |
| `inconclusive` | 20 | 8 | 8 | **36** |
| `mismatch_found` | 510 | 170 | 170 | **850** |
| `blocked` | 0 | 0 | 0 | 0 |
| Engine đúng trên giao dịch gốc | 1.610/1.610 | 526/526 | 534/534 | **2.670/2.670** |
| Giữ unknown đúng / ca cần unknown | 440/440 | 153/153 | 143/143 | **736/736** |
| Giữ unsupported đúng / ca ngoài phạm vi | 60/60 | 20/20 | 20/20 | **100/100** |

False pass trong miền đã công bố: **0/164** run báo no-mismatch; known-error bị báo no-mismatch: **0/849**. Mismatch gồm 849 lỗi cũ và **1 phát hiện synthetic mới**, giữ ngoài mẫu số recall cũ. Không đổi nhãn corpus để làm tăng chỉ số. Cả 36 inconclusive là control tương đương có required unknown; không gọi chúng là pass hoặc lỗi phát hiện sai. Danh sách và coverage ở [inconclusive-runs.json](../evaluation/results/m5/inconclusive-runs.json).

Trong **118.937 ca sinh được thực thi**, **25.525 ca không so được**; các ca này không bị bỏ khỏi số đếm coverage. Có **237.874/237.874** kết quả engine hai phía khớp Decimal. **8.066/8.066** witness được oracle kiểm tra và chạy lại ngay; artifact giữ witness đầu tiên kèm full trace cho mỗi run có lỗi, **850/850** witness đã lưu replay khớp. Những witness còn lại có thể tái sinh từ hai spec, seed/options và plan hash. Không phải 8.066 ca người duyệt.

Latency xác minh trên máy hiện tại: **p50 19,2293 ms; p95 36,1264 ms; max 56,2246 ms**, N=1.050, đo bằng monotonic clock, không loại warm-up. Mỗi run giới hạn 200 ca, 2.000 ms, seed 20261126; tất cả kết thúc `completed`. Đây là thời gian riêng `verify`, chưa gồm đọc dữ liệu, chấm Decimal, model hoặc công người dùng. Latency engine theo từng split có ở report; HTTP gating 3 luồng có p50/p95 riêng và không phải thời gian hoàn thành công việc của con người.

### Lỗi tìm được và sửa lại

Lần đầu probes 0.1 tìm **834/849** lỗi đã xác định; 15 lỗi còn lại đều inconclusive. [Bằng chứng trước sửa](../evaluation/results/m5/before-probe-fix/train-failures.json) và [validation](../evaluation/results/m5/before-probe-fix/validation-failures.json) giữ nguyên. Baseline amount gây tiền lẻ khi rounding chưa biết, che khác biệt audience/lượt/thời gian/cap; min=0 còn thiếu amount dương có reward nguyên chung cho hai rate.

Probes **0.2.0** thêm chu kỳ amount tạo VND nguyên cho cả reference/candidate và dùng amount đó cho baseline, vẫn giữ probe tiền lẻ unknown. Sau sửa cả 15 lỗi được tìm lại; không mặc định rounding. Replay chọn đúng generator 0.1 hoặc 0.2 nên **6/6 bundle M4 lịch sử** vẫn khớp. Ba test hồi quy mới kiểm tra nguyên nhân và tương thích này.

Candidate trước đây `unwitnessed_change`, ID **c_818729a41b1049b0**, nay có witness amount **33.400 VND**, reference **10.000**, candidate **1.002 VND**. [Artifact tự chứa](../evaluation/results/m5/new-synthetic-witnesses.jsonl) giữ spec/transaction/trace; đây là tình huống tổng hợp, không phải sai cấu hình MoMo thật.

### Phần chưa đo và hồ sơ cần duyệt

Audit R1: `data/review/` chỉ có README/template trống, **0 ca reviewed**; queue nguồn **12/12 pending**. [Hồ sơ](../evaluation/review-packet/public-source-review.json) có URL/câu hỏi từng nguồn; [25 ca R1 trống](../evaluation/review-packet/r1-25-blank-cases.json), [mẫu holdout mới](../evaluation/review-packet/fresh-holdout-template.json) và [phiên người dùng](../evaluation/review-packet/workflow-session-template.json) không có reviewer/nhãn phê duyệt. M1 giữ WAITING_REVIEW; không tự duyệt nguồn hay nhãn.

Ollama CLI không có, tags timeout; không có OpenAI key/model cấu hình. Đã chạy tùy chọn provider thật, **0 model call, 0 USD phát sinh**. Sai field/citation/unknown của extraction, token/latency model và công sửa của người thật đều **chưa đo (`null`, 0/0)**; không dùng kết quả test double để điền. Citation locator tồn tại và citation hỗ trợ ý nghĩa là hai phép chấm riêng; semantic support cần gold do người độc lập duyệt.

Đã chuẩn bị **12 tác vụ so sánh** lấy mẫu train bằng seed, cùng input hash: nguồn, synthetic reference/candidate, semantics và toàn bộ miền giao dịch công bố. Không có expected/mutation/witness kết quả trong packet hoặc prompt. Product engine đã làm 12/12 verdict đúng, 10/10 lỗi có witness; **checklist 0 lượt, LLM 0 lượt, 0 cặp so sánh**. Không kết luận ưu thế. Đây là so reasoning/search khi đã có synthetic reference, chưa phải so workflow extraction. Baseline người dùng cần phép tính, thời gian thật và metadata; scorer từ chối bản ghi trùng, hash khác, test double hoặc thiếu danh tính/ngày/thời gian.

Workflow đo **3/3 HTTP gating** fixed/percentage/missing: chặn run trước duyệt (409), provider lỗi (503), draft khôi phục sau reload. Không tạo approval hay reviewer mới. Replay **6/6 bundle M4** chỉ là regression từ approval mô phỏng lịch sử; **0 phiên người dùng thật**, chưa đo chất lượng toàn workflow, công sửa hoặc mức hiểu giới hạn. G2 online/browser vẫn chưa qua.

### Chạy lại và bổ sung dữ liệu thật

```powershell
python -m evaluation run --run-model
python scripts/check_m5.py
python -m evaluation replay evaluation/results/m5/engine/validation-candidate-results.jsonl --id c_818729a41b1049b0
```

`run` không có `--run-model` chỉ chạy deterministic/HTTP và probe availability. Có cờ này thì dùng adapter thật nếu đã cấu hình; không có provider thì ghi thiếu, không dùng fake. Extraction chỉ nhận source/schema; baseline LLM chỉ nhận packet công bằng. Dùng chung `PROMOTION_DB`/ledger ngân sách toàn dự án 5 USD, cache, timeout 20s, tối đa 1 retry; giá phải cấu hình xác minh. Usage không biết giữ null và charge giữ reservation, không giả token bằng 0. Cache hit không thành API call mới.

`--reuse-engine` chỉ dùng lại khi hash dữ liệu/implementation, version và options khớp; không phải chạy benchmark mới. Report hiện tại tổng hợp lại evidence engine đã đo sau sửa bằng cờ này. `--output <folder>` cho lần chạy mới, `--splits` chọn riêng nhóm regression. Không đổi tên split test thành holdout. Input/labels/manifest đã kiểm tra hash; source hash và artifact hash được lưu để đối chiếu phiên bản.

Sao chép mẫu trước khi điền, giữ bản blank làm template. R1 hoàn chỉnh đặt dưới `data/review/` với reviewer thật, reviewed_at có timezone, origin/review_scope, spec, phép tính từng ca và trạng thái reviewed. Audit chỉ xác nhận metadata được cung cấp, không xác thực danh tính hay tự cấp approval. Nguồn reviewed còn cần quote/field review hợp lệ; R1 số học không thay review nguồn.

Khi có checklist thực, ghi từng dòng theo [response template](../evaluation/review-packet/baselines/response-template.json) và dùng `--baseline-responses <responses.jsonl>`. Phiên người dùng thực dùng template session, chuyển `origin=human_session` sau khi thực hiện, method=`product_workflow|human_checklist|llm_free_reading`, ghi thời gian/công sửa kể cả ca không hoàn thành; nạp bằng `--workflow-sessions <sessions.jsonl>`. Scorer không suy số phút hoặc số trường sửa từ API event. Holdout mới chỉ được công nhận sau khi có nguồn gốc, nhãn độc lập và niêm phong trước lần đánh giá đầu; hiện chưa cung cấp, chưa có số đo.

Kiểm tra kỹ thuật **78/78 test Python + 7/7 test dữ liệu**, validator 0 lỗi, compile và CLI replay qua. M5 vẫn **IN_PROGRESS_REVIEW_MODEL_BASELINES_PENDING**: thiếu R1/nguồn reviewed, model cuối, checklist/LLM, holdout mới và phiên người dùng. Không suy ROI hay tổn thất MoMo từ bất kỳ con số synthetic nào ở trên.

## Ba tầng đánh giá

| Tầng | Đầu vào và đáp án độc lập | Chỉ số chính |
|---|---|---|
| Hiểu văn bản | Thể lệ và nhãn điều kiện/thiếu/mơ hồ do người duyệt lập trước | Sai ngưỡng/cap/đối tượng, bỏ sót điều kiện, dẫn nguồn sai, công sửa |
| Thực thi và tìm lỗi | Reference đã duyệt, cấu hình đúng/sai, fixture tính tay | Quyết định/tiền sai, lỗi tìm được, false pass, báo nhầm, tái lập |
| Công việc hoàn chỉnh | Người dùng tự xử lý một campaign mới | Thời gian gồm review/sửa, mức hoàn thành, khả năng hiểu giới hạn |

Tách độ đúng của model với độ đúng cuối sau người duyệt. Không báo accuracy trên dữ liệu đã được sửa thủ công như accuracy model nguyên bản.

## Đối chứng

1. **Checklist/form:** người dùng đọc cùng văn bản, cùng cấu hình, có cùng dữ liệu thử và công cụ tính cơ bản.
2. **LLM đọc tự do:** model cuối nhận cùng thông tin, prompt cố định, nhận xét không có engine phản ví dụ. Cấp lượng thông tin công bằng; không cố tình làm đối chứng yếu.
3. **Sản phẩm đầy đủ:** trích có nguồn, xác nhận reference, engine, phản ví dụ và báo cáo.

Nếu thử sản phẩm thương mại, ghi tính năng/phiên bản thực dùng và giới hạn truy cập. Không suy hiệu năng đối thủ từ marketing. So sánh tối thiểu với checklist và LLM có thể thực hiện trong ngân sách hiện tại.

## Bộ kiểm tra tối thiểu

- Hai họ fixed/percentage có cap, mỗi họ có ca thường, biên và đối tượng gần giống.
- Các nhóm lỗi trong [kế hoạch dữ liệu](data-plan.md), cùng cấu hình tương đương để đo báo nhầm.
- Ca unknown/unsupported: thiếu rounding, dữ liệu audience, kho mã, danh mục; tích tem/referral ngoài phạm vi.
- Ca đổi nguồn/cấu hình sau khi duyệt: kết quả cũ không được giữ như còn hiệu lực.
- Ca tài liệu chứa chỉ dẫn không đáng tin, JSON hỏng, số tiền lỗi, API timeout và retry.
- Ca reference xác định nhưng candidate unknown/unsupported, run hết thời gian và diagnostics thiếu input: nhóm bắt buộc/diagnostics chốt trước khi chạy; không thay mẫu số sau khi xem kết quả.
- Nếu có chuỗi lượt dùng, phải có trạng thái ban đầu, thứ tự sự kiện và expected theo cả chuỗi.

[Fixture ban đầu](../data/sandbox-fixture.json) có 16 ca và 6 mô tả mutation tổng hợp. Đã có thêm [corpus tổng hợp](../data/README.md) với validator số nguyên/Decimal; kết quả này chưa phải đánh giá model. Chín policy seed nguồn thật vẫn chờ người kiểm tra trước khi dùng làm gold.

## Cách tính và trình bày

| Chỉ số | Định nghĩa thực dụng |
|---|---|
| False pass trọng yếu | Báo đạt trong phạm vi tuyên bố dù đáp án có sai eligibility/tiền hoặc điều kiện bắt buộc chưa giải quyết |
| Recall theo họ lỗi | Lỗi được phát hiện với witness hợp lệ / lỗi không tương đương trong miền; ghi cả tử và mẫu |
| Báo nhầm | Cấu hình đúng/tương đương bị kết luận có sai khác |
| Citation correctness | Dẫn chứng thật sự hỗ trợ trường/kết luận, có tồn tại trong input |
| Unknown correctness | Ca cần dữ liệu/làm rõ được giữ đúng trạng thái; không dùng abstention cho mọi ca để tránh sai |
| Công sửa | Số trường/lần xác nhận và phút review, bao gồm việc kiểm lại đầu ra AI |
| Tái lập | Cùng phiên bản/input cho cùng kết quả engine và witness đã lưu chạy lại được |
| Hiệu năng | Thời gian model, engine, tổng; p50/p95 nếu số lượt đủ; token và USD thực tế |

Mục tiêu phát hành nội bộ: không có false pass trọng yếu quan sát được trong bộ reviewed đã chạy; số học engine đúng toàn bộ fixture; nguồn không bịa; mọi ca thiếu/ngoài phạm vi được trình bày đúng. Đây là tiêu chí nghiệm thu trên một bộ hữu hạn, không phải bảo đảm ngoài bộ đó. Với tập nhỏ báo số ca trước tỷ lệ, không dùng “99,9% an toàn”.

## Thử người dùng

Nhờ người đúng vai trò thử một ca chưa xem trước, không hướng dẫn từng bước. Nếu cùng người thử nhiều phương án, đổi thứ tự hoặc dùng ca tương đương để giảm hiệu ứng học; ghi chênh lệch độ khó. Người làm nhãn không nhìn output model trước khi chốt kỳ vọng.

Thành viên kế toán có thể kiểm tra số học/baseline, nhưng thử nội bộ đội chưa chứng minh adoption của operator MoMo. Nên có thêm reviewer QA/campaign nếu tiếp cận được. Ghi rõ vai trò, số ca, công cụ đang dùng, điều họ không hiểu và ca thất bại; không biến vài lượt thử thành tỷ lệ đại diện doanh nghiệp.

## Đo chiều sâu kỹ thuật

Chạy các biến thể bỏ từng thành phần: không nguồn; không người duyệt; ca ngẫu nhiên thay ca biên; không engine; không thu gọn; model 4B so với API cuối. Chỉ giữ phép so trả lời được một câu hỏi thật và đủ thời gian. Chưa có dữ liệu đủ để yêu cầu fine-tune.

Với mutation score, loại equivalent mutant và mutation ngoài miền trước khi tính. Một tên mutation không được lộ cho model ở lượt đánh giá. Nếu dùng solver, ghi miền/encoding/timeout; `unsat` chỉ nói về công thức đã mã hóa. Không dùng cùng model làm người chấm duy nhất cho tiền, hành vi hoặc mức độ đúng của nguồn.

## Bằng chứng giá trị doanh nghiệp

Chuỗi cần chứng minh: một tác vụ review được hoàn thành tốt hơn → giảm công/lỗi quan sát được → có khả năng tạo lợi ích nếu triển khai. Mô hình chi phí dùng số ca thật, phút giảm đã đo và chi phí phù hợp do owner cung cấp; biến chưa biết giữ trống.

Chênh lệch tiền trên fixture là kết quả của kịch bản có chủ ý, không phải ước lượng số tiền MoMo sẽ mất/tiết kiệm. Không dùng tổng giao dịch toàn MoMo để nhân với tỷ lệ lỗi tổng hợp. Báo cáo cuộc thi nên gồm một ca thành công, một ca mơ hồ và một giới hạn thật của sản phẩm.
