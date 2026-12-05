import hashlib
import json
import os
import subprocess
import time
import tempfile
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from core import runtime

WINDOW = dict(creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
def binary(name):
    return runtime.find_binary(name) or name

def probe(path):
    path=str(path)
    if not Path(path).is_file():raise ValueError(f"Файл недоступен. Добавьте его повторно: {path}")
    stat=Path(path).stat()
    return dict(_probe_cached(path,stat.st_mtime_ns,stat.st_size))

@lru_cache(maxsize=256)
def _probe_cached(path,mtime,size):
    p=subprocess.run([binary('ffprobe'),'-v','error','-show_streams','-show_format','-of','json',path],
                     capture_output=True,timeout=30,**WINDOW)
    if p.returncode: raise ValueError("Файл повреждён или формат не поддерживается: "+str(path))
    data=json.loads(p.stdout)
    streams=data['streams']
    video=next((v for v in streams if v['codec_type']=='video' and not v.get('disposition',{}).get('attached_pic')), {})
    audio=next((a for a in streams if a['codec_type']=='audio'),{})
    track=video or audio
    duration=track.get('duration')
    if duration in (None,'N/A'):
        tag=track.get('tags',{}).get('DURATION','')
        if tag:
            h,m,sec=tag.split(':');duration=int(h)*3600+int(m)*60+float(sec)
        else:duration=data['format'].get('duration',0)
    dur=float(duration)
    if dur<=0: raise ValueError("Не удалось определить длительность: "+str(path))
    return dict(name=Path(path).name,duration=dur,w=video.get('width',0),h=video.get('height',0),
                fps=float(Fraction(video['avg_frame_rate'])) if video.get('avg_frame_rate') not in (None,'0/0') else 0,
                video=video.get('index',-1),audio=audio.get('index',-1),
                offset=float(audio.get('start_time',0))-float(video.get('start_time',0)),
                vcodec=video.get('codec_name',''),acodec=audio.get('codec_name',''))

def inspect(path,kind,cache,cancel=None):
    i=probe(path)
    audio=kind in ('music','sfx')
    if (i['audio'] if audio else i['video'])<0: raise ValueError("В файле отсутствует нужная дорожка: "+path)
    # Fast import: ffprobe has already validated the container and stream metadata.
    # Do not decode the entire file here. Full decoding belongs to rendering or
    # an explicit integrity-check operation, not the media-library import path.
    if cancel and cancel.is_set():
        raise ValueError('Импорт отменён: '+path)
    if not audio:
        tag=hashlib.sha256((path+str(Path(path).stat().st_mtime_ns)).encode()).hexdigest()
        thumb=cache/(tag+'.jpg')
        if not thumb.exists():
            p=subprocess.run([binary('ffmpeg'),'-v','error','-y','-i',path,'-map',f"0:{i['video']}",
                              '-frames:v','1','-vf','scale=160:160:force_original_aspect_ratio=decrease',
                              '-threads','1',str(thumb)],capture_output=True,timeout=45,**WINDOW)
            if p.returncode or not thumb.exists(): raise ValueError("Не удалось декодировать видео: "+path)
        i['thumb']=thumb.as_uri()
    return i
