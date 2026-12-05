from PIL import Image

from circle_editor.app.controller import Controller
from circle_editor.app.core.layers import text_layer


def test_center_selected_object_and_rendered_text(tmp_path):
    editor = Controller(tmp_path)
    try:
        editor.centerLayer("circle")
        circle = editor.s["circle"]
        assert abs(circle["x"] + circle["diameter"] / 2 - .5) < 1e-8
        assert abs(circle["y"] + circle["diameter"] * 9 / 32 - .5) < 1e-8
        editor.centerLayer("maze")
        maze = editor.s["maze"]
        assert abs(maze["x"] + maze["width"] / 2 - .5) < 1e-8
        assert abs(maze["y"] + maze["width"] * 9 / 32 - .5) < 1e-8
        editor.textAction("add", 0)
        editor.edit("text0", "font", "Fixel Text")
        editor.edit("text0", "value", "Кружочки\nТест")
        editor.centerLayer("text0")
        rendered = tmp_path / "text.png"
        text_layer(editor.s["texts"], 1080, 1920, rendered)
        with Image.open(rendered) as image:
            left, top, right, bottom = image.getbbox()
        assert abs((left + right) / 2 - 540) <= 2
        assert abs((top + bottom) / 2 - 960) <= 2
    finally:
        editor.close()
