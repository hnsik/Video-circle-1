import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
os.environ.setdefault('QT_QUICK_BACKEND','software')
import tempfile
import time
import unittest
from pathlib import Path
import shiboken6
from PySide6.QtCore import QUrl,Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine,qmlRegisterType
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtMultimedia import QMediaPlayer,QAudioOutput,QAudioBufferOutput
from circle_editor.app.controller import Controller
from circle_editor.app.disc import Disc
from circle_editor.app.modules.circle_maze.qt_item import MazeView
from circle_editor.app.modules.circle_maze.controller import MazeController
from circle_editor.app.core.model import ROOT
from test_render import ff

class PreviewUITests(unittest.TestCase):
    def wait(self,check):
        deadline=time.monotonic()+25
        while not check() and time.monotonic()<deadline:
            self.app.processEvents();time.sleep(.01)
        self.assertTrue(check())
    def test_sound_controls_seek_and_next_window(self):
        self.app=QGuiApplication.instance() or QGuiApplication([])
        QQuickStyle.setStyle('Basic');qmlRegisterType(Disc,'Studio.Editor',1,0,'Disc');qmlRegisterType(MazeView,'Studio.Maze',1,0,'MazeView')
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);source=root/'sound.mp4'
            ff('-f','lavfi','-i','testsrc2=s=160x90:r=30:d=6','-f','lavfi','-i','sine=frequency=440:duration=6','-c:v','libx264','-c:a','aac',source)
            studio=Controller(root/'db');maze=MazeController(studio);engine=QQmlApplicationEngine()
            errors=[];warnings=[];studio.message.connect(errors.append);engine.warnings.connect(lambda a:warnings.extend(x.toString() for x in a))
            engine.rootContext().setContextProperty('studio',studio);engine.rootContext().setContextProperty('maze',maze)
            engine.load(QUrl.fromLocalFile(str(ROOT/'app/ui/Main.qml')));self.assertTrue(engine.rootObjects(),warnings)
            window=engine.rootObjects()[0]
            try:
                studio.add('source',[QUrl.fromLocalFile(str(source))]);self.wait(lambda:bool(studio.s['selected']))
                self.wait(lambda:not window.property('preparing'))
                player=window.findChild(QMediaPlayer,'projectPlayer');audio=window.findChild(QAudioOutput,'monitorAudio')
                self.assertIsNotNone(audio);self.assertFalse(audio.isMuted());self.assertAlmostEqual(audio.volume(),1)
                window.toggleSound();self.app.processEvents();self.assertTrue(audio.isMuted())
                studio.setMonitor(.6,False,'');self.app.processEvents();self.assertAlmostEqual(audio.volume(),.6,places=4)
                output=QAudioBufferOutput(player);samples=[]
                output.audioBufferReceived.connect(lambda b:samples.append(bytes(b.data())) if b.isValid() else None,Qt.QueuedConnection)
                player.setAudioBufferOutput(output)
                window.seek(3.6);window.play()
                self.wait(lambda:window.property('chunkStart')==4.)
                self.wait(lambda:window.property('at')>4.15)
                self.assertTrue(player.hasAudio());self.wait(lambda:any(any(v for v in data) for data in samples))
                window.play();self.assertFalse(window.property('wantPlay'))
                window.seek(.2);self.wait(lambda:window.property('chunkStart')==0 and not window.property('preparing'))
                self.assertNotEqual(player.playbackState(),QMediaPlayer.PlayingState)
                self.assertFalse(errors,errors);self.assertFalse(warnings,warnings)
            finally:shiboken6.delete(engine);studio.close()
            again=Controller(root/'db')
            try:self.assertAlmostEqual(again.monitor['volume'],.6);self.assertFalse(again.monitor['muted'])
            finally:again.close()
