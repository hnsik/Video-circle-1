from PIL import Image, ImageDraw, ImageFont, ImageColor
from core.font_catalog import font_file

TEXT_WIDTH, TEXT_HEIGHT = 1080, 1920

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

def _text_layout(draw, text):
    path, index = font_file(text["font"])
    font = ImageFont.truetype(str(path), round(text["size"]), index=index)
    maxwidth = round(text["width"] * TEXT_WIDTH)
    lines = []
    for paragraph in text["value"].split("\n"):
        line = ""
        for word in paragraph.split(" "):
            candidate = f"{line} {word}" if line else word
            if line and draw.textlength(candidate, font=font) > maxwidth:
                lines.append(line)
                line = word
            else:
                line = candidate
            while len(line) > 1 and draw.textlength(line, font=font) > maxwidth:
                cut = 1
                while cut < len(line) and draw.textlength(line[:cut + 1], font=font) <= maxwidth:
                    cut += 1
                lines.append(line[:cut])
                line = line[cut:]
        lines.append(line)
    step = round(text["size"] * 1.22)
    positions = []
    for index, line in enumerate(lines):
        gap = maxwidth - draw.textlength(line, font=font)
        x = gap if text["align"] == "right" else gap / 2 if text["align"] == "center" else 0
        positions.append((x, index * step, line))
    return font, positions


def centered_text_origin(text):
    draw = ImageDraw.Draw(Image.new("RGBA", (1, 1)))
    font, positions = _text_layout(draw, text)
    bounds = []
    for x, y, line in positions:
        if not line.strip():
            continue
        bounds.append(draw.textbbox((x, y), line, font=font, stroke_width=round(text["stroke"]), anchor="lt"))
        if text["shadow"]:
            bounds.append(draw.textbbox((x + 3, y + 4), line, font=font, anchor="lt"))
    if not bounds:
        return (1 - text["width"]) / 2, .5
    left, top, right, bottom = zip(*bounds)
    return (
        (TEXT_WIDTH - min(left) - max(right)) / (2 * TEXT_WIDTH),
        (TEXT_HEIGHT - min(top) - max(bottom)) / (2 * TEXT_HEIGHT),
    )


def text_layer(items, width, height, dest):
    canvas = Image.new("RGBA", (TEXT_WIDTH, TEXT_HEIGHT))
    for text in items:
        layer = Image.new("RGBA", canvas.size)
        draw = ImageDraw.Draw(layer)
        font, positions = _text_layout(draw, text)
        ox, oy = round(text["x"] * TEXT_WIDTH), round(text["y"] * TEXT_HEIGHT)
        for x, y, line in positions:
            if text["shadow"]:
                draw.text((ox + x + 3, oy + y + 4), line, font=font, fill=(0, 0, 0, 180), anchor="lt")
            draw.text((ox + x, oy + y), line, font=font, fill=text["color"],
                      stroke_width=round(text["stroke"]), stroke_fill=text["strokeColor"], anchor="lt")
        layer.putalpha(layer.getchannel("A").point(lambda alpha: round(alpha * text["opacity"])))
        canvas.alpha_composite(layer)
    canvas.resize((width, height), Image.Resampling.LANCZOS).save(dest)
