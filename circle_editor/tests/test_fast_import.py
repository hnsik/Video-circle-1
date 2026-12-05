import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from circle_editor.app.core import media

class FastImportTests(unittest.TestCase):
    def test_audio_import_does_not_decode_entire_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "audio.mp3"
            f.write_bytes(b"placeholder")
            info = dict(name=f.name, duration=3600.0, w=0, h=0, fps=0,
                        video=-1, audio=0, offset=0, vcodec="", acodec="mp3")
            with patch.object(media, "probe", return_value=info), patch.object(media.subprocess, "Popen") as popen:
                result = media.inspect(str(f), "music", Path(d))
            self.assertEqual(result["duration"], 3600.0)
            popen.assert_not_called()

    def test_video_import_only_generates_thumbnail(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "video.mp4"
            f.write_bytes(b"placeholder")
            info = dict(name=f.name, duration=3600.0, w=1920, h=1080, fps=30,
                        video=0, audio=1, offset=0, vcodec="h264", acodec="aac")
            def fake_run(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b"jpg")
                class Result: returncode = 0
                return Result()
            with patch.object(media, "probe", return_value=info), patch.object(media.subprocess, "run", side_effect=fake_run) as run, patch.object(media.subprocess, "Popen") as popen:
                result = media.inspect(str(f), "background", Path(d))
            self.assertIn("thumb", result)
            self.assertEqual(run.call_count, 1)
            self.assertIn("-frames:v", run.call_args.args[0])
            popen.assert_not_called()
