import threading
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import Signal,Slot,Qt
from PySide6.QtQuick import QQuickPaintedItem
from .models import validate
from .renderer import Renderer,draw_state

class MazeView(QQuickPaintedItem):
    picked=Signal(str,int)
    ready=Signal(object,int)
    def __init__(self,parent=None):
        super().__init__(parent)
        self.renderer=None;self.current=None;self.pending=None
        self.generation=0;self.working=False;self.cancel=threading.Event();self.job_cancel=threading.Event()
        self.pool=ThreadPoolExecutor(1,thread_name_prefix="maze-preview")
        self.ready.connect(self._received,Qt.QueuedConnection)
        cancel=self.cancel;pool=self.pool
        self.destroyed.connect(lambda: (cancel.set(),self.job_cancel.set(),pool.shutdown(wait=False,cancel_futures=True)))
        self.setAntialiasing(True);self.setAcceptedMouseButtons(Qt.LeftButton)
    @Slot("QVariantMap",float)
    def configure(self,config,seconds):
        try:
            next_request=(validate(config),max(0,seconds))
            if self.working and self.pending and (next_request[0]!=self.pending[0] or abs(next_request[1]-self.pending[1])>1):
                self.job_cancel.set()
            self.pending=next_request
        except ValueError:return
        self.generation+=1
        if not self.working:self._launch()
    def _launch(self):
        if self.cancel.is_set():return
        checked,seconds=self.pending;gen=self.generation;self.working=True
        self.job_cancel=threading.Event();token=self.job_cancel
        def work():
            try:
                if self.renderer is None or checked!=self.renderer.config:self.renderer=Renderer(checked)
                result=self.renderer.sim.state_at(seconds,token)
                if not self.cancel.is_set():self.ready.emit(result,gen)
            except Exception:
                if not self.cancel.is_set():self.ready.emit(None,gen)
        self.pool.submit(work)
    @Slot(object,int)
    def _received(self,result,gen):
        self.working=False
        # Show the most recently computed frame while a newer request is queued.
        if result is not None:self.current=result;self.update()
        if gen!=self.generation:self._launch()
    def paint(self,painter):
        if self.current:draw_state(painter,self.current,min(self.width(),self.height()))
    def mousePressEvent(self,event):
        if not self.current:return
        import math
        side=min(self.width(),self.height())
        x,y=2*event.position().x()/side-1,2*event.position().y()/side-1
        for i,b in enumerate(self.current["balls"]):
            if math.hypot(x-b["x"],y-b["y"])<b["spec"]["radius"]+.02:
                self.picked.emit("balls",i);event.accept();return
        radius=math.hypot(x,y)
        candidates=[i for i,r in enumerate(self.current["rings"]) if r["fadeAt"] is None or
                    self.current["time"]-r["fadeAt"]<self.current["config"]["fade"]]
        if candidates:
            nearest=min(candidates,key=lambda i:abs(self.current["rings"][i]["spec"]["radius"]-radius))
            self.picked.emit("rings",nearest)
        event.accept()
