import copy
import json
import math
import random
import shutil
import struct
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image, ImageChops
from circle_editor.app.core.engine import render, materials, reserve, Cancelled
from circle_editor.app.core.media import probe,inspect,binary
from circle_editor.app.core.model import clean,FONTS,preset
from circle_editor.app.core.layers import text_layer
from circle_editor.app.core.preview import plates
from circle_editor.app.database.storage import Storage

def ff(*args):
    return subprocess.run([binary('ffmpeg'),'-hide_banner','-loglevel','error','-y',*map(str,args)],
                          check=True,capture_output=True).stdout

class RenderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.base=Path(cls.temp.name)
        cls.src=cls.base/'Кружок №1.mp4';cls.bg=cls.base/'Короткий фон.mp4';cls.sound=cls.base/'звук.wav'
        ff('-f','lavfi','-i','color=red:s=200x150:r=30:d=1','-f','lavfi','-i','sine=f=720:d=1',
           '-vf','drawbox=x=100:y=0:w=100:h=150:color=white:t=fill','-c:v','libx264','-c:a','aac',cls.src)
        ff('-f','lavfi','-i','color=blue:s=100x160:r=15:d=0.35','-c:v','libx264',cls.bg)
        ff('-f','lavfi','-i','sine=f=240:d=0.3',cls.sound)
        cls.s=clean({'circle':{'x':.2,'y':.25,'diameter':.55}})
        cls.out=cls.base/'result.mp4'
        render(str(cls.src),cls.s,(str(cls.bg),'',0),cls.out,width=270)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def frame(self,path,at):
        m=probe(path)
        data=ff('-ss',at,'-i',path,'-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-threads','1','pipe:1')
        return Image.frombytes('RGB',(m['w'],m['h']),data)
    def test_export_streams_and_duration(self):
        m=probe(self.out)
        self.assertEqual((m['w'],m['h'],m['fps'],m['vcodec'],m['acodec']),(270,480,30,'h264','aac'))
        self.assertAlmostEqual(m['duration'],1.75,delta=1/30+.001)
    def test_mask_coordinates_fade_and_background_loop(self):
        # Center slightly left of the red/white boundary is red after fade.
        for sec,lo,hi in [(0,0,10),(.36,95,155),(.8,230,255),(1.6,230,255)]:
            pic=self.frame(self.out,sec)
            r,g,b=pic.getpixel((110,190));self.assertTrue(lo<=r<=hi,(sec,r,g,b))
            self.assertGreater(pic.getpixel((56,123))[2],220)
        pic=self.frame(self.out,1.3)
        self.assertGreater(pic.getpixel((65,190))[0],220)
        self.assertGreater(pic.getpixel((44,190))[2],220)
    def test_diameter_position_inner_crop(self):
        s=clean({'circle':{'diameter':.3,'x':.4,'y':.4,'zoom':2,'panX':1}})
        f=self.base/'crop.png';render(str(self.src),s,(str(self.bg),'',0),f,width=270,frame=1.)
        with Image.open(f) as im:
            self.assertGreater(im.convert('RGB').getpixel((148,233))[1],220)
            self.assertGreater(im.convert('RGB').getpixel((102,233))[2],220)
        p=clean({'circle':{'x':-.3}});self.assertEqual(p['circle']['x'],0)
        self.assertLess(clean({'circle':{'outside':True,'x':-.3}})['circle']['x'],0)
    def test_synchronized_audio_and_mix(self):
        def rms(path,sec):
            data=ff('-ss',sec,'-i',path,'-vn','-t','.1'.replace('.1','0.1'),'-ar','48000','-ac','1','-f','s16le','pipe:1')
            samples=struct.unpack('<'+'h'*(len(data)//2),data)
            return math.sqrt(sum(v*v for v in samples)/len(samples))
        self.assertGreater(rms(self.out,.25),100)
        self.assertGreater(rms(self.out,.85),100)
        f=self.base/'mix.mp4';render(str(self.src),self.s,(str(self.bg),str(self.sound),0),f,width=180)
        self.assertGreater(rms(f,.5),100)
        self.assertGreater(rms(f,1.55),100)
    def test_chromakey_green_blue_and_foreground(self):
        for color,key in [('lime','#00ff00'),('blue','#0000ff')]:
            banner=self.base/(color+'.mov')
            ff('-f','lavfi','-i',f'color=c={color}:s=100x50:d=0.2','-vf','drawbox=x=20:y=10:w=60:h=30:color=yellow:t=fill','-c:v','png','-threads','1',banner)
            s=clean({'banner':{'enabled':True,'path':str(banner),'key':key,'x':0,'y':.6,'width':1.,'similarity':.2}})
            dest=self.base/(color+'.png');render(str(self.src),s,('','',0),dest,width=180,frame=1.)
            with Image.open(dest) as im:
                self.assertLess(max(im.getpixel((5,198))[:3]),25)
                r,g,b=im.getpixel((90,232))[:3];self.assertGreater(min(r,g),200);self.assertLess(b,30)
    def test_text_all_fonts_and_unicode(self):
        for font in FONTS:
            t=clean({'texts':[{'font':font,'value':"Ёж и Юля\nABC's %: \\ 50"}]})['texts']
            dest=self.base/'text.png';text_layer(t,270,480,dest)
            with Image.open(dest) as im:self.assertIsNotNone(im.getbbox())
        s=clean({'texts':[{'value':'КИРИЛЛИЦА','x':0.,'y':.8,'size':125}]})
        dest=self.base/'title.png';render(str(self.src),s,('','',0),dest,width=270,frame=1)
        with Image.open(dest) as im:self.assertGreater(im.crop((0,384,270,430)).convert('L').getextrema()[1],180)
    def test_random_selection_and_empty_library(self):
        s=clean({'randomBackground':True,'randomMusic':True})
        seen={materials(s,[str(self.bg),str(self.src)],[str(self.sound)],random.Random(n))[0] for n in range(10)}
        self.assertEqual(seen,{str(self.bg),str(self.src)})
        self.assertRaises(ValueError,materials,s,[],[])
    def test_formats_and_audio_library(self):
        db=Storage(self.base/'library')
        for ext,codec in [('mp4','libx264'),('mov','mpeg4'),('mkv','ffv1'),('webm','libvpx-vp9'),('avi','mpeg4')]:
            f=self.base/('Тест.'+ext)
            ff('-i',self.src,'-t','0.1','-an','-c:v',codec,'-threads','1',f)
            meta=inspect(str(f),'source',self.base);self.assertGreater(meta['w'],0)
        for ext in ['mp3','wav','aac','m4a','flac','ogg']:
            f=self.base/('тест.'+ext);ff('-i',self.sound,f)
            meta=inspect(str(f),'sfx',self.base);db.put_media('sfx',str(f),meta)
        self.assertEqual(len(db.media('sfx')),6)
    def test_cancel_running_and_cleanup(self):
        token=threading.Event();f=self.base/'cancel.mp4'
        def cancel_after_progress(_):token.set()
        with self.assertRaises(Cancelled):render(str(self.src),self.s,('','',0),f,token,cancel_after_progress)
        self.assertFalse(f.exists());self.assertFalse(list(self.base.glob('vcs-*')))
    def test_invalid_media_disk_and_collision(self):
        bad=self.base/'bad.mp4';bad.write_text('broken')
        with self.assertRaises(ValueError):probe(bad)
        with self.assertRaises(ValueError):render(str(self.src),self.s,('absent.mp4','',0),self.base/'no.mp4')
        with patch('circle_editor.app.core.engine.shutil.disk_usage',return_value=shutil._ntuple_diskusage(100,99,1)):
            with self.assertRaisesRegex(ValueError,'места'):render(str(self.src),self.s,('','',0),self.base/'no.mp4')
        f1=reserve(self.base,'abc.mp4');f2=reserve(self.base,'abc.avi');self.assertNotEqual(f1,f2)
    def test_database_presets_restore(self):
        root=self.base/'db';db=Storage(root);s=clean({'circle':{'diameter':.4},'sources':[str(self.src)],'musicVolume':.27})
        db.save('проект',s);db.put_preset('circle','малый',s);db.put_preset('project','общий',s)
        db=Storage(root);self.assertEqual(db.load('проект'),s)
        self.assertEqual(set(db.read_preset('circle','малый')),{'circle'})
        self.assertNotIn('sources',db.read_preset('project','общий'))
        self.assertRaises(ValueError,clean,{'circle':{'fade':'oops'}})
    def test_vfr_and_no_audio(self):
        path=self.base/'variable.mkv'
        ff('-f','lavfi','-i','testsrc2=size=100x80:rate=30:duration=1.2','-vf',"select=if(lt(t\\,0.5)\\,1\\,not(mod(n\\,3)))",'-fps_mode','vfr','-c:v','libx264',path)
        dest=self.base/'silent.mp4';render(str(path),{},('','',0),dest,width=180)
        self.assertEqual(probe(dest)['acodec'],'aac')
        self.assertAlmostEqual(probe(path)['duration']+.75,probe(dest)['duration'],delta=.05)
    def test_editable_plates_and_time_cache(self):
        token=threading.Event();s=clean({'texts':[{'value':'Тест'}]})
        a=plates(str(self.src),s,(str(self.bg),'',0),self.base,1.,token)
        s['circle']['x']=.3;s['texts'][0]['x']=.15
        b=plates(str(self.src),s,(str(self.bg),'',0),self.base,1.,token)
        self.assertEqual(a,b)

if __name__=='__main__':unittest.main()
