import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import Studio.Maze 1.0
import ".."
ApplicationWindow {
    id:editor;objectName:"circleMazeEditor";title:"Circle Maze · Video Circle Studio";width:1280;height:850;minimumWidth:930;minimumHeight:600
    color:win.base
    palette.window:win.panel;palette.windowText:win.ink;palette.text:win.ink;palette.button:win.tile;palette.buttonText:win.ink;palette.base:win.tile;palette.highlight:"#007aff"
    property var cfg:maze.config
    property string group:"global"
    property int selected:0
    property int tab:0
    property int activeLayout:-1
    property real seconds:0
    property bool playing:false
    property bool moving:false
    property bool guides:true
    property real elapsed:0
    property var obj:group==="global"?cfg:cfg[group][Math.min(selected,cfg[group].length-1)]
    onCfgChanged:{activeLayout=-1;if(group!=="global")selected=Math.min(selected,cfg[group].length-1);seconds=0}
    property real pixelScale:1080*cfg.width/2
    property real ringThickness:cfg.rings[0].thickness*pixelScale
    property real ringGap:cfg.rings.length>1?(cfg.rings[1].radius-cfg.rings[0].radius-(cfg.rings[0].thickness+cfg.rings[1].thickness)/2)*pixelScale:18
    property bool advancedGeometry:false
    onClosing:playing=false
    function put(key,value){maze.setValue(group,selected,key,value)}
    function globalValue(key,value){maze.setValue("global",0,key,value)}
    Timer{interval:16;running:editor.visible && editor.playing;repeat:true
        onTriggered:{let now=Date.now();let dt=editor.elapsed?Math.min(.08,(now-editor.elapsed)/1000):.016;editor.elapsed=now;editor.seconds=(editor.seconds+dt)%editor.cfg.duration}}
    onPlayingChanged:elapsed=0
    ColumnLayout{anchors.fill:parent;spacing:1
        Rectangle{Layout.fillWidth:true;Layout.preferredHeight:54;color:win.panel
            RowLayout{anchors.fill:parent;anchors.margins:12
                Act{objectName:"backToMontage";text:"← Вернуться к монтажу";onClicked:{editor.playing=false;editor.hide();win.show();win.raise();win.requestActivate()}}
                Label{text:"Circle Maze";color:win.ink;font.pixelSize:20;font.bold:true}
                Label{text:"Прозрачный слой";color:win.muted;Layout.fillWidth:true}
                Toggle{text:"Включить в ролик";checked:editor.cfg.enabled;onClicked:editor.globalValue("enabled",checked)}
                Act{text:"Экспорт MOV";primary:true;enabled:!studio.busy;onClicked:exportFolder.open()}
            }}
        RowLayout{Layout.fillWidth:true;Layout.fillHeight:true;spacing:1
            Rectangle{Layout.preferredWidth:210;Layout.fillHeight:true;color:win.panel
                ScrollView{anchors.fill:parent;anchors.margins:12;contentWidth:availableWidth;clip:true
                    Column{width:parent.width;spacing:7
                        Act{width:parent.width;text:"Размер и толщина колец";primary:editor.group==="global";onClicked:{editor.group="global";editor.tab=0}}
                        Label{text:"ГОТОВЫЕ РАЗМЕРЫ";color:win.muted;font.pixelSize:11}
                        Repeater{model:maze.layoutNames;delegate:Act{required property string modelData;required property int index;width:parent.width;text:modelData;primary:editor.activeLayout===index;onClicked:{maze.applyLayout(index);editor.activeLayout=index;presets.currentIndex=presets.model.indexOf(modelData);editor.group="global";editor.tab=0}}}
                        Label{text:"КОЛЬЦА";font.pixelSize:11;color:win.muted;topPadding:12}
                        Repeater{model:editor.cfg.rings;delegate:Act{required property var modelData;required property int index;width:parent.width;text:"Кольцо "+(index+1);primary:editor.group==="rings" && editor.selected===index
                            onClicked:{editor.group="rings";editor.selected=index}}}
                        Label{text:"ШАРИКИ";font.pixelSize:11;color:win.muted;topPadding:12}
                        Repeater{model:editor.cfg.balls;delegate:Act{required property var modelData;required property int index;width:parent.width;text:"Шарик "+(index+1);primary:editor.group==="balls" && editor.selected===index
                            onClicked:{editor.group="balls";editor.selected=index}}}
                        Label{text:"ПРЕСЕТЫ";font.pixelSize:11;color:win.muted;topPadding:12}
                        Choice{id:presets;width:parent.width;model:maze.names}
                        Entry{id:presetName;width:parent.width;placeholderText:"Название / новое имя"}
                        Flow{width:parent.width;spacing:5
                            Act{text:"Сохранить";enabled:presets.currentText!=="";onClicked:editor.savePreset("save",presets.currentText,"")}
                            Act{text:"Сохранить как";enabled:presetName.text.trim()!=="";onClicked:editor.savePreset("save",presetName.text.trim(),"")}
                            Act{text:"Восстановить настройки";onClicked:maze.preset("restore","","")}
                            Act{text:"Загрузить";enabled:presets.currentText!=="";onClicked:maze.preset("apply",presets.currentText,"")}
                            Act{text:"Копия";enabled:presets.currentText!=="";onClicked:editor.savePreset("copy",presets.currentText,presetName.text.trim())}
                            Act{text:"Переименовать";enabled:presets.currentText!=="";onClicked:editor.savePreset("rename",presets.currentText,presetName.text.trim())}
                            Act{text:"Удалить";enabled:presets.currentText!=="";onClicked:maze.preset("delete",presets.currentText,"")}
                            Act{text:"Импорт";onClicked:importPreset.open()}
                            Act{text:"Экспорт";enabled:presets.currentText!=="";onClicked:exportPreset.open()}
                        }
                    }}}
            ColumnLayout{Layout.fillWidth:true;Layout.fillHeight:true;spacing:8
                RowLayout{Layout.fillWidth:true;Layout.margins:8
                    Toggle{text:"Перемещение слоя";checked:editor.moving;onClicked:editor.moving=checked}
                    Toggle{text:"Направляющие";checked:editor.guides;onClicked:editor.guides=checked}
                    Item{Layout.fillWidth:true}
                }
                Item{id:space;Layout.fillWidth:true;Layout.fillHeight:true
                    Rectangle{id:stage;width:Math.min(parent.width-20,(parent.height-10)*9/16);height:width*16/9;anchors.centerIn:parent;color:win.dark?"#20242a":"#e9edf1";clip:true
                        Canvas{anchors.fill:parent;onPaint:{let p=getContext("2d");p.fillStyle=win.dark?"#292e36":"#d7dee6";for(let y=0;y<height;y+=14)for(let x=0;x<width;x+=14)if((x/14+y/14)%2===0)p.fillRect(x,y,14,14)}}
                        Rectangle{visible:editor.guides;x:parent.width/2;width:1;height:parent.height;color:"#397daf"}
                        Rectangle{visible:editor.guides;y:parent.height/2;height:1;width:parent.width;color:"#397daf"}
                        Item{id:mazeBox;x:editor.cfg.x*stage.width+dragX;y:editor.cfg.y*stage.height+dragY;width:editor.cfg.width*stage.width+sizeDelta;height:width;rotation:editor.cfg.rotation;opacity:editor.cfg.opacity
                            property real dragX:0;property real dragY:0;property real sizeDelta:0
                            MazeView{objectName:"mazePreview";anchors.fill:parent;enabled:!editor.moving
                                property var settings:editor.cfg;property real moment:editor.seconds
                                onSettingsChanged:configure(settings,moment);onMomentChanged:configure(settings,moment)
                                Component.onCompleted:configure(settings,moment)
                                onPicked:(kind,index)=>{editor.group=kind;editor.selected=index}}
                            Rectangle{anchors.fill:parent;color:"transparent";border.width:editor.moving?1:0;border.color:"#007aff"}
                            MouseArea{anchors.fill:parent;enabled:editor.moving;cursorShape:Qt.SizeAllCursor
                                property point origin
                                onPressed:m=>origin=mapToItem(stage,m.x,m.y)
                                onPositionChanged:m=>{if(pressed){let pos=mapToItem(stage,m.x,m.y);mazeBox.dragX=pos.x-origin.x;mazeBox.dragY=pos.y-origin.y}}
                                onReleased:{let x=mazeBox.x/stage.width,y=mazeBox.y/stage.height;mazeBox.dragX=0;mazeBox.dragY=0;studio.geometry("maze",x,y,-1)}}
                            Rectangle{visible:editor.moving;x:parent.width-7;y:parent.height-7;width:14;height:14;radius:7;color:"#007aff"
                                MouseArea{anchors.fill:parent;anchors.margins:-5;cursorShape:Qt.SizeFDiagCursor;property real begin
                                    onPressed:m=>begin=mapToItem(stage,m.x,m.y).x
                                    onPositionChanged:m=>{if(pressed)mazeBox.sizeDelta=mapToItem(stage,m.x,m.y).x-begin}
                                    onReleased:{let width=mazeBox.width/stage.width;mazeBox.sizeDelta=0;editor.globalValue("width",Math.max(.02,width))}}}
                        }
                    }}
                RowLayout{Layout.fillWidth:true;Layout.margins:8
                    Act{text:editor.playing?"Ⅱ":"▶";onClicked:editor.playing=!editor.playing}
                    Act{text:"‹";onClicked:{editor.playing=false;editor.seconds=Math.max(0,editor.seconds-1/editor.cfg.fps)}}
                    Act{text:"›";onClicked:{editor.playing=false;editor.seconds=Math.min(editor.cfg.duration-1/editor.cfg.fps,editor.seconds+1/editor.cfg.fps)}}
                    Label{text:editor.seconds.toFixed(2)+" / "+editor.cfg.duration+" с";color:win.muted}
                    Choice{model:["30 FPS","60 FPS"];currentIndex:editor.cfg.fps===30?0:1;onActivated:editor.globalValue("fps",currentIndex===0?30:60)}
                }
                Slider{Layout.fillWidth:true;Layout.margins:8;from:0;to:editor.cfg.duration;value:editor.seconds;onMoved:{editor.playing=false;editor.seconds=value}}
            }
            Rectangle{Layout.preferredWidth:320;Layout.fillHeight:true;color:win.panel
                ColumnLayout{anchors.fill:parent;anchors.margins:13;spacing:10
                    Label{text:editor.group==="global"?"Лабиринт":(editor.group==="rings"?"Кольцо ":"Шарик ")+(editor.selected+1);font.pixelSize:19;font.bold:true;color:win.ink}
                    Choice{Layout.fillWidth:true;model:["Геометрия","Физика","Цвета и градиенты","Анимации и эффекты","Пакетная генерация"];currentIndex:editor.tab;onActivated:editor.tab=currentIndex}
                    ScrollView{id:inspector;Layout.fillWidth:true;Layout.fillHeight:true;contentWidth:availableWidth;clip:true
                        Column{width:inspector.availableWidth;spacing:8
                            Column{width:parent.width;spacing:7;visible:editor.tab===0 && editor.group==="global"
                                Act{text:"По центру кадра";onClicked:studio.centerLayer("maze")}
                                Repeater{model:[["X, % кадра","x",-200,200,100],["Y, % кадра","y",-200,200,100],["Размер лабиринта, % ширины кадра","width",2,300,100],["Поворот, °","rotation",-360,360,1],["Непрозрачность, %","opacity",0,100,100]]
                                    delegate:Num{required property var modelData;caption:modelData[0];val:editor.cfg[modelData[1]];lo:modelData[2];hi:modelData[3];factor:modelData[4];onEdited:n=>editor.globalValue(modelData[1],n)}}
                                Choice{width:parent.width;model:["Под видеокружком","Над видеокружком","Поверх всех слоёв"];currentIndex:["under","above","top"].indexOf(editor.cfg.order);onActivated:editor.globalValue("order",["under","above","top"][currentIndex])}
                                Label{text:"Все кольца сразу";color:win.ink;font.bold:true;topPadding:12}
                                Num{caption:"Количество колец";val:editor.cfg.rings.length;lo:1;hi:30;onEdited:n=>maze.easyGeometry(Math.round(n),editor.ringThickness,editor.ringGap)}
                                Num{caption:"Толщина колец, px";val:Math.round(editor.ringThickness*10)/10;lo:1;hi:60;onEdited:n=>maze.easyGeometry(editor.cfg.rings.length,n,editor.ringGap)}
                                Slider{width:parent.width;from:2;to:Math.max(2,Math.min(40,editor.pixelScale*.12,editor.cfg.rings.length>1?.76*editor.pixelScale/(editor.cfg.rings.length-1)-editor.ringGap:40));value:editor.ringThickness;onMoved:maze.easyGeometry(editor.cfg.rings.length,value,editor.ringGap)}
                                Num{caption:"Промежуток между кольцами, px";val:Math.round(editor.ringGap*10)/10;lo:3;hi:100;onEdited:n=>maze.easyGeometry(editor.cfg.rings.length,editor.ringThickness,n)}
                                Label{text:"Размер всего лабиринта меняется полем «Размер лабиринта» выше. Толщина — ширина линии кольца. Пиксели указаны для видео шириной 1080 px. Размер шариков подстраивается под проходы.";width:parent.width;wrapMode:Text.WordWrap;color:win.muted}
                                Toggle{text:"Дополнительная геометрия";checked:editor.advancedGeometry;onClicked:editor.advancedGeometry=checked}
                                Column{width:parent.width;spacing:7;visible:editor.advancedGeometry
                                Label{text:"Новая геометрия";color:win.ink;font.bold:true;topPadding:12}
                                SpinBox{id:ringCount;from:1;to:30;value:editor.cfg.rings.length;editable:true}
                                Num{id:inner;caption:"Внутренний радиус";val:.30;lo:.06;hi:.85;onEdited:n=>val=n}
                                Num{id:outer;caption:"Внешний радиус";val:.86;lo:.06;hi:.91;onEdited:n=>val=n}
                                Num{id:thickness;caption:"Толщина кольца";val:.012;lo:.003;hi:.12;onEdited:n=>val=n}
                                Label{text:"Шарики";color:win.muted}
                                SpinBox{id:ballCount;from:1;to:20;value:editor.cfg.balls.length;editable:true}
                                Act{text:"Создать геометрию";primary:true;onClicked:maze.generate(ringCount.value,inner.val,outer.val,thickness.val,ballCount.value)}
                                Label{text:"Размеры заданы в локальных единицах. Радиус области — 1.";width:parent.width;wrapMode:Text.WordWrap;color:win.muted}
                                }
                            }
                            Column{width:parent.width;spacing:7;visible:editor.tab===0 && editor.group==="rings"
                                Label{text:"Меняется только выбранное кольцо. Для всех колец нажмите «Размер и толщина колец» слева.";width:parent.width;wrapMode:Text.WordWrap;color:win.muted}
                                Num{caption:"Диаметр кольца, px";val:Math.round(editor.obj.radius*editor.pixelScale*20)/10;lo:1;hi:1080;onEdited:n=>editor.put("radius",n/(editor.pixelScale*2))}
                                Num{caption:"Толщина кольца, px";val:Math.round(editor.obj.thickness*editor.pixelScale*10)/10;lo:1;hi:60;onEdited:n=>editor.put("thickness",n/editor.pixelScale)}
                                Repeater{model:[["Отверстия","holes",1,4],["Ширина отверстия, °","gap",4,160],["Начальный угол, °","angle",-360,360],["Вращение, °/с","omega",-180,180]]
                                    delegate:Num{required property var modelData;caption:modelData[0];val:editor.obj[modelData[1]]||0;lo:modelData[2];hi:modelData[3];onEdited:n=>editor.put(modelData[1],n)}}
                                Repeater{model:editor.obj.offsets||[]
                                    delegate:Num{required property real modelData;required property int index;caption:"Угол отверстия "+(index+1)+", °";val:modelData;lo:0;hi:359.99;onEdited:n=>{let offsets=editor.obj.offsets.slice();offsets[index]=n;editor.put("offsets",offsets)}}}
                                Toggle{text:"Скруглённые края";checked:!!editor.obj.rounded;onClicked:editor.put("rounded",checked)}
                            }
                            Column{width:parent.width;spacing:7;visible:editor.tab===0 && editor.group==="balls"
                                Repeater{model:[["Радиус","radius",.003,.15],["Начальный X","x",-1,1],["Начальный Y","y",-1,1]]
                                    delegate:Num{required property var modelData;caption:modelData[0];val:editor.obj[modelData[1]]||0;lo:modelData[2];hi:modelData[3];onEdited:n=>editor.put(modelData[1],n)}}
                            }
                            Column{width:parent.width;spacing:7;visible:editor.tab===1
                                Choice{width:parent.width;model:["Physical · свободная физика","Controlled · поиск отверстий"];currentIndex:editor.cfg.mode==="physical"?0:1;onActivated:editor.globalValue("mode",currentIndex===0?"physical":"controlled")}
                                Num{caption:"Гравитация мира";val:editor.cfg.gravity;lo:-8;hi:8;onEdited:n=>editor.globalValue("gravity",n)}
                                Num{caption:"Сопротивление среды";val:editor.cfg.drag;hi:5;onEdited:n=>editor.globalValue("drag",n)}
                                Toggle{text:"Столкновения шариков";checked:editor.cfg.ballCollisions;onClicked:editor.globalValue("ballCollisions",checked)}
                                Column{visible:editor.group==="balls";width:parent.width;spacing:7
                                    Repeater{model:[["Масса","mass",.01,100],["Скорость X","vx",-4,4],["Скорость Y","vy",-4,4],["Максимальная скорость","maxSpeed",.05,4],["Буст от стенки","impactBoost",0,2],["Упругость","restitution",0,1],["Трение","friction",0,1],["Влияние гравитации","gravity",0,3]]
                                        delegate:Num{required property var modelData;caption:modelData[0];val:editor.obj[modelData[1]]||0;lo:modelData[2];hi:modelData[3];onEdited:n=>editor.put(modelData[1],n)}}}
                            }
                            Column{width:parent.width;spacing:8;visible:editor.tab===2
                                Choice{width:parent.width;model:maze.schemes;onActivated:maze.scheme(currentText)}
                                ColorEditor{visible:editor.group!=="global";group:editor.group==="global"?"rings":editor.group;selection:editor.group==="global"?0:editor.selected}
                                Label{visible:editor.group==="global";text:"Выберите кольцо или шарик для редактирования каждого визуального слоя.";color:win.muted;width:parent.width;wrapMode:Text.WordWrap}
                            }
                            Column{width:parent.width;spacing:7;visible:editor.tab===3
                                Choice{width:parent.width;model:["Исчезать после первого шарика","Исчезать после всех шариков"];currentIndex:editor.cfg.passRule==="first"?0:1;onActivated:editor.globalValue("passRule",currentIndex===0?"first":"all")}
                                Repeater{model:[["Исчезновение, с","fade",.1,2],["Уменьшение масштаба","shrink",0,.3],["Вспышка","flash",0,1],["Частицы","particles",0,60],["Переход между циклами, с","transition",.1,3]]
                                    delegate:Num{required property var modelData;caption:modelData[0];val:editor.cfg[modelData[1]];lo:modelData[2];hi:modelData[3];onEdited:n=>editor.globalValue(modelData[1],n)}}
                                Choice{width:parent.width;model:["Повтор лабиринта","Новая геометрия отверстий"];currentIndex:editor.cfg.cycle==="repeat"?0:1;onActivated:editor.globalValue("cycle",currentIndex===0?"repeat":"random")}
                                Toggle{text:"Новые цвета в каждом цикле";checked:editor.cfg.cycleColors;onClicked:editor.globalValue("cycleColors",checked)}
                                Column{visible:editor.group==="balls";width:parent.width;spacing:7
                                    Repeater{model:[["Сила следа","trail",0,1],["Длина следа, с","trailLength",0,2],["Сжатие при ударе","squash",0,.4],["Пульсация","pulse",0,.2],["Изменение цвета, об/с","colorSpeed",-3,3]]
                                        delegate:Num{required property var modelData;caption:modelData[0];val:editor.obj[modelData[1]]||0;lo:modelData[2];hi:modelData[3];onEdited:n=>editor.put(modelData[1],n)}}}
                            }
                            Column{width:parent.width;spacing:7;visible:editor.tab===4
                                Num{caption:"Seed";val:editor.cfg.seed;hi:2147483647;onEdited:n=>editor.globalValue("seed",Math.round(n))}
                                Choice{width:parent.width;model:["Одинаковый лабиринт","Случайный лабиринт","Выбор случайных параметров"];currentIndex:["same","random","custom"].indexOf(editor.cfg.batch);onActivated:editor.globalValue("batch",["same","random","custom"][currentIndex])}
                                Repeater{model:[["Количество колец","count"],["Отверстия","holes"],["Вращение","rotation"],["Количество шариков","ballCount"],["Цвета","colors"],["Градиенты","gradients"],["Начальные скорости","velocities"],["Физика","physics"]]
                                    delegate:Toggle{required property var modelData;text:modelData[0];checked:editor.cfg.randomize.indexOf(modelData[1])>=0
                                        onClicked:{let a=editor.cfg.randomize.filter(v=>v!==modelData[1]);if(checked)a.push(modelData[1]);editor.globalValue("randomize",a)}}}
                                Act{text:"Новый случайный вариант";onClicked:maze.reroll()}
                                Num{caption:"Длительность MOV, с";val:editor.cfg.duration;lo:.1;hi:3600;onEdited:n=>editor.globalValue("duration",n)}
                                Num{caption:"Количество MOV";val:editor.cfg.batchCount;lo:1;hi:100;onEdited:n=>editor.globalValue("batchCount",Math.round(n))}
                                Label{width:parent.width;wrapMode:Text.WordWrap;color:win.muted;text:"В составе ролика длительность определяется исходным видео. Для самостоятельного экспорта используется длительность выше."}
                            }
                        }}
                }}
        }
    }
    FolderDialog{id:exportFolder;onAccepted:{maze.export(selectedFolder.toString());win.page="queue";editor.playing=false;editor.close()}}
    function savePreset(action,source,target){
        if ((action==="save" && maze.names.includes(source)) || (source!==target && maze.names.includes(target))){
            replaceMaze.action=action;replaceMaze.sourceName=source;replaceMaze.targetName=target;replaceMaze.open()
        } else maze.preset(action,source,target)
    }
    Dialog{
        id:replaceMaze;title:"Имя уже занято";modal:true;anchors.centerIn:Overlay.overlay;width:340
        property string action
        property string sourceName
        property string targetName
        contentItem:Column{
            spacing:8
            Label{text:"Заменить «"+(replaceMaze.targetName||replaceMaze.sourceName)+"»?"}
            Row{spacing:6
                Act{text:"Заменить";onClicked:{maze.preset(replaceMaze.action==="save"?"replace":replaceMaze.action+"-replace",replaceMaze.sourceName,replaceMaze.targetName);replaceMaze.close()}}
                Act{text:"Другое имя";onClicked:{replaceMaze.close();presetName.forceActiveFocus();presetName.selectAll()}}
                Act{text:"Отмена";onClicked:replaceMaze.close()}
            }
        }
    }
    FileDialog{id:importPreset;nameFilters:["Пресет (*.json)"];onAccepted:maze.preset("import",presetName.text,selectedFile.toString())}
    FileDialog{id:exportPreset;fileMode:FileDialog.SaveFile;defaultSuffix:"json";nameFilters:["Пресет (*.json)"];onAccepted:maze.preset("export",presets.currentText,selectedFile.toString())}
}
