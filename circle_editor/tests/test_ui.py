import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
import tempfile
import time
import unittest
from pathlib import Path
import shiboken6
from PySide6.QtCore import QUrl,QPoint,QPointF,Qt,QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickItem
from PySide6.QtQml import QQmlApplicationEngine,qmlRegisterType
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from circle_editor.app.controller import Controller
from circle_editor.app.disc import Disc
from circle_editor.app.modules.circle_maze.qt_item import MazeView
from circle_editor.app.modules.circle_maze.controller import MazeController
from circle_editor.app.core.model import ROOT
from circle_editor.app.core.media import probe
from test_render import ff

class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QGuiApplication.instance() or QGuiApplication([])
        QQuickStyle.setStyle('Basic')
        qmlRegisterType(Disc,'Studio.Editor',1,0,'Disc')
        qmlRegisterType(MazeView,'Studio.Maze',1,0,'MazeView')
    def waitFor(self,predicate,seconds=45):
        end=time.monotonic()+seconds
        while not predicate() and time.monotonic()<end:
            self.app.processEvents();time.sleep(.01)
        self.assertTrue(predicate())
    def test_editor_batch_and_relaunch(self):
        with tempfile.TemporaryDirectory() as data:
            root=Path(data);exports=root/'экспорт';exports.mkdir()
            a=root/'Первый.mp4';b=root/'Второй.mov'
            ff('-f','lavfi','-i','testsrc2=s=160x90:d=0.5:r=30','-c:v','libx264',a)
            ff('-i',a,'-c','copy',b)
            studio=Controller(root/'db');errors=[];studio.message.connect(errors.append)
            engine=QQmlApplicationEngine();warnings=[]
            engine.warnings.connect(lambda w:warnings.extend(e.toString() for e in w))
            engine.rootContext().setContextProperty('studio',studio)
            maze= MazeController(studio)
            engine.rootContext().setContextProperty('maze',maze)
            engine.load(QUrl.fromLocalFile(str(ROOT/'app/ui/Main.qml')))
            self.assertTrue(engine.rootObjects(),warnings);window=engine.rootObjects()[0]
            try:
                studio.add('source',[QUrl.fromLocalFile(str(a)),QUrl.fromLocalFile(str(b))])
                self.waitFor(lambda:len(studio.s['sources'])==2)
                self.waitFor(lambda: not window.property('preparing') and bool(window.property('plates').toVariant().get('source')))
                for page in ['audio','background','banner','projects','presets','settings','texts','queue']:
                    window.setProperty('page',page);self.app.processEvents()
                window.setProperty('page','editor')
                circle=next(i for i in window.findChildren(QQuickItem) if i.property('targetLayer')=='circle')
                before=studio.s['circle'].copy()
                pos=circle.mapToScene(QPointF(circle.width()/2,circle.height()/2)).toPoint()
                QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,pos)
                QTest.mouseMove(window,pos+QPoint(12,12),30)
                QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,pos+QPoint(12,12))
                self.assertGreater(studio.s['circle']['y'],before['y'])
                moved=studio.s['circle'].copy()
                handle=circle.mapToScene(QPointF(circle.width()-1,circle.height()-1)).toPoint()
                QTest.mousePress(window,Qt.LeftButton,Qt.NoModifier,handle)
                QTest.mouseMove(window,handle+QPoint(12,12),30)
                QTest.mouseRelease(window,Qt.LeftButton,Qt.NoModifier,handle+QPoint(12,12))
                self.assertGreater(studio.s['circle']['diameter'],before['diameter'])
                resized=studio.s['circle'].copy()
                self.assertAlmostEqual(resized['x']+resized['diameter']/2,moved['x']+moved['diameter']/2)
                self.assertAlmostEqual(resized['y']+resized['diameter']*9/32,moved['y']+moved['diameter']*9/32)
                studio.undoGeometry(False)
                self.assertEqual(studio.s['circle'],moved)
                studio.undoGeometry(True)
                self.assertEqual(studio.s['circle'],resized)
                studio.crop(.5,-.2);studio.textAction('add',0);studio.edit('text0','value','Тест монтажа')
                studio.presetAction('save','project','С обводкой','','')
                studio.presetAction('export','project','С обводкой','',str(root/'preset.json'))
                studio.presetAction('delete','project','С обводкой','','')
                studio.presetAction('import','','','',str(root/'preset.json'))
                studio.presetAction('apply','project','С обводкой','','')
                # Create a playable proxy from the same FFmpeg graph, then decode it in Qt.
                from PySide6.QtMultimedia import QMediaPlayer
                player=window.findChild(QMediaPlayer,'projectPlayer')
                proxy=[];studio.previewReady.connect(lambda url,movie:proxy.append(url) if movie else None)
                self.app.processEvents()
                window.play()
                self.waitFor(lambda:bool(proxy))
                self.waitFor(lambda:player.duration()>0)
                self.waitFor(lambda:player.position()>100)
                player.pause();player.setPosition(300)
                self.waitFor(lambda:250<=player.position()<=400,5)
                studio.edit('project','folder',str(exports))
                studio.setTheme('light');studio.batch(False)
                ticks=[];timer=QTimer();timer.timeout.connect(lambda:ticks.append(studio.running));timer.start(30)
                self.waitFor(lambda:not studio.running,90);timer.stop()
                self.assertTrue(any(ticks));self.assertEqual([r['status'] for r in studio.rows],['Готово','Готово'],studio.rows)
                for path in exports.iterdir():self.assertEqual((probe(path)['w'],probe(path)['h']),(1080,1920))
                self.assertEqual(len(list(exports.glob('*.mp4'))),2)
                self.assertFalse(errors,errors);self.assertFalse(warnings,warnings)
                if os.getenv('VCS_SCREENSHOT'):
                    window.setProperty('page','editor');self.app.processEvents()
                    window.grabWindow().save(os.environ['VCS_SCREENSHOT'])
            finally:
                shiboken6.delete(engine);studio.close()
            again=Controller(root/'db')
            try:
                self.assertEqual(again.theme,'light');self.assertEqual(again.s['texts'][0]['value'],'Тест монтажа')
                self.assertEqual([Path(path) for path in again.s['sources']],[a,b])
            finally:again.close()
