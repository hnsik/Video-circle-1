import copy
import json
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from PIL import Image
from circle_editor.app.modules.circle_maze.renderer import Renderer,render_frame,rgba_bytes
from circle_editor.app.modules.circle_maze.models import default_config,GRADIENTS,generate
from circle_editor.app.modules.circle_maze.export_adapter import export_animation
from circle_editor.app.modules.circle_maze.presets import encode,decode
from circle_editor.app.core.engine import render,Cancelled
from circle_editor.app.core.media import binary,probe
from test_render import ff

class MazeRenderTests(unittest.TestCase):
    def test_rgba_and_all_gradients(self):
        c=default_config();c.update(x=0,y=0,width=1)
        images=set()
        for kind in GRADIENTS:
            cfg=copy.deepcopy(c)
            for r in cfg["rings"]:r["fill"]["kind"]=kind
            image=render_frame(0,360,360,cfg)
            raw=rgba_bytes(image);pic=Image.frombytes('RGBA',(360,360),raw)
            self.assertEqual(pic.getpixel((0,0))[3],0)
            self.assertGreater(pic.getchannel('A').getextrema()[1],240)
            images.add(raw)
        self.assertGreater(len(images),4)
    def test_effects_and_animated_colors(self):
        c=default_config()
        for r in c["rings"]:
            r["fill"]["kind"]="animated";r["glow"]["opacity"]=.5;r["shadow"]["opacity"]=.3;r["inner"]["opacity"]=1
        a=render_frame(.5,270,480,c);b=render_frame(1.,270,480,c)
        self.assertNotEqual(rgba_bytes(a),rgba_bytes(b))
        c["rotation"]=45;c["opacity"]=.5
        pic=Image.frombytes('RGBA',(270,480),rgba_bytes(render_frame(.5,270,480,c)))
        self.assertLessEqual(pic.getchannel('A').getextrema()[1],128)
    def test_arbitrary_seek_rgba_equality(self):
        c=default_config();r=Renderer(c)
        first=rgba_bytes(r.frame(3.123,180,320))
        r.frame(18,180,320)
        second=rgba_bytes(r.frame(3.123,180,320))
        self.assertEqual(first,second)
        self.assertEqual(second,rgba_bytes(render_frame(3.123,180,320,c)))
    def test_preset_schema_migration(self):
        c=default_config()
        self.assertEqual(decode(encode(c)),c)
        self.assertEqual(decode(c),c)
        data=encode(c);data["version"]=200
        self.assertRaises(ValueError,decode,data)
    def test_prores_alpha_and_cancel(self):
        c=default_config()
        with tempfile.TemporaryDirectory() as temp:
            dest=Path(temp)/'alpha.mov'
            export_animation(c,dest,.5,180,320)
            raw=ff('-i',dest,'-frames:v','1','-pix_fmt','rgba','-f','rawvideo','-threads','1','pipe:1')
            pic=Image.frombytes('RGBA',(180,320),raw)
            self.assertEqual(pic.getpixel((0,0))[3],0)
            self.assertGreater(pic.getchannel('A').getextrema()[1],240)
            token=threading.Event()
            with self.assertRaises(Cancelled):
                export_animation(c,Path(temp)/'cancel.mov',4,180,320,token,lambda _:token.set())
            self.assertFalse((Path(temp)/'cancel.mov').exists())
            self.assertFalse(list(Path(temp).glob('maze-*')))
    def test_integrated_layer_order_and_audio(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source.mp4'
            ff('-f','lavfi','-i','color=red:s=100x100:r=30:d=.5'.replace('d=.5','d=0.5'),
               '-f','lavfi','-i','sine=frequency=440:duration=0.5','-c:v','libx264','-c:a','aac',source)
            c=default_config();c.update(enabled=True,x=0,y=.15,width=1)
            pictures=[]
            for order in ['under','above','top']:
                c['order']=order;s=dict(maze=copy.deepcopy(c),circle=dict(x=0,y=.15,diameter=1))
                dest=root/(order+'.mp4');render(str(source),s,('','',0),dest,width=270)
                self.assertEqual(probe(dest)['acodec'],'aac')
                pictures.append(ff('-ss','1','-i',dest,'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-threads','1','pipe:1'))
            self.assertNotEqual(pictures[0],pictures[1]);self.assertEqual(pictures[1],pictures[2])
