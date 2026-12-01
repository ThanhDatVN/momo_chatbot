# Thiết kế kỹ thuật cho bộ kiểm chứng ưu đãi

**Cập nhật phạm vi 27/11:** đây là thiết kế **module kiểm chứng ưu đãi** trong sản phẩm [Trợ lý bán hàng](sales-assistant.md). Thiết kế mở rộng sales, phần tái sử dụng và phần phải thêm được ghi tại đó; code module hiện có không đồng nghĩa các tính năng sales đã được triển khai.

Thiết kế đề xuất cho [phạm vi sản phẩm](product-brief.md), chưa phải code đã triển khai. Tách hiểu văn bản, duyệt nghiệp vụ và thực thi phép tính để đo được lỗi ở từng công đoạn.

**Cụ thể hóa 26/11:** dùng [hợp đồng triển khai](implementation-contract.md) để code M0–M4: DSL AND phẳng, adapter dataset có version, predicate đối tượng có tên/phạm vi và bốn trạng thái run. Tài liệu này giải thích lý do; contract sở hữu tên trường/API và quyết định thực thi phiên bản đầu. Trạng thái code thực ở [HANDOFF](../HANDOFF.md).

## Kiến trúc

```mermaid
flowchart LR
    A[Thể lệ có phiên bản] --> B[AI trích điều kiện và nguồn]
    B --> C[Người dùng kiểm tra và xác nhận]
    C --> D[Bản tham chiếu được duyệt]
    E[Cấu hình cần kiểm tra] --> F[Parser và kiểm tra kiểu]
    D --> G[Sinh ca biên và tổ hợp]
    F --> H[Engine cấu hình]
    G --> I[Engine tham chiếu]
    G --> H
    I --> J[So kết quả và tìm phản ví dụ]
    H --> J
    J --> K[Thu gọn ca và trace]
    K --> L[Người dùng sửa rồi chạy lại]
    K --> M[Báo cáo phạm vi và tiền chênh lệch]
```

Hai engine cùng dùng thư viện số học đã kiểm thử nhưng phải có bộ ca tính tay độc lập. Hai bản cấu hình giống nhau cho kết quả giống nhau không chứng minh việc hiểu thể lệ đúng. Engine tham chiếu chỉ có ý nghĩa với bản đã được người dùng kiểm tra, version và đóng dấu xác nhận.

## Dữ liệu trung gian

Schema phiên bản đầu nên nhỏ, typed và chỉ có toán tử được cho phép:

| Thành phần | Trường điển hình |
|---|---|
| Nguồn | URL/tệp, hash, thời điểm nhận, section/đoạn và offset nguồn |
| Độ tin cậy diễn giải | `stated`, `not_stated`, `ambiguous`, `external_dependency`, người xác nhận |
| Tiền | currency `VND`, đơn vị nguyên; `fixed_amount` hoặc `rate_bps`, `cap`, cơ sở tính, làm tròn |
| Điều kiện | amount comparison, tập kênh/nguồn tiền, thuộc tính đối tượng, usage counter, cửa sổ thời gian |
| Giới hạn | điều kiện chưa hỗ trợ, nguồn phụ chưa có, giả định người dùng đã duyệt |
| Phiên bản | schema, source hash, reference hash, config hash, engine, model, prompt |

Giá trị `null` khác `false`, `0`, tập rỗng và “không áp dụng”. Không có số ngân sách trong văn bản không có nghĩa ngân sách vô hạn; không nêu ngưỡng không tự gán ngưỡng bằng 0. Trường optional cần xác định phạm vi nào không phụ thuộc nó.

Phiên bản đầu chốt AND phẳng giữa các điều kiện và OR trong tập nguồn tiền; không xây cây `all`/`any` tùy ý. Nếu văn bản nói OR giữa hai nhóm điều kiện khác nhau, giữ nghĩa đó ở draft và báo chưa hỗ trợ thay vì đổi thành AND. Cây typed có giới hạn độ sâu chỉ là nâng cấp sau. Không nhận Python, SQL hoặc mã thực thi tự do do model sinh làm cấu hình engine. Các predicate first-service-use, khách MoMo mới và nhóm được thông báo không cùng nghĩa; giữ key/mô tả riêng, nhận thuộc tính mock như contract.

## Trích xuất và xác nhận

