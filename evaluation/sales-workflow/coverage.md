# Coverage 36 ca Sales

**Hiện hành R4b · 29/11:** [thành viên/quyền và managed recovery](../../topic/sales-access-r4b.md), [255 Python +7 data, 150 DOM/HTTP](../results/sales-access-r4b/checks.json). Bổ sung 16 Python/8 DOM về role, actor binding, thu hồi/rotate/expiry/replay và owner recovery; 14+17 checkpoint recovery, restart/replay/S6 qua. Không đổi expected/status/review gốc: **30 full/2 partial/4 F10 chưa làm/0 reviewed**. Tên được owner cấp trong test không là reviewer thật hoặc SSO/host acceptance.

**Hiện hành R4a · 29/11:** [HTTP/quota/recovery local](../../topic/sales-ops-r4.md), [239 Python +7 data, 142 DOM/HTTP](../results/sales-ops-r4/checks.json), [drill phục hồi](../results/sales-ops-r4/recovery-drill.json). Bổ sung 18 Python/5 DOM cho hạn mức bền, body/timeout, giữ form/key và phục hồi quyền/snapshot/receipt/quota; S6 12/12 ca/49 assertion và replay/restart qua. Không đổi expected/status/review gốc, giữ **30 full/2 partial/4 F10 chưa làm/0 reviewed**; không nhận local recovery là nghiệm thu host/SF36.

**Hiện hành R3 · 29/11:** [giao diện người bán và giới hạn visual](../../topic/sales-ux-r3.md), [221 Python +7 data, 137 DOM/HTTP](../results/sales-ux-r3/checks.json). 10 DOM/HTTP mới kiểm giữ ca/form xuyên trang, tách module, điều kiện voucher có chọn, cờ bổ sung unknown, Escape/focus và khách chưa có ca. Restart/replay/S6 12/12/49 assertion qua; coverage gốc giữ **30 full/2 partial/4 F10 chưa làm/0 reviewed**. Chưa visual browser, model/người dùng/online acceptance; không nâng SF12/SF36 hoặc số reviewed.

**Hiện hành R2 · 29/11:** [dữ liệu cửa hàng](../../topic/sales-data-r2.md), [221 Python +7 data, 127 DOM/HTTP](../results/sales-data-r2/checks.json). Bổ sung 12 test Python/10 DOM cho create/import/edit/review/retry/nguồn, dùng chung khách/quote/care và giữ snapshot khi đổi dữ liệu. S6 12/12 ca/49 assertion; input/expected/status/review của 36 ca gốc giữ nguyên: **30 full/2 partial/4 F10 chưa làm/0 reviewed**. Dữ liệu/nhân viên giả lập origin shop trong test không là review thật.

**Hiện hành sau R1/ngôn ngữ 28/11:** [kế hoạch R1–R5](../../topic/sales-development-plan-2026-11-28.md), [209 Python +7 data, 117 DOM/HTTP](../results/sales-language-r1/checks.json). Bổ sung 11 test Python và 6 DOM cho giá tham khảo khác ngân sách, phủ định/mơ hồ/nguồn, quote bị chặn, khôi phục hồ sơ cũ và replay. S6 vẫn 12/12 ca, 49/49 assertion; không đổi input/expected/status/review của 36 ca gốc: **30 full/2 partial/4 F10 chưa làm/0 reviewed**. Không nhận R1 là model thật, visual QA hay nghiệm thu người dùng. Các số phía dưới là lịch sử.

Hiện hành 28/11, [freshness.1/audit 7 mốc](../../topic/sales-progress-audit-2026-11-28.md): **198 Python +7 data, 111 DOM/HTTP**, [report](../results/sales-freshness/report.json), [7 UI cases mới](../results/sales-freshness/dom/freshness-dom.json). Thêm evidence SF03/SF04/SF05/SF06/SF23/SF24/SF36 cho tin đã lưu chưa derive, quote cũ bị chặn và phục hồi; [36 input/expected/status/review gốc giữ nguyên](../results/sales-freshness/coverage-preservation.json). **Không tăng số ca đạt:** 30 full/2 partial/4 F10 chưa làm/0 reviewed; SF12/SF36 còn partial. Model thật/browser/người ngoài/online vẫn chờ. Các khối dưới đây là snapshot nghiệm thu trước sửa.

S6: [per-case execution/test IDs](../results/sales-s6/coverage-execution.json), [report](../results/sales-s6/report.json). 32 implemented cases: 30 full technical + 2 partial; 4 F10 P1 deferred, 0/36 reviewed. 188 Python + 7 data, 104 DOM/HTTP; original inputs/expected/review/status preserved. [Scope and limitations](../../topic/sales-s6-evaluation.md).

