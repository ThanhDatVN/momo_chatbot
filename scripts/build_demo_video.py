"""Edit actual captured app footage, produce subtitles, and decode-check the final MP4."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import cv2
from PIL import Image, ImageDraw
from scripts.demo_kit import ROOT, OUTPUT, RUNTIME, dump


def main():
    sys.path.insert(0,str(RUNTIME/'media-tools'))
    import imageio_ffmpeg
    ffmpeg=imageio_ffmpeg.get_ffmpeg_exe();shots=RUNTIME/'shots'
    # Recorded scenes only. Keep ten seconds of the generation click/wait; cut the remaining wait.
    segments=[('01-overview',0,15),('02-ai',10,10),('03b-ai-result',0,15),('04-quote',0,25),
        ('05-policy',0,25),('06-care',0,25),('07-data',0,25),('08-roles',0,15),('09-end',0,10)]
    rendered=[];timeline=[];cursor=0
    def stamp(seconds):
        millis=round(seconds*1000);h,millis=divmod(millis,3600000);m,millis=divmod(millis,60000);s,ms=divmod(millis,1000)
        return f'{h:02}:{m:02}:{s:02},{ms:03}'
    for name,start,duration in segments:
        meta=json.loads((shots/(name+'.json')).read_text(encoding='utf-8'))
        source=shots/(name+'.mp4');dest=shots/(name+'-edit.mp4')
        subprocess.run([ffmpeg,'-y','-v','error','-ss',str(start),'-i',str(source),'-t',str(duration),'-an',
            '-c:v','libx264','-preset','veryfast','-crf','20','-pix_fmt','yuv420p','-r','10',str(dest)],check=True)
        rendered.append(dest)
        timeline.append({'scene':name,'start_s':cursor,'end_s':cursor+duration,'raw_in_s':start,'raw_duration_s':meta['duration_s'],
            'caption':meta['caption'],'raw_sha256':sha256(source.read_bytes()).hexdigest()})
        cursor+=duration
    listing=shots/'concat.txt'
    listing.write_text('\n'.join("file '"+str(p).replace('\\','/')+"'" for p in rendered),encoding='utf-8')
    final=OUTPUT/'Momo-demo.mp4'
    subprocess.run([ffmpeg,'-y','-v','error','-f','concat','-safe','0','-i',str(listing),'-c','copy','-movflags','+faststart',str(final)],check=True)
    subprocess.run([ffmpeg,'-v','error','-i',str(final),'-f','null','-'],check=True,capture_output=True)
    cap=cv2.VideoCapture(str(final));frames=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));fps=cap.get(cv2.CAP_PROP_FPS)
    assert frames==round(cursor*10) and fps==10,(frames,fps)
    thumbnails=[]
    for scene in timeline:
        at=(scene['start_s']+scene['end_s'])/2
        cap.set(cv2.CAP_PROP_POS_MSEC,at*1000);ok,frame=cap.read();assert ok
        cv2.imwrite(str(shots/(scene['scene']+'-final.png')),frame)
        img=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB));img.thumbnail((480,270));thumbnails.append((scene['scene'],img))
    cap.release()
    sheet=Image.new('RGB',(1440,870),'#dde7ea');draw=ImageDraw.Draw(sheet)
    for i,(name,img) in enumerate(thumbnails):
        x=(i%3)*480;y=(i//3)*290;sheet.paste(img,(x,y));draw.text((x+8,y+273),name,fill='#153b44')
    sheet.save(RUNTIME/'video-contact-sheet.jpg')
    srt='\n\n'.join(f'{i}\n{stamp(s["start_s"])} --> {stamp(s["end_s"])}\n{s["caption"]}' for i,s in enumerate(timeline,1))+'\n'
    (OUTPUT/'Momo-demo.srt').write_text(srt,encoding='utf-8')
    (OUTPUT/'Momo-demo.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(f'{stamp(s["start_s"]).replace(",",".")} --> {stamp(s["end_s"]).replace(",",".")}\n{s["caption"]}' for s in timeline)+'\n',encoding='utf-8')
    manifest={'format':'momo-demo-video-1','actual_ui_capture':True,'capture_scope':'selected dedicated Chrome window, application viewport only',
        'editing':'scene cuts and 30 seconds of model-wait footage omitted; no fabricated UI or generated result images',
        'audio':False,'subtitles':'Vietnamese, burned-in and SRT/VTT','width':1600,'height':900,'fps':fps,'frames':frames,
        'duration_s':frames/fps,'all_frames_decode_passed':True,'visual_review_pending':True,'scenes':timeline,
        'bytes':final.stat().st_size,'sha256':sha256(final.read_bytes()).hexdigest(),
        'human_acceptance':False,'external_submission':False}
    dump(OUTPUT/'video-manifest.json',manifest)
    print(json.dumps({k:v for k,v in manifest.items() if k!='scenes'}))


if __name__=='__main__':main()
