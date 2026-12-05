"""Pure RGBA raster output. The editor and FFmpeg share these exact drawing routines."""
import math
from collections import OrderedDict
import json
from PySide6.QtCore import Qt,QPointF,QRectF
from PySide6.QtGui import QImage,QPainter,QPainterPath,QPen,QBrush,QColor,QLinearGradient,QRadialGradient,QConicalGradient
from .physics_engine import Simulation
from .models import validate,SCHEMES

def brush(style,rect,time,hue=0.):
    stops=style["stops"];kind=style["kind"]
    def color_at(hex_value):
        color=QColor(hex_value)
        if hue:
            h,s,v,a=color.getHsvF()
            color=QColor.fromHsvF((max(0,h)+hue)%1,s,v,a)
        return color
    if kind=="solid":return QBrush(color_at(stops[0]["color"]))
    cx,cy=rect.center().x(),rect.center().y();r=rect.width()/2
    angle=math.radians(style["angle"])
    if kind in ("angular","rainbow","animated"):
        gradient=QConicalGradient(cx,cy,style["angle"]+time*style["speed"]*360 if kind=="animated" else style["angle"])
    elif kind=="radial":
        gradient=QRadialGradient(cx-r*.25,cy-r*.3,r*1.4)
    else:
        dx,dy=math.cos(angle)*r,math.sin(angle)*r
        gradient=QLinearGradient(cx-dx,cy-dy,cx+dx,cy+dy)
    if kind=="rainbow":
        for i,color in enumerate(SCHEMES["Rainbow"]+[SCHEMES["Rainbow"][0]]):
            gradient.setColorAt(i/len(SCHEMES["Rainbow"]),QColor(color))
    else:
        for stop in stops:gradient.setColorAt(stop["pos"],color_at(stop["color"]))
    return QBrush(gradient)

def arc_path(ring,angle,scale=1.):
    radius=ring["radius"]*scale;rect=QRectF(-radius,-radius,2*radius,2*radius)
    path=QPainterPath();offsets=ring["offsets"]
    for offset,end in zip(offsets,offsets[1:]+[offsets[0]+360]):
        start=math.degrees(angle)+offset+ring["gap"]/2
        sector=end-offset
        path.arcMoveTo(rect,-start)
        path.arcTo(rect,-start,-(sector-ring["gap"]))
    return path

