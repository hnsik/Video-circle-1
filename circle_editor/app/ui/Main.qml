import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import QtMultimedia
import Studio.Editor 1.0
import Studio.Maze 1.0
import "maze"
ApplicationWindow {
    id:win;visible:true;width:1240;height:820;minimumWidth:740;minimumHeight:520
    title:"Video Circle Studio · "+studio.projectName
    property bool dark:studio.appearance==="dark"
    property color base:dark?"#111215":"#eff0f3"
    property color panel:dark?"#1c1e23":"#ffffff"
    property color tile:dark?"#292c33":"#edeff3"
    property color hover:dark?"#333944":"#e0e5ed"
    property color line:dark?"#353942":"#d6d9df"
    property color ink:dark?"#f2f3f6":"#151820"
    property color muted:dark?"#a4abb8":"#525d70"
    color:base;palette.window:panel;palette.windowText:ink;palette.button:tile;palette.buttonText:ink;palette.text:ink;palette.base:tile;palette.highlight:"#007aff";font.family:"Roboto"
    property string page:"source"
    property string selectedLayer:"circle"
    property string presetKind:"project"
    property string importKind:"source"
    property var s:studio.state
    property var info:(studio.libraryData.source||[]).find(a=>a.path===s.selected)||{}
    property real duration:info.duration?info.duration+s.circle.fade:0
    property real at:1
    property var plates:({})
    property int resumeMs:-1
    property real chunkStart:0
    property real chunkEnd:0
    property bool wantPlay:false
    property var monitor:studio.monitorSettings
    property var outputDevice:audioDevices.audioOutputs.find(d=>d.description===monitor.device)||audioDevices.defaultAudioOutput
    function monitorVolume(v){studio.setMonitor(v,monitor.muted,monitor.device)}
    function toggleSound(){studio.setMonitor(monitor.volume, !monitor.muted, monitor.device)}
    MediaDevices{id:audioDevices}
    property bool preparing:false
    property bool guides:false
    property bool cropMode:false
    property bool bannerOutside:bannerBox.outsideZone
    property real zoom:1
    property var nav:[["▤","Проекты","projects"],["▷","Исходные видео","source"],["▧","Фоновые видео","background"],["▱","Баннеры","banner"],["♫","Музыка и звуки","audio"],["T","Текст","texts"],["◎","Лабиринт","maze"],["◇","Пресеты","presets"],["☷","Очередь обработки","queue"],["⚙","Настройки","settings"]]
    function openMaze(){mazeEditor.show();mazeEditor.raise();mazeEditor.requestActivate()}
    function titleFor(key){let n=nav.find(i=>i[2]===key);return n?n[1]:"Инспектор"}
    function beginGeometry(){
        if(player.source.toString()){wantPlay=false;studio.invalidateMovie();player.stop();player.source="";stillTimer.restart()}
    }
    function inspect(id){selectedLayer=id;page="editor";if(id!=="circle")cropMode=false}
    function clock(s){s=Math.max(0,s||0);return Math.floor(s/60)+":"+Math.floor(s%60).toString().padStart(2,"0")}
    function pick(kind){importKind=kind;files.open()}
    function chooseFolder(){folder.open()}
    function notice(msg){errorText.text=msg;alerts.open()}
    function loadChunk(){stillTimer.stop();preparing=true;studio.preview(true,at)}
    function seek(v){
        at=Math.min(Math.max(0,duration-.04),Math.max(0,v))
        if(player.source.toString()){
            if(at>=chunkStart && at<chunkEnd-.02)player.position=(at-chunkStart)*1000
            else {player.stop();player.source="";loadChunk()}
        }else if(wantPlay)loadChunk();else stillTimer.restart()
    }
    function play(){
        if(wantPlay){wantPlay=false;player.pause();return}
        wantPlay=true
        if(at>=duration-.06)at=0
        if(player.source.toString() && at>=chunkStart && at<chunkEnd-.02){player.play();return}
        if(s.selected)loadChunk()
    }
    Timer{id:stillTimer;interval:140;onTriggered:if(win.s.selected){win.preparing=true;studio.preview(false,win.at)}}
    Component.onCompleted:if(s.selected)stillTimer.start()
    Connections{target:studio
        function onChanged(){win.wantPlay=false;studio.invalidateMovie();player.stop();player.source="";win.preparing=false
            if(win.s.selected){if(win.duration>0)win.at=Math.min(Math.max(win.at,0),Math.max(0,win.duration-.04));stillTimer.restart()}else win.plates=({})}
        function onPlatesReady(result){win.plates=result;if(!win.wantPlay)win.preparing=false}
        function onMessage(msg){win.preparing=false;win.wantPlay=false;player.pause();win.notice(msg)}
        function onPreviewReady(url,movie){}
        function onPreviewChunkReady(url,start,end,total){
            win.chunkStart=start;win.chunkEnd=end;win.resumeMs=Math.max(0,win.at-start)*1000
            player.source=url
        }
    }
    MediaPlayer{id:player;objectName:"projectPlayer";videoOutput:screen
        audioOutput:AudioOutput{id:monitorAudio;objectName:"monitorAudio";volume:win.monitor.volume;muted:win.monitor.muted;device:win.outputDevice}
        onPositionChanged:(position)=>{if(source.toString() && playbackState===MediaPlayer.PlayingState && win.resumeMs<0)win.at=win.chunkStart+position/1000}
        onMediaStatusChanged:{
            if((mediaStatus===MediaPlayer.LoadedMedia || mediaStatus===MediaPlayer.BufferedMedia) && win.resumeMs>=0){
                let start=win.resumeMs;win.resumeMs=-1;position=start;win.preparing=false
                if(win.wantPlay)Qt.callLater(function(){if(win.wantPlay)player.play()})
            }
            if(mediaStatus===MediaPlayer.EndOfMedia && win.wantPlay){
                win.at=win.chunkEnd
                if(win.chunkEnd<win.duration-.04)win.loadChunk()
                else win.wantPlay=false
            }
        }
        onErrorOccurred:(e,m)=>{win.wantPlay=false;win.preparing=false;win.notice("Ошибка воспроизведения: "+m)}
    }
    Shortcut{sequence:"Ctrl+Z";enabled:win.page==="editor" && !(win.activeFocusItem instanceof TextField) && !(win.activeFocusItem instanceof TextArea);onActivated:studio.undoGeometry(false)}
    Shortcut{sequence:"Ctrl+Y";enabled:win.page==="editor" && !(win.activeFocusItem instanceof TextField) && !(win.activeFocusItem instanceof TextArea);onActivated:studio.undoGeometry(true)}
    MazeEditor{id:mazeEditor}
    FileDialog{id:files;fileMode:FileDialog.OpenFiles;title:"Добавить файлы";nameFilters:win.importKind==="music"||win.importKind==="sfx"?["Аудио (*.mp3 *.wav *.aac *.m4a *.flac *.ogg)"]:win.importKind==="banner"?["Видеобаннеры (*.mp4 *.mov *.webm)"]:["Видео (*.mp4 *.mov *.mkv *.webm *.avi)"];onAccepted:studio.add(win.importKind,selectedFiles)}
    FolderDialog{id:folder;title:"Куда сохранить готовые MP4";onAccepted:studio.edit("project","folder",studio.filePath(selectedFolder.toString()))}
    Dialog{id:alerts;title:"Video Circle Studio";modal:true;anchors.centerIn:parent;width:Math.min(520,win.width-50);standardButtons:Dialog.Ok
        contentItem:ScrollView{implicitHeight:Math.min(280,errorText.implicitHeight+10);TextArea{id:errorText;readOnly:true;wrapMode:TextEdit.Wrap;color:win.ink}}}
    ColumnLayout{anchors.fill:parent;spacing:0
        Rectangle{Layout.fillWidth:true;Layout.preferredHeight:58;color:panel
            RowLayout{anchors.fill:parent;anchors.margins:11;spacing:10
                Rectangle{width:30;height:30;radius:9;color:"#007aff";Rectangle{anchors.centerIn:parent;width:16;height:16;radius:8;color:"transparent";border.width:2;border.color:"white"}}
                Label{text:"Video Circle Studio";font.pixelSize:17;font.bold:true;color:ink}
                Rectangle{width:1;height:20;color:line}
                Label{text:studio.projectName;color:muted;Layout.fillWidth:true;elide:Text.ElideRight}
                Act{text:"Кружок";onClicked:inspect("circle")}
                Act{text:studio.busy?"Очередь":"Экспорт";primary:true;onClicked:{win.page="queue";if(!win.s.folder)folder.open()}}
            }}
        RowLayout{Layout.fillWidth:true;Layout.fillHeight:true;spacing:1
            Rectangle{Layout.preferredWidth:win.width<1000?56:190;Layout.fillHeight:true;color:panel
                Column{anchors.fill:parent;anchors.margins:7;spacing:4
                    Repeater{model:nav;delegate:ItemDelegate{
                        required property var modelData;width:parent.width;height:39
                        onClicked:{win.page=modelData[2];if(win.page==="maze")win.openMaze()}
                        ToolTip.visible:hovered && win.width<1000;ToolTip.text:modelData[1]
                        contentItem:Row{spacing:10;Text{text:modelData[0];width:22;font.pixelSize:18;color:win.page===modelData[2]?"#5baaff":muted;horizontalAlignment:Text.AlignHCenter}
                            Text{visible:win.width>=1000;text:modelData[1];font.pixelSize:13;color:win.page===modelData[2]?ink:muted}}
                        background:Rectangle{radius:8;color:win.page===modelData[2]?win.tile:"transparent";Behavior on color{ColorAnimation{duration:160}}}
                    }}
                }}
            ColumnLayout{Layout.fillHeight:true;Layout.fillWidth:true;spacing:0
                Item{Layout.fillWidth:true;Layout.preferredHeight:40
                    RowLayout{anchors.fill:parent;anchors.leftMargin:15;anchors.rightMargin:12
                        Label{text:"Монитор";font.bold:true;color:ink;Layout.fillWidth:true}
                        CheckBox{text:"Сетка";checked:guides;onClicked:guides=checked}
                        ComboBox{model:["75%","100%","125%","150%"];currentIndex:1;onActivated:win.zoom=[.75,1,1.25,1.5][currentIndex]}}}
                Flickable{id:viewport;Layout.fillWidth:true;Layout.fillHeight:true;clip:true
                    contentWidth:Math.max(width,canvas.width+24);contentHeight:Math.max(height,canvas.height+14)
                    Rectangle{id:canvas;x:(viewport.contentWidth-width)/2;y:(viewport.contentHeight-height)/2
                        width:Math.min(viewport.width-24,(viewport.height-14)*9/16)*win.zoom;height:width*16/9;color:"#090a0d";clip:true
                        Image{anchors.fill:parent;source:plates.background||"";fillMode:Image.Stretch;visible:!!s.selected && !player.source.toString()}
                        VideoOutput{id:screen;anchors.fill:parent;visible:!!player.source.toString()}
                        Column{visible:!s.selected;anchors.centerIn:parent;spacing:10
                            Label{anchors.horizontalCenter:parent.horizontalCenter;text:"Исходное видео";color:"#e1e3e9";font.bold:true;font.pixelSize:17}
                            Act{anchors.horizontalCenter:parent.horizontalCenter;text:"+ Добавить";primary:true;onClicked:win.pick("source")}}
                        Rectangle{visible:guides;x:parent.width/2;width:1;height:parent.height;color:"#82adff";opacity:.6}
                        Rectangle{visible:guides;y:parent.height/2;height:1;width:parent.width;color:"#82adff";opacity:.6}
                        LayerBox{
                            visible:s.maze.enabled && !player.source.toString();targetLayer:"maze";itemData:s.maze;ratio:1
                            rotation:s.maze.rotation;opacity:s.maze.opacity
                            z:s.maze.order==="under"?1:s.maze.order==="above"?3:7
                            MazeView{anchors.fill:parent;enabled:false;z:-1
                                property var settings:studio.mazePreviewConfig
                                property real moment:win.at
                                onSettingsChanged:configure(settings,moment)
                                onMomentChanged:configure(settings,moment)
                                Component.onCompleted:configure(settings,moment)}
                        }
                        LayerBox{id:circleBox;z:2;visible:!!s.selected;targetLayer:"circle";itemData:s.circle
                            Disc{
                                x:0;y:0;z:-1;width:parent.width;height:parent.height;visible:!player.source.toString()
                                opacity:Math.min(1,Math.max(0,win.at/s.circle.fade))
                                property var params:[plates.source||"",s.circle.zoom,circleBox.livePanX,circleBox.livePanY,s.circle.stroke*canvas.width/1080,s.circle.color,s.circle.fit,s.circle.matte]
                                onParamsChanged:configure(params[0],params[1],params[2],params[3],params[4],params[5],params[6],params[7])
                            }
                        }
                        Rectangle{
                            visible:win.selectedLayer==="banner" && win.page==="editor" && s.banner.enabled
                            z:3
                            property var zone:studio.bannerZone
                            x:zone[0]*canvas.width;y:zone[1]*canvas.height
                            width:Math.max(0,zone[2]-zone[0])*canvas.width
                            height:Math.max(0,zone[3]-zone[1])*canvas.height
                            color:bannerBox.outsideZone?"#33ff4655":"#25007aff"
                            border.color:bannerBox.outsideZone?"#ff4655":"#55aaff"
                            border.width:1
                        }
                        LayerBox{id:bannerBox;z:4;visible:!!s.selected && s.banner.enabled;targetLayer:"banner";itemData:s.banner
                            property bool outsideZone:{
                                let z=studio.bannerZone
                                return x/canvas.width<z[0]-.0001 || y/canvas.height<z[1]-.0001 ||
                                    (x+width)/canvas.width>z[2]+.0001 || (y+height)/canvas.height>z[3]+.0001
                            }
                            property var meta:(studio.libraryData.banner||[]).find(v=>v.path===s.banner.path)||{}
                            property real angle:s.banner.rotation*Math.PI/180
                            property real aspect:(meta.h||1)*(1-s.banner.top-s.banner.bottom)/((meta.w||1)*(1-s.banner.left-s.banner.right))
                            Image{anchors.fill:parent;z:-1;visible:!player.source.toString();source:plates.banner||"";fillMode:Image.Stretch}
                            scaleFactor:rotationScale
                            property real rotationScale:Math.abs(Math.cos(angle))+aspect*Math.abs(Math.sin(angle))
                            width:Math.max(3,canvas.width*itemData.width*rotationScale+dw)
                            ratio:(Math.abs(Math.sin(angle))+aspect*Math.abs(Math.cos(angle)))/(Math.abs(Math.cos(angle))+aspect*Math.abs(Math.sin(angle))||1)}
                        Repeater{model:s.texts;delegate:LayerBox{z:6;required property var modelData;required property int index;targetLayer:"text"+index;itemData:modelData;visible:!!s.selected
                                Image{id:titleImage;anchors.fill:parent;z:-1;visible:!player.source.toString();source:(plates.texts||[])[index]||"";fillMode:Image.Stretch}
                                ratio:titleImage.sourceSize.width>0?titleImage.sourceSize.height/titleImage.sourceSize.width:Math.max(.04,(modelData.value.split("\n").length*modelData.size*1.3)/(1080*modelData.width))}}
                    }}
                RowLayout{Layout.fillWidth:true;Layout.preferredHeight:42;Layout.leftMargin:12;Layout.rightMargin:12
                    Act{text:win.wantPlay?"Ⅱ":"▶";enabled:!!s.selected;onClicked:win.play()}
                    Label{text:clock(at)+" / "+clock(duration);color:muted}
                    Slider{Layout.fillWidth:true;from:0;to:Math.max(.01,duration);value:at;onMoved:win.seek(value)}
                    Label{visible:preparing;text:"Подготовка фрагмента…";color:muted;font.pixelSize:11}}
                RowLayout{Layout.fillWidth:true;Layout.leftMargin:12;Layout.rightMargin:12;Layout.preferredHeight:34
                    Act{objectName:"monitorMute";text:win.monitor.muted?"Звук выкл.":"Звук "+Math.round(win.monitor.volume*100)+"%";onClicked:win.toggleSound()}
                    Slider{objectName:"monitorVolume";Layout.preferredWidth:70;from:0;to:1;value:win.monitor.volume;onMoved:win.monitorVolume(value)}
                    ComboBox{objectName:"monitorDevice";Layout.fillWidth:true
                        model:["По умолчанию"].concat(audioDevices.audioOutputs.map(d=>d.description))
                        currentIndex:Math.max(0,model.indexOf(win.monitor.device))
                        onActivated:studio.setMonitor(win.monitor.volume,win.monitor.muted,currentIndex===0?"":currentText)
                        ToolTip.visible:hovered;ToolTip.text:audioDevices.audioOutputs.length?"Устройство звука предпросмотра":"Windows не предоставила устройство вывода звука"}
                }
                Rectangle{Layout.fillWidth:true;Layout.preferredHeight:win.height<640?110:141;color:panel
                    Column{anchors.fill:parent;anchors.margins:8;spacing:3
                        Repeater{model:[["Фон","background","#315b58"],["Кружок","circle","#284f89"],["Баннер","banner","#664578"],["Текст","texts","#6f5638"],["Аудио","audio","#40557a"]]
                            delegate:Rectangle{required property var modelData;width:parent.width;height:(parent.height-12)/5;radius:4
                                color:(modelData[1]==="circle"?!!s.selected:modelData[1]==="banner"?s.banner.enabled:modelData[1]==="texts"?s.texts.length>0:modelData[1]==="background"?!!s.background || s.randomBackground:!!s.music || s.randomMusic || !!s.selected)?modelData[2]:tile
                                Label{anchors.left:parent.left;anchors.leftMargin:9;anchors.verticalCenter:parent.verticalCenter;color:parent.color==win.tile?muted:"#eef0f5";font.pixelSize:11;text:modelData[0]+(modelData[1]==="circle" && info.name?"     "+info.name:"")}
                                Rectangle{x:Math.min(parent.width-2,parent.width*at/(duration||1));width:1;height:parent.height;color:"#e0eaff";visible:!!s.selected}
                                MouseArea{anchors.fill:parent;onClicked:m=>{win.seek(m.x/width*duration);if(modelData[1]==="circle"||modelData[1]==="banner" && s.banner.path)win.inspect(modelData[1]);else win.page=modelData[1]}}
                            }}}
                }}
            Rectangle{Layout.preferredWidth:win.width<1000?258:305;Layout.fillHeight:true;color:panel
                ScrollView{id:scroll;anchors.fill:parent;anchors.margins:13;contentWidth:availableWidth;clip:true
                    Column{width:scroll.availableWidth;spacing:10
                        Library{visible:["source","audio","background","banner"].includes(win.page)}
                        Inspector{visible:win.page==="editor"}
                        WorkspaceTools{visible:!["editor","source","audio","background","banner"].includes(win.page)}
                    }}}
        }
    }
    DropArea{anchors.fill:parent;onDropped:e=>{if(e.hasUrls){let k=win.page==="audio"?"music":["banner","background"].includes(win.page)?win.page:"source";studio.add(k,e.urls);e.acceptProposedAction()}}}
}
