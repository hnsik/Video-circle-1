"""Approximate rectangles traced from the supplied six-panel reference.

Bounds are fractions of the composition, measured from the upper left.
"""
import math

BOUNDS = {
    'tiktok-1': (.03, .13, .82, .78),
    'tiktok-2': (.03, .13, .97, .35),
    'reels-1': (.03, .13, .82, .79),
    'reels-2': (.03, .13, .97, .46),
    'shorts-1': (.03, .13, .82, .66),
    'shorts-2': (.03, .13, .97, .35),
}


def bounds(b):
    left, top, right, bottom = (
        (b['zoneLeft'], b['zoneTop'], b['zoneRight'], b['zoneBottom'])
        if b['customZone'] else BOUNDS[b['zone']]
    )
    return (max(left, b['marginX']), max(top, b['marginY']),
            min(right, 1-b['marginX']), min(bottom, 1-b['marginY']))


def geometry(b, meta):
    aspect = meta['h']*(1-b['top']-b['bottom'])/(meta['w']*(1-b['left']-b['right']))
    angle = math.radians(b['rotation'])
    sine, cosine = abs(math.sin(angle)), abs(math.cos(angle))
    return b['width']*(cosine+aspect*sine), b['width']*(sine+aspect*cosine)*9/16


def place(b, meta, horizontal, vertical):
    left, top, right, bottom = bounds(b)
    width, height = geometry(b, meta)
    if horizontal is not None:
        b['x'] = left + max(0., right-left-width)*horizontal
    if vertical is not None:
        b['y'] = top + max(0., bottom-top-height)*vertical
