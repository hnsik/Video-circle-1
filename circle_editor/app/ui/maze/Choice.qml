import QtQuick
import QtQuick.Controls
ComboBox {
    id:control;implicitHeight:34;font.pixelSize:13
    background:Rectangle{radius:8;color:win.tile;border.color:control.activeFocus?"#007aff":win.line}
    contentItem:Text{leftPadding:10;rightPadding:27;text:control.displayText;color:win.ink;font:control.font;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight}
    indicator:Text{x:control.width-23;y:(control.height-height)/2;text:"⌄";color:win.muted;font.pixelSize:18}
    popup:Popup{
        y:control.height+3;width:control.width;padding:4
        implicitHeight:Math.min(320,contentItem.implicitHeight+8)
        background:Rectangle{radius:8;color:win.panel;border.color:win.line}
        contentItem:ListView{
            clip:true;implicitHeight:contentHeight;model:control.popup.visible?control.delegateModel:null
            currentIndex:control.highlightedIndex;ScrollIndicator.vertical:ScrollIndicator{}
        }
    }
    delegate:ItemDelegate{
        width:control.width-8
        required property var modelData
        required property int index
        contentItem:Text{text:modelData;color:win.ink;verticalAlignment:Text.AlignVCenter;elide:Text.ElideRight;font.pixelSize:13}
        background:Rectangle{radius:6;color:control.highlightedIndex===index?win.hover:"transparent"}
        highlighted:control.highlightedIndex===index
    }
}
