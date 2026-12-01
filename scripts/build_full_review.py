"""Build silent review video, timed captions, chapter index, and verifiable coverage."""
from collections import Counter
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import html
import json
from pathlib import Path
import subprocess
import sys
import zipfile
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scripts.demo_full_review import OUT, RUN, ROOT, RUNTIME, DB


def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def stamp(seconds,comma=False):
    ms=round(seconds*1000);hours,ms=divmod(ms,3600000);minutes,ms=divmod(ms,60000);seconds,ms=divmod(ms,1000)
    return f'{hours:02}:{minutes:02}:{seconds:02}{"," if comma else "."}{ms:03}'
def short(seconds):return f'{int(seconds)//60:02}:{int(seconds)%60:02}'


def build():
    receipt=json.loads((RUN/'capture-receipt.json').read_text(encoding='utf-8'))
    chapters=json.loads((OUT/'chapters.json').read_text(encoding='utf-8'))['chapters']
    assert receipt['complete'] and receipt['audio'] is False and receipt['keyframes']==118
    events=receipt['events']; starts={}; phase_ends={}
    for i,e in enumerate(events):
        if e.get('ready') and not e.get('finished'):
            assert not e.get('error') and e.get('visible_target') not in (None,'false',''),e
            key=(e['id'],e['phase']);assert key not in starts,key;starts[key]=e['time_s']
            phase_ends[key]=events[i+1]['time_s'] if i+1<len(events) else receipt['duration_s']
    assert set(starts)=={(c['id'],p) for c in chapters for p in (0,1)}
    assert all(6.8<=phase_ends[k]-v<=10 for k,v in starts.items()),'Caption dwell outside expected reading range'
    sys.path.insert(0,str(RUNTIME/'media-tools'));import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe();flags={'creationflags':subprocess.CREATE_NO_WINDOW,'check':True}
    intro=RUN/'intro.mp4';video=OUT/'Momo-59-kich-ban.mp4'
    subprocess.run([ffmpeg,'-y','-loglevel','error','-loop','1','-i',str(RUN/'capture-probe.png'),'-vf','scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0x182330','-t','8','-r','10','-an','-c:v','libx264','-preset','veryfast','-crf','22','-pix_fmt','yuv420p',str(intro)],**flags)
    concat=RUN/'concat.txt';concat.write_text("file 'intro.mp4'\nfile 'full-capture.mp4'\n",encoding='utf-8')
    subprocess.run([ffmpeg,'-y','-loglevel','error','-f','concat','-safe','0','-i',str(concat),'-c','copy','-an','-movflags','+faststart',str(video)],**flags)
    cues=[{'start':0,'end':8,'text':'Momo hỗ trợ đọc nhu cầu, kiểm dữ kiện, báo giá, đơn nháp và bàn giao. Người bán kiểm tra và quyết định bước tiếp theo.'}]
    rows=[]
    for i,c in enumerate(chapters):
        begin=starts[(c['id'],0)]+8;end=phase_ends[(c['id'],1)]+8
        rows.append({**c,'number':i+1,'start_s':begin,'end_s':end,'timestamp':short(begin),'recorded':True,'phases':[]})
        for phase in (0,1):
            start=starts[(c['id'],phase)]+8;stop=phase_ends[(c['id'],phase)]+8
            cues.append({'start':start,'end':stop,'text':c['captions'][phase]})
            rows[-1]['phases'].append({'phase':phase,'start_s':start,'end_s':stop,'visible_target':next(e['visible_target'] for e in events if e.get('ready') and not e.get('finished') and e.get('id')==c['id'] and e.get('phase')==phase)})
    finish=next(e['time_s']+8 for e in events if e.get('finished'))
    cues.append({'start':finish,'end':receipt['duration_s']+8,'text':'Đã trình diễn đủ 59 lối mở. Dữ liệu hư cấu; chưa gửi tin, giữ tồn, thanh toán hoặc hoàn tiền. Tiếp tục nghiệm thu với người bán thật.'})
    (OUT/'Momo-59-kich-ban.srt').write_text('\n\n'.join(f'{i+1}\n{stamp(c["start"],True)} --> {stamp(c["end"],True)}\n{c["text"]}' for i,c in enumerate(cues))+'\n',encoding='utf-8')
    (OUT/'Momo-59-kich-ban.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(f'{stamp(c["start"])} --> {stamp(c["end"])}\n{c["text"]}' for c in cues)+'\n',encoding='utf-8')
    dump(OUT/'chapter-times.json',rows)
    cap=cv2.VideoCapture(str(video));count=0;blank=0
    while True:
        ok,frame=cap.read()
        if not ok:break
        count+=1
        if frame.std()<3:blank+=1
    fps=cap.get(cv2.CAP_PROP_FPS);w=cap.get(cv2.CAP_PROP_FRAME_WIDTH);h=cap.get(cv2.CAP_PROP_FRAME_HEIGHT);cap.release()
    assert count==receipt['frames']+80 and fps==10 and (w,h)==(1920,1080) and blank==0
    probe=subprocess.run([ffmpeg,'-hide_banner','-i',str(video)],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
    probe_text=probe.stderr.decode('utf-8',errors='replace');assert 'Video: h264' in probe_text and 'Audio:' not in probe_text
    (RUN/'video-probe.txt').write_text(probe_text,encoding='utf-8')
    # Contact sheets show captured frames, not reconstructed or synthesized application screens.
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',20)
    framefiles=sorted((RUN/'frames').glob('*.jpg'));sheets=[]
    for start in range(0,len(framefiles),6):
        batch=framefiles[start:start+6];sheet=Image.new('RGB',(1920,1710),'#dce8eb');draw=ImageDraw.Draw(sheet)
        for j,p in enumerate(batch):
            x=j%2*960;y=j//2*570;shot=Image.open(p).convert('RGB');shot.thumbnail((960,540));sheet.paste(shot,(x,y+30));draw.text((x+10,y+3),p.stem,font=font,fill='#103f48')
        dest=RUN/f'contact-{start//6+1:02}.jpg';sheet.save(dest,quality=93);sheets.append(dest.name)
    Image.open(RUN/'capture-probe.png').save(OUT/'Momo-cover.jpg',quality=92)
    report={'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),'old_video':{'seconds':165,'scenes':9,'covers_all_59':False},'current_video':{'file':video.name,'duration_s':count/fps,'frames':count,'width':1920,'height':1080,'fps':fps,'video_streams':1,'audio_streams':0,'all_frames_decoded':True,'blank_frames':blank,'prepared_entries':59,'recorded_entries':len(rows),'caption_phases':118,'caption_cues_with_intro_outro':len(cues),'minimum_caption_seconds':round(min(phase_ends[k]-v for k,v in starts.items()),2),'captions_burned_in':True,'srt_vtt':True},'coverage_by_group':dict(Counter(c['group'] for c in chapters)),'capture':'Selected Chrome window application viewport; UI started via computer-use; built-in guided tour; no desktop capture or audio','scope':'Read-only presentation of 59 prepared demo entrypoints and stored results, not replaying all business mutations or exhaustive real-world acceptance','unique_synthetic_workspaces':52,'new_model_calls':0,'external_submission':False,'human_acceptance':False,'visual_review_pending':True,'browser_playback_pending':True,'contact_sheets':sheets}
    dump(OUT/'video-audit.json',report)
    document(rows,report)
    print(json.dumps({'video':video.name,'seconds':count/fps,'chapters':len(rows),'captions':len(cues),'frames_decoded':count,'audio_streams':0,'contact_sheets':len(sheets)}))


def document(rows,report):
    duration=short(report['current_video']['duration_s'])
    lines=['# Kịch bản phụ đề · 59 chương','','Video không lời đọc, không nhạc. Phụ đề tiếng Việt đã gắn trực tiếp vào hình và có bản SRT/VTT rời.','','Mỗi chương mở hồ sơ đã chuẩn bị trên ứng dụng thật, đọc dữ liệu và kết quả đang lưu. Không giả là thực hiện lại mọi thao tác ghi từ đầu. Dữ liệu hoàn toàn hư cấu.','']
    for r in rows:
        lines += [f'## {r["number"]:02} · {r["timestamp"]} · {r["title"]}', '',f'Nhóm: {r["group"]}. Mã: `{r["id"]}`.','',f'1. {r["captions"][0]}',f'2. {r["captions"][1]}','']
    (OUT/'KICH-BAN-PHU-DE.md').write_text('\n'.join(lines),encoding='utf-8')
    index=''.join(f'<button data-time="{r["start_s"]}"><time>{r["timestamp"]}</time><span><b>{r["number"]:02} · {html.escape(r["title"])}</b><small>{html.escape(r["group"])}</small></span></button>' for r in rows)
    page='''<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Momo · 59 kịch bản có phụ đề</title><style>*{box-sizing:border-box}body{margin:0;background:#eef4f4;color:#153d43;font:17px/1.5 system-ui}main{max-width:1480px;margin:auto;padding:28px}h1{font-size:32px;margin-bottom:8px}.lead{max-width:1050px}a{color:#146d60}.layout{display:grid;grid-template-columns:minmax(0,2fr) minmax(290px,1fr);gap:20px;margin:25px 0}video{width:100%;background:#182330;border-radius:12px}.chapters{max-height:650px;overflow:auto;background:white;padding:12px;border-radius:12px}.chapters button{display:flex;width:100%;gap:12px;padding:12px;text-align:left;background:white;border:0;border-bottom:1px solid #d7e5e4;cursor:pointer;color:inherit;font:inherit}.chapters button:hover{background:#e1f1ea}small{display:block;color:#567377;font-size:14px}time{font-variant-numeric:tabular-nums;color:#0c7163}.card{background:white;padding:24px;border-radius:12px;margin:20px 0}@media(max-width:900px){.layout{grid-template-columns:1fr}.chapters{max-height:350px}}</style><main><p>MOMO · TRỢ LÝ BÁN HÀNG</p><h1>Hiểu chức năng qua 59 kịch bản</h1><p class="lead">DURATION · 59 chương · 118 đoạn phụ đề giải thích · Không có âm thanh. Xem lần lượt hoặc chọn ca trong mục lục. Phụ đề đã nằm trong hình nên không cần bật thêm.</p><div class="layout"><div><video id="video" controls preload="metadata" poster="Momo-cover.jpg"><source src="Momo-59-kich-ban.mp4" type="video/mp4"><track kind="subtitles" srclang="vi" label="Tiếng Việt (bản rời)" src="Momo-59-kich-ban.vtt"></video><p><a download href="Momo-59-kich-ban.mp4">Tải video MP4</a> · <a href="KICH-BAN-PHU-DE.md">Đọc toàn bộ kịch bản</a> · <a href="Momo-59-kich-ban.srt">Phụ đề SRT</a></p></div><nav class="chapters" aria-label="Mục lục 59 chương">CHAPTERS</nav></div><section class="card"><h2>Dự án làm gì?</h2><p>Ghi nhận nhu cầu từ hội thoại, hỏi phần còn thiếu, đối chiếu sản phẩm và nguồn, tính báo giá cùng ưu đãi, kiểm lại khi giá hoặc tồn đổi, tạo đơn nháp và giữ ngữ cảnh chăm sóc/bàn giao. Dữ liệu có phiên bản, nguồn và phân quyền. AI local hỗ trợ hiểu câu và soạn nháp để người bán kiểm tra.</p><p>Bộ phim trình diễn các hồ sơ và kết quả đã chuẩn bị bằng ứng dụng thật. Các chương cùng workspace hoặc khác vai trò vẫn được tính là các lối mở, không phải 59 chức năng độc lập. Không thực hiện lại mọi thao tác ghi từ đầu.</p></section><section class="card"><h2>Kiểm duyệt và giới hạn</h2><p>Bản 02:45 trước đây có 9 cảnh giới thiệu, chưa bao phủ 59 lối mở. Bản này có chương riêng cho cả 59 lối mở. Xem <a href="KIEM-DUYET.md">báo cáo kiểm duyệt</a> và <a href="video-audit.json">bằng chứng máy đọc</a>.</p><p>Dữ liệu hư cấu; báo giá và preview lưu có thể hết hạn. Chưa gửi tin, giữ tồn, thanh toán hoặc hoàn tiền. Task chăm sóc được tạo thủ công; chưa có F10 tự trích cam kết. Nghiệm thu người bán và các gate triển khai bên ngoài còn mở.</p><p><a download href="Momo-59-kich-ban.zip">Tải toàn bộ video, phụ đề và tài liệu</a></p></section></main><script>document.querySelectorAll('[data-time]').forEach(b=>b.addEventListener('click',()=>{const v=document.getElementById('video');v.currentTime=Number(b.dataset.time);v.play();v.scrollIntoView({block:'center',behavior:'smooth'})}));</script></html>'''.replace('DURATION',duration).replace('CHAPTERS',index)
    (OUT/'INDEX.html').write_text(page,encoding='utf-8')


def package():
    from app.storage.sqlite import SQLiteStore
    audit=json.loads((OUT/'video-audit.json').read_text(encoding='utf-8'))
    assert not audit['visual_review_pending'] and not audit['browser_playback_pending']
    baseline=json.loads((RUN/'baseline.json').read_text(encoding='utf-8'));store=SQLiteStore(DB)
    changed_workspaces=[i for i,h in baseline['workspaces'].items() if sha256(json.dumps(store.get(i),sort_keys=True,ensure_ascii=False).encode()).hexdigest()!=h]
    changed_old=[p for p,h in baseline['old_media'].items() if sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    assert not changed_workspaces and not changed_old
    audit.update(business_workspaces_unchanged=52,old_media_files_unchanged=len(baseline['old_media']))
    dump(OUT/'video-audit.json',audit)
    private=json.loads((RUNTIME/'private-cases.json').read_text(encoding='utf-8'));tokens={r['session']['token'].encode() for r in private['cases']}
    files=sorted(p for p in OUT.iterdir() if p.is_file() and p.name not in {'Momo-59-kich-ban.zip','artifact-manifest.json','package-receipt.json'})
    assert all(p.suffix in {'.json','.md','.txt','.mp4','.srt','.vtt','.html','.jpg'} for p in files)
    for p in files:
        content=p.read_bytes();assert all(t not in content for t in tokens),p.name
    dump(OUT/'artifact-manifest.json',{'files':{p.name:{'bytes':p.stat().st_size,'sha256':sha256(p.read_bytes()).hexdigest()} for p in files},'private_tokens_included':False,'runtime_databases_included':False})
    files.append(OUT/'artifact-manifest.json');archive=OUT/'Momo-59-kich-ban.zip'
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for p in files:z.write(p,'Momo-59-kich-ban/'+p.name)
    with zipfile.ZipFile(archive) as z:assert z.testzip() is None
    dump(OUT/'package-receipt.json',{'file':archive.name,'bytes':archive.stat().st_size,'sha256':sha256(archive.read_bytes()).hexdigest(),'files':len(files),'crc_passed':True})
    print(json.dumps({'package':archive.name,'files':len(files),'bytes':archive.stat().st_size,'workspaces_unchanged':52}))


if __name__=='__main__':
    package() if '--package' in sys.argv else build()
