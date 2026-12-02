"""Prepare a disposable in-repository submission folder; no upload or external publication."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from html import escape
import json,os,re,shutil,sys,zipfile
from pathlib import Path
import pymupdf
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from scripts.demo_product_film import ROOT,RUN,OUT as MEDIA
from scripts import build_sales_submission as pdf

OUT=ROOT/'output/ban-nop-2026-12-01'
FILES=OUT/'nop-bai'
EXTRA=OUT/'phu-luc'
VERSION='sales-0.3.0-ai-a1.5-cloud.1'
DOC_DATE='02/12/2026'
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def write(p,s):p.write_text(s.strip()+'\n',encoding='utf-8')


def documents():
    for folder in (OUT,FILES,EXTRA,RUN/'pdf-render'):folder.mkdir(parents=True,exist_ok=True)
    config=OUT/'submission-config.json'
    if not config.exists():dump(config,{'public_url':None,'demo_account':None,'team_registration_verified':False,'rights_verified_by_team':False,'external_access_verified':False,'submitted':False})
    current=read(config)
    for key,value in {'team_code':'TD26-YPAQAT','video_drive_file_url':None,'video_drive_permission':None,'video_drive_file_verified':False}.items():current.setdefault(key,value)
    dump(config,current)
    pdf.fonts();pdf.INK=HexColor('#253140');pdf.PINK=HexColor('#99145c');pdf.MUTED=HexColor('#667181')
    c=canvas.Canvas(str(FILES/'01-huong-dan.pdf'),pagesize=(595.2756,841.8898),invariant=1);c.setTitle('Trợ lý bán hàng - Hướng dẫn sử dụng')
    y=pdf.text(c,'Trợ lý bán hàng',40,802,515,size=28,bold=True,color=pdf.INK)
    y=pdf.text(c,'Công cụ làm việc cho cửa hàng bán lẻ nhỏ',40,y-8,515,size=13,color=pdf.MUTED)
    access=current['public_url'] or 'Chưa có URL công khai. Bản hiện tại chạy tại máy của đội.'
    account=current.get('demo_account') or 'Chưa có tài khoản dùng thử cho BGK.'
    sections=[('Truy cập',access+'\n'+account),
      ('1. Xem dữ liệu cửa hàng','Cửa hàng dùng thử đã có sản phẩm, giá, tồn, khách và chính sách hư cấu. Mở Dữ liệu để xem nguồn, phiên bản và trạng thái duyệt; có thể nhập hoặc sửa dữ liệu trong cửa hàng riêng.'),
      ('2. Tư vấn theo nhu cầu','Mở Bán hàng, chọn khách và hội thoại. Ghi câu khách, lời nhân viên đã xác nhận hoặc nháp chưa gửi đúng vai trò. Hệ thống giữ câu nguồn, hỏi phần thiếu và đối chiếu lựa chọn với dữ kiện.'),
      ('3. Kiểm tra nháp AI','Qwen3-4B tóm tắt và soạn nháp để người bán duyệt. Bản online xử lý AI tại Space của đội; video dùng Ollama local. Đọc nguồn và điều kiện, làm mới khi hồ sơ đổi. Nháp chưa tự gửi tới khách.'),
      ('4. Báo giá và đơn nháp','Chọn hàng, số lượng, vùng giao và ưu đãi. Xem từng khoản và điều kiện áp dụng. Trước khi xác nhận, máy chủ kiểm lại giá, tồn, phiên bản và hiệu lực. Giá đổi cần xem bản mới. Gửi lại cùng thao tác trả cùng đơn nháp.'),
      ('5. Chăm sóc và bàn giao','Mở Chăm sóc để đọc yêu cầu, điều shop đã xác nhận và phần chưa rõ. Giao người phụ trách, ghi bước tiếp theo, hẹn việc nội bộ và theo dõi lịch sử xử lý. Bàn Hôm nay gom việc cần tiếp tục.'),
      ('Lưu ý khi dùng thử','Host có thể ngủ và AI có hạn mức miễn phí; chờ khởi động hoặc dùng quy tắc khi AI chưa sẵn sàng. Dữ liệu hư cấu, đơn chưa giữ tồn/thanh toán. Chưa nối gửi tin, vận chuyển, hoàn tiền hoặc tự trích lời hứa. Chưa nghiệm thu với người bán thật.')]
    for title,body in sections:
        y=pdf.text(c,title,40,y-18,515,size=11.5,bold=True,color=pdf.PINK)
        top=y-5
        y=pdf.text(c,body,40,top,515,size=10.2,leading=14)
        if title=='Truy cập' and current['public_url']:c.linkURL(current['public_url']+'/sales-access',(40,top-14,555,top),relative=0,thickness=0)
    pdf.text(c,DOC_DATE+' - '+VERSION+' - Đội dreamer · TD26-YPAQAT',40,35,515,size=8,color=pdf.MUTED,minimum=15)
    c.save()
    slides=[
      ('Trợ lý bán hàng','Giữ đầy đủ ngữ cảnh\ntrong công việc của shop nhỏ',[]),
      ('Nhu cầu rải rác làm khó việc xử lý','Giả thuyết thiết kế cần tiếp tục đo với người bán thật',[
        ('Thông tin thay đổi giữa các lượt','Khách bổ sung thiết bị, sửa ngân sách hoặc đổi cách nhận hàng. Người bán cần biết câu nào là thông tin mới nhất.'),
        ('Báo giá cần nhiều căn cứ','Giá hàng, tồn, phí và điều kiện ưu đãi có thể đổi trước lúc xác nhận.'),
        ('Bàn giao dễ mất ngữ cảnh','Người nhận việc cần phân biệt yêu cầu khách, lời shop đã xác nhận và nháp chưa gửi.')]),
      ('Một hồ sơ xuyên suốt công việc','Người bán kiểm tra và quyết định từng bước',[
        ('Hội thoại và nhu cầu','Ghi lời nói đúng vai trò, giữ nguồn và hỏi phần còn thiếu.'),
        ('Lựa chọn và báo giá','Đối chiếu khả năng đáp ứng, tách từng khoản tiền, kiểm lại khi dữ liệu đổi.'),
        ('Đơn nháp và chăm sóc','Lưu đơn nháp, giao người phụ trách và tiếp tục từ đúng ngữ cảnh.')]),
      ('AI hỗ trợ hiểu câu và soạn nháp','Qwen3-4B · online qua ZeroGPU, bản video chạy Ollama local',[
        ('Đầu vào có phạm vi','AI đọc tin đã ghi và dữ kiện liên quan có nguồn. Nhãn kỳ vọng đánh giá nằm ngoài luồng chạy.'),
        ('Đầu ra cần kiểm tra','Kiểm schema, giá trị và bằng chứng. Code tính tiền và kiểm phiên bản trước xác nhận.'),
        ('Giới hạn đã biết','Diễn giải tự do từng nhầm trạng thái policy tương lai và nguồn dài. Chưa tự xét quyền lợi đổi trả hoặc bảo hành.')]),
      ('Báo giá giữ phiên bản và điều kiện','Ví dụ hư cấu đã lưu: 320.000đ đổi thành 330.000đ',[
        ('Xem từng khoản','Tiền hàng, giao, giảm giá và phí khác được trình bày riêng. Khoản chưa rõ giữ trạng thái chưa xác định.'),
        ('Kiểm lại trước xác nhận','Giá hoặc tồn đổi dẫn tới bản mới để người bán xem lại. Hết hàng hoặc thiếu điều kiện có thể chặn đơn.'),
        ('Chống tạo trùng','Cùng mã thao tác trả cùng kết quả. Đơn vẫn là bản nháp, chưa giữ tồn hay thanh toán.')]),
      ('Dữ liệu và quyền nằm trong workflow','FastAPI, SQLite và giao diện HTML/CSS/JavaScript',[
        ('Dữ liệu có nguồn','Mỗi bản ghi giữ phiên bản, nguồn và trạng thái duyệt. Sửa dữ liệu cần đối chiếu lại.'),
        ('Năm vai trò','Chủ cửa hàng, quản lý dữ liệu, người duyệt, nhân viên và chỉ xem. Máy chủ kiểm quyền ghi.'),
        ('Bàn giao có lịch sử','Case giữ người phụ trách, bước tiếp theo và việc nội bộ. Chưa có F10 tự trích lời hứa.')]),
      ('Kiểm chứng trên bộ ca hữu hạn','Bằng chứng kỹ thuật và video chưa thay thế nghiệm thu người dùng',[
        ('Bộ dữ liệu trình diễn','59 lối mở trên 52 workspace hư cấu, gồm vai trò và nhiều lối mở trên cùng hồ sơ.'),
        ('Hồi quy giao diện hiện tại','7 bộ DOM/HTTP liên quan đều qua trên DB tạm. Video bản dài có ma trận kiểm riêng.'),
        ('Coverage giữ đúng phạm vi','30 full kỹ thuật, 2 partial, 4 F10 chưa triển khai, 0 dòng được người thật nghiệm thu. Chưa đo ROI hoặc tăng doanh số.')]),
      ('Dùng thử bản online','Đội dreamer · TD26-YPAQAT',[
        ('Sản phẩm đã lên mạng','momo-contest-production.up.railway.app · Railway Free giữ web và SQLite trên volume riêng, AI 4B chạy tại Space ZeroGPU của đội.'),
        ('Truy cập và vận hành','Hướng dẫn A4 có mã cửa hàng và khóa BGK cho dữ liệu hư cấu. Host có thể ngủ; AI có hạn mức. Có quy tắc khi AI chưa sẵn sàng.'),
        ('Phần cần tiếp tục đo','Chưa nghiệm thu với người bán thật, chưa đo ROI hoặc tăng doanh số. Chưa có gửi tin, giữ tồn, thanh toán hay hoàn tiền thật.')])]
    c=canvas.Canvas(str(FILES/'02-mo-ta-san-pham.pdf'),pagesize=(960,540),invariant=1);c.setTitle('Trợ lý bán hàng - Mô tả sản phẩm')
    for i,(title,subtitle,items) in enumerate(slides):
        c.setFillColor(HexColor('#f5f6f8'));c.rect(0,0,960,540,fill=1,stroke=0)
        if i==0:
            c.setFillColor(pdf.PINK);c.rect(0,0,18,540,fill=1,stroke=0)
            pdf.text(c,title,54,450,390,size=42,bold=True,leading=50)
            pdf.text(c,subtitle,54,320,390,size=25,leading=34)
            team=current.get('team_name','dreamer')
            pdf.text(c,'Đội '+team+'\nMã đội '+current['team_code']+'\nMoMo Tech Contest 2026\nChủ đề Trợ lý AI · '+DOC_DATE,54,170,390,size=15,leading=23,color=pdf.MUTED)
            photo=RUN/'frames/01-ai_natural-0.jpg'
            if photo.exists():c.drawImage(str(photo),480,0,width=480,height=540,preserveAspectRatio=True,anchor='c',mask='auto')
        else:
            pdf.text(c,title,48,490,864,size=31,bold=True)
            pdf.text(c,subtitle,48,439,864,size=17,color=pdf.MUTED)
            y=378
            for label,body in items:
                pdf.text(c,label,48,y,235,size=19,bold=True,color=pdf.INK)
                end=pdf.text(c,body,315,y,595,size=18,leading=25)
                y=min(y-95,end-25)
            pdf.text(c,'Nguồn: mã nguồn, kiểm thử và bản online; cập nhật '+DOC_DATE+'. Dữ liệu minh họa hư cấu.',48,40,830,size=9,color=pdf.MUTED,minimum=15)
            c.setFont('SalesBody',9);c.drawRightString(912,21,str(i+1)+'/8')
        c.showPage()
    c.save()
    renders=[]
    for filename in ('01-huong-dan.pdf','02-mo-ta-san-pham.pdf'):
        doc=pymupdf.open(FILES/filename)
        assert len(doc)==(1 if filename.startswith('01') else 8)
        for i,page in enumerate(doc):
            assert page.get_text().strip()
            dest=RUN/'pdf-render'/f'{filename[:-4]}-{i+1:02}.png';page.get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(dest);renders.append(str(dest))
    dump(RUN/'pdf-render/index.json',renders)
    write(OUT/'README.md',README)
    write(EXTRA/'KHAI-BAO.md',DISCLOSURES)
    write(OUT/'DON-DEP.md',CLEANUP)
    dump(EXTRA/'yeu-cau-dinh-dang.json',{'checked_date':'2026-12-01','exam_url':'https://techday.momo.vn/content/exam.json','exam_sha256':sha256((RUN/'official-exam.json').read_bytes()).hexdigest(),'rules_url':'https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf','additional_evidence':'Submission instructions screenshot supplied by user in chat','guide':{'format':'PDF','max_pages':1,'paper':'A4','max_bytes':1000000,'upload_to':'form','requires_public_product_url':True,'requires_demo_account':True},'description':{'format':'PDF','max_pages':10,'max_bytes':10000000,'upload_to':'form'},'video':{'format':'MP4','max_seconds':180,'running_product_required':True,'upload_to':'team Google Drive','sharing':'anyone_with_link_viewer','submit_file_link_not_folder':True},'source':{'format':'ZIP','max_bytes':100000000,'readme_required':True,'upload_to':'form'},'summary_authored_for_bundle':True})
    if (RUN/'regression-checks.json').exists():shutil.copy2(RUN/'regression-checks.json',EXTRA/'kiem-tra-giao-dien.json')
    if (RUN/'fresh-ai.json').exists():shutil.copy2(RUN/'fresh-ai.json',EXTRA/'ai-local.json')
    dump(OUT/'manifest.json',{'version':VERSION,'prepared_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),'status':'PREPARED_INCOMPLETE','submitted':False,'public_url':current['public_url'],'video_complete':False,'guide_pages':1,'slide_pages':8,'open_gates':['Video final and media audit pending','Public HTTPS URL and external product access','Team registration, rights, identity and operating owner','Seller acceptance and external operations review']})
    print(json.dumps({'folder':str(OUT),'guide_pages':1,'slide_pages':8,'pdf_renders':len(renders)}))


README='''
# Bản chuẩn bị nộp - Trợ lý bán hàng

02/12/2026. Đội dreamer · TD26-YPAQAT. Sản phẩm: https://momo-contest-production.up.railway.app. Gói chưa có biên nhận nộp Form; trạng thái kiểm và hash nằm trong `manifest.json`, `delivery-checks.json` và `package-receipt.json`.

## Tệp dùng để nộp

- `nop-bai/01-huong-dan.pdf`: hướng dẫn 1 trang A4, dưới 1 MB, có URL HTTPS và mã/khóa cửa hàng hư cấu dành BGK. Tải PDF lên Form.
- `nop-bai/02-mo-ta-san-pham.pdf`: mô tả sản phẩm 8 trang, tối đa 10 trang / 10 MB, tải lên Form.
- `nop-bai/03-video-gioi-thieu.mp4`: video 02:56, không âm thanh, phụ đề Việt gắn trực tiếp. Tải tệp này lên Google Drive của đội, đặt “Bất kỳ ai có đường liên kết - Người xem”, rồi dán link tệp video vào Form. Không dán link thư mục, link localhost hoặc link bản dài.
- `nop-bai/04-ma-nguon.zip`: mã nguồn hiện tại, hướng dẫn chạy, dependency lock và khai báo. Tối đa 100 MB, tải tệp ZIP nguồn này lên Form.

`Momo-ban-nop.zip` là gói vận chuyển toàn bộ hồ sơ, gồm cả phụ lục; không dùng thay cho `04-ma-nguon.zip` ở trường nộp mã nguồn. Bảng kích thước và cách nộp từng tệp nằm ở `NOP-BAI.md`.

`phu-luc/` giữ bản dài đủ các lối mở, phụ đề rời, mục lục thời gian và bằng chứng kiểm. Video dài dùng để đối chiếu, không thay video giới thiệu giới hạn 3 phút.

## Sản phẩm và AI

Người dùng là nhân viên và chủ shop bán lẻ nhỏ. Luồng chính: ghi hội thoại, giữ nhu cầu có nguồn, đối chiếu lựa chọn, tính báo giá, kiểm lại và lưu đơn nháp, chăm sóc hoặc bàn giao. Bản online dùng Railway Free cho web/SQLite và Qwen3-4B trên Space ZeroGPU của đội; bản video dùng GGUF qua Ollama local. Hai fingerprint được ghi riêng. Code tính tiền, kiểm dữ kiện, phiên bản và quyền ghi.

Dữ liệu trình diễn hư cấu. Task chăm sóc được tạo thủ công. Chưa có gửi tin, giữ tồn, thanh toán, hoàn tiền hoặc vận chuyển thật. Nguồn chính sách và diễn giải AI cần người bán đối chiếu. Coverage 30 full kỹ thuật / 2 partial / 4 F10 chưa làm / 0 reviewed thật được giữ nguyên.

## Vận hành và nộp bài

URL HTTPS và một nháp AI mới đã kiểm ngoài host; dữ liệu, quyền và nháp AI giữ nguyên qua restart/redeploy. Guide có khóa dành riêng cho cửa hàng BGK hư cấu. Host có thể ngủ và AI có hạn mức miễn phí; dùng quy tắc khi AI chưa sẵn sàng. Chưa kiểm restore trên host thật hoặc nghiệm thu với người bán thật.

Video trên Drive đã được tải không đăng nhập và đối chiếu khớp byte với MP4 đã duyệt. Link tệp nằm trong `submission-config.json` và `NOP-BAI.md`. Không cần tải thêm bản trùng. Ba tệp PDF/PDF/ZIP vẫn phải gắn đúng các trường Form, sau đó mới gửi và lưu biên nhận. Tài khoản Google đã đối chiếu với email BTC là `thanhdataivn@gmail.com`.

Đội tự chịu trách nhiệm về danh tính/tư cách, quyền tài sản và người vận hành. Nguồn đối chiếu yêu cầu ngày 01/12/2026: https://techday.momo.vn/content/exam.json và https://techday.momo.vn/assets/docs/the-le-cuoc-thi.pdf. Hạn nộp: 03/12/2026 23:59:59 GMT+7. Giữ nguyên bài, video và sản phẩm đến hết 11/12/2026 sau hạn nộp; chỉ đánh dấu đã nộp khi có biên nhận Form.

Thư mục này là đầu ra độc lập có thể xóa sau khi đã lưu bản nộp. Xem `DON-DEP.md`.
'''

SOURCE_README='''
# Trợ lý bán hàng - mã nguồn

Bản cập nhật 02/12/2026 trên nền sales-0.3.0-ai-a1.5. Python 3.11, FastAPI, Pydantic, SQLite, HTML/CSS/JavaScript. Sản phẩm online: https://momo-contest-production.up.railway.app. Web dùng Railway Free; AI dùng Qwen3-4B tại Space ZeroGPU của đội. Bản local vẫn hỗ trợ Ollama/GGUF. Chưa có biên nhận nộp Form.

## Chạy tại máy

Trong PowerShell tại thư mục đã giải nén:

```powershell
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.lock
$env:PROMOTION_DB = '.runtime/submission.sqlite3'
.venv/Scripts/python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Mở http://127.0.0.1:8000/sales-data để tạo cửa hàng, nhập nguồn dữ liệu và khách. Sau đó mở Bán hàng. Công cụ nhập/chuyển dữ liệu nằm ở `/sales-data?tools=1`; thư viện dữ liệu mẫu ở `/sales-consult?tools=1`. Chế độ thường ẩn các công cụ thử nghiệm.

## Bật AI local

Cài Ollama từ https://ollama.com và tải `qwen3:4b`. Kiểm model thực tế bằng `ollama list` và `ollama show qwen3:4b`. Trong phiên chạy backend, đặt model và digest trước khi chạy Uvicorn:

```powershell
$env:PROMOTION_SALES_AI_MODEL = 'qwen3:4b'
$env:PROMOTION_SALES_AI_DIGEST = '359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
```

Digest trên là model đã kiểm tại máy đội; chỉ dùng khi khớp model đã tải. Backend kiểm digest, không tự coi model khác là cùng bản. Ollama chạy ở localhost:11434. AI cần thời gian và bộ nhớ riêng; cấu hình local này chưa chứng minh chạy được trên host online. Không cần paid API key cho luồng này.

## Triển khai từ GitHub

Đội chọn chỉ dùng miễn phí: đọc `deploy/cloud/FREE-DEPLOY.md`. `railway.json` dùng `Dockerfile.free` cho web 512 MB / 1 vCPU và SQLite trên volume `/state`; model 4B chạy tại Space ZeroGPU của đội. Khóa giữa web và AI đặt trong secret manager, không đưa vào mã nguồn. Hạn mức miễn phí và thời gian khởi động áp dụng; còn workflow bằng quy tắc khi AI chưa sẵn sàng. Model cloud BF16 và model video local GGUF có fingerprint riêng.

`Dockerfile.managed`, `fly.toml`, `render.yaml` và `deploy/railway.managed.json` giữ phương án một instance khoảng 8 GB / 4 vCPU để tham khảo, chưa được chọn khi chỉ dùng miễn phí. Bản VPS Compose nằm tại `deploy/cloud.compose.yaml`.

Image managed đã build và kiểm tại Docker máy đội: AI thật, quyền truy cập, restart/recreate giữ dữ liệu, workflow bán hàng và bàn giao. Xem `evaluation/results/cloud-container-2026-12-01.json`. Kiểm local này chưa xác minh HTTPS, tốc độ, durability hoặc vận hành của host bên ngoài.

## Luồng sử dụng và kiểm chứng

Ghi tin đúng vai trò, xem nhu cầu và câu nguồn, chọn hàng, tính phí/ưu đãi rồi kiểm lại trước xác nhận. Đơn chỉ là draft. Đọc/soạn nháp AI và duyệt nội dung trước khi copy. Chăm sóc giữ yêu cầu khách, lời shop, việc chưa rõ và người nhận.

`python -m unittest discover -s tests` chạy unit tests. DOM/HTTP tests dùng Node và jsdom theo `package-lock.json`; `scripts/check_product_delivery.py` tạo DB tạm cho 7 bộ liên quan. Video trình diễn 59 lối mở đã chuẩn bị, có lối mở cùng workspace và vai trò khác nhau, không phải mọi tình huống thực tế.

## Khai báo và phạm vi

Đọc `KHAI-BAO.md`, `THIRD_PARTY_NOTICES.md`, `third_party/` và các data card. Codex/ChatGPT hỗ trợ code, dữ liệu và tài liệu. Cả Ollama local và ZeroGPU cloud đã có preview thật, nhưng không đồng nhất fingerprint/độ chính xác. Dữ liệu synthetic do đội soạn, labels đánh giá nằm ngoài runtime/prompt. Chưa có dữ liệu shop thật trong gói, chưa kết nối API/giao dịch MoMo hoặc gửi tin thật. Font, model weights, môi trường cài đặt, DB, token và secret không nằm trong ZIP nguồn.

Gói có script dữ liệu và kiểm thử. Các script dựng media chỉ chạy trên môi trường authoring có quyền quay cửa sổ, không phải dependency của ứng dụng. Coverage và giới hạn được ghi ở tài liệu đi kèm, không đồng nghĩa nghiệm thu người thật.
'''

DISCLOSURES='''
# Khai báo tài sản, dữ liệu và công cụ

- Mã trong workspace tái sử dụng engine ưu đãi, adapter model, schema, SQLite, replay và các workflow Sales. Đội cần tự xác nhận tác giả, thời điểm và quyền đối với tài sản có sẵn.
- Python/FastAPI/Pydantic/httpx/Uvicorn và phụ thuộc được pin tại `requirements.lock`. JavaScript test dùng jsdom và npm lock. License inventory và notices giữ tại `third_party/` và `THIRD_PARTY_NOTICES.md`.
- Qwen3:4b chạy local qua Ollama. Digest đã kiểm: `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`. License của model và Ollama theo nguồn nhà phát hành, không đóng gói model weights.
- Bản online dùng Qwen/Qwen3-4B BF16 revision `1cfa9a7208912126459214e8b04321603b3df60c`, Transformers/Outlines và Gradio trên ZeroGPU miễn phí. Model cloud và GGUF trong video có fingerprint riêng. Hạn mức, hàng đợi và sleep áp dụng; số token cloud dựa trên token hóa nội dung hiển thị, không phải hóa đơn.
- Codex/ChatGPT hỗ trợ viết code, fixture, tài liệu và kiểm tra. Không dùng hình dựng AI để giả giao diện hoặc kết quả. Video lấy từ cửa sổ ứng dụng chạy thật, phần giải thích được biên tập thành phụ đề, không lời đọc.
- ReportLab tạo PDF, PyMuPDF render kiểm tra. Arial TrueType có trên máy được nhúng subset; không phân phối font hệ điều hành. OpenCV/Pillow/imageio-ffmpeg được dùng ở authoring media, không là runtime ứng dụng.
- Catalog, giá, tồn, khách, hội thoại và policy trong video đều hư cấu. Public references được giữ nguồn và trạng thái review, không tự thành dữ liệu đã được duyệt. Nhãn/expected đánh giá tách khỏi runtime.
- ZIP nguồn không có DB, giấy tờ đội, paid API key, bearer capability, file môi trường hoặc tài khoản thật. Guide/config của bộ tài liệu có đúng khóa cửa hàng hư cấu được chuẩn bị cho BGK; các khóa khác và khóa vận hành Space đều ở ngoài gói. Không đại diện xác nhận của MoMo/BTC và chưa tích hợp giao dịch MoMo.
- Các bước xác nhận đăng ký, tư cách, quyền tài sản, chủ vận hành và nộp bài do đội thực hiện. Chưa có biên nhận nộp.
'''

CLEANUP='''
# Dọn đầu ra sau khi đã lưu bản nộp

Thư mục `output/ban-nop-2026-12-01` chứa toàn bộ bản giao tự chứa. Có thể xóa riêng thư mục này sau khi đã sao lưu ZIP cuối và biên nhận. Các tệp mã nguồn ứng dụng nằm ngoài thư mục này.

Media trung gian ở `.runtime/demo-kit-2026-12-01/product-film` và `.runtime/output-archive-2026-12-01/momo-product-2026-12-01`. Giữ nếu còn cần dựng lại video. DB demo `.runtime/demo-kit-2026-12-01/demo.sqlite3` dùng chung với thư viện dữ liệu nên không thuộc nhóm media để xóa. Không xóa service/volume cloud, video Drive hoặc thay đổi bản đã nộp trước khi hết thời gian BTC yêu cầu giữ.

Không xóa cả `.runtime`, `data`, `app` hoặc các output lịch sử. Gói không tự chạy lệnh xóa và không thay đổi các bản nộp đã lưu trước đây.
'''


def source():
    allowed={'.py','.js','.cjs','.mjs','.html','.css','.json','.jsonl','.md','.yaml','.yml','.txt','.lock','.ndjson'}
    items=[]
    for folder in ('app','tests','scripts','data_tools','data','evaluation','schemas','examples','topic','third_party','deploy'):
        for p in (ROOT/folder).rglob('*'):
            if not p.is_file() or any(x in p.parts for x in ('__pycache__','.runtime','node_modules','.git','.venv','.aws','.codex','.agents')):continue
            if p.suffix not in allowed and not p.name.endswith('.example') and p.name not in ('Caddyfile','Dockerfile'):continue
            if p.name.startswith('.env') and p.name not in ('.env.production.example','.env.sales.example'):continue
            items.append(p)
    for n in ('requirements.lock','requirements-artifacts.lock','package.json','package-lock.json','Dockerfile','Dockerfile.managed','Dockerfile.free','railway.json','render.yaml','fly.toml','.dockerignore','.gitignore','.gitattributes','THIRD_PARTY_NOTICES.md'):
        p=ROOT/n
        if p.exists():items.append(p)
    payload={p.relative_to(ROOT).as_posix():p.read_bytes() for p in sorted(set(items))}
    payload['README.md']=(SOURCE_README.strip()+'\n').encode();payload['KHAI-BAO.md']=(DISCLOSURES.strip()+'\n').encode()
    private=read(RUN.parent/'private-cases.json');secrets=[r['session']['token'].encode() for r in private['cases']]
    secrets += [os.environ[k].encode() for k in ('OPENAI_API_KEY','AWS_SECRET_ACCESS_KEY') if os.getenv(k)]
    service_secret=ROOT/'.runtime/cloud-check/model-service-token.txt'
    if service_secret.exists():secrets.append(service_secret.read_bytes().strip())
    manifest=[]
    with zipfile.ZipFile(FILES/'04-ma-nguon.zip','w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for name,content in sorted(payload.items()):
            assert all(s not in content for s in secrets),'Capability in source '+name
            assert not re.search(rb'sk-(?:proj-)?[A-Za-z0-9_-]{35,}',content),'Potential API key '+name
            z.writestr(name,content);manifest.append({'path':name,'sha256':sha256(content).hexdigest(),'bytes':len(content)})
        z.writestr('SOURCE-MANIFEST.json',json.dumps({'version':VERSION,'files':manifest,'runtime_db_included':False,'credentials_included':False},ensure_ascii=False,indent=2))
    dump(EXTRA/'source-checks.json',{'files':len(manifest),'private_capability_scan_passed':True,'environment_and_database_excluded':True})
    print(json.dumps({'source_files':len(manifest),'source_bytes':(FILES/'04-ma-nguon.zip').stat().st_size}))


if __name__=='__main__':
    source() if '--source' in sys.argv else documents()
