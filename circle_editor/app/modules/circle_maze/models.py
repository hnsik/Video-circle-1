"""Versioned JSON configuration in a local world with centre (0, 0)."""
import copy
import math
import random
import re

SCHEMES = {
    "Classic Pink": ["#ff64b5", "#ffb8de"], "Neon Purple": ["#8e43ff", "#ed76ff"],
    "Electric Blue": ["#007aff", "#65a9ff"], "Cyan Glow": ["#00dabb", "#a2fff2"],
    "Rainbow": ["#ff365a", "#ffba36", "#5cff8b", "#27c6ff", "#af5cff"],
    "Gold": ["#885415", "#ffe9a0", "#dca73c"], "Orange Fire": ["#ff3e24", "#ffba44"],
    "Green Neon": ["#32e75d", "#e8ed59"], "Red Neon": ["#ff164e", "#ff7998"],
    "Pastel": ["#ffc7dd", "#b5b8ff", "#aef2e5"], "Ice Blue": ["#93caff", "#effcff"],
    "Dark Neon": ["#6334ad", "#dc44bb", "#36dcca"],
}
GRADIENTS = ["solid", "linear", "radial", "angular", "rainbow", "multicolor", "animated", "custom"]

def paint(colors=None, kind="linear", opacity=1., width=.006):
    colors = colors or SCHEMES["Green Neon"]
    return dict(kind=kind, stops=[dict(pos=i/max(1,len(colors)-1),color=c) for i,c in enumerate(colors)],
                opacity=opacity, width=width, angle=90., speed=.12, intensity=.5)

def ring(radius, index=0):
    return dict(radius=radius, thickness=.018, holes=1, offsets=[0.], gap=65., angle=index*15.,
                omega=22. if index%2==0 else -17., rounded=True,
                fill=paint(), outline=paint(["#c8fb4f"],"solid",1.,.003),
                inner=paint(["#11402f"],"solid",0.,.002),
                glow=paint(["#72ef94"],"solid",0.,.015),
                shadow=paint(["#000000"],"solid",0.,.012))

