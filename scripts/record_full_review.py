"""Capture only the dedicated, observed Chrome window. No UI input or audio."""
import argparse
import ctypes
import json
from pathlib import Path
import subprocess
import sys
import time
import cv2
import httpx
import numpy as np
import win32gui
from scripts.record_demo import capture
from scripts.demo_full_review import RUN, OUT, RUNTIME


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--title',required=True)
    parser.add_argument('--probe',action='store_true')
    args=parser.parse_args()
    ctypes.windll.user32.SetProcessDPIAware()
    matches=[]
    win32gui.EnumWindows(lambda h,_:matches.append(h) if win32gui.GetWindowText(h)==args.title and win32gui.GetClassName(h)=='Chrome_WidgetWin_1' else None,None)
    if len(matches)!=1:raise RuntimeError('Expected exactly one observed demo window')
    hwnd=matches[0];first=capture(hwnd)
    if first.std()<3:raise RuntimeError('Blank window; no desktop fallback')
    RUN.mkdir(exist_ok=True);(RUN/'frames').mkdir(exist_ok=True)
    cv2.imwrite(str(RUN/'capture-probe.png'),first)
    if args.probe:
        print(json.dumps({'width':first.shape[1],'height':first.shape[0],'path':str(RUN/'capture-probe.png')}));return
    meta=json.loads((RUN/'server.json').read_text(encoding='utf-8'))
    sys.path.insert(0,str(RUNTIME/'media-tools'));import imageio_ffmpeg
    fps=10;width=1920;height=1080
    dest=RUN/'full-capture.mp4'
    if dest.exists():raise RuntimeError('Preserve previous capture; choose a fresh run explicitly')
    writer=None;frames=0;events=[];previous=None;started=None;ended=None;last_poll=0;state={};seen=set();problem=None
    with httpx.Client(base_url=meta['origin'],trust_env=False,timeout=4) as client:
        print('Waiting for user-visible Play action in demo window.',flush=True)
        while True:
            state=client.get('/review/state').json()
            if state.get('running') and state.get('ready') and state.get('index')==0 and state.get('phase')==0:break
            time.sleep(.2)
        writer=subprocess.Popen([imageio_ffmpeg.get_ffmpeg_exe(),'-y','-loglevel','error','-f','rawvideo','-pix_fmt','bgr24','-s',f'{width}x{height}','-r',str(fps),'-i','-','-an','-c:v','libx264','-preset','veryfast','-crf','22','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
        started=time.monotonic();print('Recording dedicated app viewport; audio disabled.',flush=True)
        try:
            while time.monotonic()-started<1500:
                now=time.monotonic()
                if now-last_poll>=.2:
                    state=client.get('/review/state').json();last_poll=now
                    key=(state.get('index'),state.get('phase'),state.get('ready'),state.get('finished'),state.get('error'))
                    if key!=previous:
                        event={'frame':frames,'time_s':frames/fps,'wall_s':round(now-started,3),**state};events.append(event);previous=key
                        (RUN/'recording-progress.json').write_text(json.dumps({'frames':frames,'state':state,'events':len(events)},ensure_ascii=False,indent=2),encoding='utf-8')
                        print(json.dumps({'frame':frames,'case':state.get('id'),'phase':state.get('phase'),'ready':state.get('ready'),'finished':state.get('finished')},ensure_ascii=True),flush=True)
                    if state.get('error'):raise RuntimeError(state['error'])
                    if state.get('finished') and ended is None:ended=now
                if ended and now-ended>=3:break
                if not win32gui.IsWindow(hwnd) or win32gui.GetWindowText(hwnd)!=args.title:raise RuntimeError('Recording target changed; refusing other window content')
                raw=capture(hwnd)
                if raw.std()<3:raise RuntimeError('Blank capture')
                scale=min(width/raw.shape[1],height/raw.shape[0]);resized=cv2.resize(raw,(round(raw.shape[1]*scale),round(raw.shape[0]*scale)))
                frame=np.full((height,width,3),(48,35,24),np.uint8);x=(width-resized.shape[1])//2;y=(height-resized.shape[0])//2;frame[y:y+resized.shape[0],x:x+resized.shape[1]]=resized
                writer.stdin.write(frame.tobytes());frames+=1
                key=(state.get('id'),state.get('phase'))
                if state.get('ready') and not state.get('finished') and key not in seen and events and frames/fps-events[-1]['time_s']>=1.0:
                    cv2.imwrite(str(RUN/'frames'/f'{state["index"]+1:02}-{key[0]}-{key[1]}.jpg'),frame,[cv2.IMWRITE_JPEG_QUALITY,92]);seen.add(key)
                time.sleep(max(0,started+frames/fps-time.monotonic()))
            if not state.get('finished'):raise RuntimeError('Tour did not finish within recording limit')
        except Exception as exc:problem=str(exc)
        finally:
            writer.stdin.close();writer.wait(timeout=30)
            receipt={'file':dest.name,'frames':frames,'fps':fps,'width':width,'height':height,'duration_s':frames/fps,'wall_s':round(time.monotonic()-started,2),'audio':False,'capture':'PrintWindow selected Chrome app viewport only','events':events,'complete':bool(state.get('finished')) and not problem and writer.returncode==0,'error':problem,'keyframes':len(seen)}
            (RUN/'capture-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf-8')
        if problem:raise RuntimeError(problem)
        if writer.returncode:raise RuntimeError('Encoder failed')
        print(json.dumps({k:v for k,v in receipt.items() if k!='events'},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
