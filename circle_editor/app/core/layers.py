from PIL import Image, ImageDraw, ImageFont, ImageColor
from circle_editor.app.core.model import FONTS,ROOT

def circle_images(d,stroke,color,folder):
    # Render the contour at twice the target resolution for a smooth alpha edge.
    side=d*2
    mask=Image.new('L',(side,side))
    box=(0,0,side-1,side-1)
    ImageDraw.Draw(mask).ellipse(box,fill=255)
    mask.resize((d,d),Image.Resampling.LANCZOS).save(folder/'mask.png')
    rim=Image.new('RGBA',(side,side))
    if stroke: ImageDraw.Draw(rim).ellipse(box,outline=color,width=max(1,round(stroke*2)))
    rim.resize((d,d),Image.Resampling.LANCZOS).save(folder/'rim.png')

def text_layer(items,width,height,dest):
    canvas=Image.new('RGBA',(1080,1920))
    for t in items:
        layer=Image.new('RGBA',canvas.size)
        draw=ImageDraw.Draw(layer)
        font=ImageFont.truetype(str(ROOT/'assets'/'fonts'/(FONTS[t['font']]+'.ttf')),round(t['size']))
        maxwidth=round(t['width']*1080)
        lines=[]
        for paragraph in t['value'].split('\n'):
            line=''
            for word in paragraph.split(' '):
                candidate=line+' '+word if line else word
                if line and draw.textlength(candidate,font=font)>maxwidth:
                    lines.append(line); line=word
                else: line=candidate
                while len(line)>1 and draw.textlength(line,font=font)>maxwidth:
                    cut=1
                    while cut<len(line) and draw.textlength(line[:cut+1],font=font)<=maxwidth: cut+=1
                    lines.append(line[:cut]); line=line[cut:]
            lines.append(line)
        x,y=round(t['x']*1080),round(t['y']*1920)
        for line in lines:
            gap=maxwidth-draw.textlength(line,font=font)
            pos=x+(gap if t['align']=='right' else gap/2 if t['align']=='center' else 0)
            if t['shadow']: draw.text((pos+3,y+4),line,font=font,fill=(0,0,0,180),anchor='lt')
            draw.text((pos,y),line,font=font,fill=t['color'],stroke_width=round(t['stroke']),
                      stroke_fill=t['strokeColor'],anchor='lt')
            y+=round(t['size']*1.22)
        layer.putalpha(layer.getchannel('A').point(lambda a:round(a*t['opacity'])))
        canvas.alpha_composite(layer)
    canvas.resize((width,height),Image.Resampling.LANCZOS).save(dest)
