"""Record the selected product window; editorial captions are added outside its viewport."""
import argparse,ctypes,json,subprocess,sys,time
import cv2
import httpx
import numpy as np
import win32gui
from PIL import Image,ImageDraw,ImageFont
from scripts.record_demo import capture
from scripts.demo_product_film import RUN,OUT,RUNTIME


def caption_frame(state,chapters):
    img=Image.new('RGB',(1920,1080),'#182330');draw=ImageDraw.Draw(img)
    body=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',30)
    small=ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf',19)
    if state.get('finished'):label='Momo';caption='Người bán kiểm tra và quyết định từng bước. Dữ liệu minh họa hư cấu. Các giao dịch bên ngoài chưa được kết nối.'
    elif state.get('ready') and state.get('id') in chapters:
        c=chapters[state['id']];label=c['title'];caption=c['captions'][state['phase']]
    else:label='Momo';caption=''
    draw.text((44,935),label,font=small,fill='#e8a9ca')
    lines=['']
    for word in caption.split():
        candidate=(lines[-1]+' '+word).strip()
        if draw.textlength(candidate,font=body)>1832:lines.append(word)
        else:lines[-1]=candidate
    if len(lines)>2:raise ValueError('Caption exceeds two lines')
    for i,line in enumerate(lines):draw.text((44,970+i*40),line,font=body,fill='white')
    return cv2.cvtColor(np.asarray(img),cv2.COLOR_RGB2BGR)


def main():
    global RUN
    p=argparse.ArgumentParser();p.add_argument('--title',required=True);p.add_argument('--probe',action='store_true');p.add_argument('--start-case',default='ai_natural');p.add_argument('--take');a=p.parse_args()
    base_run=RUN
    if a.take:
        if not a.take.replace('-','').replace('_','').isalnum():raise ValueError('Invalid take directory')
        RUN=RUN/a.take
    ctypes.windll.user32.SetProcessDPIAware();matches=[]
    win32gui.EnumWindows(lambda h,_:matches.append(h) if win32gui.GetWindowText(h)==a.title and win32gui.GetClassName(h)=='Chrome_WidgetWin_1' else None,None)
    if len(matches)!=1:raise RuntimeError('Expected one exact observed product title')
    hwnd=matches[0];raw=capture(hwnd);RUN.mkdir(parents=True,exist_ok=True);(RUN/'frames').mkdir(exist_ok=True)
    if raw.std()<3:raise RuntimeError('Blank product capture; no desktop fallback')
    cv2.imwrite(str(RUN/'capture-probe.png'),raw)
    if a.probe:print(json.dumps({'width':raw.shape[1],'height':raw.shape[0]}));return
    meta=json.loads((base_run/'server.json').read_text(encoding='utf-8'));chapters={c['id']:c for c in json.loads((OUT/'chapters.json').read_text(encoding='utf-8'))['chapters']}
    dest=RUN/'product-raw.mp4'
    if dest.exists():raise RuntimeError('Capture exists; preserve previous take')
    sys.path.insert(0,str(RUNTIME/'media-tools'));import imageio_ffmpeg
    events=[];previous=None;frames=0;seen=set();fps=10;error=None;ended=None;lastpoll=0;blank_frames=0;blank_since=None;last_good=None
    with httpx.Client(base_url=meta['origin'],trust_env=False,timeout=5) as client:
        print('Waiting for Play navigation on product page.',flush=True)
        while True:
            state=client.get('/film/state').json()
            if state.get('running') and state.get('ready') and state.get('id')==a.start_case and state.get('phase')==0:break
            time.sleep(.2)
        writer=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s','1920x1080','-r','10','-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','21','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        start=time.monotonic();background=caption_frame(state,chapters)
        try:
            while time.monotonic()-start<1500:
                now=time.monotonic()
                if now-lastpoll>.2:
                    state=client.get('/film/state').json();lastpoll=now
                    key=(state.get('index'),state.get('phase'),state.get('ready'),state.get('finished'),state.get('error'))
                    if key!=previous:
                        events.append({'frame':frames,'time_s':frames/fps,'wall_s':round(now-start,3),**state});previous=key;background=caption_frame(state,chapters)
                        (RUN/'progress.json').write_text(json.dumps({'frames':frames,'state':state,'events':len(events)},ensure_ascii=False,indent=2),encoding='utf-8')
                        print(json.dumps({'frame':frames,'id':state.get('id'),'phase':state.get('phase'),'ready':state.get('ready'),'finished':state.get('finished')},ensure_ascii=True),flush=True)
                    if state.get('error'):raise RuntimeError(state['error'])
                    if state.get('finished') and ended is None:ended=now
                if ended and now-ended>=3:break
                if not win32gui.IsWindow(hwnd) or win32gui.GetWindowText(hwnd)!=a.title:raise RuntimeError('Target window changed')
                raw=capture(hwnd);fresh=raw.std()>=3
                if not fresh:
                    blank_frames+=1
                    if blank_since is None:blank_since=now
                    if now-blank_since>8 or last_good is None:raise RuntimeError('Product window stayed blank')
                    raw=last_good
                else:last_good=raw;blank_since=None
                scale=min(1920/raw.shape[1],916/raw.shape[0]);shot=cv2.resize(raw,(round(raw.shape[1]*scale),round(raw.shape[0]*scale)))
                frame=background.copy();x=(1920-shot.shape[1])//2;y=(916-shot.shape[0])//2;frame[y:y+shot.shape[0],x:x+shot.shape[1]]=shot
                writer.stdin.write(frame.tobytes());frames+=1
                key=(state.get('id'),state.get('phase'))
                if fresh and state.get('ready') and not state.get('finished') and key not in seen and frames/fps-events[-1]['time_s']>=1:
                    cv2.imwrite(str(RUN/'frames'/f'{state["index"]+1:02}-{key[0]}-{key[1]}.jpg'),frame,[cv2.IMWRITE_JPEG_QUALITY,92]);seen.add(key)
                time.sleep(max(0,start+frames/fps-time.monotonic()))
            if not state.get('finished'):raise RuntimeError('Tour timeout')
        except Exception as exc:error=str(exc)
        finally:
            writer.stdin.close();writer.wait(timeout=30)
            receipt={'complete':not error and state.get('finished') and writer.returncode==0,'error':error,'file':dest.name,'fps':fps,'frames':frames,'duration_s':frames/fps,'width':1920,'height':1080,'audio':False,'keyframes':len(seen),'transient_blank_frames_held':blank_frames,'wall_s':round(time.monotonic()-start,2),'events':events}
            (RUN/'capture-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
        if error:raise RuntimeError(error)
        print(json.dumps({k:v for k,v in receipt.items() if k!='events'}),flush=True)


if __name__=='__main__':main()
