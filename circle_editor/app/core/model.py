"""Project schema. All layer positions use fractions of the finished frame."""
from pathlib import Path
from core import runtime
import math
import copy
import re
from circle_editor.app.core.safe_zone import BOUNDS
from circle_editor.app.modules.circle_maze.models import default_config,validate as validate_maze

ROOT = runtime.app_dir() / "circle_editor"
FONTS = {"Roboto": "roboto", "Montserrat": "montserrat", "Noto Sans": "notosans",
         "PT Sans": "ptsans", "Oswald": "oswald"}
PAN = dict(panX=0., panY=0.)
CIRCLE = dict(x=.18, y=.20, diameter=.64, zoom=1., panX=0., panY=0., fade=.75,
              fit="fill", matte="#000000", stroke=0., color="#ffffff", outside=False)
BANNER = dict(path="", enabled=False, x=.12, y=.58, width=.68, rotation=0.,
              opacity=1., key="#00ff00", similarity=.15, softness=.08,
              left=0., right=0., top=0., bottom=0., zone="shorts-1", autoZone=True,
              marginX=.10, marginY=.10, customZone=False, zoneLeft=.03, zoneTop=.13,
              zoneRight=.82, zoneBottom=.66)
TEXT = dict(value="Ваш текст", x=.08, y=.73, width=.84, size=72., font="Roboto",
            color="#ffffff", opacity=1., stroke=2., strokeColor="#101010",
            shadow=True, align="center")
DEFAULT = dict(maze=default_config(),circle=CIRCLE, banner=BANNER, texts=[], background="", randomBackground=False,
               music="", randomMusic=False, sourceVolume=1., backgroundVolume=0.,
               musicVolume=.5, crf=20, fps=30, sources=[], selected="", folder="")

def clean(raw):
    if not isinstance(raw, dict):
        raise ValueError("Настройки должны быть объектом JSON.")
    def merge(template, values):
        if not isinstance(values, dict):
            raise ValueError("Неверный формат параметров слоя.")
        out = copy.deepcopy(template)
        for k in template.keys() & values.keys():
            v, d = values[k], template[k]
            if isinstance(d, dict): out[k] = merge(d, v)
            elif isinstance(d, bool):
                if type(v) is not bool: raise ValueError("Ожидалось логическое значение: "+k)
                out[k] = v
            elif isinstance(d, (int,float)):
                if not isinstance(v,(int,float)) or not math.isfinite(v): raise ValueError("Некорректное число: "+k)
                out[k] = type(d)(v)
            elif isinstance(d,str):
                if not isinstance(v,str): raise ValueError("Ожидалась строка: "+k)
                out[k] = v
            elif isinstance(v,list): out[k] = copy.deepcopy(v)
            else: raise ValueError("Ожидался список: "+k)
        return out
    s = merge(DEFAULT, raw)
    # Existing projects retain the manual banner placement they already saved.
    if raw.get('banner') and 'autoZone' not in raw['banner']:
        s['banner']['autoZone']=False
    def bound(obj,k,lo,hi): obj[k]=min(hi,max(lo,obj[k]))
    c=s['circle']; b=s['banner']
    bound(c,'diameter',.04,1.); bound(c,'fade',.5,1.); bound(c,'zoom',.1,6.)  # Continue to read 3×–6× values saved by older versions.
    if c['fit'] not in ('fill','contain','matte'): raise ValueError('Неизвестный режим кадрирования.')
    if b['zone'] not in BOUNDS: raise ValueError('Неизвестная безопасная зона.')
    for key in ('marginX','marginY'): bound(b,key,0.,.49)
    for key in ('zoneLeft','zoneTop','zoneRight','zoneBottom'): bound(b,key,0.,1.)
    for k in ['panX','panY']: bound(c,k,-1.,1.)
    bound(c,'stroke',0.,40.)
    for k,span in [('x',c['diameter']),('y',c['diameter']*9/16)]:
        bound(c,k,-span+.01 if c['outside'] else 0.,.99 if c['outside'] else 1.-span)
    bound(b,'width',.02,2.); bound(b,'rotation',-180.,180.); bound(b,'opacity',0.,1.)
    bound(b,'similarity',.01,1.); bound(b,'softness',0.,1.)
    for k in ['left','right','top','bottom']: bound(b,k,0.,.48)
    for k in ['musicVolume','backgroundVolume','sourceVolume']: bound(s,k,0.,1.)
    bound(s,'crf',15,32); bound(s,'fps',12,60)
    if not all(isinstance(p,str) for p in s['sources']): raise ValueError("Некорректный список исходников.")
    s['texts']=[merge(TEXT,t) for t in s['texts']]
    for t in s['texts']:
        bound(t,'width',.05,1.); bound(t,'size',10.,250.); bound(t,'opacity',0.,1.); bound(t,'stroke',0.,20.)
        if t['font'] not in FONTS or t['align'] not in ('left','center','right'): raise ValueError("Неизвестный шрифт или выравнивание.")
    for color in [c['color'],c['matte'],b['key']]+[t[k] for t in s['texts'] for k in ('color','strokeColor')]:
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',color): raise ValueError("Укажите цвет в формате #RRGGBB.")
    positions = raw.get("sourcePan", {})
    if not isinstance(positions, dict):
        raise ValueError("Некорректные смещения исходников.")
    sources = set(s["sources"])
    s["sourcePan"] = {}
    for path, position in positions.items():
        if path in sources:
            pan = merge({key: c[key] for key in PAN}, position)
            for key in PAN:
                bound(pan, key, -1., 1.)
            s["sourcePan"][path] = pan
    s["maze"]=validate_maze(s["maze"])
    return s

def circle_for_source(state, source):
    return {**state["circle"], **state.get("sourcePan", {}).get(str(source), {})}


def preset(state,kind):
    if kind in ('circle','banner'): return {kind:copy.deepcopy(state[kind])}
    return {k:copy.deepcopy(v) for k,v in state.items() if k not in ('sources','selected','folder','sourcePan')}
