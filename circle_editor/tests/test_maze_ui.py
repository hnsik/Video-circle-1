import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
import tempfile
import time
import unittest
from pathlib import Path
import shiboken6
from PySide6.QtCore import QUrl,QPointF,Qt,QObject
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine,qmlRegisterType
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtQuick import QQuickWindow
from PySide6.QtTest import QTest
from circle_editor.app.controller import Controller
from circle_editor.app.disc import Disc
from circle_editor.app.core.model import ROOT
from circle_editor.app.modules.circle_maze.qt_item import MazeView
from circle_editor.app.modules.circle_maze.controller import MazeController

class MazeEditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=QGuiApplication.instance() or QGuiApplication([])
        QQuickStyle.setStyle('Basic');qmlRegisterType(Disc,'Studio.Editor',1,0,'Disc')
        qmlRegisterType(MazeView,'Studio.Maze',1,0,'MazeView')
    def wait(self,check,timeout=20):
        end=time.monotonic()+timeout
        while time.monotonic()<end and not check():
            self.app.processEvents();time.sleep(.01)
        self.assertTrue(check())
    def test_editor_presets_and_alpha_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);studio=Controller(root/'db');maze=MazeController(studio)
            errors=[];studio.message.connect(errors.append)
            engine=QQmlApplicationEngine();warnings=[]
            engine.warnings.connect(lambda ws:warnings.extend(w.toString() for w in ws))
            engine.rootContext().setContextProperty('studio',studio)
            engine.rootContext().setContextProperty('maze',maze)
            engine.load(QUrl.fromLocalFile(str(ROOT/'app/ui/Main.qml')))
            self.assertTrue(engine.rootObjects(),warnings)
            main=engine.rootObjects()[0]
            main.openMaze();editor=main.findChild(QQuickWindow,'circleMazeEditor')
            view=editor.findChild(MazeView,'mazePreview')
            try:
                self.wait(lambda:view.current is not None)
                back=editor.findChild(QObject,'backToMontage')
                self.assertIsNotNone(back)
                QTest.mouseClick(editor,Qt.LeftButton,Qt.NoModifier,back.mapToScene(QPointF(back.width()/2,back.height()/2)).toPoint())
                self.wait(lambda:not editor.isVisible())
                self.assertTrue(main.isVisible());main.openMaze()
                picked=[];view.picked.connect(lambda group,i:picked.append((group,i)))
                point=view.mapToScene(QPointF(view.width()*.85,view.height()/2)).toPoint()
                QTest.mouseClick(editor,Qt.LeftButton,Qt.NoModifier,point)
                self.wait(lambda:bool(picked))
                for group in ['global','rings','balls']:
                    editor.setProperty('group',group)
                    for tab in range(5):
                        editor.setProperty('tab',tab);self.app.processEvents()
                maze.setValue('rings',0,'holes',2)
                self.assertEqual(maze.config['rings'][0]['offsets'],[0,180])
                maze.style('rings',0,'fill','kind','animated')
                maze.stop('rings',0,'fill','add',0,.5,'#007aff')
                self.assertEqual(len(maze.config['rings'][0]['fill']['stops']),3)
                maze.preset('save','мой лабиринт','')
                maze.preset('copy','мой лабиринт','копия')
                maze.preset('rename','копия','новое имя')
                maze.preset('export','мой лабиринт',QUrl.fromLocalFile(str(root/'preset.json')).toString())
                maze.preset('delete','мой лабиринт','')
                maze.preset('import','импорт',QUrl.fromLocalFile(str(root/'preset.json')).toString())
                maze.preset('apply','импорт','')
                editor.setProperty('seconds',60.)
                self.wait(lambda:view.current['time']==60.)
                # Full-HD transparent batch exercises worker queue, progress, and unique seeds.
                maze.setValue('global',0,'duration',.1);maze.setValue('global',0,'batchCount',2)
                maze.setValue('global',0,'batch','custom')
                maze.export(str(root))
                self.wait(lambda:not studio.running,60)
                self.assertEqual([r['status'] for r in studio.rows],['Готово','Готово'],studio.rows)
                self.assertEqual(len(list(root.glob('*.mov'))),2)
                # A failed animation retries its original snapshot even after the editor changes.
                original=maze.last_jobs[0]
                studio.rows[0]["status"]="Ошибка"
                maze.setValue('global',0,'seed',9999)
                studio.batch(True)
                self.wait(lambda:not studio.running,60)
                self.assertEqual(len(studio.rows),1)
                self.assertEqual(maze.last_jobs[0],original)
                self.assertEqual(studio.rows[0]['status'],'Готово')

                self.assertEqual(len(list(root.glob('*.mov'))),3)
                self.assertFalse(errors,errors);self.assertFalse(warnings,warnings)
                if os.getenv('MAZE_SCREENSHOT'):
                    maze.setValue('global',0,'duration',15.)
                    editor.setProperty('group','rings');editor.setProperty('tab',2);editor.setProperty('seconds',2.)
                    self.wait(lambda:view.current['time']==2.)
                    QTest.qWait(200);editor.grabWindow().save(os.environ['MAZE_SCREENSHOT'])
            finally:
                shiboken6.delete(engine);studio.close()