S5 UX: [104 DOM/HTTP + 183 Python/7 data](../results/sales-workflow/s5-checks.json), [journey](../results/sales-workflow/s5-regression/s5-journey-dom.json). State/retry/reload/handoff technical checks added; coverage statuses and original inputs/expected/review fields unchanged. Visual/model/reviewer/holdout/public host remain open.

**30/36 đạt kỹ thuật synthetic, 2 một phần, 4 chưa triển khai; 0/36 nghiệm thu reviewed.**

S4 thêm 6 ca care P0 (SF25–SF30) và gap review cơ bản SF35. [Evidence S4](../results/sales-workflow/s4-checks.json), [UI/HTTP](../results/sales-workflow/s4-care-dom.json), [restart](../results/sales-workflow/s4-http-restart.json). Expected/input gốc giữ ở [coverage.json](coverage.json).

| Ca | Nội dung | Mốc thiết kế | Ưu tiên | Trạng thái |
|---|---|---|---|---|
| SF01 | Tin đầu thiếu model | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF02 | Đã có budget không hỏi lại | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF03 | Khách sửa model | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF04 | Budget cả ship | S2/S3 | P0 | Đạt kỹ thuật, chờ review |
| SF05 | Fact giả trong draft AI | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF06 | Khách chỉ xem và muốn dừng | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF07 | Hard constraint fail | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF08 | Compatibility unknown | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF09 | Đã có cáp | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF10 | Hết hàng | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF11 | Unknown stock | S2 | P0 | Đạt kỹ thuật, chờ review |
| SF12 | Không có lựa chọn | S2 | P0 | Một phần, chờ mốc sau |
| SF13 | Fixed threshold | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF14 | Percentage cap và rounding | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF15 | Ship unknown | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF16 | Missing voucher predicate | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF17 | Thuế đã gồm được xác nhận | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF18 | Thêm hàng đạt voucher nhưng tổng tăng | S3 | P1 | Đạt kỹ thuật, chờ review |
| SF19 | Giá đổi | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF20 | Tồn đổi | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF21 | Coupon/policy hết hiệu lực | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF22 | Quote hết hạn | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF23 | Double confirm cùng key | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF24 | Key payload khác và cạnh tranh version | S3 | P0 | Đạt kỹ thuật, chờ review |
| SF25 | Mã đơn sai | S4 | P0 | Đạt kỹ thuật, chờ review |
| SF26 | Truy cập chéo khách/workspace | S4 | P0 | Đạt kỹ thuật, chờ review |
| SF27 | Không có carrier event | S4 | P0 | Đạt kỹ thuật, chờ review |
| SF28 | Policy lúc mua khác hiện tại | S4 | P0 | Đạt kỹ thuật, chờ review |
| SF29 | Yêu cầu hoàn cần người xử lý | S4 | P0 | Đạt kỹ thuật, chờ review |
| SF30 | Reopen giữ context | S4 | P0 | Đạt kỹ thuật, chờ review |
| SF31 | Yêu cầu khách chưa là lời shop hứa | S4 | P1 | Chưa triển khai 0.2 |
| SF32 | Draft chưa gửi | S4 | P1 | Chưa triển khai 0.2 |
| SF33 | Due mơ hồ và timezone | S4 | P1 | Chưa triển khai 0.2 |
| SF34 | Task nội bộ khác quyền liên hệ | S4 | P1 | Chưa triển khai 0.2 |
| SF35 | Gap cần duyệt | S5 | P1 | Đạt kỹ thuật, chờ review |
| SF36 | Provider timeout/quota giữ draft | S6 | P0 | Một phần, chờ mốc sau |

P0: 28/30 đạt kỹ thuật; 2 partial SF12/SF36 còn giữ gap gốc/S6. P1: 2/6 đạt kỹ thuật (F07 hữu hạn và SF35 gap cơ bản); 4 ca F10 SF31–SF34 chưa triển khai, không tính pass.

S4 bắt buộc: đúng quyền workspace/customer/order, mã sai/missing, lịch sử synthetic khác draft, manual khác provider event, policy lúc mua khác hiện tại, handoff đủ nguồn/unknown/owner/next action, resolve có xác nhận và reopen giữ lịch sử. Replay/concurrency/rollback/reload và restart thật được kiểm.

Phần thêm thực sự: task nội bộ thủ công có owner/hạn Asia/Saigon; gap scoped theo case có observations/field/source/owner, proposed → reviewed → published ghi chú trong workspace. Không trích lời hứa, không suy giờ từ “chiều mai”, chưa nối gap vào shared retrieval hoặc tự đổi policy/catalog.

45 review task gốc vẫn pending; 0 human approved, thiếu holdout mới. Model thật, visual browser, reviewer và public host còn mở. Không dùng số test kỹ thuật thay review/36 ca.
