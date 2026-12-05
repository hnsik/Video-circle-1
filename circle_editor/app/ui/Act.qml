import QtQuick
import QtQuick.Controls
Button {
    id: control
    property bool primary: false
    implicitHeight: 34
    leftPadding: 11; rightPadding: 11
    font.pixelSize: 13
    contentItem: Text { text: control.text; font: control.font; color: control.primary ? "white" : win.ink; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter; elide: Text.ElideRight }
    opacity: enabled ? 1 : 0.4
    background: Rectangle {
        radius: 8; color: control.primary ? (control.down ? "#0060cf" : "#007AFF") : (control.hovered ? win.hover : win.tile)
        border.width: control.activeFocus ? 2 : 0; border.color: "#469dff"
        Behavior on color { ColorAnimation { duration: 150 } }
    }
}
