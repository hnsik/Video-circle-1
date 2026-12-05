import QtQuick
import QtQuick.Controls
import QtMultimedia
Column {
    id:lib;width:parent.width;spacing:8
    property string kind:win.page==="audio"?(category.currentIndex===0?"music":"sfx"):win.page
    property var marked:[]
    property var s:studio.state
    property var records:(studio.libraryData[kind]||[]).filter(m=>(kind!=="source" || s.sources.indexOf(m.path)>=0) && m.name.toLowerCase().includes(search.text.toLowerCase()))
    onKindChanged:{marked=[];listen.stop();listen.source=""}
    onVisibleChanged:if(!visible)listen.stop()
    Label{text:win.titleFor(win.page);font.pixelSize:19;font.bold:true;color:win.ink}
    ComboBox{id:category;visible:win.page==="audio";width:parent.width;model:["Музыка","Звуковые эффекты"]}
    TextField{id:search;width:parent.width;placeholderText:"Поиск по названию"}
    Row{spacing:6;Act{text:"+ Добавить";primary:true;onClicked:win.pick(lib.kind)} Act{text:"Удалить ("+lib.marked.length+")";enabled:lib.marked.length>0;onClicked:{studio.remove(lib.kind,lib.marked);lib.marked=[]}}}
    CheckBox{visible:lib.kind==="background" || win.page==="audio";text:"Случайный выбор для каждого ролика"
        checked:lib.kind==="background"?lib.s.randomBackground:lib.s.randomMusic
        onClicked:studio.edit("project",lib.kind==="background"?"randomBackground":"randomMusic",checked)}
    Label{visible:studio.importing>0;text:"Проверка и импорт файлов…";color:win.muted}
    Act{visible:(lib.kind==="background" && lib.s.randomBackground) || (win.page==="audio" && lib.s.randomMusic);text:"Новый случайный выбор";onClicked:studio.reroll()}
    Act{visible:lib.kind==="background" || win.page==="audio";text:lib.kind==="background"?"Без фонового видео":"Без музыки"
        onClicked:{studio.use(lib.kind,"")}}
    CheckBox{visible:lib.kind==="banner";text:"Показывать баннер";checked:lib.s.banner.enabled;onClicked:studio.edit("banner","enabled",checked)}
    Act{visible:lib.kind==="banner" && lib.s.banner.path!=="";text:"Параметры хромакея и положения";onClicked:win.inspect("banner")}
    Label{visible:lib.records.length===0;text:"Файлы не найдены";color:win.muted}
    Repeater{
        model:lib.records
        delegate:Rectangle{
            id:row;required property var modelData;width:lib.width;height:89;color:win.tile;radius:9
            CheckBox{x:2;y:6;width:32;checked:lib.marked.indexOf(row.modelData.path)>=0;onClicked:{
                let arr=lib.marked.filter(p=>p!==row.modelData.path);if(checked)arr.push(row.modelData.path);lib.marked=arr}}
            Image{x:36;y:10;width:40;height:36;source:row.modelData.thumb||"";fillMode:Image.PreserveAspectFit}
            Column{x:82;y:8;width:parent.width-90;spacing:3
                Label{width:parent.width;text:row.modelData.name;color:win.ink;elide:Text.ElideMiddle}
                Label{width:parent.width;text:win.clock(row.modelData.duration)+(row.modelData.w?"  ·  "+row.modelData.w+"×"+row.modelData.h+"  ·  "+Math.round(row.modelData.fps*10)/10+" fps":"");color:win.muted;font.pixelSize:11;elide:Text.ElideRight}}
            Row{x:36;y:50;spacing:5
                Act{text:(lib.kind==="source"?lib.s.selected:lib.kind==="background"?lib.s.background:lib.kind==="banner"?lib.s.banner.path:lib.s.music)===row.modelData.path?"Выбрано":"Выбрать"
                    onClicked:{studio.use(lib.kind,row.modelData.path);if(lib.kind==="banner")win.inspect("banner")}}
                Act{text:"Просмотр";onClicked:{listen.source=studio.url(row.modelData.path);listen.play()}}}
        }
    }
    MediaPlayer{id:listen;audioOutput:AudioOutput{volume:win.monitor.volume;muted:win.monitor.muted;device:win.outputDevice}
        videoOutput:clip;onErrorOccurred:(e,msg)=>win.notice(msg)}
    VideoOutput{id:clip;visible:listen.hasVideo && listen.source.toString()!=="";width:parent.width;height:visible?130:0}
    Row{visible:listen.source.toString()!=="";spacing:4
        Act{text:listen.playbackState===MediaPlayer.PlayingState?"Пауза":"Пуск";onClicked:listen.playbackState===MediaPlayer.PlayingState?listen.pause():listen.play()}
        Slider{width:Math.max(70,lib.width-100);from:0;to:Math.max(1,listen.duration);value:listen.position;onMoved:listen.position=value}}
    Column{visible:win.page==="audio";width:parent.width;spacing:5
        Label{text:"Микшер";font.bold:true;color:win.ink}
        Repeater{model:[["Кружок, %","sourceVolume"],["Фон, %","backgroundVolume"],["Музыка, %","musicVolume"]]
            delegate:Num{required property var modelData;caption:modelData[0];val:lib.s[modelData[1]];factor:100;onEdited:n=>studio.edit("project",modelData[1],n)}}}
}
