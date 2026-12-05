"""Readable ring layouts; dimensions are normalized for any export resolution."""
import copy
from .models import default_config,generate,paint,validate

LAYOUTS=[('Компактный — 4 кольца',.44,4,.065),('Средний — 5 колец',.58,5,.060),('Крупный — 6 колец',.72,6,.055),('Максимальный — 7 колец',.86,7,.050)]

def layouts():
    out=[]
    for name,width,count,thickness in LAYOUTS:
        cfg=default_config();cfg.update(enabled=True,width=width,x=(1-width)/2,y=.52)
        cfg=generate(cfg,count,.22,.86,thickness,1)
        for r in cfg['rings']:
            r['fill']=paint(['#33ff96','#f5ff57'])
            r['outline']=paint(['#111725'],'solid',1.,.008)
        out.append((name,validate(cfg)))
    return out

def edit_geometry(cfg,count,thickness_px,gap_px):
    cfg=copy.deepcopy(cfg);scale=1080*cfg['width']/2
    thick=thickness_px/scale;gap=gap_px/scale
    outer=.86;inner=outer-(count-1)*(thick+gap)
    if inner<.1:
        raise ValueError('Кольца не помещаются. Уменьшите число колец, толщину или промежуток; либо увеличьте размер лабиринта.')
    if not .003<=thick<=.12:
        raise ValueError('Толщина слишком велика или мала для этого размера лабиринта.')
    result=generate(cfg,count,inner,outer,thick,len(cfg['balls']))
    for i,r in enumerate(result['rings']):
        old=cfg['rings'][min(i,len(cfg['rings'])-1)]
        for key in old:
            if key not in ('radius','thickness'):r[key]=copy.deepcopy(old[key])
    for i,b in enumerate(result['balls']):
        for key,value in cfg['balls'][i].items():
            if key not in ('radius','x','y'):b[key]=copy.deepcopy(value)
    return validate(result)
