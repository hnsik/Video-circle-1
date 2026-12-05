import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
Column {
    id:p;width:parent.width;spacing:8
    property var s:studio.state
    Label{text:win.titleFor(win.page);color:win.ink;font.pixelSize:19;font.bold:true}
    Column{visible:win.page==="maze";width:parent.width;spacing:8
        CheckBox{text:"Включить лабиринт";checked:studio.state.maze.enabled;onClicked:maze.setValue("global",0,"enabled",checked)}
        Act{text:"Открыть редактор лабиринта";primary:true;onClicked:win.openMaze()}
    }
    Column{visible:win.page==="projects";width:parent.width;spacing:8
        Repeater{model:studio.projectNames;delegate:Act{required property string modelData;width:p.width;text:modelData;primary:studio.projectName===modelData;onClicked:studio.project(modelData)}}
        TextField{id:newName;placeholderText:"Название проекта";width:parent.width}
        Act{text:"Создать проект";enabled:newName.text.trim()!=="";onClicked:{studio.project(newName.text);newName.clear()}}
    }
    Column{visible:win.page==="settings";width:parent.width;spacing:9
        Label{text:"Оформление";color:win.muted}
        Row{spacing:6;Act{text:"Тёмное";primary:studio.appearance==="dark";onClicked:studio.setTheme("dark")} Act{text:"Светлое";primary:studio.appearance==="light";onClicked:studio.setTheme("light")}}
        Label{text:"Экспорт MP4 · H.264 / AAC";font.bold:true;color:win.ink;topPadding:12}
        Label{text:"1080 × 1920  ·  9:16  ·  YUV 4:2:0";color:win.muted}
        Num{caption:"Кадры в секунду";val:p.s.fps;lo:12;hi:60;onEdited:n=>studio.edit("project","fps",n)}
        Num{caption:"CRF (ниже — качественнее)";val:p.s.crf;lo:15;hi:32;onEdited:n=>studio.edit("project","crf",n)}
        Act{text:"Папка экспорта…";onClicked:win.chooseFolder()}
        Label{text:p.s.folder||"Папка не выбрана";width:parent.width;wrapMode:Text.WrapAnywhere;color:win.muted}
    }
    Column{visible:win.page==="texts";width:parent.width;spacing:8
        Act{text:"+ Надпись";primary:true;onClicked:{studio.textAction("add",0);win.inspect("text"+(studio.state.texts.length-1))}}
        Repeater{model:p.s.texts;delegate:Act{required property var modelData;required property int index;text:modelData.value||"Надпись";width:p.width;onClicked:win.inspect("text"+index)}}
    }
    Column{visible:win.page==="presets";width:parent.width;spacing:8
        ComboBox{width:parent.width;model:["Проект целиком","Только круг","Только баннер"];currentIndex:["project","circle","banner"].indexOf(win.presetKind);onActivated:win.presetKind=["project","circle","banner"][currentIndex]}
        TextField{id:presetName;width:parent.width;placeholderText:"Название пресета"}
        Act{text:"Сохранить";primary:true;enabled:list.currentText!=="";onClicked:confirmPreset.request("save",list.currentText,"")}
        Act{text:"Сохранить как";enabled:presetName.text.trim()!=="";onClicked:confirmPreset.request("save",presetName.text.trim(),"")}
        ComboBox{id:list;width:parent.width;model:studio.presetList.filter(o=>o.kind===win.presetKind).map(o=>o.name)}
        Flow{width:parent.width;spacing:5
            Repeater{model:[["Применить","apply"],["По умолчанию","default"],["Переименовать","rename"],["Дублировать","copy"],["Удалить","delete"],["Восстановить настройки","restore"]]
                delegate:Act{required property var modelData;text:modelData[0];enabled:modelData[1]==="restore" || (list.currentText!=="" && (!["rename","copy"].includes(modelData[1]) || presetName.text.trim()!==""));onClicked:confirmPreset.request(modelData[1],list.currentText,presetName.text.trim())}}}
        Dialog{
            id:confirmPreset; width:340; title:"Имя уже занято"; modal:true; anchors.centerIn:Overlay.overlay
            property string action
            property string kind
            property string sourceName
            property string destinationName
            function request(op,name,target){
                if ((op==="save" && list.model.includes(name)) || (["rename","copy"].includes(op) && name!==target && list.model.includes(target))){
                    action=op;kind=win.presetKind;sourceName=name;destinationName=target;open()
                } else studio.presetAction(op,win.presetKind,name,target,"")
            }
            contentItem: Column{
                spacing:8
                Label{text:"Заменить «"+(confirmPreset.destinationName||confirmPreset.sourceName)+"»?"}
                Row{spacing:6
                    Act{text:"Заменить";onClicked:{studio.presetAction(confirmPreset.action==="save"?"replace":confirmPreset.action+"-replace",confirmPreset.kind,confirmPreset.sourceName,confirmPreset.destinationName,"");confirmPreset.close()}}
                    Act{text:"Другое имя";onClicked:{confirmPreset.close();presetName.forceActiveFocus();presetName.selectAll()}}
                    Act{text:"Отмена";onClicked:confirmPreset.close()}
                }
            }
        }
        Row{spacing:5;Act{text:"Импорт JSON";onClicked:jsonIn.open()} Act{text:"Экспорт JSON";enabled:list.currentText!=="";onClicked:jsonOut.open()}}
        FileDialog{id:jsonIn;nameFilters:["Пресеты (*.json)"];onAccepted:studio.presetAction("import","","","",selectedFile.toString())}
        FileDialog{id:jsonOut;fileMode:FileDialog.SaveFile;defaultSuffix:"json";nameFilters:["Пресеты (*.json)"];onAccepted:studio.presetAction("export",win.presetKind,list.currentText,"",selectedFile.toString())}
    }
    Column{visible:win.page==="queue";width:parent.width;spacing:8
        Act{text:"Выбрать папку…";onClicked:win.chooseFolder()}
        Label{text:p.s.folder||"Выберите папку для готовых MP4";width:parent.width;wrapMode:Text.WrapAnywhere;color:win.muted}
        Act{text:"Начать обработку";primary:true;enabled:!studio.busy;onClicked:studio.batch(false)}
        Row{spacing:4;Act{text:"Отмена файла";enabled:studio.busy;onClicked:studio.cancel(false)} Act{text:"Стоп";enabled:studio.busy;onClicked:studio.cancel(true)}}
        Act{text:"Повторить ошибки";enabled:!studio.busy && studio.jobs.some(r=>r.status==="Ошибка" || r.status==="Отменено");onClicked:studio.batch(true)}
        Act{text:"Открыть результаты";enabled:p.s.folder!=="";onClicked:studio.openPath(p.s.folder)}
        ProgressBar{width:parent.width;visible:studio.jobs.length>0;value:studio.jobs.reduce((sum,r)=>sum+(["Ошибка","Отменено"].includes(r.status)?100:r.percent),0)/Math.max(1,studio.jobs.length)/100}
        Repeater{model:studio.jobs;delegate:Column{required property var modelData;width:p.width;spacing:3
            Label{text:modelData.path.split(/[\\/]/).pop();width:parent.width;elide:Text.ElideMiddle;color:win.ink}
            Label{text:modelData.status+"   "+modelData.percent+"%   "+modelData.eta;color:win.muted}
            Label{visible:modelData.error!=="";width:parent.width;wrapMode:Text.WrapAnywhere;text:modelData.error;color:"#ee7979"}
            Act{text:"Открыть MP4";visible:modelData.output!=="";onClicked:studio.openPath(modelData.output)}}}
    }
}