def stroke(painter,path,style,width,rect,time,opacity=1.,rounded=True):
    if width<=0 or style["opacity"]<=0:return
    painter.setOpacity(max(0,min(1,opacity*style["opacity"])))
    painter.setPen(QPen(brush(style,rect,time),width,Qt.SolidLine,Qt.RoundCap if rounded else Qt.FlatCap,Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush);painter.drawPath(path)

def draw_ball(p,b,x,y,t,alpha,fade_birth):
    spec=b["spec"];r=spec["radius"];rect=QRectF(x-r,y-r,2*r,2*r)
    if alpha<=0:return
    if spec["trail"]>0 and "trail" in b:
        trail=list(b["trail"]);length=max(.01,spec["trailLength"])
        for stamp,tx,ty in trail[::3]:
            age=t-stamp
            if age>length or age<0:continue
            opacity=(1-age/length)*spec["trail"]*alpha*.35
            p.setOpacity(opacity);p.setPen(Qt.NoPen)
            p.setBrush(brush(spec["fill"],QRectF(tx-r,ty-r,2*r,2*r),t,t*spec["colorSpeed"]))
            pr=r*(1-age/length)*.8
            p.drawEllipse(QPointF(tx,ty),pr,pr)
    shadow=spec["shadow"]
    if shadow["opacity"]:
        p.setOpacity(alpha*shadow["opacity"]);p.setPen(Qt.NoPen)
        p.setBrush(brush(shadow,rect,t));p.drawEllipse(rect.translated(.009,.013))
    glow=spec["glow"]
    for n in range(5,0,-1):
        grow=glow["width"]*n/5
        p.setOpacity(alpha*glow["opacity"]*glow["intensity"]*.1)
        p.setBrush(brush(glow,rect,t));p.setPen(Qt.NoPen)
        p.drawEllipse(rect.adjusted(-grow,-grow,grow,grow))
    p.save();p.translate(x,y)
    age=t-b.get("hit",-10)
    squash=spec["squash"]*math.exp(-max(0,age)*18) if age>=0 and b.get("hit",0)>0 else 0
    pulse=1+spec["pulse"]*math.sin(t*6)
    p.rotate(math.degrees(b.get("hitAngle",0)))
    p.scale(pulse*(1-squash),pulse*(1+squash))
    p.setOpacity(alpha*spec["fill"]["opacity"]);p.setPen(Qt.NoPen)
    p.setBrush(brush(spec["fill"],QRectF(-r,-r,2*r,2*r),t,t*spec["colorSpeed"]))
    p.drawEllipse(QPointF(0,0),r,r);p.restore()

def draw_state(p,state,size):
    cfg=state["config"];t=state["time"]
    birth=min(1,(t-state["cycleStart"])/cfg["transition"]) if state["cycle"] else 1.
    p.save();p.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
    p.translate(size/2,size/2);p.scale(size/2,size/2)
    for i,ring in enumerate(state["rings"]):
        r=ring["spec"];age=0 if ring["fadeAt"] is None else t-ring["fadeAt"]
        alpha=birth if ring["fadeAt"] is None else max(0,1-age/cfg["fade"])
        if alpha<=0:continue
        scale=1-cfg["shrink"]*(1-alpha) if ring["fadeAt"] is not None else 1.
        rotation=math.radians(r["angle"]+r["omega"]*(t-state["cycleStart"]))
        path=arc_path(r,rotation,scale)
        rect=QRectF(-r["radius"],-r["radius"],2*r["radius"],2*r["radius"])
        shadow=r["shadow"]
        if shadow["opacity"]:
            p.save();p.translate(.006,.01)
            stroke(p,path,shadow,r["thickness"]+2*shadow["width"],rect,t,alpha, r["rounded"])
            p.restore()
        for n in range(5,0,-1):
            glow=r["glow"]
            flash=cfg["flash"]*(1-age/cfg["fade"]) if ring["fadeAt"] is not None else 0
            st=dict(glow,opacity=min(1,glow["opacity"]+flash))
            stroke(p,path,st,r["thickness"]+glow["width"]*n*.5,rect,t,alpha*glow["intensity"]*.13,r["rounded"])
        stroke(p,path,r["outline"],r["thickness"]+2*r["outline"]["width"],rect,t,alpha,r["rounded"])
        stroke(p,path,r["fill"],r["thickness"],rect,t,alpha,r["rounded"])
        inner=dict(r,radius=max(.01,r["radius"]-r["thickness"]/2+r["inner"]["width"]/2))
        stroke(p,arc_path(inner,rotation,scale),r["inner"],r["inner"]["width"],rect,t,alpha,r["rounded"])
        if ring["fadeAt"] is not None and cfg["particles"]:
            p.setPen(Qt.NoPen);p.setBrush(brush(r["fill"],rect,t));p.setOpacity(alpha*.8)
            for j in range(cfg["particles"]):
                theta=(j*2.399963+i*.31+cfg["seed"]*.01)%math.tau
                distance=r["radius"]+age*(.12+(j%5)*.04)
                p.drawEllipse(QPointF(math.cos(theta)*distance,math.sin(theta)*distance),.004,.004)
    for ghost in state["ghosts"]:
        age=t-ghost["time"];alpha=max(0,1-age/cfg["transition"])
        draw_ball(p,ghost,ghost["x"]+ghost["vx"]*age*.2,ghost["y"]+ghost["vy"]*age*.2,t,alpha,False)
    for b in state["balls"]:draw_ball(p,b,b["x"],b["y"],t,birth,True)
    p.restore()

class Renderer:
    def __init__(self,config):
        self.config=validate(config);self.sim=Simulation(self.config)
    def tile(self,time,size,cancel=None):
        image=QImage(size,size,QImage.Format_RGBA8888);image.fill(Qt.transparent)
        state=self.sim.state_at(time,cancel)
        painter=QPainter(image)
        try:draw_state(painter,state,size)
        finally:painter.end()
        return image
    def frame(self,time,width,height,cancel=None):
        image=QImage(width,height,QImage.Format_RGBA8888);image.fill(Qt.transparent)
        size=max(2,round(width*self.config["width"]))
        tile=self.tile(time,size,cancel)
        painter=QPainter(image)
        try:
            painter.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
            painter.setOpacity(self.config["opacity"])
            painter.translate(self.config["x"]*width+size/2,self.config["y"]*height+size/2)
            painter.rotate(self.config["rotation"]);painter.drawImage(QPointF(-size/2,-size/2),tile)
        finally:painter.end()
        return image

# Thread-local API sessions prevent one preview from mutating another export's simulation.
import threading
_sessions=threading.local()
def render_frame(time_seconds,width,height,config):
    """Return a QImage Format_RGBA8888, deterministic for random timeline seeks."""
    if width<2 or height<2 or width>8192 or height>8192:raise ValueError("Недопустимый размер кадра.")
    key=json.dumps(config,sort_keys=True)
    if not hasattr(_sessions,"cache"):_sessions.cache=OrderedDict()
    cache=_sessions.cache
    if key not in cache:cache[key]=Renderer(config)
    cache.move_to_end(key)
    while len(cache)>2:cache.popitem(last=False)
    return cache[key].frame(time_seconds,width,height)

def rgba_bytes(image):
    image=image.convertToFormat(QImage.Format_RGBA8888)
    return bytes(image.constBits())
