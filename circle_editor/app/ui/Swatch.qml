import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts
RowLayout {
    id:r
    property string caption
    property string val
    signal edited(string value)
    width:parent.width
    Label{text:r.caption;color:win.ink;Layout.fillWidth:true}
    Act{text:r.val;onClicked:{picker.selectedColor=r.val;picker.open()}}
    Rectangle{width:22;height:22;radius:11;color:r.val;border.color:win.line}
    ColorDialog{id:picker;onAccepted:r.edited(selectedColor.toString())}
}