1. Phân đoạn theo tiêu đề/bảng; giữ mốc nguồn để UI mở đúng phần liên quan. MVP ưu tiên paste text và mẫu tự biên soạn; PDF/OCR chỉ thêm nếu cần cho đầu vào thực.
2. Một lần gọi model đề xuất các điều kiện cùng bằng chứng và danh sách cần làm rõ; toàn bộ tài liệu đầu vào là dữ liệu, không có quyền đổi chỉ dẫn hệ thống.
3. Parser kiểm tra schema, đơn vị, kiểu, số âm, ngày, phép so sánh và toán tử. Quote/offset phải tồn tại trong đầu vào, không coi URL model tự viết là citation hợp lệ.
4. UI trình bày điều kiện theo nhóm, cho sửa từng trường, giữ dấu “AI đề xuất” tới khi xác nhận. Trường thiếu/mơ hồ quan trọng chặn việc phê duyệt phạm vi liên quan.
5. Khóa bản tham chiếu đã duyệt bằng hash; thay đổi nguồn hoặc giả định thì bản duyệt cũ hết hiệu lực cho lượt chạy mới.

[Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs) giúp ràng buộc hình dạng JSON khi model hỗ trợ. Vẫn cần kiểm tra nghĩa nghiệp vụ, output không hoàn tất, refusal và lỗi API. Chưa biết model 4B cụ thể nên thiết kế adapter có parser/validation chung, không giả định nó hỗ trợ cùng cơ chế với API cuối.

## Quy tắc tính tiền và thời gian

- Tiền VND lưu số nguyên; tỷ lệ lưu basis points, 1.000 bps = 10%. Tính bằng integer/rational hoặc Decimal, tránh float.
- Với phần trăm: tính theo cơ sở đã được duyệt, áp làm tròn và cap đúng thứ tự đã xác nhận. Không tự chọn thứ tự nếu đặc tả chưa đủ.
- Nếu phần lẻ xuất hiện và quy tắc làm tròn chưa được xác nhận, kết quả tiền cần làm rõ; không mặc định cắt phần lẻ. Ví dụ số học nguyên không cần làm tròn vẫn đánh giá được trong phạm vi đó.
- Ràng buộc `0 <= reward <= approved_cap` chỉ áp dụng nếu cap thật sự được duyệt. Quy tắc `reward <= order_value` cũng cần định nghĩa theo loại ưu đãi; không áp sang cashback/gift mọi trường hợp.
- Dùng thời gian timezone-aware. Chuẩn hóa cửa sổ theo mốc nửa mở `[start, end)` sau khi người duyệt xác nhận cách hiểu ngày cuối. Không mặc định “đến hết ngày” thành 00:00 đầu ngày đó.
- Thiếu lịch sử người dùng, tồn mã hoặc danh mục thì giữ unknown. Sandbox chỉ dùng thuộc tính mock; không xác minh người thật đủ điều kiện.

## Kết quả và giới hạn

Tách hai loại trạng thái:

| Lớp | Giá trị đề xuất | Ý nghĩa |
|---|---|---|
| Đánh giá một giao dịch | `eligible`, `ineligible`, `indeterminate`, `unsupported` | Có thể quyết định hay còn thiếu gì |
| Báo cáo so cấu hình | `mismatch_found`, `no_mismatch_found_in_scope`, `inconclusive`, `blocked` | Có phản ví dụ; hoàn tất miền so được và chưa thấy; đã chạy nhưng chưa đủ kết luận; hoặc chưa đủ điều kiện chạy |

Khi một điều kiện bắt buộc đã biết là false, giao dịch có thể ineligible dù trường khác unknown, nhưng báo cáo vẫn liệt kê điều chưa biết. Muốn kết luận eligible phải giải quyết tất cả điều kiện bắt buộc. `unsupported` là cơ chế engine chưa có, khác dữ liệu đầu vào thiếu. Không hiển thị “an toàn 100%” hoặc “sẵn sàng production” từ một lượt chạy sandbox.

Nếu không có witness nhưng ca bắt buộc không so được hoặc run chưa hoàn tất, dùng `inconclusive`; không đổi unknown thành pass. Missing probes cố ý nằm ở nhóm diagnostics công bố trước lượt chạy. Field nguồn thiết yếu chưa rõ thì chặn approval hoặc thu hẹp phạm vi bằng giả định được người dùng ghi nhận; không bỏ dependency thật vào diagnostics để tránh ảnh hưởng kết luận.

## Sinh ca và tìm phản ví dụ

Ưu tiên ba bước để giữ thời gian thực thi có giới hạn:

