"""Capture-only recorder for a uniquely named demo Chrome window; never injects UI input."""
import argparse
import ctypes
import json
from pathlib import Path
import subprocess
import sys
import time
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import win32gui
import win32ui
from scripts.demo_kit import ROOT, RUNTIME, OUTPUT


def capture(hwnd):
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    width, height = right-left, bottom-top
    dc = win32gui.GetWindowDC(hwnd)
    source = win32ui.CreateDCFromHandle(dc); memory = source.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap(); bitmap.CreateCompatibleBitmap(source, width, height)
    memory.SelectObject(bitmap)
    try:
        if not ctypes.windll.user32.PrintWindow(hwnd, memory.GetSafeHdc(), 2):
            raise RuntimeError('Window capture failed; no desktop fallback allowed')
        pixels = np.frombuffer(bitmap.GetBitmapBits(True), dtype=np.uint8).reshape(height, width, 4)
        # Exclude browser profile, tabs, URL bar and window shadow. Only the app viewport is recorded.
        dpi = ctypes.windll.user32.GetDpiForWindow(hwnd) or 96
        return pixels[dpi:height-round(8*dpi/96), round(8*dpi/96):width-round(8*dpi/96), :3].copy()
    finally:
        win32gui.DeleteObject(bitmap.GetHandle()); memory.DeleteDC(); source.DeleteDC(); win32gui.ReleaseDC(hwnd, dc)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--title', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--seconds', type=float, default=25)
    parser.add_argument('--caption', default='Dữ liệu giả lập · Thao tác trên ứng dụng đang chạy')
    parser.add_argument('--probe', action='store_true')
    args = parser.parse_args()
    ctypes.windll.user32.SetProcessDPIAware()
    matches = []
    win32gui.EnumWindows(lambda hwnd, _: matches.append(hwnd) if win32gui.GetWindowText(hwnd) == args.title and win32gui.GetClassName(hwnd) == 'Chrome_WidgetWin_1' else None, None)
    if len(matches) != 1: raise RuntimeError('Expected exactly one observed demo Chrome title')
    hwnd = matches[0]
    first = capture(hwnd)
    if first.std() < 3: raise RuntimeError('Blank capture; refusing to create video')
    shots = RUNTIME / 'shots'; shots.mkdir(exist_ok=True)
    cv2.imwrite(str(shots / (args.name + '-probe.png')), first)
    if args.probe:
        print(json.dumps({'probe': str(shots / (args.name + '-probe.png')), 'width': first.shape[1], 'height': first.shape[0]})); return
    sys.path.insert(0, str(RUNTIME / 'media-tools'))
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    dest = shots / (args.name + '.mp4')
    fps, width, height = 10, 1600, 900
    writer = subprocess.Popen([ffmpeg, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{width}x{height}', '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(dest)], stdin=subprocess.PIPE,
        creationflags=subprocess.CREATE_NO_WINDOW)
    font = ImageFont.truetype('C:/Windows/Fonts/arial.ttf', 25)
    bold = ImageFont.truetype('C:/Windows/Fonts/arialbd.ttf', 25)
    canvas = Image.new('RGB', (width, height), '#f1f5f7')
    draw = ImageDraw.Draw(canvas)
    draw.rectangle((0,0,width,60), fill='#103f48')
    draw.text((30,17), 'MOMO  |  DEMO THỰC TẾ', font=bold, fill='white')
    draw.text((1120,17), 'Dữ liệu hư cấu · AI local', font=font, fill='#b4f2dd')
    draw.rectangle((0,814,width,height), fill='#103f48')
    # Two lines max; preserve full Vietnamese glyphs in video captions.
    words = args.caption.split(); lines = ['']
    for word in words:
        proposed = (lines[-1] + ' ' + word).strip()
        if draw.textlength(proposed, font=font) > width - 60:
            lines.append(word)
        else: lines[-1] = proposed
    if len(lines) > 2: raise ValueError('Caption too long')
    for i,line in enumerate(lines): draw.text((30,825+i*31), line, font=font, fill='white')
    background = cv2.cvtColor(np.array(canvas), cv2.COLOR_RGB2BGR)
    frames = 0; started = time.monotonic(); last = first
    try:
        while frames < round(args.seconds * fps):
            if not win32gui.IsWindow(hwnd): raise RuntimeError('Demo window closed during capture')
            # Capture the selected window even when another window occludes it.
            last = capture(hwnd)
            scale = min(width/last.shape[1], 754/last.shape[0])
            resized = cv2.resize(last, (round(last.shape[1]*scale), round(last.shape[0]*scale)))
            frame = background.copy(); x=(width-resized.shape[1])//2; y=60+(754-resized.shape[0])//2
            frame[y:y+resized.shape[0],x:x+resized.shape[1]] = resized
            writer.stdin.write(frame.tobytes()); frames += 1
            if frames % (fps * 10) == 0: cv2.imwrite(str(shots / f'{args.name}-{frames//fps}s.png'), frame)
            time.sleep(max(0, started + frames/fps - time.monotonic()))
    finally:
        writer.stdin.close(); writer.wait(timeout=30)
    if writer.returncode: raise RuntimeError('Video encoding failed')
    (shots / (args.name + '.json')).write_text(json.dumps({'file': dest.name, 'frames': frames, 'fps': fps, 'duration_s': frames/fps,
        'wall_seconds': round(time.monotonic()-started,2), 'capture': 'PrintWindow selected Chrome only', 'audio': False,
        'caption': args.caption, 'width':width, 'height':height}, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'video': str(dest), 'duration_s': frames/fps, 'frames': frames}))


if __name__ == '__main__': main()