def ball(index=0):
    return dict(radius=.027, mass=1., x=(index%4-1.5)*.065, y=(index//4-2)*.065,
                vx=.2, vy=.05, maxSpeed=1.8, impactBoost=.5, restitution=.85, friction=.12, gravity=1.,
                fill=paint(["#ff213e","#ff9687"],"radial"), glow=paint(["#ff4165"],"solid",.25,.03),
                shadow=paint(["#000000"],"solid",.3,.01), trail=.25, trailLength=.45,
                squash=.18, pulse=.025, colorSpeed=0.)

def default_config():
    rings=[ring(.30+i*.075,i) for i in range(8)]
    balls=[ball()];balls[0].update(x=0.,y=-.08)
    return dict(version=1, enabled=False, x=.18, y=.59, width=.64, rotation=0., opacity=1.,
                order="above", seed=1729, mode="controlled", gravity=1.2, drag=.03,
                ballCollisions=True, passRule="first", fade=.35, shrink=0., flash=.3, particles=0,
                cycle="repeat", cycleColors=False, transition=.4, duration=15., fps=30,
                batch="same", batchCount=3,
                randomize=["holes","rotation","velocities","colors"],
                rings=rings, balls=balls)

def _merge(default, data):
    out=copy.deepcopy(default)
    if not isinstance(data,dict):raise ValueError("Настройки лабиринта должны быть объектом JSON.")
    for key in default.keys() & data.keys():
        value=data[key]
        if isinstance(default[key],dict):out[key]=_merge(default[key],value)
        else:out[key]=copy.deepcopy(value)
    return out

def validate(data):
    cfg=_merge(default_config(),data)
    if cfg["version"]!=1:raise ValueError("Версия настроек лабиринта не поддерживается.")
    def num(obj,key,lo,hi):
        v=obj[key]
        if isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) or not lo<=v<=hi:
            raise ValueError(f"Параметр «{key}» должен быть от {lo} до {hi}.")
    def choice(key,values):
        if cfg[key] not in values:raise ValueError("Неизвестный режим: "+key)
    for key,lo,hi in [("seed",0,2147483647),("x",-2,2),("y",-2,2),("width",.02,3),
                     ("rotation",-360,360),("opacity",0,1),("gravity",-8,8),("drag",0,5),
                     ("fade",.1,2),("shrink",0,.3),("flash",0,1),("particles",0,60),
                     ("transition",.1,3),("duration",.1,3600),("batchCount",1,100)]:
        num(cfg,key,lo,hi)
    for key in ("seed","particles","batchCount"):
        if int(cfg[key])!=cfg[key]:raise ValueError("Требуется целое число: "+key)
        cfg[key]=int(cfg[key])
    for key in ("enabled","ballCollisions","cycleColors"):
        if type(cfg[key]) is not bool:raise ValueError("Требуется переключатель: "+key)
    choice("mode",("physical","controlled"));choice("cycle",("repeat","random"))
    choice("passRule",("first","all"));choice("batch",("same","random","custom"))
    choice("order",("under","above","top"));choice("fps",(30,60))
    if not isinstance(cfg["randomize"],list) or any(x not in
        ("count","holes","rotation","ballCount","colors","gradients","velocities","physics") for x in cfg["randomize"]):
        raise ValueError("Некорректный список случайных параметров.")
    if not isinstance(cfg["rings"],list) or not 1<=len(cfg["rings"])<=30:raise ValueError("Допустимо от 1 до 30 колец.")
    if not isinstance(cfg["balls"],list) or not 1<=len(cfg["balls"])<=20:raise ValueError("Допустимо от 1 до 20 шариков.")
    def style(p):
        p=_merge(paint(),p)
        if p["kind"] not in GRADIENTS:raise ValueError("Неизвестный градиент.")
        for k,l,h in [("opacity",0,1),("width",0,.15),("speed",-3,3),("angle",-360,360),("intensity",0,3)]:num(p,k,l,h)
        if not isinstance(p["stops"],list) or not 1<=len(p["stops"])<=12:raise ValueError("Градиент содержит от 1 до 12 точек.")
        for stop in p["stops"]:
            num(stop,"pos",0,1)
            if not re.fullmatch(r"#[0-9a-fA-F]{6}",str(stop.get("color",""))):raise ValueError("Укажите цвет HEX #RRGGBB.")
        p["stops"]=sorted(p["stops"],key=lambda v:v["pos"])
        if len({v['pos'] for v in p['stops']})!=len(p['stops']):raise ValueError("Точки градиента должны иметь разные позиции.")
        return p
    cfg["balls"]=[_merge(ball(i),v) for i,v in enumerate(cfg["balls"])]
    for b in cfg["balls"]:
        for key,lo,hi in [("radius",.003,.15),("mass",.01,100),("x",-1,1),("y",-1,1),
                         ("vx",-4,4),("vy",-4,4),("maxSpeed",.05,4),("restitution",0,1),("impactBoost",0,2),
                         ("friction",0,1),("gravity",0,3),("trail",0,1),("trailLength",0,2),
                         ("squash",0,.4),("pulse",0,.2),("colorSpeed",-3,3)]:num(b,key,lo,hi)
        for key in ("fill","glow","shadow"):b[key]=style(b[key])
    cfg["rings"]=[_merge(dict(ring(.5,i),offsets=[j*360/max(1,int(v.get("holes",1))) for j in range(max(1,min(4,int(v.get("holes",1)))))]),v) for i,v in enumerate(cfg["rings"])]
    if any(cfg["rings"][i]["radius"]>=cfg["rings"][i+1]["radius"] for i in range(len(cfg["rings"])-1)):
        raise ValueError("Радиусы колец должны возрастать из центра наружу.")
    maxball=max(b["radius"] for b in cfg["balls"])
    for i,r in enumerate(cfg["rings"]):
        for key,lo,hi in [("radius",.06,.91),("thickness",.003,.12),("gap",4,160),
                         ("angle",-360,360),("omega",-180,180),("holes",1,4)]:num(r,key,lo,hi)
        if int(r["holes"])!=r["holes"]:raise ValueError("Число отверстий должно быть целым.")
        r["holes"]=int(r["holes"])
        if not isinstance(r["offsets"],list) or len(r["offsets"])!=r["holes"]:
            raise ValueError("Число углов отверстий должно совпадать с числом отверстий.")
        for offset in r["offsets"]:
            if not isinstance(offset,(float,int)) or not math.isfinite(offset):raise ValueError("Некорректный угол отверстия.")
        r["offsets"]=sorted(v%360 for v in r["offsets"])
        for left,right in zip(r["offsets"],r["offsets"][1:]+[r["offsets"][0]+360]):
            if right-left<r["gap"]+4:raise ValueError("Отверстия пересекаются. Раздвиньте их углы.")
        if r["gap"]>=360/r["holes"]-4:raise ValueError("Отверстия перекрывают друг друга.")
        if type(r["rounded"]) is not bool:raise ValueError("Некорректный тип края.")
        if 2*r["radius"]*math.sin(math.radians(r["gap"])/2)<2*maxball+r["thickness"]+.004:
            raise ValueError("Отверстие слишком узкое для выбранных шариков.")
        if i:
            prev=cfg["rings"][i-1]
            if r["radius"]-prev["radius"]-(r["thickness"]+prev["thickness"])/2<2*maxball+.003-1e-9:
                raise ValueError("Между кольцами недостаточно места для шарика. Уменьшите шарики или толщину колец.")
        for key in ("fill","outline","inner","glow","shadow"):r[key]=style(r[key])
    first=cfg["rings"][0]
    for i,b in enumerate(cfg["balls"]):
        if math.hypot(b["x"],b["y"])+b["radius"]>=first["radius"]-first["thickness"]/2:
            raise ValueError("Начальная позиция шарика должна быть внутри первого кольца.")
        for prev in cfg["balls"][:i]:
            if math.hypot(b["x"]-prev["x"],b["y"]-prev["y"])<b["radius"]+prev["radius"]+.001:
                raise ValueError("Начальные позиции шариков пересекаются.")
    return cfg

