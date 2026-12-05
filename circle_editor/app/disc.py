import math

from PySide6.QtCore import Slot,QRectF,QUrl,Qt
from PySide6.QtGui import QImage,QPainter,QPainterPath,QColor,QPen
from PySide6.QtQuick import QQuickPaintedItem

class Disc(QQuickPaintedItem):
    """Render a draggable still at display scale without starting FFmpeg on mouse movement."""
    def __init__(self,parent=None):
        super().__init__(parent)
        self.pic=QImage(); self.path=''; self.params=(1.,0.,0.,0.,'#ffffff','fill','#000000')
        self.setAntialiasing(True)
    @Slot(str,float,float,float,float,str,str,str)
    def configure(self,url,zoom,panX,panY,stroke,color,fit,matte):
        if self.path!=url:
            self.path=url; self.pic=QImage(QUrl(url).toLocalFile()) if url else QImage()
        self.params=(zoom,panX,panY,stroke,color,fit,matte); self.update()
    def paint(self,painter):
        if self.pic.isNull():return
        d=self.width(); zoom,px,py,stroke,color,fit,matte=self.params
        if d<=0:return
        painter.setRenderHints(QPainter.Antialiasing|QPainter.SmoothPixmapTransform)
        clip=QPainterPath(); clip.addEllipse(QRectF(0,0,d,d))
        painter.setClipPath(clip)
        if fit=='fill':
            zoom=max(1.,zoom)
        if fit=='contain':
            scale=d*zoom/math.hypot(self.pic.width(),self.pic.height())
        else:
            scale=max(d/self.pic.width(),d/self.pic.height())*zoom
        painter.fillRect(QRectF(0,0,d,d),QColor(matte if fit=='matte' else '#000000'))
        w=self.pic.width()*scale;h=self.pic.height()*scale
        painter.drawImage(QRectF((d-w)*(1+px)/2,(d-h)*(1+py)/2,w,h),self.pic)
        if stroke>0:
            painter.setPen(QPen(QColor(color),stroke)); painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(QRectF(stroke/2,stroke/2,d-stroke,d-stroke))
