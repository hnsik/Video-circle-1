import QtQuick
import QtQuick.Controls
TextField {
    id:control;implicitHeight:33;color:win.ink;placeholderTextColor:win.muted;font.pixelSize:13
    background:Rectangle{color:win.tile;radius:7;border.color:control.activeFocus?"#007aff":win.line}
}
