# Hợp đồng triển khai phiên bản đầu

**Phạm vi tài liệu sau cập nhật 27/11:** contract này thuộc **module ưu đãi** đã có, được tái sử dụng trong [Trợ lý bán hàng](sales-assistant.md). Sales còn cần catalog/conversation/quote/order/handoff contract mới từ S0; engine hiện không tự có tồn kho, shipping, giỏ hàng hoặc thanh toán.

**Cập nhật M0–M7 prep, ngày 27/11/2026:** M4 local/API/DOM; M5 đo synthetic; M6 qua clean install/restart/restore local, thiếu host/auth/cloud/provider/người ngoài. M7 có PDF/ZIP draft, thiếu MP4/URL và chưa nộp. M0/M2 DONE, M1 chờ R1, M3 chưa có model thật. Dataset giữ `promotion-data-0.1`; schema **`promotion-app-0.1`**, không sửa ngầm corpus cũ. [Thiết kế nền](technical-design.md).

## 1. Quyết định kiến trúc cho đường triển khai

Chốt **Python 3.11 + FastAPI/Pydantic, UI HTML/CSS/JavaScript cùng origin**, một backend CPU. M4 phục vụ workspace tại `/`, chỉ mount `app/static` ở `/assets`. Không có engine/extractor trong frontend. Python 3.11.9, FastAPI 0.141.1, Pydantic 2.13.5, Uvicorn 0.52.4; [requirements.lock](../requirements.lock) giữ nguyên. Node/jsdom chỉ phục vụ DOM test ([package.json](../package.json), lock); runtime không cần npm build. M3 SQLite/adapters đã có; model thật và deploy chưa được xác minh. Tham chiếu: [Pydantic strict mode](https://pydantic.dev/docs/validation/latest/concepts/strict_mode/), [FastAPI testing](https://fastapi.tiangolo.com/tutorial/testing/), [Ollama chat API](https://github.com/ollama/ollama/blob/main/docs/api.md), [OpenAI Chat Completions](https://developers.openai.com/api/reference/resources/chat/subresources/completions/methods/create).

Engine là pure function dùng chung cho API/evaluator; tách model qua adapter Ollama/OpenAI. Một persistent store sở hữu project/version/report; SQLite phù hợp bản một instance nếu filesystem bền và cơ chế ghi được host hỗ trợ. Nếu dùng Modal, thử mount/reload/commit thật, một writer/instance trước; không coi file trong container là lưu bền. Nếu phép thử lưu bền không qua, dùng store được host hỗ trợ thay vì thêm distributed database vào MVP.

```text
# Layout đã có; evaluation M5 đang làm, model thật/cloud còn thiếu
app/
  main.py                    # routes, dependency wiring
  schemas.py                 # typed input/output, version
  engine/                    # evaluate, arithmetic, trace
  verification/              # domains, probes, compare, replay
  extraction/                # prompt, model adapters, evidence validation
  services/                  # approval, versions, report, quota
  storage/                   # persistence abstraction
  static/                    # HTML/CSS/JS
tests/                       # app contracts và ca độc lập
evaluation/                  # runner/results; không public labels qua web
data_tools/                  # giữ pipeline dữ liệu riêng như hiện có
```

Không phục vụ toàn bộ root/data qua static route. Chỉ cung cấp mẫu tổng hợp được chọn rõ ràng; không expose labels, secrets hoặc queue người duyệt cho khách không liên quan.

## 2. Đối tượng và vòng đời

| Đối tượng | Nội dung tối thiểu |
|---|---|
| `SourceDocument` | ID, text được phép giữ, origin, URL tùy chọn, received_at, hash nội dung; metadata bài nguồn riêng |
| `ExtractionDraft` | model/prompt/schema version, trường đề xuất, evidence, unresolved/unsupported; không có quyền approve |
| `ReferenceVersion` | spec, field reviews, người xác nhận, thời điểm, limitations/assumptions, source hash, content hash; bất biến sau duyệt |
| `CandidateVersion` | spec nhập riêng, hash, parent version tùy chọn; không mặc định là đáp án đúng |
| `VerificationRun` | reference/candidate/engine/probe versions, domain, seed, inputs, decisions, witnesses, exclusions, stop reason |
| `ReportBundle` | source được phép xuất, bản duyệt, candidate, case inputs, kết quả/trace và manifest phiên bản; tái hiện bằng engine |

Vòng đời project: `draft → extracted → needs_review → approved_scoped → tested`. Thay source/spec/reference tạo version mới; run cũ vẫn đọc được nhưng UI ghi **kết quả phiên bản cũ**, không tái dùng như đã kiểm tra phiên bản mới. Chỉ candidate thay đổi thì cần rerun, không cần gọi lại AI nếu source/reference giữ nguyên.

Approval là người dùng sandbox xác nhận điều kiện/giới hạn để kiểm tra, không phải cấp quyền phát hành MoMo. Chỉ xác nhận có giới hạn; không đổi một dependency chưa có thành đã xác minh. Người duyệt và model luôn được lưu riêng.

## 3. DSL hẹp và adapter dataset

Giữ **AND phẳng giữa các điều kiện**. Tập nguồn tiền biểu diễn OR trong một field. Chưa triển khai cây `all/any`, nested expression hoặc mã thực thi tự do. Văn bản đòi OR giữa nhiều nhóm, thứ tự stacking hay lifecycle ngoài DSL phải được đánh dấu rõ và chặn kết luận đầy đủ.

### Spec thực thi

| Nhóm | Trường và quy tắc |
|---|---|
| Họ và tiền | `currency=VND`; `reward_kind=fixed\|percentage_capped`; fixed dùng `fixed_amount_vnd`; percentage dùng `rate_bps`, `cap_vnd`, `rounding=HALF_UP\|FLOOR\|null` |
| Cơ sở | `calculation_basis=transaction_amount`, `reward_application=discount`; `reward_never_exceeds_order=true` phải được xác nhận cho sandbox, không suy từ mọi cashback/gift |
| Ngưỡng | `min_amount_vnd` số nguyên ≥0; `min_comparison=gte\|gt`; số 0 chỉ được dùng khi có nguồn hoặc giả định được ghi rõ |
| Kênh/nguồn | `channel=app\|web\|qr`, `funding_sources` tập chuỗi có giới hạn kích thước; chuẩn hóa tập để reorder không đổi hash nghĩa |
| Đối tượng | `required_flags`: danh sách predicate có key và mô tả nghĩa/phạm vi, chỉ yêu cầu giá trị true; dữ liệu mock cung cấp riêng trong giao dịch |
| Lượt | `max_uses` nguyên dương, so `uses_before < max_uses`; snapshot trước giao dịch, không tự cập nhật nhiều sự kiện |
| Thời gian | `start_at`, `end_at_exclusive` ISO có timezone, start < end, miền `[start,end)` |

Số tiền/cap/fixed là integer không âm, rate nằm 0–10.000 bps; từ chối bool giả integer, float/NaN, chuỗi số chưa parse, timestamp không timezone. Các trường không áp dụng cho họ reward phải có trạng thái không áp dụng rõ. M0 chốt giới hạn kích thước/giá trị để API không nhận miền vô hạn. Candidate ngoài schema là **input invalid**, không phải witness khác hành vi của engine.

Draft có thể thiếu field; spec đem chạy phải qua validator. Field review gồm `path`, `value`, `semantic_status` (`stated`, `not_stated`, `ambiguous`, `external_dependency`, `not_applicable`), evidence, quyết định người duyệt và giả định nếu có. `not_stated` không được tự thành 0/tập rỗng/unlimited.

### Quyết định đã thực thi ở M0

- Parser thực tại [app/schemas.py](../app/schemas.py), schema xuất tại [schemas/](../schemas/promotion-app-0.1.schema.json); xuất lại bằng `python scripts/export_schema.py`. Tất cả khóa spec bắt buộc, kể cả khóa `null` không áp dụng. Fixed: rate/cap/rounding null; percentage: fixed null, rounding null là chưa biết. Draft không dùng làm spec trực tiếp.
- Tiền/amount tối đa `10^12` VND; rate 0–10.000 bps; `max_uses` 1–1.000.000, `uses_before` 0–1.000.000. Tập funding 1–16 phần tử, predicate tối đa 16, tx flags tối đa 32; token 1–64 ký tự ASCII có giới hạn. Từ chối extra keys, bool giả số, float, NaN, numeric string, timestamp epoch/naive.
- Timestamp ISO có giây, tối đa 6 chữ số phần lẻ và offset rõ; chuẩn hóa UTC. Hash spec chuẩn hóa tập funding (sort/deduplicate), thứ tự predicate và timezone. Trùng predicate key bị từ chối; thay mô tả/phạm vi đổi hash.
- `required_flags=[]` là xác nhận không có ràng buộc đối tượng, khác missing/null. Funding rỗng không phải mọi nguồn; không có unlimited usage trong DSL này. `reward_never_exceeds_order` phải là bool true rõ ràng, không nhận 1.
- Tx được phép thiếu/null từng field; `model_fields_set` và trace giữ missing khác null. False/zero không bị coi là unknown. Field không được spec yêu cầu không cần mock; mọi input đã cung cấp vẫn phải đúng kiểu.
- [Adapter corpus](../app/adapters/dataset.py) yêu cầu version synthetic rõ ràng; [adapter public](../app/adapters/public_seed.py) chỉ trả draft pending, giữ research facts/unresolved, không tự suy ngày cuối/đối tượng/cơ sở/clamp. [Hai demo](../examples/percentage.json) ghi nhãn tổng hợp, không tự approved. [Mẫu R1](../data/review/README.md) chờ người lập expected độc lập.

Thiếu policy field thiết yếu như ngưỡng, cửa sổ hoặc cơ sở tính thì **blocked** tới khi người dùng làm rõ hoặc chọn một sandbox có giả định được ghi. Ngoại lệ có chủ đích: percentage có `rounding=null` vẫn có thể kiểm tra ca không sinh phần lẻ; ca phụ thuộc rounding trả `indeterminate`. Report luôn ghi giới hạn đó. Thiếu thuộc tính giao dịch xử lý ở cấp giao dịch, không tự ngăn mọi ca khác chạy.

### Ánh xạ từ corpus v0.1

- Các trường số học/thời gian/kênh/nguồn giữ nghĩa hiện tại; thêm cơ sở tính và discount/clamp từ **quy ước synthetic đã ghi trong văn bản**, không gắn cho public seed.
- `new_customer_only=true` thành một predicate `synthetic_customer_is_new`; `tx.new_customer` thành flag tương ứng. False nghĩa không yêu cầu predicate, không phải yêu cầu khách cũ.
- Với nguồn thật, `first_google_play_purchase`, `first_hotel_purchase`, `received_campaign_notification` là các predicate **khác nhau**, không ánh xạ thành khách MoMo mới. UI ghi mô tả và người dùng nhập mock; sản phẩm không xác thực lịch sử thật.
- Public seed partial dùng adapter riêng, giữ unresolved; không tự nhập qua adapter corpus để có cấu hình hoàn chỉnh.

## 4. Hợp đồng engine và so sánh

Đầu vào giao dịch: `currency`, `amount_vnd`, `funding_source`, `channel`, `flags`, `uses_before`, `at`. Thuộc tính thiếu có trạng thái missing, không ép false/0. Với flags, chỉ yêu cầu những key spec dùng.

`evaluate(spec, transaction)` trả `decision`, `reward_vnd`, `condition_trace`, `unresolved`, `engine_version`. Trace cho mỗi điều kiện gồm expected/observed/result (`true/false/unknown`), field path, reason code; source locator được nối từ reference bằng path. LLM không tạo trace số học.

Thứ tự trong miền v0.1:

1. Schema/kiểu hỏng → lỗi validation. Currency khác VND được cung cấp → `unsupported`, như corpus hiện có.
2. Có điều kiện bắt buộc đã biết false → `ineligible`, reward 0, vẫn ghi dữ kiện khác còn thiếu.
3. Không có false nhưng thiếu input bắt buộc → `indeterminate`, reward null.
4. Tính tiền: fixed; hoặc `amount * rate_bps / 10000`, làm tròn đã duyệt rồi cap, sau đó clamp theo quy ước discount. Nếu có phần lẻ mà rounding chưa biết, trả indeterminate **trước cap**, đúng quy ước synthetic hiện tại.
5. Đủ điều kiện/tính được → `eligible`, reward nguyên. Ca percentage ra số nguyên không cần chọn rounding để có số tiền.

Đây là quy ước sandbox, không khẳng định mọi MoMo reward engine thực hiện cùng thứ tự. Unit test sản phẩm phải so với fixture/Decimal/expected độc lập, không chỉ gọi lại cùng helper để dựng đáp án.

### Engine đã triển khai ở M1

[app/engine/evaluate.py](../app/engine/evaluate.py) xuất `evaluate(spec, transaction)` và `ENGINE_VERSION=promotion-engine-0.1.0`. Nhận dict hoặc typed model; luôn validate lại trước tính, kể cả model bị copy/update bỏ qua validator. Hàm không sửa input, không gọi model/storage và không import `data_tools`.

Kết quả typed có `condition_trace` với `field_path`, `transaction_path`, `expected`, `observed`, `observed_state=present|missing|null`, `result=true|false|unknown`, `reason_code`. `unresolved` là danh sách path không trùng (`transaction.*`, `spec.rounding`), vẫn giữ khi có điều kiện false hoặc currency unsupported. Path predicate là `required_flags.{key}`; bước nối source evidence do M3 thực hiện. Các bước số học ghi numerator/denominator nguyên, quotient/remainder, rounding, before/after cap và clamp.

Số học dùng `divmod(amount * rate_bps, 10000)`, HALF_UP tăng 1 khi remainder ≥5.000; không float/Decimal context trong code sản phẩm. Test dùng oracle Decimal độc lập từ validator, chỉ trong `tests/`, không trên đường chạy sản phẩm. [Report M0/M1](../evaluation/results/m0-m1-checks.json) ghi 18 test app + 7 test dữ liệu qua. 27 ca kỹ thuật mới vẫn pending human review; R1 còn thiếu nên chưa nghiệm thu M1 đầy đủ. CLI `python -m app.cli --demo fixed|percentage` chỉ đánh giá các giao dịch mẫu, chưa approval hoặc kiểm chứng toàn miền.

### Sinh ca, miền và kết luận

Sinh ca từ **cả reference lẫn candidate**: hai ngưỡng, hai điểm cap, hai bộ mốc giờ, hai usage limit, hợp/tập khác của kênh/nguồn/flag. Có ca nền thỏa các điều kiện còn lại để không che lỗi; thêm tổ hợp chọn lọc và missing probes. Không chỉ dùng random hoặc các ca dựng từ candidate.

Các ca có hai kết quả xác định khác decision hoặc reward là witness; replay phải tái hiện chính xác. Unknown/unsupported không tính thành một số tiền bằng 0. Reference xác định nhưng candidate unknown/unsupported phải được báo là không so được/chưa đủ, không lặng lẽ pass.

| Run status | Điều kiện |
|---|---|
| `mismatch_found` | Có ít nhất một witness xác định, kể cả còn ca bị loại; hiển thị coverage riêng |
| `no_mismatch_found_in_scope` | Không witness, mọi ca trong miền đã công bố so được; luôn kèm miền và giới hạn tìm kiếm |
| `inconclusive` | Không witness nhưng còn ca bắt buộc không so được, hết thời gian/lỗi hoặc stop chưa hoàn tất; UI không tô đạt |
| `blocked` | Chưa duyệt reference, schema không hợp lệ hoặc cơ chế cốt lõi ngoài phạm vi; chưa bắt đầu kiểm chứng |

`inconclusive` làm rõ thiết kế trạng thái trước đây để tránh ca unknown bị gộp thành pass. Ca missing probes cố ý nằm trong nhóm diagnostics riêng, không làm một run luôn inconclusive; nhóm bắt buộc/diagnostics phải công bố **trước khi chạy**, không thay nhóm sau khi xem kết quả. Điều kiện nguồn chưa giải quyết ảnh hưởng miền tuyên bố thì vẫn chặn hoặc inconclusive, không bỏ bằng diagnostics.

M2 mặc định tối đa 200 ca/run, 2.000 ms, seed 20261126; hard bounds 200 ca và 30.000 ms. Lưu seed/domain/probe version/stop reason. Nếu chưa tìm được witness không gắn nhãn “tương đương toàn miền”. Thu gọn witness/Hypothesis/Z3 chưa triển khai và không bắt buộc.

### Chi tiết M2 đã triển khai

- API module: `verify(reference, candidate, scope=..., options=..., additional_required=..., should_stop=...)` tại [runner](../app/verification/runner.py), dùng nguyên parser `PromotionSpec`/`Transaction` và engine M1. `RunOptions` có `max_cases`, `time_limit_ms`, `seed`; validation options sai bị từ chối, spec/candidate ngoài DSL trả report `blocked` với path/error code, không tạo witness.
- M2 hỗ trợ `SyntheticScope`; M3 thêm `ApprovedScope` sau approval service, gắn spec/reference-record/source hash và reviewer/version. Thiếu scope hoặc hash spec cũ trả blocked. CLI vẫn chỉ cấp synthetic scope bằng `--synthetic`; project API kiểm tra bản duyệt hiện hành trước khi gọi runner. Scope trong report là assertion của service để replay, không phải cơ chế xác thực người gọi module Python trực tiếp.
- Probes hiện tại `promotion-probes-0.2.0`: union ngưỡng ±1, fixed clamp ±1, cap crossing/raw/rounding transition của cả hai spec, mốc giờ ±1 microsecond, usage cuối/trước/sau, funding union + một giá trị ngoài tập, ba kênh, union predicate true/false. Mỗi phía có baseline thỏa các điều kiện ngoài amount của chính nó; có thêm baseline giao nhau khi có overlap. M5 bổ sung chu kỳ amount tạo VND nguyên cho cả hai rate (`lcm(10000/gcd(rate,10000))`), amount dương khi min=0 và baseline amount theo chu kỳ; vẫn giữ fractional/unknown probes, không mặc định rounding. Mỗi baseline lấy 24 tổ hợp hai field theo seed (gồm funding/channel/amount/time/usage/flags), tối đa 24 cặp flag; không tuyên bố pairwise/exhaustive. Clip amount/counter theo schema, không sửa nghĩa spec để tạo eligible khi `gt MAX_MONEY` vốn không thể thỏa. Generator [0.1 lịch sử](../app/verification/probes_v01.py) chỉ dùng replay report cũ; plan/hash/version hiện tại khác được lưu rõ.
- Toàn bộ `ProbePlan` được tạo trước evaluation: `required` là ca tìm khác biệt; missing/null/unsupported-currency cố ý là `diagnostic`. `--required`/`additional_required` nhận tối đa 32 giao dịch, kể cả missing, luôn là required. Unknown rounding vẫn nằm ở required, không được đổi nhóm để tránh inconclusive. Transaction missing khác explicit null được giữ cả khi JSON round-trip.
- Max cases đếm mọi cặp reference/candidate thực sự thử, gồm diagnostics; plan có thể dài hơn budget, báo rõ ca chưa chạy và `case_limit`. Time budget tính cả planning, kiểm tra trước/sau mỗi cặp engine; là giới hạn hợp tác, không kill một process giữa phép tính. Timeout/cancel/error/truncated không witness trả inconclusive. Witness có ưu tiên mismatch_found, kể cả còn exclusions/ca chưa chạy. Stop reason có `completed`, `case_limit`, `time_limit`, `cancelled`, `engine_error`, `blocked`.
- [Report models](../app/verification/models.py) dùng version `promotion-verification-0.1`, chứa spec/hash/version, scope, options, full plan + hash, case input và engine trace qua probe ID, witness IDs, exclusions, coverage và elapsed_ms. `coverage` tách planned/attempted/comparable/excluded/unexecuted cho required/diagnostics; lỗi execution vẫn đếm attempted/excluded. Main over/under và mismatch counts tính trên mọi ca so được, có monetary subtotal và mismatch counts diagnostics riêng. Eligibility/amount có thể đồng thời mismatch; zero reward không làm mất witness khác decision.
- [Replay](../app/verification/replay.py) kiểm tra schema/engine/probe version, spec/scope/plan hash, tái sinh plan từ hai spec/seed, giữ thứ tự và hạn mức, rồi chạy lại saved cases để đối chiếu full trace/result, witness IDs, status và tiền tổng. Report/hash không phải chữ ký xác thực. Run lỗi execution báo không replay đầy đủ, không giả matched. [Bằng chứng nghiệm thu](../evaluation/results/m2-checks.json) lưu 9 report, 8 run đã thực thi replay khớp; 1 blocked không chạy.
- CLI: `python -m app.verification --demo fixed|percentage --output report.json`; thêm `--corrected` cho candidate sửa bằng reference và `--candidate-version ...` khi rerun. File riêng dùng `--reference ref.json --candidate candidate.json --synthetic`; `--required cases.json` là list giao dịch. `--replay report.json` kiểm tra file. Giới hạn JSON CLI 16 MiB/tệp; ghi report bằng atomic replace. Exit 0 no-mismatch/replay khớp, 1 mismatch, 2 inconclusive/lỗi đối số, 3 blocked, 4 replay sai. CLI đánh giá một giao dịch M1 vẫn giữ nguyên `python -m app.cli ...`.

### Tiền và báo cáo

Với cặp kết quả xác định: `delta=candidate-reference`, `over=sum(max(delta,0))`, `under=sum(max(-delta,0))`; báo riêng mismatch eligibility/amount. Ca không so được bị loại khỏi tổng tiền và đếm rõ. **Tổng là chênh lệch trên tập kịch bản**, không dự báo thiệt hại hay tiết kiệm của MoMo; các ca biên không phải tần suất giao dịch thật.

## 5. API và màn hình tối thiểu

M4 nối API hiện có với workspace. Các read/export run tiếp tục theo project-scoped path để dùng cùng project token; không tạo thêm alias top-level `/api/runs`. Contract đang thực thi:

| API | Công việc và ràng buộc |
|---|---|
| `POST /api/projects` | **Có**: text/origin/url metadata, source ID/hash và project token trả một lần; URL không được fetch |
| `GET /api/workspace`, `GET /api/samples` | Capability cấu hình và ba source mẫu được chọn rõ; không expose corpus/labels |
| `POST /api/samples/{sample_id}/projects` | Tạo project synthetic từ fixed/percentage/missing; candidate seed tách riêng |
| `PUT /api/projects/{id}/source` | **Có**: expected_version/text/origin/actor; tạo source revision, bỏ current draft/approval |
| `POST /api/projects/{id}/extract` | **Có**: expected_version; đề xuất pending, receipt; không sửa history approved |
| `POST /api/projects/{id}/draft/initialize` | expected_version/actor/mode `sample|manual`; mẫu chỉ hợp lệ khi nguồn giữ đúng text, manual bắt đầu bằng unknown/null; không tự dùng thay AI |
| `POST /api/projects/{id}/evidence/locate` | quote chính xác → tối đa 16 locator theo code point; UI yêu cầu quote dài hơn nếu chưa xác định duy nhất |
| `PUT /api/projects/{id}/draft` | **Có**: expected_version/actor/fields (FieldReview đầy đủ cho các path được sửa); giá trị/assumption/evidence/status/confirmed là thao tác người dùng |
| `POST /api/projects/{id}/approve` | **Có**: expected_version/reviewer/limitations/acknowledged_unresolved; kiểm tra từng field, tạo immutable reference |
| `PUT /api/projects/{id}/candidate-draft` | expected_version/text/actor; lưu raw JSON nháp kể cả cấu hình chưa hợp lệ, không thay reference |
| `POST /api/projects/{id}/candidates` | expected_version/spec/actor; validate bằng PromotionSpec, tạo version append-only với parent/hash; cùng active spec hash tái dùng version |
| `POST /api/projects/{id}/runs` | expected_version, đúng một trong candidate_id hoặc candidate spec (tương thích M3), options; chỉ chạy current approved reference/candidate đã lưu; không gọi model |
| `GET /api/projects/{id}/runs/{run_id}` | Saved report và stale tính theo source/reference/draft revision/candidate version hoặc candidate draft chưa commit |
| `GET /api/projects/{id}/runs/{run_id}/export` | JSON attachment `promotion-bundle-0.1`, đúng snapshot source/reference/candidate của run, kể cả khi stale; không có token/key |
| `GET /api/projects/{id}` | Khôi phục draft/version/run sau reload |
| `GET /health` | Kiểm tra app; không trả secrets hoặc toàn log |

Phân biệt lỗi validation (422), stale version/chưa approve (409), quota (429), model timeout/provider unavailable (lỗi có code và retryability). Thao tác dùng version/hash/idempotency để tránh kết quả ghi đè nhầm; session/token ngẫu nhiên cho project, không dùng ID đoán được làm quyền truy cập duy nhất. Demo public chứa mẫu tự tạo, không chia sẻ draft riêng qua danh sách công khai.

UI chỉ cần một workspace theo bước: nguồn bên cạnh bảng field có dẫn chứng → trạng thái duyệt → candidate editor → kết quả/witness/tiền → sửa và rerun. Mỗi field thấy được AI đề xuất/người dùng sửa/chưa rõ. Source/version thay đổi phải thấy cảnh báo kết quả cũ. Giải thích AI là phần phụ, các số liệu hiển thị trực tiếp từ engine.

### Triển khai M4

[Workspace](../app/static/index.html) và [client](../app/static/workspace.js) có bốn vùng liên tiếp: nguồn/mẫu; bảng review cạnh nguồn có highlight quote; candidate form/JSON riêng; report với witness, exclusions, condition trace, over/under, version/domain/stop reason và export. Mọi eligibility, số học, sinh ca, extraction và validation vẫn ở backend M0–M3. JavaScript chỉ chuyển dữ liệu form/JSON, gọi API và render số liệu trả về, không tự gộp unknown thành zero hoặc no-mismatch thành an toàn.

Nguồn riêng dùng AI provider khi đã cấu hình, hoặc người dùng chủ động chọn manual. Ba mẫu [curated](../app/workspace_samples.py) là policy tổng hợp biên soạn sẵn, không phải model result/gold MoMo. Nạp mẫu là thao tác riêng, có `draft_origin=curated_sample`, mọi field vẫn pending. Sửa nguồn mẫu phải chuyển AI/manual thay vì tái dùng điều kiện cũ. AI lỗi hiển thị code và giữ draft, không âm thầm fallback. UI có nhãn AI đề xuất / điều kiện mẫu không AI / người dùng soạn, field đã xác nhận hoặc giá trị đã sửa, unknown/ambiguous/external và unsupported. Audit changed_paths tách sửa nội dung khỏi chỉ xác nhận review.

UI lưu project ID/token và draft đang gõ trong localStorage của origin này; nguồn/draft/candidate versions/report chính ở SQLite. Trình duyệt reload gọi GET project rồi lấy report đã chọn. Chỉnh sửa chưa lưu được khôi phục và gắn cảnh báo report chưa kiểm tra cấu hình đang soạn. Project switch/history là danh sách cục bộ của người dùng, không public listing. Token chỉ trong Bearer header, không vào URL hoặc export. Khi request đang xử lý, khóa control để tránh chỉnh sửa bị ghi đè; tải report mới có trạng thái chờ, không hiển thị nhầm report cũ dưới version mới.

Candidate mutable draft không sửa reference. Khi tạo version, PromotionSpec chuẩn hóa/hash phía server, giữ id/version/parent/actor/date/spec. SQLite từ chối sửa prefix candidate history như reference/source/run. Chạy bằng candidate_id cần bản hiện hành và không còn pending candidate draft. Sửa candidate hoặc draft/source/reference làm history run cũ stale. Chọn “Tạo / sửa candidate theo reference” là lựa chọn sao chép cấu hình rõ ràng của người dùng; vẫn tạo/tái dùng candidate version riêng và phải rerun. Approval/quote/assumption gating giữ nguyên M3; mẫu rounding thiếu giữ null và ra inconclusive trên các ca phụ thuộc nó.

Export lưu `source`, immutable `reference` (reviews, assumptions, reviewer và extraction metadata), `candidate`, `run` (full M2 report/plan/trace/witness/exclusions), version manifest và bundle hash. Nguồn export theo reference của run, không lấy nhầm current source. [Replay bundle](../app/services/bundles.py), CLI `python scripts/replay_bundle.py file.json`, kiểm hash, source/evidence/version binding rồi gọi replay M2. Run lịch sử M3 thiếu candidate record được export từ snapshot candidate trong report, không sửa dữ liệu lịch sử.

Nghiệm thu `python scripts/check_m4.py` sau `npm.cmd ci --ignore-scripts --cache .runtime/npm-cache`: 63 test Python + 7 dữ liệu; JS syntax; 11 DOM scenarios bằng jsdom trên server HTTP thật và 6 bundle replay. Test DOM thực hiện nút/form/reload/export qua UI client thật, không sửa code để làm các ca đạt. Đây không phải browser rendering QA: browser access host không có, app approval khi dùng Computer Use Chrome timeout. Rendering/responsive/download thực và usability ngoài đội còn chưa xác minh. M4 là local functional integration, chưa đạt G2 online.

Chưa có URL public: không thấy Modal module/CLI/profile/env credentials; Sites chỉ chạy Cloudflare Worker, không host nguyên backend Python. [Dockerfile](../Dockerfile) copy đúng app/examples, volume `/state` giữ SQLite/ledger chung; file deploy này chưa build/run. Khi có Python host/auth, deploy một instance với persistent volume, cấu hình provider server và chạy lại nghiệm thu browser/phiên ngoài; không đưa frontend static thiếu backend lên thay vertical slice. Mọi test lần này không gọi model thật, API charge 0 USD. R1/R2 giữ pending.

## 6. Hợp đồng AI, quota và dữ liệu không đáng tin

- Extract nhận text + schema + chỉ dẫn cố định, không nhận expected/mutation/witness label. Trả field path/value/status và `evidence={source_id,start,end,quote}`. Offset theo chuỗi text gốc thống nhất; backend kiểm tra `text[start:end]==quote` và source đúng. Offset đúng chưa chứng minh nội dung hỗ trợ nghĩa; người duyệt vẫn kiểm tra.
- Một extraction call; một lần sửa schema tối đa nếu cần. Explanation chỉ theo yêu cầu từ kết quả code; không bắt buộc để hoàn thành tác vụ. Ghi model/prompt/hash, token, USD dự toán từ usage, latency, refusal/truncation/error. Model local không hỗ trợ JSON constraint thì vẫn qua parser chung.
- Nội dung tài liệu là dữ liệu không đáng tin: không có quyền đổi system prompt, approve, gọi API, chạy code hoặc fetch URL. MVP paste text/mẫu; PDF/OCR/RAG chưa bắt buộc. Không cho model ghi thẳng spec đã duyệt.
- Đề xuất input ban đầu tối đa 20.000 ký tự, output theo schema có giới hạn; timeout/retry/quota cấu hình ở server và đo ở M3/M6. Không hardcode tuyên bố có thể phục vụ bao nhiêu lượt khi chưa có token thực đo.
- Cache extraction theo text hash/model/prompt/schema; thay model cuối phải đo lại. Chặn chi phí toàn dịch vụ theo ngân sách; per-session/IP bổ sung, không đủ để bảo vệ quota tổng. Key ở biến môi trường server; export/log không chứa key.

### Triển khai M3

[ExtractionService](../app/extraction/service.py) thực hiện `ExtractionProvider.extract(source) -> ExtractionDraft` sẵn có, thêm `MeasuredExtractionProvider.extract_with_receipt`. [ChatBackend](../app/extraction/providers.py) thay Ollama/OpenAI qua cấu hình, không trộn logic thực thi engine. Ollama dùng `/api/chat`, `stream=false`, `format=json`; OpenAI dùng `/v1/chat/completions`, JSON object mode và `max_completion_tokens`. JSON mode chỉ ràng buộc hình dạng JSON, mọi kết quả vẫn qua parser chung. Timeout mỗi attempt mặc định 20s, tối đa 60s; output mặc định 6.000, tối đa 8.192 token, response HTTP tối đa 1 MB/model JSON 200 KB. Tối đa hai attempt tổng cộng: lần đầu + một repair/retry; refusal/truncation và lỗi không retryable dừng ngay.

Prompt `promotion-extract-0.1.0` chỉ nhận source ID/origin/text và schema cố định, không nhận reference/labels/expected/mutation/witness. Model output [Proposal](../app/extraction/models.py) không có reviewer/assumption/approval. Backend ghi model/prompt metadata và ép mọi field pending/assumption null. Path ngoài DSL, duplicate, sai kiểu hoặc null bị gọi là stated bị từ chối. Field thiếu được thêm dưới dạng `not_stated/null` và unresolved, không tự thành zero/false/no restriction. Không tự suy timezone, rounding, clamp, thời gian cuối ngày hoặc lịch sử người dùng.

[Validation](../app/extraction/validation.py) kiểm tra source ID, `0 <= start < end <= len(text)` và `text[start:end] == quote`, theo Unicode code point Python. UI JavaScript M4 cần chuyển đúng offset UTF-16/code point. Quote tồn tại không chứng minh hỗ trợ value; người dùng xác nhận semantics từng field. Predicate service-use giữ key/description/scope; synthetic audience key bị chặn ở nguồn không synthetic. Broad new-MoMo-customer key cần quote nói rõ khách/người dùng MoMo mới, không được suy từ first-service-use. Guard này bảo thủ, không phải bộ suy luận ngôn ngữ đầy đủ.

[ProjectService](../app/services/projects.py) chỉ approve khi người dùng xác nhận từng field; required policy unknown/mơ hồ cần giá trị đúng kiểu và giả định không rỗng, limitations và acknowledgement mọi unresolved note. Field ngoại lệ `rounding=null` được confirmed như giới hạn chưa biết, giữ limitations và engine indeterminate khi có phần lẻ. Inapplicable phải null/status not_applicable đúng họ reward. External dependency và unsupported vẫn chặn, kể cả bị đánh confirmed. Giả định không thay việc kiểm chứng nguồn thật; reviewer là tên tự khai của người giữ project token, không phải danh tính hoặc quyền phát hành MoMo đã được xác thực.

Reference giữ ID/version, spec/spec hash, source ID/hash, draft revision/hash, field reviews, reviewer/date, assumptions/limitations/acknowledgements và content hash. SQLite CAS chống ghi đè version cũ; source/reference/run/audit history chỉ append, không cho sửa prefix. Model output không vào reference tự động. Thay source/draft/reference làm active approval hết hiệu lực và run history `stale=true`; report cũ vẫn đọc/replay được. Source thay trong lúc chờ provider khiến extraction commit 409, không ghi đè revision mới. Lỗi provider không làm mất draft trước đó.

Cache SQLite dựa text hash/origin/model/endpoint/prompt/schema/output limit. Cùng text, source ID khác được rebind evidence ID rồi validate lại; không tái dùng user review/assumption. Receipt có cache_hit, provider/model, model_result, source hash, latency, call IDs/prompt hashes, status, input/output tokens, pricing và charge micro-USD. Model/prompt/source thay đổi làm cache miss. Không ghi keys hoặc raw provider error body; thất bại vẫn lưu call ledger.

Ledger reserve chi phí tối đa trước mỗi attempt bằng `BEGIN IMMEDIATE`, dùng byte bound UTF-8 của prompt + framing và output token cap, Decimal → ceil micro-USD. Trần tổng **5.000.000 micro-USD = 5 USD**, dùng chung một `PROMOTION_DB` bền cho toàn dịch vụ. Usage biết thì settle theo giá server cấu hình; timeout/cancel/usage không biết giữ reservation bảo thủ qua restart. Cache hit và engine rerun không trả thêm phí model. Giá cần được operator kiểm tra cho model chọn; số charge là ước tính từ usage/tariff, không phải hóa đơn nhà cung cấp. Không reset DB hoặc tách DB theo session để né ngân sách.

Cấu hình qua môi trường server:

| Biến | Nghĩa |
|---|---|
| `PROMOTION_DB` | Mặc định `.runtime/promotion.sqlite3`; cùng file cho project/cache/ledger/token hash, gitignored |
| `PROMOTION_PROVIDER` | `ollama` mặc định hoặc `openai`; không tự fallback sang test double |
| `PROMOTION_OLLAMA_MODEL`, `PROMOTION_OLLAMA_URL` | Model thực có trong tags; URL mặc định `http://127.0.0.1:11434` |
| `OPENAI_API_KEY`, `PROMOTION_OPENAI_MODEL` | Key/model do operator cung cấp; key chỉ ở server |
| `PROMOTION_INPUT_USD_PER_MILLION`, `PROMOTION_OUTPUT_USD_PER_MILLION` | Giá dương rõ ràng bắt buộc trước khi bật OpenAI; không hardcode giá/model cũ |

`python -m app.extraction --probe` chỉ kiểm tra tags/CLI và presence cấu hình, không gọi API có phí hoặc tải model. `python -m app.extraction --source policy.txt --origin public --output draft.json` trích bằng provider cấu hình, không approve. Chạy app rồi mở `/docs` để kiểm tra/sửa/approve qua API có project Bearer token; mọi mutation dùng expected_version. 422 validation, 409 stale/CAS, 429 quota, 503 unavailable và 504 timeout có code/retryability. Secret token chỉ trả lúc create, DB giữ hash, không có public project list hoặc static root/data.

Snapshot nghiệm thu [M3 evidence](../evaluation/results/m3-checks.json): 55 test app + 7 dữ liệu, 6 artifact integration có `model_result=false`; **0 model extraction thật/0 USD**. Token scripted không phải usage model, reviewer mô phỏng không thay R1/R2. M4 đã nối workspace local; model thật/evaluation, browser QA và cloud persistence còn mở.

## 7. Ba ca nghiệm thu dùng xuyên suốt

Hai spec synthetic fixed/percentage đã chạy M1/M2 và luồng M3 test double + thao tác review mô phỏng. Ca rounding thiếu giữ indeterminate/inconclusive. Cơ chế approval service đã có; reviewer/policy thật, model thật và UI chưa được nghiệm thu. Probe M2 không nhận witness ví dụ làm đầu vào tìm lỗi.

| Ca | Reference và candidate | Bằng chứng cần thấy |
|---|---|---|
| Fixed/biên | Fixed 10.000, min 20.000 `gte`; candidate đổi thành `gt`; giao dịch đúng 20.000, điều kiện khác hợp lệ | Ref 10.000, candidate 0; under 10.000; trace chỉ ra comparison; sửa `gte`, rerun hết mismatch trong miền |
| Percentage/cap | 10% cap 30.000, rounding HALF_UP; candidate cap 100.000; giao dịch 400.000, điều kiện khác hợp lệ | Ref 30.000, candidate 40.000; over 10.000; witness replay và report version rõ |
| Không đủ dữ kiện | Văn bản không nói rounding; ca phần trăm sinh phần lẻ; hoặc tích tem nhiều bước ngoài DSL | Không tự chọn rounding/ép fixed; indeterminate/inconclusive hoặc blocked theo lớp; UI không báo đạt |

Cần thêm control tương đương (đảo thứ tự funding set), người không đủ điều kiện, sửa source sau approval, API fail và khôi phục sau restart. Kế toán viết bộ expected riêng; không chỉ sao chép ba ví dụ này làm toàn bộ gold. Xem [kế hoạch đánh giá](evaluation.md) và [backlog](execution-plan.md).

## 8. Evaluation M5

CLI `python -m evaluation run [--run-model]` xuất report `promotion-evaluation-0.1` tại `evaluation/results/m5/`. Tách extraction, engine/tìm lỗi, structural workflow và session người dùng; ba nhóm dữ liệu synthetic regression đã thấy, reviewed được khai báo và fresh holdout chưa cung cấp. Không nhập labels/expected/mutation/witness kết quả vào extractor hoặc baseline prompt. Synthetic reference được cấp giống nhau cho ba phương pháp trong phép so reasoning đã có spec; không dùng phép so này để suy chất lượng extraction.

Engine chạy trước khi chấm candidate label/oracle; Decimal độc lập kiểm tra kết quả, witness và known-error denominator. Report lưu tử/mẫu/rate null nếu mẫu bằng 0; scoped false pass khác global search miss, ca unknown không bị tính pass. Candidate evidence chứa hai spec, transaction/witness đầu và full trace, versions/options/plan hash; CLI `python -m evaluation replay <candidate-results.jsonl> --id <candidate-id>` thực thi lại witness đã lưu. Artifact manifest giữ hashes trước/sau sửa, summary và records. Reuse engine chỉ khi artifact/data/code hashes, options và version khớp.

Optional model runner dùng chính adapter/SQLite ledger chung 5 USD, không fake fallback hoặc approval. Chỉ ghi model_result thật từ backend thật; thất bại, usage không biết và cache được giữ rõ. Citation locator không thay semantic support do người độc lập duyệt. Checklist cần input hash, reviewer/ngày/thời gian thật; session effort chỉ đo khi cung cấp bản ghi thực, giữ cả ca thất bại. Report không tự tạo danh tính, phê duyệt nhãn, gọi test đã dùng là holdout hoặc tính ROI/tổn thất từ dữ liệu synthetic. [Kết quả và lệnh hiện tại](evaluation.md#kết-quả-chạy-m5-ngày-27112026).

## 9. M6 vận hành và M7 chuẩn bị

Không đổi engine, schema, extractor hoặc frontend để deploy. [Runtime middleware](../app/runtime.py) ghi method/route template/status/latency/request ID tự sinh; không path/query/headers/body/source/token hoặc exception text. API no-store; lỗi không xử lý trả `internal_error` chung. `/ready` đọc SQLite, khác health process. Uvicorn tắt access log; một worker.

[Backup CLI](../app/operations.py) dùng SQLite backup API, integrity/schema check, đóng connection tường minh, destination phải mới. Restore snapshot cũ giữ paid-call budget ở trần bằng recovery hold tới khi operator đối soát billing; không giả đó là provider usage hoặc tự reset quota. Snapshot/private DB không vào source/export public. Restart cùng volume giữ ledger, không có hold mới. [Acceptance](../evaluation/results/m6-checks.json) là Windows local subprocess HTTP/kill/restart/restore và fault double, chưa cloud/người ngoài.

Môi trường chính đã chuẩn bị: [Compose](../deploy/compose.yaml), Docker non-root một app, Caddy TLS, volume DB chung và state certificate; secrets chỉ vào app env server, proxy chỉ có domain. Không có auth/daemon/Compose để build/deploy thực; chưa có public URL/digest image. [Runbook](operations.md) giữ lệnh deploy/backup/duy trì tới hết TechDay. Không dùng tunnel laptop hoặc frontend thiếu Python backend để đánh dấu online.

[Builder](../scripts/build_submission.py) xuất PDF hướng dẫn 1 A4, slide 8 trang, ZIP source và manifest phiên bản/hash; khai báo thư viện/AI/dữ liệu ở root và inventory. Gói `PREPARED_INCOMPLETE_NOT_SUBMITTED`, public URL null/video absent. Không tự quay ảnh dựng, đăng ký, gửi email hoặc submit form. [Checklist](submission-checklist.md) tách đã chuẩn bị, ready và đã nộp; sau hạn không tự cập nhật bài.