def generate(cfg,count,inner,outer,thickness,ball_count=None):
    cfg=copy.deepcopy(cfg)
    if not 1<=int(count)<=30:raise ValueError("Число колец от 1 до 30.")
    count=int(count);rng=random.Random(cfg["seed"])
    step=(outer-inner)/max(1,count-1)
    radius=min(.027,max(.003,(step-thickness-.006)/2.2)) if count>1 else .027
    cfg["rings"]=[]
    for i in range(count):
        r=ring(inner+i*step,i);r["thickness"]=thickness;r["angle"]=rng.uniform(0,360)
        cfg["rings"].append(r)
    n=len(cfg["balls"]) if ball_count is None else int(ball_count)
    cfg["balls"]=[]
    for i in range(n):
        b=ball(i);b["radius"]=radius
        angle=2*math.pi*i/max(1,n)
        spread=0 if n==1 else min(inner*.65,radius*max(2,n/math.pi+1))
        b.update(x=spread*math.cos(angle),y=spread*math.sin(angle))
        cfg["balls"].append(b)
    return validate(cfg)

def variation(cfg,index):
    cfg=validate(cfg)
    if cfg["batch"]=="same":return cfg
    rng=random.Random(cfg["seed"]+index*104729)
    keys=cfg["randomize"] if cfg["batch"]=="custom" else ["count","holes","rotation","ballCount","colors","gradients","velocities","physics"]
    seed=(cfg["seed"]+index*104729+1)%2147483647
    cfg["seed"]=seed
    if "count" in keys:
        old=cfg["rings"]
        inner=old[0]["radius"];outer=old[-1]["radius"] if len(old)>1 else max(inner,.86)
        ball_size=max(b["radius"] for b in cfg["balls"])
        thickness=max(r["thickness"] for r in old)
        maximum=max(1,min(12,1+int((outer-inner)/(2*ball_size+thickness+.003))))
        count=rng.randint(1,maximum)
        cfg["rings"]=[]
        for i in range(count):
            radius=inner+(outer-inner)*i/max(1,count-1)
            template=min(old,key=lambda r:abs(r["radius"]-radius))
            cfg["rings"].append(dict(copy.deepcopy(template),radius=radius))
    if "ballCount" in keys:
        # Retain the user's ring geometry and ball properties when only population is randomized.
        old=cfg["balls"];inner=cfg["rings"][0]
        radius=max(b["radius"] for b in old)
        space=inner["radius"]-inner["thickness"]/2-radius-.003
        possible=[n for n in range(1,5) if n==1 or 2*space*math.sin(math.pi/n)>2*radius+.002]
        count=rng.choice(possible)
        spread=0 if count==1 else min(space,(2*radius+.004)/(2*math.sin(math.pi/count)))
        cfg["balls"]=[]
        for i in range(count):
            b=copy.deepcopy(old[i%len(old)])
            b.update(x=spread*math.cos(i*math.tau/count),y=spread*math.sin(i*math.tau/count))
            cfg["balls"].append(b)
    for r in cfg["rings"]:
        if "holes" in keys:
            count=rng.randint(1,3)
            r.update(holes=count,offsets=[i*360/count for i in range(count)],gap=rng.uniform(55,80),angle=rng.uniform(0,360))
        if "rotation" in keys:r["omega"]=rng.choice([-1,1])*rng.uniform(10,45)
    if "colors" in keys:
        colors=rng.choice(list(SCHEMES.values()))
        for r in cfg["rings"]:r["fill"]["stops"]=paint(colors)["stops"]
    if "gradients" in keys:
        for r in cfg["rings"]:r["fill"]["kind"]=rng.choice(GRADIENTS)
    for b in cfg["balls"]:
        if "velocities" in keys:b.update(vx=rng.uniform(-.4,.4),vy=rng.uniform(-.4,.4))
        if "physics" in keys:b.update(restitution=rng.uniform(.65,.95),friction=rng.uniform(.03,.3))
    return validate(cfg)
