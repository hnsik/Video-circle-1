import math

TAU=math.tau
def wrap(angle):
    return (angle+math.pi)%TAU-math.pi

def gap_delta(angle,rotation,offsets):
    return min((wrap(angle-rotation-math.radians(offset)) for offset in offsets),key=abs)

def contact(x,y,radius,ring,angle,old_x,old_y):
    """Closest point on an annular arc, including moving hole endpoints."""
    dist=math.hypot(x,y)
    if abs(dist-ring["radius"])>ring["thickness"]/2+radius:return None
    phi=math.atan2(y,x)
    delta=gap_delta(phi,angle,ring["offsets"])
    half=math.radians(ring["gap"])/2
    center=ring["radius"]; thickness=ring["thickness"]/2
    if abs(delta)>=half:
        nx=x/max(dist,1e-12);ny=y/max(dist,1e-12)
        side=-1 if math.hypot(old_x,old_y)<center else 1
        depth=radius+thickness-side*(dist-center)
        return nx*side,ny*side,depth,center*nx,center*ny
    edge=phi-delta+(half if delta>=0 else -half)
    ex,ey=math.cos(edge),math.sin(edge)
    if ring["rounded"]:
        cx,cy=center*ex,center*ey
        dx,dy=x-cx,y-cy
        length=math.hypot(dx,dy)
        depth=radius+thickness-length
    else:
        along=max(center-thickness,min(center+thickness,x*ex+y*ey))
        cx,cy=along*ex,along*ey
        dx,dy=x-cx,y-cy
        length=math.hypot(dx,dy);depth=radius-length
    if depth<=0:return None
    if length<1e-12:return -ey,ex,depth,cx,cy
    return dx/length,dy/length,depth,cx,cy

def hole_clear(x,y,ball_radius,ring,rotation):
    d=math.hypot(x,y)
    delta=abs(gap_delta(math.atan2(y,x),rotation,ring["offsets"]))
    half=math.radians(ring["gap"])/2
    margin=math.asin(min(.999,(ball_radius+ring["thickness"]/2+.00001)/max(d,.001)))
    return delta+margin<half
