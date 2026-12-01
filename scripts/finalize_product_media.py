"""Edit actual captured product footage, retain full-case appendix, and build the short submission cut."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json,subprocess,sys,shutil
from pathlib import Path
import cv2
from PIL import Image,ImageDraw,ImageFont
from scripts.demo_product_film import ROOT,RUN,OUT as MEDIA,RUNTIME
from scripts.prepare_current_submission import OUT,FILES,EXTRA,dump

SHORT=['today_tasks','ai_natural','need_model','correct_model','member_yes','quote_lifecycle','policy_conditional','care_lifecycle','data_sources','access_roles']
def stamp(seconds,comma=False):
    ms=round(seconds*1000);h,ms=divmod(ms,3600000);m,ms=divmod(ms,60000);s,ms=divmod(ms,1000)
    return f'{h:02}:{m:02}:{s:02}{"," if comma else "."}{ms:03}'
def ffmpeg():
    sys.path.insert(0,str(RUNTIME/'media-tools'));import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()
def run(args):subprocess.run([ffmpeg(),'-y','-loglevel','error',*args],check=True,creationflags=subprocess.CREATE_NO_WINDOW)


def card(path,title,body,footer):
    img=Image.new('RGB',(1920,1080),'#f5f6f8');d=ImageDraw.Draw(img)
    d.rectangle((0,0,24,1080),fill='#99145c')
    d.text((100,100),'Momo',font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',38),fill='#99145c')
    d.multiline_text((100,280),title,font=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',84),fill='#253140',spacing=20)
    d.multiline_text((104,560),body,font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',35),fill='#5c6978',spacing=18)
    d.text((104,965),footer,font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',25),fill='#6b7482')
    img.save(path)
def still(src,dest,seconds=8):run(['-loop','1','-i',str(src),'-t',str(seconds),'-r','10','-an','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p',str(dest)])
def subtitles(path,cues):
    path.with_suffix('.srt').write_text('\n\n'.join(f'{i+1}\n{stamp(c["start"],True)} --> {stamp(c["end"],True)}\n{c["text"]}' for i,c in enumerate(cues))+'\n',encoding='utf-8')
    path.with_suffix('.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(f'{stamp(c["start"])} --> {stamp(c["end"])}\n{c["text"]}' for c in cues)+'\n',encoding='utf-8')
def concat(parts,dest):
    manifest=RUN/(dest.stem+'-concat.txt');manifest.write_text(''.join("file '"+str(p.resolve()).replace('\\','/')+"'\n" for p in parts),encoding='utf-8')
    run(['-f','concat','-safe','0','-i',str(manifest),'-c','copy','-an','-movflags','+faststart',str(dest)])

def contact(prefix='video'):
    pictures=sorted((RUN/'frames').glob('*.jpg'));font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',18)
    for begin in range(0,len(pictures),6):
        if prefix=='live' and len(pictures)-begin<6:break
        sheet=Image.new('RGB',(1920,1710),'#e5e9ed');draw=ImageDraw.Draw(sheet)
        for j,p in enumerate(pictures[begin:begin+6]):
            x=j%2*960;y=j//2*570;shot=Image.open(p);shot.thumbnail((960,540));sheet.paste(shot,(x,y+30));draw.text((x+8,y+3),p.stem,font=font,fill='#253140')
        sheet.save(RUN/f'{prefix}-contact-{begin//6+1:02}.jpg',quality=93)


def main():
    chapters=json.loads((MEDIA/'chapters.json').read_text(encoding='utf-8'))['chapters'];intervals={};takes=[]
    for directory in (RUN,RUN/'continuation',RUN/'patch'):
        if not (directory/'capture-receipt.json').exists():continue
        receipt=json.loads((directory/'capture-receipt.json').read_text(encoding='utf-8'))
        if directory!=RUN:assert receipt['complete'],receipt.get('error')
        takes.append({'take':directory.name,'complete':receipt['complete'],'phases':receipt['keyframes'],'error':receipt.get('error')})
        events=receipt['events']
        for i,e in enumerate(events):
            if e.get('ready') and not e.get('finished'):
                assert not e.get('error') and e.get('visible_target') not in (None,'false','')
                key=(e['id'],e['phase']);end=events[i+1]['time_s'];assert end-e['time_s']>=3
                intervals[key]=(e['time_s'],end,e['visible_target'],directory/'product-raw.mp4')
        if directory!=RUN:
            for picture in (directory/'frames').glob('*.jpg'):
                id=picture.stem[3:-2];phase=picture.stem[-1];number=next(i+1 for i,c in enumerate(chapters) if c['id']==id)
                dest=RUN/'frames'/f'{number:02}-{id}-{phase}.jpg'
                if dest.exists():
                    backup=directory/('previous-'+dest.name)
                    if not backup.exists():shutil.copy2(dest,backup)
                shutil.copy2(picture,dest)
    assert set(intervals)=={(c['id'],p) for c in chapters for p in (0,1)}
    parts=RUN/'edits';parts.mkdir(exist_ok=True)
    jobs=[]
    for i,c in enumerate(chapters):
        for phase in (0,1):
            start,end,_,raw=intervals[(c['id'],phase)];duration=end-start-.6
            jobs.append((start+.3,duration,parts/f'{i+1:02}-{c["id"]}-{phase}.mp4',raw))
    def encode(job):
        start,duration,dest,raw=job
        if '--reuse' in sys.argv and dest.exists():
            existing=cv2.VideoCapture(str(dest));valid=int(existing.get(cv2.CAP_PROP_FRAME_COUNT))==80 and existing.get(cv2.CAP_PROP_FPS)==10;existing.release()
            if valid:return dest
        run(['-ss',str(start),'-t',str(duration),'-i',str(raw),'-vf',f'setpts={8/duration:.10f}*(PTS-STARTPTS)','-t','8','-r','10','-an','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p',str(dest)])
        # Pad a dropped last tick, if needed, so each caption has a full eight seconds.
        cap=cv2.VideoCapture(str(dest));n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));cap.release()
        if n!=80:
            pad=dest.with_name(dest.stem+'-padded.mp4');run(['-i',str(dest),'-vf','tpad=stop_mode=clone:stop_duration=1','-t','8','-r','10','-an','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p',str(pad)]);pad.replace(dest)
        return dest
    with ThreadPoolExecutor(max_workers=2) as pool:
        for n,_ in enumerate(pool.map(encode,jobs),1):
            if n%20==0:print('Encoded caption segments: '+str(n)+'/118',flush=True)
    card(RUN/'intro.png','Trợ lý bán hàng','Từ hội thoại đến báo giá và bàn giao\nNgười bán kiểm tra và quyết định từng bước','Ứng dụng đang chạy thật - Dữ liệu minh họa hư cấu - Không lời đọc')
    card(RUN/'outro.png','Tiếp tục từ đúng\nngữ cảnh của khách','Nhu cầu có nguồn. Báo giá có phiên bản.\nĐơn nháp và công việc nội bộ giữ lịch sử.','Chưa kết nối gửi tin, giữ tồn, thanh toán hoặc hoàn tiền. Bản hiện tại chạy local.')
    still(RUN/'intro.png',parts/'intro.mp4');still(RUN/'outro.png',parts/'outro.mp4')
    introtext='Trợ lý bán hàng giúp xử lý hội thoại, báo giá và bàn giao. Người bán kiểm tra và quyết định từng bước. Dữ liệu minh họa hư cấu.'
    outrotext='Nhu cầu có nguồn, báo giá có phiên bản. Chưa kết nối gửi tin, giữ tồn, thanh toán hoặc hoàn tiền. Bản hiện tại chạy local.'
    timeline=[];fullparts=[parts/'intro.mp4'];fullcues=[{'start':0,'end':8,'text':introtext}];t=8
    for i,c in enumerate(chapters):
        row={**c,'number':i+1,'start_s':t,'end_s':t+16,'recorded':True,'targets':[intervals[(c['id'],p)][2] for p in (0,1)]};timeline.append(row)
        for phase in (0,1):fullparts.append(parts/f'{i+1:02}-{c["id"]}-{phase}.mp4');fullcues.append({'start':t,'end':t+8,'text':c['captions'][phase]});t+=8
    fullparts.append(parts/'outro.mp4');fullcues.append({'start':t,'end':t+8,'text':outrotext})
    full=EXTRA/'05-video-day-du.mp4';concat(fullparts,full);subtitles(full,fullcues);dump(EXTRA/'muc-luc-59-ca.json',timeline)
    shortparts=[parts/'intro.mp4'];shortcues=[{'start':0,'end':8,'text':introtext}];t=8;shortrows=[]
    byid={c['id']:(i,c) for i,c in enumerate(chapters)}
    for id in SHORT:
        i,c=byid[id];shortrows.append({'id':id,'title':c['title'],'start_s':t,'end_s':t+16})
        for phase in (0,1):shortparts.append(parts/f'{i+1:02}-{id}-{phase}.mp4');shortcues.append({'start':t,'end':t+8,'text':c['captions'][phase]});t+=8
    shortparts.append(parts/'outro.mp4');shortcues.append({'start':t,'end':t+8,'text':outrotext})
    short=FILES/'03-video-gioi-thieu.mp4';concat(shortparts,short);subtitles(EXTRA/'03-video-gioi-thieu.mp4',shortcues)
    dump(EXTRA/'muc-luc-video-ngan.json',shortrows)
    checks=[]
    for p,expected in ((short,1760),(full,9600)):
        cap=cv2.VideoCapture(str(p));frames=0;blank=0
        while True:
            ok,frame=cap.read()
            if not ok:break
            frames+=1
            if frame[::16,::16].std()<3:blank+=1
            if frames%2000==0:print('Decoded '+p.name+': '+str(frames)+' frames',flush=True)
        fps=cap.get(cv2.CAP_PROP_FPS);cap.release();assert frames==expected and fps==10 and blank==0,(p.name,frames)
        proc=subprocess.run([ffmpeg(),'-hide_banner','-i',str(p)],capture_output=True,creationflags=subprocess.CREATE_NO_WINDOW)
        probe=proc.stderr.decode('utf-8',errors='replace');assert 'Audio:' not in probe and 'Video: h264' in probe
        checks.append({'file':p.relative_to(OUT).as_posix(),'seconds':frames/fps,'frames':frames,'fps':fps,'all_frames_decoded':True,'blank_frames':blank,'audio_streams':0,'sha256':sha256(p.read_bytes()).hexdigest()})
    dump(EXTRA/'kiem-duyet-video.json',{'complete':True,'media':checks,'recorded_entrypoints':59,'recorded_caption_phases':118,'takes':takes,'short_video_cases':SHORT,'full_caption_dwell_s':8,'burned_in_vietnamese_captions':True,'ui_script_and_recording_prompts_visible':False,'capture':'PrintWindow of exact observed Momo Chrome app viewport, no desktop fallback','editing':'Read-only product presentation; removed load transitions; each captured caption view held for 8 seconds; short cut selects 10 entries','new_business_mutations_during_film':False,'visual_review_pending':True,'browser_playback_pending':True,'coverage_scope':'59 prepared entrypoints, with shared workspaces and roles; not exhaustive real-world acceptance'})
    # Two phase frames per entry, six frames per sheet, for the final visual audit.
    contact()
    print(json.dumps({'short_seconds':176,'full_seconds':960,'all_cases':59,'phases':118,'audio_streams':0}),flush=True)


if __name__=='__main__':main()
