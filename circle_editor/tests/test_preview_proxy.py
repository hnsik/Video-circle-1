import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
import array
import math
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from circle_editor.app.core.model import clean
from circle_editor.app.core.engine import render,Cancelled
from circle_editor.app.core.media import probe,binary
from circle_editor.app.core.proxy import ProxyCache
from test_render import ff

class PreviewProxyTests(unittest.TestCase):
    def test_windows_audio_timeline_cache_and_seek(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'source.mp4';bg=root/'bg.mp4';music=root/'music.wav'
            ff('-f','lavfi','-i','testsrc2=s=180x320:r=30:d=10','-f','lavfi','-i','sine=frequency=440:duration=10','-c:v','libx264','-c:a','aac',source)
            ff('-f','lavfi','-i','color=blue:s=180x320:r=30:d=1','-c:v','libx264',bg)
            ff('-f','lavfi','-i','sine=frequency=880:duration=1',music)
            state=clean({});state['musicVolume']=0
            cache=ProxyCache(root/'cache');cancel=threading.Event();selected=(str(bg),str(music),.3)
            first=cache.get(str(source),state,selected,0,cancel)
            self.assertEqual(first[1:3],(0.,4.));self.assertAlmostEqual(probe(first[0])['duration'],4.,places=1)
            def rms(path,start):
                data=subprocess.run([binary('ffmpeg'),'-v','error','-ss',str(start),'-i',str(path),'-t','0.2','-vn','-ac','1','-ar','48000','-f','s16le','-'],capture_output=True,check=True).stdout
                a=array.array('h');a.frombytes(data)
                return math.sqrt(sum(v*v for v in a)/max(1,len(a)))
            self.assertGreater(rms(first[0],.2),500)
            self.assertGreater(rms(first[0],1.),500)
            state['maze']['enabled']=True
            state['musicVolume']=.3
            late=cache.get(str(source),state,selected,8.3,cancel)
            self.assertEqual(late[1:3],(8.,10.75))
            self.assertGreater(rms(late[0],.2),500)
            with patch('circle_editor.app.core.proxy.render',side_effect=AssertionError('cache miss')):
                self.assertEqual(cache.get(str(source),state,selected,8.7,cancel),late)
            # Input seeks must show the same source moment as the complete export.
            full=root/'full.mp4';render(str(source),state,selected,full,width=360)
            def image(path,at):
                return subprocess.run([binary('ffmpeg'),'-v','error','-ss',str(at),'-i',str(path),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout
            a=image(full,8.5);b=image(late[0],.5)
            self.assertEqual(len(a),len(b));self.assertLess(sum(abs(x-y) for x,y in zip(a,b))/len(a),4)
            cancel.set()
            with self.assertRaises(Cancelled):cache.get(str(source),state,selected,0,cancel)
