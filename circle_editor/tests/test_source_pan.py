import tempfile
import threading
from pathlib import Path
from unittest.mock import patch

from circle_editor.app.controller import Controller
from circle_editor.app.core.engine import render
from circle_editor.app.core.model import circle_for_source, clean, preset


def test_per_source_position_survives_switching_and_reopening():
    with tempfile.TemporaryDirectory() as folder:
        editor = Controller(folder)
        first, second = "first.mp4", "second.mp4"
        try:
            editor.commit(clean({
                "sources": [first, second],
                "selected": first,
                "circle": {"panX": 0.2, "panY": -0.3},
            }))
            editor.crop(0.7, -0.6)
            editor.use("source", second)
            assert editor.state["circle"]["panX"] == 0.2
            editor.edit("circle", "panY", 0.8)
            editor.use("source", first)
            assert editor.state["circle"]["panX"] == 0.7
            assert editor.state["circle"]["panY"] == -0.6
            assert preset(editor.state, "circle")["circle"]["panX"] == 0.7
            assert "sourcePan" not in preset(editor.state, "project")
            editor.reset("crop")
            assert editor.state["circle"]["panX"] == 0
            assert circle_for_source(editor.s, second)["panY"] == 0.8
            editor.undoGeometry(False)
            assert editor.state["circle"]["panX"] == 0.7
            editor.flushAutosave()
        finally:
            editor.close()

        reopened = Controller(folder)
        try:
            assert reopened.state["circle"]["panX"] == 0.7
            reopened.use("source", second)
            assert reopened.state["circle"]["panY"] == 0.8
        finally:
            reopened.close()


def test_render_uses_job_source_position_not_selected_one(tmp_path):
    first, second = "first.mp4", "second.mp4"
    state = clean({
        "sources": [first, second], "selected": first,
        "sourcePan": {
            first: {"panX": -1, "panY": 0},
            second: {"panX": 1, "panY": 0},
        },
    })
    info = {"video": 0, "audio": -1, "duration": 1., "w": 400, "h": 100, "fps": 30, "offset": 0}
    class StopAfterGraph(Exception):
        pass

    graphs = []
    def capture(command, *args, **kwargs):
        graphs.append(command[command.index("-filter_complex") + 1])
        raise StopAfterGraph()

    with patch("circle_editor.app.core.engine.probe", return_value=info), \
            patch("circle_editor.app.core.engine.subprocess.Popen", side_effect=capture):
        for source in (first, second):
            try:
                render(source, state, ("", "", 0), Path(tmp_path) / "out.mp4", threading.Event())
            except StopAfterGraph:
                pass
    assert len(graphs) == 2 and graphs[0] != graphs[1]
