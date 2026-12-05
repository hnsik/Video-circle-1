import QtQuick
import QtQuick.Controls
CheckBox {
    id:control;implicitHeight:30;spacing:8
    indicator:Rectangle{
        x:control.leftPadding;y:(control.height-height)/2;width:19;height:19;radius:5
        color:control.checked?"#007aff":win.tile;border.color:control.checked?"#007aff":win.line
        Text{anchors.centerIn:parent;visible:control.checked;text:"✓";color:"white";font.pixelSize:14}
    }
    contentItem:Text{text:control.text;color:win.ink;leftPadding:control.indicator.width+control.spacing;font.pixelSize:13;verticalAlignment:Text.AlignVCenter;wrapMode:Text.WordWrap}
}
