"""One-time wording and shell refinement; business data and services are untouched."""
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
for name in ('sales-consult.html','sales-care.html','sales-data.html','sales-access.html'):
    path=ROOT/'app/static'/name
    text=path.read_text(encoding='utf-8')
    text=text.replace('· Sales Lab','· Momo').replace('<a href="/">Sales Lab</a>','<a href="/sales-consult#today-desk" class="brand" aria-label="Momo · Bàn làm việc"><span class="brand-mark" aria-hidden="true">m</span>Momo</a>')
    text=text.replace('Hiểu nhu cầu, chọn hàng, tính đúng tổng','Bán hàng')
    text=text.replace('Giữ ngữ cảnh, giao đúng việc tiếp theo','Chăm sóc khách hàng')
    text=text.replace('Một cửa hàng, xuyên suốt công việc','Dữ liệu cửa hàng')
    text=text.replace('Đúng người, đúng quyền thao tác','Thành viên và quyền truy cập')
    text=text.replace('Chọn workspace đã lưu hoặc tạo demo riêng để bắt đầu.','Chọn cửa hàng để xem công việc cần xử lý.')
    text=text.replace('BÁN HÀNG · TƯ VẤN CÓ CĂN CỨ','KHÔNG GIAN LÀM VIỆC').replace('BẮT ĐẦU TỪ DỮ LIỆU CÓ NGUỒN','QUẢN LÝ CỬA HÀNG')
    text=text.replace('<details><summary>Dữ liệu cũ và góc thử</summary>','<details class="workspace-tools"><summary>Công cụ nhập và chuyển dữ liệu</summary>')
    text=text.replace('<label>Cách phân tích<select id="consult-mode"><option value="rules">Quy tắc có kiểm tra</option><option value="ai">AI đề xuất · kiểm bằng chứng, dùng quy tắc khi lỗi</option>','<label>Xử lý nhu cầu<select id="consult-mode"><option value="rules">Tiêu chuẩn</option><option value="ai">Hỗ trợ bởi AI</option>')
    text=text.replace('Ví dụ: Mình cần sạc cho thiết bị mẫu C, đã có cáp C-C, tối đa 350k cả ship.','Nhập nội dung trao đổi với khách…')
    if name=='sales-data.html' and 'class="workspace-tools-link"' not in text:
        text=text.replace('</main>', '<p class="workspace-tools-link"><a href="/sales-data?tools=1">Công cụ nhập và chuyển dữ liệu</a></p></main>')
    path.write_text(text,encoding='utf-8')

p=ROOT/'app/static/sales-workspace.js';t=p.read_text(encoding='utf-8')
t=t.replace('  function navigation() {','  function navigation() {\n    document.body.classList.toggle("workspace-tools-enabled", new URLSearchParams(location.search).get("tools") === "1");')
p.write_text(t,encoding='utf-8')
p=ROOT/'app/static/sales-journey.js';t=p.read_text(encoding='utf-8').replace('Chọn workspace đã lưu hoặc tạo demo riêng. Cửa hàng đang dùng được giữ nguyên.','Chọn cửa hàng để xem công việc cần xử lý.')
p.write_text(t,encoding='utf-8')
print('Updated 4 product pages and shared navigation wording.')
