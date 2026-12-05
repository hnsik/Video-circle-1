import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
RowLayout {
    id: row
    property string caption
    property real val: 0
    property real lo: 0
    property real hi: 100
    property real factor: 1
    signal edited(real number)
    width: parent.width
    Label { text: row.caption; color:win.ink; Layout.fillWidth:true; wrapMode: Text.WordWrap; font.pixelSize:13 }
    TextField {
        id: field; Layout.preferredWidth:79; implicitHeight:31
        text:String(Math.round(row.val*row.factor*10000)/10000); color:win.ink
        horizontalAlignment: TextInput.AlignHCenter
        background:Rectangle {radius:6;color:win.tile;border.color:field.activeFocus?"#007aff":win.line}
        onEditingFinished:{
            let n=Number(text.replace(",","."))
            if(isFinite(n)) row.edited(Math.min(row.hi,Math.max(row.lo,n))/row.factor)
            text=Qt.binding(()=>String(Math.round(row.val*row.factor*10000)/10000))
        }
    }
}
