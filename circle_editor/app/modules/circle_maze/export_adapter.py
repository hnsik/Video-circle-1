"""Bounded RGBA pipe export. Cancellation kills FFmpeg even when stdin is blocked."""
import math
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from .models import validate
from .renderer import Renderer,rgba_bytes
from circle_editor.app.core.media import binary,WINDOW

def export_animation(config,destination,duration=None,width=1080,height=1920,cancel=None,progress=None,tile=False,start=0.):
    cfg=validate(config);duration=duration or cfg["duration"];fps=cfg["fps"]
    if not .1<=duration<=3600:raise ValueError("Длительность анимации от 0,1 до 3600 секунд.")
    dest=Path(destination);dest.parent.mkdir(parents=True,exist_ok=True)
    estimate=width*height*fps*duration*.3
    if shutil.disk_usage(dest.parent).free<estimate+20_000_000:raise ValueError("Недостаточно места для прозрачного MOV.")
    from circle_editor.app.core.engine import Cancelled
    with tempfile.TemporaryDirectory(prefix="maze-",dir=dest.parent) as temp:
        partial=Path(temp)/"animation.mov";log=Path(temp)/"ffmpeg.log"
        cmd=[binary("ffmpeg"),"-nostdin","-v","error","-y","-threads","2","-f","rawvideo","-pix_fmt","rgba",
             "-s",f"{width}x{height}","-r",str(fps),"-i","pipe:0","-an","-c:v","prores_ks",
             "-profile:v","4","-pix_fmt","yuva444p10le","-threads","2","-vendor","apl0",str(partial)]
        renderer=Renderer(cfg);count=math.ceil(duration*fps-1e-9);finished=threading.Event()
        with log.open("wb") as err:
            proc=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=err,**WINDOW)
            def watch():
                while not finished.wait(.08):
                    if cancel and cancel.is_set():
                        if proc.poll() is None:proc.kill()
                        return
            watcher=threading.Thread(target=watch,daemon=True);watcher.start()
            try:
                for i in range(count):
                    if cancel and cancel.is_set():raise Cancelled("Обработка отменена.")
                    frame=renderer.tile(start+i/fps,width,cancel) if tile else renderer.frame(start+i/fps,width,height,cancel)
                    proc.stdin.write(rgba_bytes(frame))
                    if progress and i%max(1,fps//5)==0:progress(i/count)
                proc.stdin.close();proc.wait()
                if cancel and cancel.is_set():raise Cancelled("Обработка отменена.")
                if proc.returncode:raise ValueError("FFmpeg не смог записать прозрачный MOV.")
            except BrokenPipeError:
                if cancel and cancel.is_set():raise Cancelled("Обработка отменена.")
                raise ValueError("Ошибка FFmpeg при записи MOV. Проверьте папку и свободное место.")
            finally:
                if proc.poll() is None:proc.kill();proc.wait()
                if proc.stdin and not proc.stdin.closed:
                    try:proc.stdin.close()
                    except BrokenPipeError:pass
                finished.set();watcher.join()
        result=subprocess.run([binary("ffprobe"),"-v","error","-select_streams","v:0","-show_entries",
                               "stream=codec_name,pix_fmt,width,height,nb_frames","-of","json",str(partial)],
                              capture_output=True,timeout=30,**WINDOW)
        import json
        streams=json.loads(result.stdout).get("streams",[])
        if result.returncode or not streams or streams[0]["codec_name"]!="prores" or not streams[0]["pix_fmt"].startswith("yuva"):
            raise ValueError("Выходной файл не содержит ожидаемую прозрачность ProRes 4444.")
        if int(streams[0].get("nb_frames",count))!=count:raise ValueError("FFmpeg записал неполную анимацию.")
        if cancel and cancel.is_set():raise Cancelled("Обработка отменена.")
        os.replace(partial,dest)
        if progress:progress(1.)
