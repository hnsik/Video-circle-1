"""One graph serves preview frames, playable proxies and finished MP4s."""
import math
import os
import random
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from circle_editor.app.core.media import binary,probe,WINDOW
from circle_editor.app.core.model import circle_for_source, clean
from circle_editor.app.core.layers import circle_images,text_layer

class Cancelled(Exception): pass

def materials(s,backgrounds,music,rng=None,durations=None):
    rng=rng or random.SystemRandom()
    def choose(randomized,files,path,label):
        if not randomized: return path
        valid=[p for p in files if Path(p).is_file()]
        if not valid: raise ValueError('Библиотека пуста: '+label)
        return rng.choice(valid)
    bg=choose(s['randomBackground'],backgrounds,s['background'],'фон')
    audio=choose(s['randomMusic'],music,s['music'],'музыка')
    offset=0.
    if s['randomBackground']:
        length=(durations or {}).get(bg) or probe(bg)['duration']
        offset=rng.uniform(0,max(0,length-.1))
    return bg,audio,offset

def render(source,state,selected,dest,cancel=None,progress=None,width=1080,frame=None,start=0.,length=None):
    s=clean(state); c=circle_for_source(s, source); b=s['banner']; info=probe(source)
    if info['video']<0: raise ValueError("В исходнике нет видеодорожки.")
    fps=s['fps']; height=round(width*16/9); d=max(4,round(c['diameter']*width/2)*2)
    total=info['duration']+c['fade']
    start=min(max(0.,start),max(0.,total-1/fps))
    duration=min(total-start,length) if length is not None else total-start
    source_seek=min(start,max(0.,info['duration']-2/fps))
    dest=Path(dest); dest.parent.mkdir(parents=True,exist_ok=True)
    if shutil.disk_usage(dest.parent).free < max(8_000_000, duration*width*height*.16):
        raise ValueError("Недостаточно свободного места в папке результата.")
    bg,music,offset=selected
    with tempfile.TemporaryDirectory(prefix='vcs-',dir=dest.parent) as temp:
        tmp=Path(temp); cmd=[binary('ffmpeg'),'-nostdin','-xerror','-hide_banner','-loglevel','error','-y',
                             '-filter_complex_threads','2']; count=0
        def stream(path,options=()):
            nonlocal count
            cmd.extend([*options,'-threads','2','-i',str(path)]); count+=1
            return count-1
        src=stream(source,['-ss',str(source_seek)] if source_seek else ())
        filters=[]
        def vf(expr): filters.append(expr)
        audios=[]
        def audio(i,metadata,vol,delay=0):
            if frame is not None or metadata['audio']<0 or not vol: return
            label=f'a{len(audios)}'
            pre=f'atrim=start={-delay},' if delay<0 else ''
            vf(f"[{i}:{metadata['audio']}]{pre}asetpts=PTS-STARTPTS,aresample=48000:async=1,"
               f"aformat=channel_layouts=stereo,volume={vol},adelay={round(1000*max(0,delay))}:all=1,apad[{label}]")
            audios.append(f'[{label}]')
        audio(src,info,s['sourceVolume'],info['offset']+source_seek-start)
        if bg:
            meta=probe(bg); idx=stream(bg,['-stream_loop','-1','-ss',str((offset+start)%meta['duration'])])
            vf(f"[{idx}:{meta['video']}]setpts=PTS-STARTPTS,fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},setsar=1[base]")
            audio(idx,meta,s['backgroundVolume'],meta['offset'])
        else: vf(f'color=c=black:s={width}x{height}:r={fps}[base]')
        fit=c['fit']
        zoom=max(1.,c['zoom']) if fit=='fill' else c['zoom']
        scale=max(2,round(d*zoom/2)*2)
        if fit=='contain':
            limit=f'{d*zoom}/sqrt(iw*iw+ih*ih)'
            sizing=(f"w='max(2,trunc(iw*{limit}/2)*2)':"
                    f"h='max(2,trunc(ih*{limit}/2)*2)'")
        else:
            sizing=f"{scale}:{scale}:force_original_aspect_ratio=increase:force_divisible_by=2"
        pad=c['matte'] if fit=='matte' else '#000000'
        vx,vy=((1+c['panX'])/2,(1+c['panY'])/2)
        vf(f"[{src}:{info['video']}]setpts=PTS-STARTPTS,fps={fps},"
           f"scale={sizing},"
           f"crop=min(iw\\,{d}):min(ih\\,{d}):(iw-ow)*{vx}:(ih-oh)*{vy},"
           f"pad={d}:{d}:(ow-iw)*{vx}:(oh-ih)*{vy}:color={pad},setsar=1,"
           f"tpad=stop_duration={c['fade']}:stop_mode=clone,format=rgba[content]")
        circle_images(d,c['stroke']*width/1080,c['color'],tmp)
        mask=stream(tmp/'mask.png'); rim=stream(tmp/'rim.png')
        vf(f'[content][{mask}:v]alphamerge[disc]')
        vf(f"[disc][{rim}:v]overlay=format=rgb,format=rgba,setpts=PTS+{start}/TB,fade=t=in:st=0:d={c['fade']}:alpha=1,setpts=PTS-STARTPTS[circle]")
        vf(f"[base][circle]overlay=x={round(c['x']*width)}:y={round(c['y']*height)}[stage0]")
        stage='stage0'
        maze=s['maze']
        if maze['enabled']:
            from circle_editor.app.modules.circle_maze.export_adapter import export_animation
            from circle_editor.app.modules.circle_maze.renderer import Renderer
            if frame is not None:
                resource=tmp/'maze.png'
                Renderer(maze).frame(frame,width,height,cancel).save(str(resource))
                idx=stream(resource)
                filters.append(f'[{idx}:v]format=rgba[mazelayer]')
                mx=my=0
            else:
                side=max(4,round(maze['width']*width/2)*2)
                resource=tmp/'maze.mov'
                export_animation(dict(maze,fps=60 if fps>30 else 30),resource,duration,side,side,cancel,
                                 (lambda f:progress(f*.4)) if progress else None,tile=True,start=start)
                idx=stream(resource)
                angle=math.radians(maze['rotation'])
                filters.append(f'[{idx}:v]fps={fps},format=rgba,rotate={angle}:c=none,colorchannelmixer=aa={maze["opacity"]}[mazelayer]')
                mx=round(maze['x']*width);my=round(maze['y']*height)
            if maze['order']=='under':
                # Replace the base input before the existing circular-video composite.
                circle_index=next(i for i,f in enumerate(filters) if f.startswith('[base][circle]'))
                filters[circle_index:circle_index+1]=[
                    f'[base][mazelayer]overlay=x={mx}:y={my}[mazebase]',
                    filters[circle_index].replace('[base][circle]','[mazebase][circle]')]
            elif maze['order']=='above':
                vf(f'[stage0][mazelayer]overlay=x={mx}:y={my}[mazestage]')
                stage='mazestage'

        if b['enabled']:
            meta=probe(b['path']); idx=stream(b['path'],['-stream_loop','-1','-ss',str(start%meta['duration'])])
            w=max(2,round(width*b['width']/2)*2)
            angle=math.radians(b['rotation'])
            vf(f"[{idx}:{meta['video']}]setpts=PTS-STARTPTS,fps={fps},"
               f"crop=iw*{1-b['left']-b['right']}:ih*{1-b['top']-b['bottom']}:iw*{b['left']}:ih*{b['top']},"
               f"format=rgba,colorkey=0x{b['key'][1:]}:{b['similarity']}:{b['softness']},scale={w}:-2,"
               f"rotate={angle}:ow=rotw({angle}):oh=roth({angle}):c=none,colorchannelmixer=aa={b['opacity']}[ad]")
            vf(f"[{stage}][ad]overlay=x={round(b['x']*width)}:y={round(b['y']*height)}[stage1]")
            stage='stage1'
        if s['texts']:
            text_layer(s['texts'],width,height,tmp/'text.png')
            idx=stream(tmp/'text.png')
            vf(f'[{stage}][{idx}:v]overlay[stage2]'); stage='stage2'
        if maze['enabled'] and maze['order']=='top':
            vf(f'[{stage}][mazelayer]overlay=x={mx}:y={my}[mazetop]');stage='mazetop'
        if music and frame is None:
            meta=probe(music); idx=stream(music,['-stream_loop','-1','-ss',str(start%meta['duration'])]); audio(idx,meta,s['musicVolume'])
        if frame is None:
            if audios: vf(''.join(audios)+f'amix=inputs={len(audios)}:normalize=0,alimiter=limit=0.97:latency=1,atrim=duration={duration}[sound]')
            else: vf(f'anullsrc=r=48000:cl=stereo,atrim=duration={duration}[sound]')
        cmd+=['-filter_complex',';'.join(filters),'-map',f'[{stage}]']
        part=tmp/('frame.png' if frame is not None else 'video.mp4')
        if frame is not None:
            cmd+=['-ss',str(min(max(0,frame),max(0,duration-1/fps))),'-frames:v','1','-threads','1']
        else:
            cmd+=['-map','[sound]','-t',str(duration),'-c:v','libx264','-threads','3','-preset',
                  'ultrafast' if length is not None else 'veryfast','-crf',str(s['crf']),'-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',
                  '-movflags','+faststart']
        cmd+=['-progress','pipe:1','-nostats',str(part)]
        with (tmp/'error.log').open('w+b') as err:
            if cancel and cancel.is_set(): raise Cancelled("Обработка отменена.")
            p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=err,text=True,**WINDOW)
            def watch():
                while p.poll() is None:
                    if cancel and cancel.wait(.1):
                        if p.poll() is None: p.kill()
                        return
                    if cancel is None: time.sleep(.1)
            watcher=threading.Thread(target=watch,daemon=True); watcher.start()
            try:
                for line in p.stdout:
                    if progress and line.startswith('out_time_us='):
                        try: progress((.4 if maze['enabled'] and frame is None else 0)+min(.99,int(line.split('=')[1])/1e6/duration)*(.6 if maze['enabled'] and frame is None else 1))
                        except ValueError: pass
            finally:
                p.stdout.close(); p.wait(); watcher.join()
            if cancel and cancel.is_set(): raise Cancelled("Обработка отменена.")
            if p.returncode or not part.is_file():
                err.seek(0); raise ValueError("FFmpeg не смог обработать файл. Проверьте дорожки и параметры слоёв.\n"+err.read().decode(errors='replace')[-1800:])
        if frame is None:
            out=probe(part)
            if (out['w'],out['h'],out['vcodec'],out['acodec'])!=(width,height,'h264','aac') or abs(out['duration']-duration)>max(.08,1.5/fps):
                raise ValueError("Проверка готового MP4 не пройдена.")
        if cancel and cancel.is_set(): raise Cancelled("Обработка отменена.")
        os.replace(part,dest)

def reserve(folder,source):
    for n in range(1,100000):
        dest=Path(folder)/(Path(source).stem+'_circle'+('' if n==1 else f'_{n}')+'.mp4')
        try:
            with dest.open('xb'): pass
            return dest
        except FileExistsError: continue
    raise ValueError("Не удалось выбрать свободное имя результата.")
