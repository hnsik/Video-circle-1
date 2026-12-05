"""Bounded, seekable preview windows; never render an entire source to start playback."""
import hashlib
import json
import math
from pathlib import Path
from circle_editor.app.core.engine import render, Cancelled
from circle_editor.app.core.media import probe

WINDOW_SECONDS = 4.

class ProxyCache:
    def __init__(self, folder):
        self.folder=Path(folder);self.folder.mkdir(exist_ok=True)
    def get(self, source, state, selected, position, cancel):
        total=probe(source)['duration']+state['circle']['fade']
        start=math.floor(min(max(0.,position),max(0.,total-.04))/WINDOW_SECONDS)*WINDOW_SECONDS
        length=min(WINDOW_SECONDS,total-start)
        paths=[source,selected[0],selected[1],state['banner']['path'] if state['banner']['enabled'] else '']
        stamps=[(p,Path(p).stat().st_mtime_ns,Path(p).stat().st_size) for p in paths if p]
        key=hashlib.sha256(json.dumps([state,selected,stamps,start],sort_keys=True).encode()).hexdigest()
        dest=self.folder/(key+'.mp4')
        if cancel.is_set():raise Cancelled()
        if not dest.exists():render(source,state,selected,dest,cancel,width=360,start=start,length=length)
        dest.touch()
        for old in sorted(self.folder.glob('*.mp4'),key=lambda f:f.stat().st_mtime,reverse=True)[8:]:
            try:old.unlink()
            except OSError:pass
        return str(dest),start,start+length,total
