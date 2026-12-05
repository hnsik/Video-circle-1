from pathlib import Path
from zipfile import ZipFile

import pytest

from core import app_updates, runtime

REQUIRED = ("boCut.exe", "studio/web/dist/index.html", "circle_editor/app/ui/Main.qml", "apply_update.ps1")


def test_release_requires_newer_version_and_both_assets(monkeypatch):
    monkeypatch.setattr(runtime, "APP_VERSION", "1.10.7")
    release = {"tag_name": "v1.11.0", "assets": [
        {"name": "boCut_Circle_Update_v1.11.0.zip"}, {"name": "SHA256SUMS.txt"},
    ]}
    assert app_updates._candidate(release) == ("v1.11.0", "boCut_Circle_Update_v1.11.0.zip")
    release["tag_name"] = "v1.9.0"
    assert app_updates._candidate(release) is None
    release["tag_name"] = "v1.11.0"
    release["assets"].pop()
    assert app_updates._candidate(release) is None


@pytest.mark.parametrize("entry", ["../outside", "a/../../outside", "a\\..\\outside", "boCut.exe:stream", "dir/COM1.txt"])
def test_archive_cannot_write_outside_expected_files(tmp_path: Path, entry: str):
    archive = tmp_path / "update.zip"
    with ZipFile(archive, "w") as handle:
        handle.writestr(entry, "invalid")
    with pytest.raises(ValueError):
        app_updates._extract(archive, tmp_path / "app")
    assert not (tmp_path / "outside").exists()


def test_archive_layout_is_extracted(tmp_path: Path):
    archive = tmp_path / "update.zip"
    with ZipFile(archive, "w") as handle:
        for path in REQUIRED:
            handle.writestr(path, "fixture")
    app_updates._extract(archive, tmp_path / "app")
    assert (tmp_path / "app" / "boCut.exe").read_text() == "fixture"
