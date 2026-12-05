import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from circle_editor.app.core.engine import render
from circle_editor.app.core.model import clean
from circle_editor.app.core.safe_zone import BOUNDS, bounds, geometry, place
from circle_editor.app.database.storage import Storage
from test_render import ff


class VideoCircleV21Tests(unittest.TestCase):
    def test_six_zones_and_banner_size(self):
        self.assertEqual(len(BOUNDS), 6)
        self.assertEqual(clean({})['banner']['zone'], 'shorts-1')
        for name in BOUNDS:
            banner=clean({'banner': {'zone': name, 'width': .2, 'rotation': 20}})['banner']
            meta={'w': 400, 'h': 140}
            place(banner,meta,.5,0 if name.endswith('-2') else 1)
            x1,y1,x2,y2=bounds(banner)
            w,h=geometry(banner,meta)
            self.assertGreaterEqual(banner['x'],x1)
            self.assertGreaterEqual(banner['y'],y1)
            self.assertLessEqual(banner['x']+w,x2+1e-9)
            self.assertLessEqual(banner['y']+h,y2+1e-9)
            self.assertEqual(banner['width'],.2)
        banner['width']=1.5
        place(banner,meta,.5,.5)
        self.assertEqual(banner['width'],1.5)
        banner.update(customZone=True,zoneLeft=.01,marginX=.14)
        self.assertEqual(bounds(banner)[0],.14)

    def test_preset_conflict_and_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as root:
            db=Storage(root)
            db.put_preset('circle','Same',{'circle':{'zoom':.3}})
            db.put_preset('banner','Same',{'banner':{'marginX':.23}})
            db.put_preset('circle','Other',{'circle':{'zoom':2}})
            with self.assertRaises(ValueError):
                db.transfer_preset('circle','Same','Other',True,False)
            self.assertEqual(db.read_preset('circle','Same')['circle']['zoom'],.3)
            db.transfer_preset('circle','Same','Other',True,True)
            db=Storage(root)
            self.assertEqual(db.read_preset('circle','Other')['circle']['zoom'],.3)
            self.assertEqual(db.read_preset('banner','Same')['banner']['marginX'],.23)
            with self.assertRaises(ValueError):
                db.read_preset('circle','Same')

    def test_frames_move_during_fade_and_small_zoom_uses_matte(self):
        with tempfile.TemporaryDirectory() as root:
            source=Path(root)/'motion.mp4'
            dest=Path(root)/'result.mp4'
            ff('-f','lavfi','-i','testsrc2=s=160x160:r=30:d=1','-c:v','libx264',source)
            state={'circle': {'diameter':1.,'x':0.,'y':0.}}
            render(str(source),state,('','',0),dest,width=180)
            ff('-i',dest,'-frames:v','23',Path(root)/'frame-%02d.png')
            def spatial_pattern(index):
                with Image.open(Path(root)/f'frame-{index:02}.png') as frame:
                    return frame.crop((45,45,135,135)).convert('L')
            first,last=spatial_pattern(9),spatial_pattern(19)
            # Normalize the fade's brightness so opacity alone cannot pass.
            def normalize(image):
                lo,hi=image.getextrema()
                return image.point(lambda v: max(0, min(255, (v-lo)*255/max(1,hi-lo))))
            changed=ImageChops.difference(normalize(first),normalize(last))
            self.assertGreater(sum(changed.histogram()[25:]),400)
            state['circle'].update(zoom=.1,fit='matte',matte='#ff00ff')
            frame=Path(root)/'matte.png'
            render(str(source),state,('','',0),frame,width=180,frame=.8)
            with Image.open(frame) as result:
                r,g,b=result.getpixel((90,50))[:3]
                self.assertGreater(min(r,b),200)
                self.assertLess(g,30)

    def test_contain_fits_all_corners_inside_circle(self):
        with tempfile.TemporaryDirectory() as root:
            source=Path(root)/'square.mp4'
            frame=Path(root)/'fit.png'
            ff('-f','lavfi','-i','color=white:s=160x160:r=30:d=1','-c:v','libx264',source)
            state={'circle': {'diameter':1.,'x':0.,'y':0.,'zoom':.99,'fit':'contain'}}
            render(str(source),state,('','',0),frame,width=180,frame=.8)
            with Image.open(frame) as result:
                for x,y in ((31,31),(149,31),(31,149),(149,149)):
                    self.assertGreater(min(result.getpixel((x,y))[:3]),220)
                self.assertLess(max(result.getpixel((15,90))[:3]),25)
            self.assertEqual(clean({'circle':{'zoom':4.5}})['circle']['zoom'],4.5)
