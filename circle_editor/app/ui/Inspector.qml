import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
Column {
    id:p; width:parent.width;spacing:8
    property var s:studio.state
    property var c:s.circle
    property var b:s.banner
    property int idx:win.selectedLayer.startsWith("text")?Number(win.selectedLayer.slice(4)):-1
    property var t:s.texts[idx] || {}
    function put(k,v){studio.edit(win.selectedLayer,k,v)}
    Column{
        visible:win.selectedLayer==="maze";width:parent.width;spacing:8
        Label{text:"Circle Maze";color:win.ink;font.pixelSize:19;font.bold:true}
        Act{text:"По центру кадра";onClicked:studio.centerLayer("maze")}
        Act{text:"Открыть редактор";primary:true;onClicked:win.openMaze()}
        CheckBox{text:"Включить в ролик";checked:studio.state.maze.enabled;onClicked:maze.setValue("global",0,"enabled",checked)}
    }
    Column{
        visible:win.selectedLayer==="circle";width:parent.width;spacing:7
        Label{text:"Круглый слой";font.pixelSize:19;font.bold:true;color:win.ink}
        Num{caption:"X, % кадра";val:p.c.x;factor:100;lo:-100;onEdited:n=>p.put("x",n)}
        Num{caption:"Y, % кадра";val:p.c.y;factor:100;lo:-100;onEdited:n=>p.put("y",n)}
        Num{caption:"Диаметр, % ширины";val:p.c.diameter;factor:100;lo:4;onEdited:n=>p.put("diameter",n)}
        Act{text:"По центру кадра";onClicked:studio.centerLayer("circle")}
        Row{spacing:5;Act{text:"Центр X";onClicked:p.put("x",(1-p.c.diameter)/2)} Act{text:"Центр Y";onClicked:p.put("y",(1-p.c.diameter*9/16)/2)}}
        CheckBox{text:"Разрешить выход за кадр";checked:p.c.outside;onClicked:p.put("outside",checked)}
        Num{caption:"Появление, с";val:p.c.fade;lo:.5;hi:1;onEdited:n=>p.put("fade",n)}
        Num{caption:"Обводка, px";val:p.c.stroke;hi:40;onEdited:n=>p.put("stroke",n)}
        Swatch{caption:"Цвет обводки";val:p.c.color;onEdited:v=>p.put("color",v)}
        Label{text:"Кадрирование внутри круга";color:win.ink;font.bold:true;topPadding:12}
        CheckBox{text:"Двигать видео внутри круга";checked:win.cropMode;enabled:!!p.s.selected;onClicked:win.cropMode=checked}
        Label{width:parent.width;wrapMode:Text.WordWrap;text:"Смещение сохраняется отдельно для каждого видео.";color:win.muted}
        ComboBox{width:parent.width;model:["Заполнить круг","Вписать целиком","Цвет фона"];currentIndex:["fill","contain","matte"].indexOf(p.c.fit);onActivated:p.put("fit",["fill","contain","matte"][currentIndex])}
        Slider{width:parent.width;from:.1;to:3;stepSize:.01;value:p.c.zoom;onMoved:p.put("zoom",value)}
        Num{caption:"Масштаб видео, ×";val:p.c.zoom;lo:.1;hi:3;onEdited:n=>p.put("zoom",n)}
        Flow{width:parent.width;spacing:4
            Repeater{model:[.5,1,1.5,2,3];delegate:Act{required property real modelData;text:modelData+"×";onClicked:p.put("zoom",modelData)}}}
        Label{width:parent.width;wrapMode:Text.WordWrap;visible:p.c.fit==="fill" && p.c.zoom<1;text:"В режиме заполнения применяется минимум 1×.";color:win.muted}
        Swatch{visible:p.c.fit==="matte";caption:"Фон внутри круга";val:p.c.matte;onEdited:v=>p.put("matte",v)}
        Num{caption:"Смещение X, %";val:p.c.panX;factor:100;lo:-100;onEdited:n=>p.put("panX",n)}
        Num{caption:"Смещение Y, %";val:p.c.panY;factor:100;lo:-100;onEdited:n=>p.put("panY",n)}
        Act{text:"Центрировать содержимое";onClicked:studio.crop(0,0)}
        Row{spacing:5;Act{text:"Сброс кадра";onClicked:studio.reset("crop")} Act{text:"Сброс круга";onClicked:studio.reset("circle")}}
        Act{text:"Сохранить пресет круга";onClicked:{win.page="presets";win.presetKind="circle"}}
    }
    Column{
        visible:win.selectedLayer==="banner";width:parent.width;spacing:7
        Label{text:"Видеобаннер";font.pixelSize:19;font.bold:true;color:win.ink}
        Act{text:"По центру кадра";enabled:!!p.b.path;onClicked:studio.centerLayer("banner")}
        CheckBox{text:"Включить баннер";checked:p.b.enabled;onClicked:p.put("enabled",checked)}
        Repeater{
            model:[["Положение X, %","x",-100,100,100],["Положение Y, %","y",-100,100,100],["Ширина, %","width",2,200,100],["Поворот, °","rotation",-180,180,1],["Прозрачность, %","opacity",0,100,100],["Порог ключа, %","similarity",1,100,100],["Мягкость, %","softness",0,100,100],["Обрезать слева, %","left",0,48,100],["Справа, %","right",0,48,100],["Сверху, %","top",0,48,100],["Снизу, %","bottom",0,48,100]]
            delegate:Num{required property var modelData;caption:modelData[0];val:p.b[modelData[1]];lo:modelData[2];hi:modelData[3];factor:modelData[4];onEdited:n=>p.put(modelData[1],n)}
        }
        Num{caption:"Зазор под кругом, px";val:(p.b.y-p.c.y-p.c.diameter*9/16)*1920;lo:-1920;hi:1920;onEdited:n=>p.put("y",p.c.y+p.c.diameter*9/16+n/1920)}
        Label{width:parent.width;visible:!!win.plates.keyWarning;text:win.plates.keyWarning||"";wrapMode:Text.WordWrap;color:win.muted}
        Swatch{caption:"Ключ";val:p.b.key;onEdited:v=>p.put("key",v)}
        Row{spacing:5;Act{text:"Зелёный";onClicked:p.put("key","#00ff00")} Act{text:"Синий";onClicked:p.put("key","#0000ff")}}
        Label{text:"Безопасная зона";font.bold:true;color:win.ink}
        ComboBox{
            property var ids:["tiktok-1","tiktok-2","reels-1","reels-2","shorts-1","shorts-2"]
            width:parent.width;model:["TikTok · 1","TikTok · 2","Instagram Reels · 1","Instagram Reels · 2","YouTube Shorts · 1","YouTube Shorts · 2"]
            currentIndex:ids.indexOf(p.b.zone);onActivated:p.put("zone",ids[currentIndex])
        }
        CheckBox{text:"Автоматическое размещение";checked:p.b.autoZone;onClicked:p.put("autoZone",checked)}
        Repeater{
            model:[["Отступ X, %","marginX"],["Отступ Y, %","marginY"]]
            delegate:Column{
                required property var modelData
                width:parent.width
                Num{caption:modelData[0];val:p.b[modelData[1]];factor:100;hi:49;onEdited:n=>p.put(modelData[1],n)}
                Slider{width:parent.width;from:0;to:.49;stepSize:.01;value:p.b[modelData[1]];onMoved:p.put(modelData[1],value)}
            }
        }
        Act{text:"Вернуть 10%";onClicked:{p.put("marginX",.1);p.put("marginY",.1)}}
        Label{visible:p.b.marginX<.1 || p.b.marginY<.1;text:"Отступ меньше рекомендованных 10%.";width:parent.width;wrapMode:Text.WordWrap;color:"#edaa52"}
        Flow{width:parent.width;spacing:4
            Repeater{model:[["Центр X","center-x"],["Центр Y","center-y"],["Центр зоны","center"],["Слева","left"],["Справа","right"],["Сверху","top"],["Снизу","bottom"]]
                delegate:Act{required property var modelData;text:modelData[0];onClicked:studio.alignBanner(modelData[1])}}}
        Label{visible:p.b.enabled && win.bannerOutside;text:"Баннер выходит за границы зоны. Измени размер или положение.";width:parent.width;wrapMode:Text.WordWrap;color:"#ff6677"}
        CheckBox{text:"Задать границы вручную";checked:p.b.customZone;onClicked:p.put("customZone",checked)}
        Repeater{
            model:[["Слева, %","zoneLeft"],["Сверху, %","zoneTop"],["Справа, %","zoneRight"],["Снизу, %","zoneBottom"]]
            delegate:Num{required property var modelData;visible:p.b.customZone;caption:modelData[0];val:p.b[modelData[1]];factor:100;onEdited:n=>p.put(modelData[1],n)}
        }
        Act{text:"Сохранить пресет баннера";onClicked:{win.page="presets";win.presetKind="banner"}}
        Act{text:"Сброс параметров баннера";onClicked:studio.reset("banner")}
    }
    Column{
        visible:p.idx>=0 && p.t.value!==undefined;width:parent.width;spacing:8
        Label{text:"Надпись";font.pixelSize:19;font.bold:true;color:win.ink}
        Act{text:"По центру кадра";enabled:p.idx>=0 && !!p.t.value;onClicked:studio.centerLayer(win.selectedLayer)}
        TextArea{width:parent.width;placeholderText:"Введите текст";text:p.t.value||"";wrapMode:TextEdit.Wrap;color:win.ink
            onActiveFocusChanged:if(!activeFocus && p.idx>=0 && text!==p.t.value)p.put("value",text)
            background:Rectangle{color:win.tile;radius:8}}
        ComboBox{width:parent.width;model:studio.fontNames;currentIndex:model.indexOf(p.t.font);font.family:p.t.font||"Roboto";onActivated:p.put("font",currentText)
            delegate:ItemDelegate{required property string modelData;width:parent.width;text:modelData;font.family:modelData}}
        ComboBox{width:parent.width;model:["По левому краю","По центру","По правому краю"];currentIndex:["left","center","right"].indexOf(p.t.align);onActivated:p.put("align",["left","center","right"][currentIndex])}
        Repeater{model:[["Размер, px","size",10,250,1],["Ширина, %","width",5,100,100],["X, %","x",-100,100,100],["Y, %","y",-100,100,100],["Обводка, px","stroke",0,20,1],["Прозрачность, %","opacity",0,100,100]]
            delegate:Num{required property var modelData;caption:modelData[0];val:p.t[modelData[1]]||0;lo:modelData[2];hi:modelData[3];factor:modelData[4];onEdited:n=>p.put(modelData[1],n)}}
        Swatch{caption:"Цвет текста";val:p.t.color||"#ffffff";onEdited:v=>p.put("color",v)}
        Swatch{caption:"Цвет обводки";val:p.t.strokeColor||"#000000";onEdited:v=>p.put("strokeColor",v)}
        CheckBox{text:"Тень";checked:!!p.t.shadow;onClicked:p.put("shadow",checked)}
        Row{spacing:4;Act{text:"Выше";onClicked:{let i=Math.min(p.idx+1,p.s.texts.length-1);studio.textAction("up",p.idx);win.inspect("text"+i)}} Act{text:"Ниже";onClicked:{let i=Math.max(0,p.idx-1);studio.textAction("down",p.idx);win.inspect("text"+i)}}}
        Row{spacing:4;Act{text:"Дублировать";onClicked:{let i=p.idx;studio.textAction("copy",i);win.inspect("text"+(i+1))}} Act{text:"Удалить";onClicked:{studio.textAction("remove",p.idx);win.page="texts"}}}
    }
}
