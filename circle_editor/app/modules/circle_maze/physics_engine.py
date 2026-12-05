"""Fixed-step deterministic dynamics. Passage events require a complete swept crossing."""
import copy
import math
from collections import OrderedDict,deque
from .models import validate,variation
from .geometry import contact,hole_clear,wrap

DT=1/120

class Simulation:
    def __init__(self,config):
        self.base=validate(config);self.config=copy.deepcopy(self.base)
        self.tick=0;self.cycle=0;self.cycle_start=0.
        self.events=deque(maxlen=2048);self.ghosts=[]
        self._spawn()
        self.checkpoints=OrderedDict()
        self.checkpoints[0]=self._save()
    @property
    def time(self):return self.tick*DT
    def _spawn(self):
        self.rings=[dict(spec=copy.deepcopy(r),passed=set(),armed=set(),crossing=set(),fadeAt=None)
                    for r in self.config["rings"]]
        self.balls=[]
        for i,b in enumerate(self.config["balls"]):
            self.balls.append(dict(spec=copy.deepcopy(b),x=b["x"],y=b["y"],vx=b["vx"],vy=b["vy"],
                                   hit=0.,hitAngle=0.,trail=deque(maxlen=241),id=i))
        for ring in self.rings:ring["armed"]=set(range(len(self.balls)))
    def _save(self):
        return copy.deepcopy((self.tick,self.cycle,self.cycle_start,self.rings,self.balls,self.ghosts,self.config,self.events))
    def _load(self,state):
        self.tick,self.cycle,self.cycle_start,self.rings,self.balls,self.ghosts,self.config,self.events=copy.deepcopy(state)
    def angle(self,ring,t):
        return math.radians(ring["spec"]["angle"]+ring["spec"]["omega"]*(t-self.cycle_start))
    def _acceleration(self,ball,t):
        spec=ball["spec"];ax=0.;ay=self.config["gravity"]*spec["gravity"]
        if self.config["mode"]=="controlled" and (spec["impactBoost"]==0 or t-ball["hit"]>=.18):
            target=next((r for r in self.rings if ball["id"] not in r["passed"] and
                         (r["fadeAt"] is None or t-r["fadeAt"]<self.config["fade"])),None)
            if target:
                r=target["spec"];br=spec["radius"]
                current=math.atan2(ball["y"],ball["x"])
                rotation=self.angle(target,t)
                opening=min((rotation+math.radians(offset) for offset in r["offsets"]),key=lambda a:abs(wrap(current-a)))
                clearance=br+r["thickness"]/2+.012
                distance=math.hypot(ball["x"],ball["y"])
                aligned=abs(wrap(current-opening))<max(.08,math.radians(r["gap"])*.24)
                # Track the opening from its inner side, then push through its moving centre.
                aim_radius=r["radius"]+clearance+.035 if aligned else r["radius"]-clearance-.015
                omega=math.radians(r["omega"])
                lead=min(.16,abs(aim_radius-distance)/max(.2,spec["maxSpeed"]))
                opening+=omega*lead
                tx,ty=aim_radius*math.cos(opening),aim_radius*math.sin(opening)
                vx,vy=-omega*ty,omega*tx
                px,py=tx-ball["x"],ty-ball["y"]
                ax=px*20+(vx-ball["vx"])*7
                ay=py*20+(vy-ball["vy"])*7
                # Bounded steering is a force, all ring and ball contacts remain active.
                length=math.hypot(ax,ay);limit=5/spec["mass"]
                if length>limit:ax*=limit/length;ay*=limit/length
        return ax-self.config["drag"]*ball["vx"],ay-self.config["drag"]*ball["vy"]
    def _walls(self,b,old_x,old_y,t):
        collided=set();spec=b["spec"];br=spec["radius"]
        for i,ring in enumerate(self.rings):
            if ring["fadeAt"] is not None and t-ring["fadeAt"]>=self.config["fade"]:continue
            r=ring["spec"];angle=self.angle(ring,t)
            hit=contact(b["x"],b["y"],br,r,angle,old_x,old_y)
            if hit is None:continue
            nx,ny,depth,cx,cy=hit
            b["x"]+=nx*(depth+1e-7);b["y"]+=ny*(depth+1e-7)
            omega=math.radians(r["omega"])
            surface_x,surface_y=-omega*cy,omega*cx
            vx,vy=b["vx"]-surface_x,b["vy"]-surface_y
            normal=vx*nx+vy*ny
            if normal<0:
                vx-=(1+spec["restitution"])*normal*nx
                vy-=(1+spec["restitution"])*normal*ny
                tangent=-vx*ny+vy*nx
                friction=min(abs(tangent),spec["friction"]*abs(normal)*(1+spec["restitution"]))
                tangent_delta=math.copysign(friction,tangent)
                vx+=ny*tangent_delta;vy-=nx*tangent_delta
                # Arcade impulse only on an approaching contact, never on resting overlap.
                # A short cooldown prevents repeated substeps from stacking wall boosts.
                boost=spec["impactBoost"] if t-b["hit"]>=.08 else 0.
                vx+=boost*nx;vy+=boost*ny
                b["vx"],b["vy"]=vx+surface_x,vy+surface_y
                speed=math.hypot(b["vx"],b["vy"])
                if speed>spec["maxSpeed"]:
                    b["vx"]*=spec["maxSpeed"]/speed;b["vy"]*=spec["maxSpeed"]/speed
                b["hit"]=t;b["hitAngle"]=math.atan2(ny,nx)
            collided.add(i)
        return collided
    def _pairs(self,t):
        for i,a in enumerate(self.balls):
            for b in self.balls[i+1:]:
                dx,dy=b["x"]-a["x"],b["y"]-a["y"];length=math.hypot(dx,dy)
                overlap=a["spec"]["radius"]+b["spec"]["radius"]-length
                if overlap<=0:continue
                nx,ny=(dx/length,dy/length) if length>1e-12 else (1.,0.)
                wa,wb=1/a["spec"]["mass"],1/b["spec"]["mass"];weight=wa+wb
                a["x"]-=nx*overlap*wa/weight;a["y"]-=ny*overlap*wa/weight
                b["x"]+=nx*overlap*wb/weight;b["y"]+=ny*overlap*wb/weight
                v=(b["vx"]-a["vx"])*nx+(b["vy"]-a["vy"])*ny
                if v<0:
                    impulse=-(1+min(a["spec"]["restitution"],b["spec"]["restitution"]))*v/weight
                    a["vx"]-=impulse*wa*nx;a["vy"]-=impulse*wa*ny
                    b["vx"]+=impulse*wb*nx;b["vy"]+=impulse*wb*ny
                    for obj in (a,b):obj["hit"]=t;obj["hitAngle"]=math.atan2(ny,nx)
    def _passage(self,b,collided,t):
        ident=b["id"];br=b["spec"]["radius"];d=math.hypot(b["x"],b["y"])
        for i,ring in enumerate(self.rings):
            if ident in ring["passed"] or ring["fadeAt"] is not None:continue
            r=ring["spec"];inner=r["radius"]-r["thickness"]/2-br
            outer=r["radius"]+r["thickness"]/2+br
            if i in collided:
                ring["crossing"].discard(ident)
                if d>inner:ring["armed"].discard(ident)
            if d<inner-1e-7:
                ring["armed"].add(ident);ring["crossing"].discard(ident)
            elif d<=outer:
                if ident in ring["armed"] and hole_clear(b["x"],b["y"],br,r,self.angle(ring,t)):
                    ring["crossing"].add(ident)
                else:
                    ring["armed"].discard(ident);ring["crossing"].discard(ident)
            elif ident in ring["crossing"]:
                ring["passed"].add(ident);ring["crossing"].discard(ident);ring["armed"].discard(ident)
                self.events.append(dict(type="RING_PASSED",ring=i,ball=ident,time=t,cycle=self.cycle,
                                        x=b["x"],y=b["y"],radius=br,angle=self.angle(ring,t)))
                if self.config["passRule"]=="first" or len(ring["passed"])==len(self.balls):ring["fadeAt"]=t
    def _step(self):
        start=self.time
        max_speed=max(b["spec"]["maxSpeed"] for b in self.balls)
        spin=max(abs(math.radians(r["spec"]["omega"]))*r["spec"]["radius"] for r in self.rings)
        min_radius=min(b["spec"]["radius"] for b in self.balls)
        steps=max(1,math.ceil((max_speed+spin)*DT/(min_radius*.32)))
        sub=DT/steps
        for j in range(steps):
            t=start+(j+1)*sub;previous=[]
            for b in self.balls:
                previous.append((b["x"],b["y"]))
                ax,ay=self._acceleration(b,t)
                b["vx"]+=ax*sub;b["vy"]+=ay*sub
                speed=math.hypot(b["vx"],b["vy"]);limit=b["spec"]["maxSpeed"]
                if speed>limit:b["vx"]*=limit/speed;b["vy"]*=limit/speed
                b["x"]+=b["vx"]*sub;b["y"]+=b["vy"]*sub
            if self.config["ballCollisions"]:self._pairs(t)
            for b,(old_x,old_y) in zip(self.balls,previous):
                collided=self._walls(b,old_x,old_y,t)
                self._passage(b,collided,t)
                # Invisible outer containment keeps escaped balls in the renderable region.
                radius=math.hypot(b["x"],b["y"]);edge=.97-b["spec"]["radius"]
                if radius>edge:
                    nx,ny=b["x"]/radius,b["y"]/radius
                    b["x"],b["y"]=edge*nx,edge*ny
                    outward=b["vx"]*nx+b["vy"]*ny
                    if outward>0:
                        b["vx"]-=1.85*outward*nx;b["vy"]-=1.85*outward*ny
        self.tick+=1
        for b in self.balls:b["trail"].append((self.time,b["x"],b["y"]))
        if all(r["fadeAt"] is not None and self.time-r["fadeAt"]>=self.config["fade"] for r in self.rings):
            self.ghosts=[dict(x=b["x"],y=b["y"],vx=b["vx"],vy=b["vy"],spec=b["spec"],time=self.time) for b in self.balls]
            self.cycle+=1;self.cycle_start=self.time
            if self.base["cycle"]=="random":
                candidate=copy.deepcopy(self.base);candidate["batch"]="custom"
                candidate["randomize"]=["holes","rotation","velocities"]
                if self.base["cycleColors"]:candidate["randomize"].append("colors")
                self.config=variation(candidate,self.cycle)
            elif self.base["cycleColors"]:
                candidate=copy.deepcopy(self.base);candidate.update(batch="custom",randomize=["colors"])
                self.config=variation(candidate,self.cycle)
            self._spawn()
    def state_at(self,seconds,cancel=None):
        if not math.isfinite(seconds) or seconds<0:raise ValueError("Время должно быть положительным.")
        target=math.floor(seconds/DT+1e-8)
        if target<self.tick:
            key=max(k for k in self.checkpoints if k<=target)
            self._load(self.checkpoints[key])
        while self.tick<target:
            if cancel and self.tick%60==0 and cancel.is_set():
                from circle_editor.app.core.engine import Cancelled
                raise Cancelled("Обработка отменена.")
            self._step()
            if self.tick%120==0:
                self.checkpoints[self.tick]=self._save()
                while len(self.checkpoints)>25:
                    key=next(k for k in self.checkpoints if k!=0);del self.checkpoints[key]
        result=dict(time=seconds,cycle=self.cycle,cycleStart=self.cycle_start,
                    rings=copy.deepcopy(self.rings),balls=copy.deepcopy(self.balls),
                    ghosts=copy.deepcopy(self.ghosts),config=self.config)
        fraction=seconds/DT-target
        if fraction>1e-8:
            saved=self._save();self._step()
            if self.cycle==result["cycle"]:
                for before,after in zip(result["balls"],self.balls):
                    before["x"]+=(after["x"]-before["x"])*fraction
                    before["y"]+=(after["y"]-before["y"])*fraction
            self._load(saved)
        return result
