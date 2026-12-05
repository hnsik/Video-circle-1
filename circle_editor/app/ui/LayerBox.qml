import QtQuick
Item {
    id: box
    required property string targetLayer
    required property var itemData
    property bool isCircle:targetLayer==="circle"
    property real ratio: isCircle ? 1 : .35
    property bool active:win.selectedLayer===targetLayer && win.page==="editor"
    property real scaleFactor:1
    property real panDeltaX:0
    property real panDeltaY:0
    property real livePanX:Math.max(-1,Math.min(1,(itemData.panX||0)+panDeltaX))
    property real livePanY:Math.max(-1,Math.min(1,(itemData.panY||0)+panDeltaY))
    property real dx:0
    property real dy:0
    property real dw:0
    x:itemData.x*parent.width+dx; y:itemData.y*parent.height+dy
    width:Math.max(3,parent.width*(isCircle?itemData.diameter:itemData.width)+dw)
    height:width*ratio
    Rectangle {anchors.fill:parent;color:"transparent";border.width:box.active?1:0;border.color:"#59adff";radius:box.isCircle?width/2:2}
    MouseArea{
        anchors.fill:parent; preventStealing:true; cursorShape:Qt.SizeAllCursor
        onWheel:w=>{if(box.isCircle && win.cropMode){studio.edit("circle","zoom",Math.max(.1,Math.min(3,box.itemData.zoom+w.angleDelta.y/120*.1)));w.accepted=true}else w.accepted=false}
        onCanceled:{box.dx=0;box.dy=0;box.panDeltaX=0;box.panDeltaY=0}
        property point start
        property bool cropDrag:false
        property string dragSource:""
        onPressed:(m)=>{win.beginGeometry();win.inspect(box.targetLayer); dragSource=win.s.selected; cropDrag=box.isCircle && (win.cropMode || !!(m.modifiers & Qt.ShiftModifier)); start=mapToItem(box.parent,m.x,m.y)}
        onPositionChanged:(m)=>{if(pressed){let p=mapToItem(box.parent,m.x,m.y);if(cropDrag){box.panDeltaX=-2*(p.x-start.x)/box.width;box.panDeltaY=-2*(p.y-start.y)/box.height}else{box.dx=p.x-start.x;box.dy=p.y-start.y}}}
        onReleased:{
            if(cropDrag){let px=box.livePanX,py=box.livePanY;box.panDeltaX=0;box.panDeltaY=0;if(dragSource===win.s.selected)studio.crop(px,py);return}
            let nx=box.x/box.parent.width, ny=box.y/box.parent.height
            let w=box.width/box.parent.width, h=box.height/box.parent.height
            if(win.guides && Math.abs(nx+w/2-.5)<.012)nx=.5-w/2
            if(win.guides && Math.abs(ny+h/2-.5)<.012)ny=.5-h/2
            box.dx=0;box.dy=0;studio.geometry(box.targetLayer,nx,ny,-1)
        }
    }
    Rectangle{
        visible:box.active; x:parent.width-7;y:parent.height-7;width:14;height:14;radius:7;color:"#007aff";border.color:"white"
        MouseArea{
            anchors.fill:parent; preventStealing:true; anchors.margins:-5; cursorShape:Qt.SizeFDiagCursor
            property real start
            onPressed:(m)=>{win.beginGeometry();start=mapToItem(box.parent,m.x,m.y).x}
            onPositionChanged:(m)=>{
                if(!pressed)return
                let delta=mapToItem(box.parent,m.x,m.y).x-start
                if(box.isCircle){
                    let base=box.itemData.diameter*box.parent.width
                    box.dw=Math.max(.04*box.parent.width,Math.min(box.parent.width,base+2*delta))-base
                    box.dx=-box.dw/2;box.dy=-box.dw/2
                }else box.dw=delta
            }
            onCanceled:{box.dw=0;box.dx=0;box.dy=0}
            onReleased:{let w=box.width/box.parent.width/box.scaleFactor, x=box.x/box.parent.width, y=box.y/box.parent.height;box.dw=0;box.dx=0;box.dy=0;studio.geometry(box.targetLayer,x,y,w)}
        }
    }
}
