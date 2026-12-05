import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs
import ".."
Column {
    id:colorEditor
    required property string group
    required property int selection
    property var objectConfig:maze.config[group][selection]||{}
    property string gradientLayer:layerChoice.currentText
    property var style:objectConfig[gradientLayer]||{}
    width:parent.width;spacing:8
    function edit(key,value){maze.style(group,selection,gradientLayer,key,value)}
    Label{text:"Оформление слоя";color:win.ink;font.bold:true}
    Choice{id:layerChoice;width:parent.width;model:colorEditor.group==="rings"?["fill","outline","inner","glow","shadow"]:["fill","glow","shadow"]
        delegate:ItemDelegate{required property string modelData;width:parent.width;text:({"fill":"Заливка","outline":"Внешний контур","inner":"Внутренний контур","glow":"Свечение","shadow":"Тень"})[modelData]}
        displayText:({"fill":"Заливка","outline":"Внешний контур","inner":"Внутренний контур","glow":"Свечение","shadow":"Тень"})[currentText]||""}
    Choice{width:parent.width;model:["Сплошной","Линейный","Радиальный","Угловой","Радуга","Многоцветный","Анимированный","Свой градиент"]
        property var keys:["solid","linear","radial","angular","rainbow","multicolor","animated","custom"]
        currentIndex:keys.indexOf(colorEditor.style.kind)
        onActivated:colorEditor.edit("kind",keys[currentIndex])}
    Num{caption:"Непрозрачность, %";val:colorEditor.style.opacity||0;factor:100;onEdited:n=>colorEditor.edit("opacity",n)}
    Num{visible:colorEditor.gradientLayer!=="fill";caption:"Толщина / радиус эффекта";val:colorEditor.style.width||0;hi:.15;onEdited:n=>colorEditor.edit("width",n)}
    Num{visible:colorEditor.gradientLayer==="glow";caption:"Интенсивность свечения";val:colorEditor.style.intensity||0;hi:3;onEdited:n=>colorEditor.edit("intensity",n)}
    Num{caption:"Угол градиента, °";val:colorEditor.style.angle||0;lo:-360;hi:360;onEdited:n=>colorEditor.edit("angle",n)}
    Num{caption:"Анимация, обороты/с";val:colorEditor.style.speed||0;lo:-3;hi:3;onEdited:n=>colorEditor.edit("speed",n)}
    Label{text:"Цветовые точки";color:win.ink;font.bold:true;topPadding:10}
    Repeater{model:colorEditor.style.stops||[]
        delegate:Column{
            id:stopRow;required property var modelData;required property int index;width:colorEditor.width;spacing:4
            Swatch{caption:"Точка "+(stopRow.index+1);val:stopRow.modelData.color
                onEdited:v=>maze.stop(colorEditor.group,colorEditor.selection,colorEditor.gradientLayer,"edit",stopRow.index,stopRow.modelData.pos,v)}
            Entry{width:parent.width;text:stopRow.modelData.color;placeholderText:"#RRGGBB";onEditingFinished:if(text!==stopRow.modelData.color)maze.stop(colorEditor.group,colorEditor.selection,colorEditor.gradientLayer,"edit",stopRow.index,stopRow.modelData.pos,text)}
            Num{caption:"Положение, %";val:stopRow.modelData.pos;factor:100;onEdited:n=>maze.stop(colorEditor.group,colorEditor.selection,colorEditor.gradientLayer,"edit",stopRow.index,n,stopRow.modelData.color)}
            Row{spacing:4
                Repeater{model:["R","G","B"];delegate:Entry{
                    required property string modelData;required property int index
                    width:(colorEditor.width-8)/3;placeholderText:modelData
                    text:parseInt(stopRow.modelData.color.slice(1+index*2,3+index*2),16)
                    onEditingFinished:{
                        let number=Math.max(0,Math.min(255,parseInt(text)||0)), hex=number.toString(16).padStart(2,"0")
                        let old=stopRow.modelData.color, pos=1+index*2
                        maze.stop(colorEditor.group,colorEditor.selection,colorEditor.gradientLayer,"edit",stopRow.index,stopRow.modelData.pos,old.slice(0,pos)+hex+old.slice(pos+2))
                    }}}
            }
            Act{text:"Удалить точку";enabled:(colorEditor.style.stops||[]).length>1;onClicked:maze.stop(colorEditor.group,colorEditor.selection,colorEditor.gradientLayer,"delete",stopRow.index,0,"")}
        }}
    Act{text:"+ Цветовая точка";enabled:(colorEditor.style.stops||[]).length<12;onClicked:{
        let stops=colorEditor.style.stops||[],position=.5
        while(stops.some(s=>Math.abs(s.pos-position)<.00001))position/=2
        maze.stop(colorEditor.group,colorEditor.selection,colorEditor.gradientLayer,"add",0,position,"#ffffff")
    }}
}
