import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
from pathlib import Path
import tempfile
import time
import unittest
from PySide6.QtGui import QGuiApplication
from circle_editor.app.controller import Controller
from test_render import ff

class QueueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.app=QGuiApplication.instance() or QGuiApplication([])
    def wait(self,check,timeout=60):
        end=time.monotonic()+timeout
        while time.monotonic()<end and not check():
            self.app.processEvents();time.sleep(.01)
        self.assertTrue(check())
    def test_fail_retry_and_cancel(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);out=root/'out';out.mkdir();a=root/'first.mp4';b=root/'second.mp4'
            ff('-f','lavfi','-i','color=red:s=64x64:d=1.1','-c:v','libx264',a)
            c=Controller(root/'db')
            try:
                c.commit({**c.s,'sources':[str(a),str(b)],'folder':str(out)})
                c.batch(False);self.wait(lambda:not c.running)
                self.assertEqual([r['status'] for r in c.rows],['Готово','Ошибка'])
                b.write_bytes(a.read_bytes());c.batch(True);self.wait(lambda:not c.running)
                self.assertEqual(len(c.rows),1);self.assertEqual(c.rows[0]['status'],'Готово')
                self.assertEqual(len(list(out.glob('*.mp4'))),2)
                c.batch(False);self.wait(lambda:c.rows[0]['status']=='Рендер');c.cancel(True)
                self.wait(lambda:not c.running);self.assertEqual([r['status'] for r in c.rows],['Отменено','Отменено'])
                self.assertEqual(len(list(out.iterdir())),2)
            finally:c.close()
