"""Cache decoded layer frames by timestamp. Moving a layer never decodes it again."""
import hashlib
import json
import math
import subprocess
import time
from pathlib import Path
from PIL import Image
from circle_editor.app.core.layers import text_layer
from circle_editor.app.core.media import binary,probe,WINDOW
from circle_editor.app.core.engine import Cancelled

def plates(source,s,choice,folder,at,token):
    folder=Path(folder); width,height=360,640
    frame=math.floor(max(0,at)*s['fps']+1e-7)/s['fps']
    def cached(keys):
        return folder/(hashlib.sha256(json.dumps(keys,sort_keys=True).encode()).hexdigest()+'.png')
    def decode(path,sec,vf,loop=False,transparent=False):
        info=probe(path); dur=info['duration']
        if loop:sec%=dur
        sec=min(max(sec,0),max(0,dur-1/max(1,info['fps'])))
        dest=cached([path,Path(path).stat().st_mtime_ns,sec,vf])
        if not dest.exists():
            if token.is_set(): raise Cancelled()
            cmd=[binary('ffmpeg'),'-v','error','-y','-threads','2','-ss',str(sec),'-i',path,
                 '-map',f"0:{info['video']}",'-vf',vf,'-frames:v','1','-threads','1',str(dest)]
            p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**WINDOW)
            deadline=time.monotonic()+40
            try:
                while True:
                    if token.is_set():raise Cancelled()
                    if time.monotonic()>deadline:raise ValueError('Получение кадра заняло слишком много времени.')
                    try:
                        _,stderr=p.communicate(timeout=.1);break
                    except subprocess.TimeoutExpired:pass
            finally:
                if p.poll() is None:p.kill();p.communicate()
                if token.is_set():dest.unlink(missing_ok=True)
            if p.returncode or not dest.is_file():
                dest.unlink(missing_ok=True)
                raise ValueError('Не удалось получить кадр предпросмотра. '+stderr.decode(errors='replace')[-500:])
        return dest.as_uri()
    bg,_,offset=choice
    out={'source':decode(source,frame,
                         'scale=1024:1024:force_original_aspect_ratio=decrease,setsar=1'),
         'background':decode(bg,offset+frame,f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1',True) if bg else '',
         'banner':'','texts':[]}
    b=s['banner']
    if b['enabled']:
        angle=math.radians(b['rotation'])
        w=max(2,round(width*b['width']/2)*2)
        vf=(f"crop=iw*{1-b['left']-b['right']}:ih*{1-b['top']-b['bottom']}:iw*{b['left']}:ih*{b['top']},"
            f"format=rgba,colorkey=0x{b['key'][1:]}:{b['similarity']}:{b['softness']},scale={w}:-2,"
            f"rotate={angle}:ow=rotw({angle}):oh=roth({angle}):c=none,colorchannelmixer=aa={b['opacity']}")
        out['banner']=decode(b['path'],frame,vf,True,True)
        from urllib.parse import urlsplit
        from urllib.request import url2pathname
        with Image.open(folder / Path(urlsplit(out['banner']).path).name) as keyed:
            if b['rotation']==0 and b['opacity']>.5 and keyed.convert('RGBA').getchannel('A').getextrema()[0]>32:
                out['keyWarning']='На этом кадре фон остался непрозрачным. Проверьте цвет ключа и порог.'

    for t in s['texts']:
        if token.is_set():raise Cancelled()
        dest=cached(['text',dict(t,x=0,y=0)])
        if not dest.exists():
            text_layer([dict(t,x=0,y=0)],width,height,dest)
            with Image.open(dest) as pic:
                box=pic.getbbox()
                thumb=pic.crop((0,0,min(width,math.ceil(t['width']*width)+4),max(1,box[3] if box else 1)))
            thumb.save(dest)
        out['texts'].append(dest.as_uri())
    if token.is_set():raise Cancelled()
    # Keep active layers and recent seek positions, bound older preview frames on disk.
    active={v for v in [out['source'],out['background'],out['banner'],*out['texts']] if v}
    files=sorted(folder.glob('*.png'),key=lambda f:f.stat().st_mtime,reverse=True)
    for old in files[120:]:
        if old.as_uri() not in active:
            try:old.unlink()
            except OSError:pass
    return out
