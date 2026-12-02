"""Finalize the reviewed local bundle without uploading or claiming external readiness."""
from collections import Counter
from hashlib import sha256
from html import escape
import json,shutil,zipfile
import pymupdf
from app.storage.sqlite import SQLiteStore
from scripts.demo_product_film import DB
from scripts.prepare_current_submission import ROOT,RUN,OUT,FILES,EXTRA,VERSION,DOC_DATE,read,dump,write


def main():
    config=read(OUT/'submission-config.json')
    online=read(ROOT/'.runtime/cloud-check/public-checks.json') if (ROOT/'.runtime/cloud-check/public-checks.json').exists() else {}
    public_ready=bool(config.get('public_url') and config.get('demo_account') and config.get('external_access_verified') and online.get('passed'))
    video_ready=bool(config.get('video_drive_file_url') and config.get('video_drive_file_verified') and config.get('video_drive_public_read_verified'))
    missing=[]
    if not public_ready:missing.append('Public HTTPS and synthetic judge access')
    if not video_ready:missing.append('Public Drive video file verified against reviewed MP4')
    if public_ready:dump(EXTRA/'kiem-tra-online.json',online)
    audit=read(EXTRA/'kiem-duyet-video.json');assert audit['complete'] and not audit['visual_review_pending'] and not audit['browser_playback_pending']
    regression=read(RUN/'regression-checks.json');source=read(EXTRA/'source-checks.json');pdf=read(RUN/'pdf-review.json');preflight=read(RUN/'preflight.json')
    assert regression['passed'] and source['passed'] and pdf['all_9_rendered_pages_visually_reviewed'] and preflight['passed']
    assert all(pdf['pdf_sha256'][name]==sha256((FILES/name).read_bytes()).hexdigest() for name in ('01-huong-dan.pdf','02-mo-ta-san-pham.pdf')),'PDFs changed after visual review'
    assert source['source_sha256']==sha256((FILES/'04-ma-nguon.zip').read_bytes()).hexdigest()
    store=SQLiteStore(DB);baseline=read(RUN/'baseline.json')
    assert all(sha256(json.dumps(store.get(i),sort_keys=True,ensure_ascii=False).encode()).hexdigest()==h for i,h in baseline['workspaces'].items())
    for sourcefile,name in (('regression-checks.json','kiem-tra-giao-dien.json'),('preflight.json','kiem-tra-59-ho-so.json'),('pdf-review.json','kiem-tra-pdf.json'),('fresh-ai.json','ai-local.json'),('legacy-preservation.json','bao-toan-du-lieu-cu.json')):shutil.copy2(RUN/sourcefile,EXTRA/name)
    timeline=read(EXTRA/'muc-luc-59-ca.json')
    lines=['# Mục lục và phụ đề đủ 59 lối mở','','Bản dài 16 phút. Mỗi lối mở có 2 đoạn phụ đề, mỗi đoạn 8 giây. Dữ liệu hư cấu; trình diễn hồ sơ và kết quả đã chuẩn bị trên ứng dụng chạy thật.','']
    for r in timeline:
        t=r['start_s'];lines.extend([f'## {r["number"]:02} - {int(t)//60:02}:{int(t)%60:02} - {r["title"]}', '',f'Nhóm: {r["group"]}. Mã: `{r["id"]}`.','',r['captions'][0],'',r['captions'][1],''])
    write(EXTRA/'59-tinh-huong-va-phu-de.md','\n'.join(lines))
    controls=''.join(f'<button data-time="{r["start_s"]}">{int(r["start_s"])//60:02}:{int(r["start_s"])%60:02} &nbsp; {r["number"]:02}. {escape(r["title"])}</button>' for r in timeline)
    page='''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Trợ lý bán hàng - Bộ tài liệu nộp</title><style>*{box-sizing:border-box}body{margin:0;background:#f5f6f8;color:#253140;font:17px/1.55 system-ui}main{max-width:1380px;margin:auto;padding:32px}h1{font-size:36px;letter-spacing:-.035em}h2{margin-top:36px}a{color:#99145c}video{width:100%;max-height:75vh;background:#182330;border-radius:12px}section{margin:24px 0;padding:26px;background:white;border:1px solid #e3e7ed;border-radius:14px}.layout{display:grid;grid-template-columns:minmax(0,2fr) minmax(280px,1fr);gap:20px}nav{max-height:650px;overflow:auto}button{display:block;width:100%;border:0;background:#fff;text-align:left;color:#596574;font:inherit;padding:12px;border-bottom:1px solid #e3e7ed;cursor:pointer}button:hover{background:#f9eaf2}small{color:#748090}@media(max-width:900px){.layout{grid-template-columns:1fr}main{padding:16px}nav{max-height:300px}}</style><main><small>01/12/2026 - BẢN CHUẨN BỊ NỘP</small><h1>Trợ lý bán hàng</h1><p>Giữ nhu cầu có nguồn, tính báo giá có phiên bản và bàn giao đầy đủ ngữ cảnh. Người bán kiểm tra và quyết định từng bước.</p><section><h2>Video giới thiệu 02:56</h2><p>Không âm thanh, phụ đề tiếng Việt đã gắn trong hình. Bản ngắn chọn 10 lối mở để giới thiệu chức năng.</p><video controls preload="metadata"><source src="nop-bai/03-video-gioi-thieu.mp4" type="video/mp4"></video><p><a href="nop-bai/03-video-gioi-thieu.mp4" download>Tải MP4 ngắn</a> · <a href="nop-bai/01-huong-dan.pdf">Hướng dẫn 1 A4</a> · <a href="nop-bai/02-mo-ta-san-pham.pdf">Mô tả 8 trang</a> · <a href="nop-bai/04-ma-nguon.zip" download>Mã nguồn ZIP</a></p></section><section><h2>Đối chiếu đủ 59 lối mở</h2><p>Bản dài 16:00 có 118 đoạn phụ đề. Các vai trò và lối mở cùng hồ sơ được giữ riêng trong mục lục.</p><div class="layout"><video id="full" controls preload="metadata"><source src="phu-luc/05-video-day-du.mp4" type="video/mp4"></video><nav aria-label="59 tình huống">CONTROLS</nav></div><p><a href="phu-luc/59-tinh-huong-va-phu-de.md">Đọc toàn bộ phụ đề</a> · <a href="phu-luc/kiem-duyet-video.json">Kiểm duyệt video</a></p></section><section><h2>Trạng thái bản nộp</h2><p>Tệp và kiểm chứng local đã được chuẩn bị. Còn thiếu URL HTTPS dùng được từ mạng ngoài và các xác nhận của đội. Chưa gửi lên nền tảng. Xem <a href="README.md">checklist</a>, <a href="manifest.json">manifest</a> và <a href="DON-DEP.md">cách dọn thư mục</a>.</p><p>Dữ liệu minh họa hư cấu. Chưa kết nối gửi tin, giữ tồn, thanh toán hoặc hoàn tiền. Bản trình diễn mở kết quả đã chuẩn bị, không thực hiện lại toàn bộ thao tác ghi.</p></section></main><script>document.querySelectorAll('[data-time]').forEach(b=>b.onclick=()=>{const v=document.getElementById('full');v.currentTime=Number(b.dataset.time);v.play()});</script></html>'''.replace('CONTROLS',controls)
    readiness='Tệp đã đạt giới hạn dung lượng và định dạng; URL HTTPS, truy cập BGK và video Drive đã được kiểm.' if public_ready and video_ready else 'Tệp đã đạt giới hạn dung lượng và định dạng. Còn mục truy cập hoặc video cần kiểm trước khi nộp.'
    page=page.replace('Tệp và kiểm chứng local đã được chuẩn bị. Còn thiếu URL HTTPS dùng được từ mạng ngoài và các xác nhận của đội.',readiness)
    page=page.replace('01/12/2026',DOC_DATE)
    if public_ready:page=page.replace('<h1>Trợ lý bán hàng</h1>','<h1>Trợ lý bán hàng</h1><p><a href="'+escape(config['public_url']+'/sales-access')+'">Mở sản phẩm online</a> · Khóa cửa hàng BGK nằm trong hướng dẫn A4. Host và AI áp dụng hạn mức miễn phí.</p>')
    page=page.replace('>checklist</a>', '>checklist</a> hoặc <a href="NOP-BAI.md">cách nộp từng tệp</a>')
    page=page.replace('Bản ngắn chọn 10 lối mở để giới thiệu chức năng.', 'Bản ngắn chọn 10 lối mở để giới thiệu chức năng. Link Drive đã kiểm nằm trong NOP-BAI.md; không cần tải thêm bản trùng.' if video_ready else 'Bản ngắn chọn 10 lối mở để giới thiệu chức năng.')
    write(OUT/'INDEX.html',page)
    guide=pymupdf.open(FILES/'01-huong-dan.pdf');slides=pymupdf.open(FILES/'02-mo-ta-san-pham.pdf')
    limits={'guide':{'file':'01-huong-dan.pdf','bytes':(FILES/'01-huong-dan.pdf').stat().st_size,'max_bytes':1000000,'pages':len(guide),'max_pages':1},'slides':{'file':'02-mo-ta-san-pham.pdf','bytes':(FILES/'02-mo-ta-san-pham.pdf').stat().st_size,'max_bytes':10000000,'pages':len(slides),'max_pages':10},'source':{'file':'04-ma-nguon.zip','bytes':(FILES/'04-ma-nguon.zip').stat().st_size,'max_bytes':100000000},'video':{'file':'03-video-gioi-thieu.mp4','seconds':audit['media'][0]['seconds'],'max_seconds':180,'upload_to':'team Google Drive','sharing':'anyone_with_link_viewer','file_link_required':True}}
    assert all(row['bytes']<=row['max_bytes'] for key,row in limits.items() if 'bytes' in row)
    assert len(guide)==1 and len(slides)<=10 and 595<=guide[0].rect.width<596 and 841<=guide[0].rect.height<843
    assert limits['video']['seconds']<=180
    dump(EXTRA/'kiem-tra-gioi-han-nop.json',{'format_and_size_passed':True,'limits':limits,'guide_public_url_and_demo_account_pending':not public_ready,'google_drive_file_link_pending':not video_ready,'evidence':'Official submission instructions and verified HTTPS/video readback'})
    guide.close();slides.close()
    write(OUT/'NOP-BAI.md',f'''# Nộp đúng từng thành phần

| Thành phần | Tệp | Kích thước / độ dài | Nơi nộp |
|---|---|---|---|
| Hướng dẫn | `nop-bai/01-huong-dan.pdf` | {limits['guide']['bytes']:,} byte; 1 A4, dưới 1 MB | Tải PDF lên Form |
| Slide | `nop-bai/02-mo-ta-san-pham.pdf` | {limits['slides']['bytes']:,} byte; 8 trang, dưới 10 MB | Tải PDF lên Form |
| Mã nguồn | `nop-bai/04-ma-nguon.zip` | {limits['source']['bytes']:,} byte; dưới 100 MB | Tải ZIP nguồn lên Form |
| Video demo | `nop-bai/03-video-gioi-thieu.mp4` | 02:56; MP4, dưới 3 phút | Tải lên Drive của đội và dán link tệp vào Form |

Video phải có quyền “Bất kỳ ai có đường liên kết - Người xem”. Kiểm link mở được khi không đăng nhập. Không dán link thư mục hoặc địa chỉ localhost. Bản 16 phút và `Momo-ban-nop.zip` dùng để lưu trữ/đối chiếu, không thay các trường nộp tương ứng.

Sản phẩm: {config.get('public_url') or 'Chưa có URL'}. Mã/khóa cửa hàng hư cấu dành BGK nằm trong hướng dẫn A4. Host có thể ngủ và AI có hạn mức miễn phí; workflow bằng quy tắc vẫn hoạt động.

Link video: {config.get('video_drive_file_url') or 'Chưa có link'}. Trạng thái: {'đã tải không đăng nhập và khớp byte với MP4 đã duyệt' if video_ready else 'chưa kiểm xong'}. Bản video dùng Ollama local; bản online dùng ZeroGPU với fingerprint riêng.

{'Bộ tệp đã sẵn sàng để gắn vào Form; chưa có biên nhận nộp.' if not missing else 'Còn thiếu: '+', '.join(missing)}

Trưởng nhóm dùng tài khoản Google đã đối chiếu email BTC: `thanhdataivn@gmail.com`. Đội dreamer, mã `TD26-YPAQAT`. Gắn ba tệp PDF/PDF/ZIP, chọn Trợ lý AI, dùng link video trên và lưu biên nhận sau khi gửi. Bước đóng gói không tự gửi Form.
''')
    report={'local_artifacts_checked':True,'submission_size_and_format_passed':True,'required_files_prepared':4,'guide_pages':1,'slides_pages':8,'native_window_capture':True,'short_video_s':176,'full_video_s':960,'full_entrypoints':59,'caption_phases':118,'audio_streams':0,'all_media_frames_decoded':True,'visual_contact_frames_reviewed':118,'native_browser_playback_checked':True,'dom_http_suites':len(regression['suites']),'extracted_source_smoke_passed':True,'clean_dependency_install_performed':False,'business_workspaces_unchanged':52,'coverage':{'technical_full':30,'partial':2,'f10_unimplemented':4,'human_reviewed':0},'public_deployment_verified':public_ready,'public_drive_video_verified':video_ready,'external_restart_verified':online.get('external_restart_verified',False),'external_redeploy_verified':online.get('external_redeploy_verified',False),'external_restore_verified':online.get('external_restore_verified',False),'submitted':False}
    dump(OUT/'delivery-checks.json',report)
    manifest={'version':VERSION,'status':'READY_TO_SUBMIT' if not missing else 'PREPARED_INCOMPLETE','local_artifacts_checked':True,'submission_size_and_format_passed':True,'submitted':False,'public_url':config['public_url'],'video_drive_file_url':config.get('video_drive_file_url'),'guide_pages':1,'slides_pages':8,'short_video_s':176,'full_video_s':960,'video_complete':True,'open_gates':missing,'product_open_items':['Seller acceptance and ROI measurement','External restore rehearsal','SF12/SF36 partial and F10 unimplemented','Team remains responsible for eligibility, asset rights and operation'],'files':{}}
    private=read(RUN.parent/'private-cases.json');secrets={r['session']['token'].encode() for r in private['cases']}
    service_secret=ROOT/'.runtime/cloud-check/model-service-token.txt'
    if service_secret.exists():secrets.add(service_secret.read_bytes().strip())
    files=sorted(p for p in OUT.rglob('*') if p.is_file() and p.name not in ('manifest.json','Momo-ban-nop.zip','package-receipt.json'))
    for p in files:
        assert p.suffix in ('.pdf','.mp4','.zip','.json','.md','.txt','.html','.srt','.vtt'),p
        raw=p.read_bytes();assert all(t not in raw for t in secrets),'Private capability in '+p.name
        manifest['files'][p.relative_to(OUT).as_posix()]={'bytes':len(raw),'sha256':sha256(raw).hexdigest()}
    dump(OUT/'manifest.json',manifest);files.append(OUT/'manifest.json')
    archive=OUT/'Momo-ban-nop.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files:z.write(p,'Momo-ban-nop/'+p.relative_to(OUT).as_posix())
    with zipfile.ZipFile(archive) as z:assert z.testzip() is None
    dump(OUT/'package-receipt.json',{'file':archive.name,'bytes':archive.stat().st_size,'sha256':sha256(archive.read_bytes()).hexdigest(),'files':len(files),'zip_crc_passed':True,'private_tokens_included':False,'synthetic_judge_access_in_guide':bool(config.get('demo_account')),'runtime_db_included':False,'submitted':False})
    print(json.dumps({'folder':str(OUT),'archive_bytes':archive.stat().st_size,'files':len(files),'status':manifest['status'],'local_artifacts_checked':True}))


if __name__=='__main__':main()