1. **Ca biên xác định:** `T-1, T, T+1` cho ngưỡng; quanh điểm chạm cap, mốc bắt đầu/kết thúc và lượt dùng cuối. Với `rate_bps > 0`, điểm chạm cap suy từ miền số nguyên, kiểm tra thêm làm tròn.
2. **Tổ hợp chọn lọc:** thay từng điều kiện trong khi giữ các điều kiện còn lại đủ; bổ sung cặp điều kiện dễ tương tác như nguồn tiền × đối tượng, ngưỡng × cap. Không gọi pairwise là bao phủ mọi tương tác.
3. **Property-based testing và thu gọn:** tìm ca làm hai kết quả khác nhau, giảm các field/số tiền/bước không cần để còn phản ví dụ dễ hiểu. Lưu input và seed để tái hiện. [Hypothesis](https://hypothesis.readthedocs.io/en/latest/stateful.html) có hỗ trợ kiểm tra chuỗi hành động; [tài liệu replay](https://hypothesis.readthedocs.io/en/latest/tutorial/replaying-failures.html) mô tả lưu và phát lại ca lỗi.

Các tính chất hợp lệ phải gắn với miền: tăng số tiền không làm giảm reward chỉ đúng khi giữ nguyên nhánh/điều kiện và không có các cơ chế khác; chuyển sang nguồn tiền không được phép phải mất ưu đãi nếu điều kiện nguồn tiền áp dụng. Đừng kiểm tra một property doanh nghiệp chưa chấp nhận rồi gọi đó là lỗi.

Giới hạn số ca/thời gian mỗi run. Báo rõ miền, seed và lý do dừng. Trên miền hữu hạn, có thể kiểm tra hết tập đã định nghĩa; đó không phải chứng minh cho đầu vào vô hạn hoặc cả hệ thống MoMo.

## Nâng cấp có điều kiện

**SMT/Z3:** khi DSL ổn, có thể mã hóa `reference(x) != candidate(x)` cùng ràng buộc miền để tìm witness. [Z3](https://microsoft.github.io/z3guide/docs/logic/intro/) kiểm tra tính thỏa được của công thức logic. Chỉ nhận đây là kết quả trên bản mã hóa; `unsat` không chứng minh model đã hiểu đúng tiếng Việt. Giữ phương án tìm ca biên/Hypothesis làm nền, solver timeout/unknown phải được trình bày đúng. Hoãn nếu mã hóa rounding/state làm vượt thời gian.

**Chuỗi tuần tự:** sau engine đơn giao dịch, kiểm tra `redeem → redeem` cùng participant mock, thay tài khoản mock không tự đổi danh tính, và reset theo quy tắc đã duyệt. MVP không xử lý hoàn/hủy và race condition production. Không gọi kiểm thử counter đầu vào là đã kiểm tra toàn bộ lịch sử sử dụng.

**Ngân sách kịch bản:** chỉ thêm replay tuần tự khi có ngân sách và quy tắc xử lý vượt ngân sách do người dùng xác nhận. Không suy cơ chế từ số lượng mã của một bài quảng bá hoặc sao chép hành vi hãng khác sang MoMo.

## Tác động tiền và báo cáo

Với cùng kịch bản có đáp án đủ điều kiện, tính `delta = candidate_reward - reference_reward`. Báo `over = sum(max(delta, 0))` và `under = sum(max(-delta, 0))` riêng; không triệt tiêu hai chiều. Tách số ca sai eligibility với số ca sai amount. Loại ca unknown khỏi tổng tiền so sánh và hiển thị số ca bị loại.

Nếu nhiều giao dịch cùng participant, hai engine chạy trên hai state độc lập nhưng cùng trạng thái ban đầu và cùng thứ tự sự kiện. Không lấy counter thay đổi của một nhánh cấp cho nhánh còn lại. Tổng tiền là **chênh lệch trong tập kịch bản**, không phải dự báo tổn thất, ngân sách tiết kiệm hay causal uplift.

Báo cáo cần đủ để người khác chạy lại: bản nguồn/metadata được phép giữ, reference đã duyệt, cấu hình, dữ liệu mock, ca phản ví dụ, trace code, seed và phiên bản engine/model/prompt. AI chỉ diễn giải từ kết quả engine; con số render trực tiếp từ dữ liệu tính toán.

## Triển khai gọn và chi phí

Một backend Python và UI theo stack quen; code engine tách module để dùng cả web và evaluator. Modal CPU có thể phục vụ HTTP app theo [tài liệu chính thức](https://modal.com/docs/guide/webhooks). Lưu bền dữ liệu cần thiết và báo cáo; giới hạn run/job, tránh phụ thuộc RAM của container hoặc laptop.

Đề xuất tối đa hai lần gọi model cho một luồng thường: trích điều kiện, rồi giải thích theo yêu cầu; một lần sửa lỗi schema có giới hạn và tính vào quota. Ca thử, phép tính, diff và export chạy CPU. Cache theo hash nguồn/model/prompt; chạy lại engine khi sửa cấu hình không cần gọi LLM lại. RAG chỉ thêm khi cần truy nhiều tài liệu; không đưa đáp án đánh giá vào retrieval.

Tài liệu nhập không được tự cấp quyền gọi API, fetch URL hoặc chạy code. MVP nhận paste/upload từ người dùng; nếu thêm fetch URL sau này phải giới hạn host/kích thước và không theo URL do model tự tạo. Các ràng buộc này giữ pipeline phù hợp ngân sách, quyền dữ liệu và mục tiêu kiểm chứng.
