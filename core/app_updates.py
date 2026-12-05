"""Download a release from the project repository and stage a checked Windows update."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from zipfile import ZipFile

import httpx

from core import runtime

REPO = "hnsik/Video-circle-1"
RELEASES = f"https://github.com/{REPO}/releases"
API = f"https://api.github.com/repos/{REPO}/releases/latest"
MAX_DOWNLOAD = 2 * 1024 ** 3
MAX_UNPACKED = 4 * 1024 ** 3
VERSION = re.compile(r"v(\d+)\.(\d+)\.(\d+)")


def supported() -> bool:
    return sys.platform == "win32" and runtime.is_frozen()


def _gh(*args: str, timeout: int) -> bytes:
    gh = shutil.which("gh")
    if not gh:
        raise ValueError("Релиз недоступен. Для приватного репозитория войдите через GitHub CLI либо откройте GitHub Releases.")
    result = subprocess.run(
        [gh, *args], capture_output=True, timeout=timeout,
        **runtime.subprocess_hidden_kwargs(),
    )
    if result.returncode:
        raise ValueError("GitHub CLI не получил доступ к релизу. Проверьте вход и права на репозиторий.")
    return result.stdout


def _latest(client: httpx.Client) -> tuple[dict, bool]:
    response = client.get(API)
    if response.status_code == 404:
        import json
        return json.loads(_gh("api", f"repos/{REPO}/releases/latest", timeout=25)), True
    response.raise_for_status()
    return response.json(), False


def _candidate(release: dict) -> tuple[str, str] | None:
    tag = release.get("tag_name") or ""
    newer = VERSION.fullmatch(tag)
    current = VERSION.fullmatch(f"v{runtime.APP_VERSION}")
    if not newer or not current or tuple(map(int, newer.groups())) <= tuple(map(int, current.groups())):
        return None
    name = f"boCut_Circle_Update_{tag}.zip"
    names = {asset["name"] for asset in release.get("assets", [])}
    if {name, "SHA256SUMS.txt"} <= names:
        return tag, name
    return None


def check() -> dict:
    status = {"supported": supported(), "current": runtime.APP_VERSION, "available": ""}
    if not status["supported"]:
        return status
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        release, _ = _latest(client)
    candidate = _candidate(release)
    if candidate:
        status["available"] = candidate[0]
    return status


def _asset(client: httpx.Client, private: bool, tag: str, name: str, root: Path, limit: int) -> Path:
    target = root / name
    if private:
        _gh("release", "download", tag, "-R", REPO, "-p", name, "-D", str(root), timeout=900)
        if target.stat().st_size > limit:
            raise ValueError("Файл обновления превышает допустимый размер.")
        return target

    size = 0
    with client.stream("GET", f"{RELEASES}/download/{tag}/{name}") as response, target.open("wb") as out:
        response.raise_for_status()
        for chunk in response.iter_bytes(256 * 1024):
            size += len(chunk)
            if size > limit:
                raise ValueError("Файл обновления превышает допустимый размер.")
            out.write(chunk)
    return target


def _extract(source: Path, target: Path) -> None:
    with ZipFile(source) as archive:
        seen = set()
        total = 0
        for item in archive.infolist():
            path = PurePosixPath(item.filename)
            total += item.file_size
            key = item.filename.rstrip("/").casefold()
            if (
                not path.parts or path.is_absolute() or key in seen
                or any(part in (".", "..") or part.endswith((" ", ".")) or ":" in part or "\\" in part for part in path.parts)
                or stat.S_ISLNK(item.external_attr >> 16)
                or total > MAX_UNPACKED
            ):
                raise ValueError("Архив обновления содержит недопустимые файлы.")
            if any(part.split(".")[0].upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))} for part in path.parts):
                raise ValueError("Архив обновления содержит зарезервированные имена Windows.")
            seen.add(key)
            out = target.joinpath(*path.parts)
            if item.is_dir():
                out.mkdir(parents=True, exist_ok=True)
            else:
                out.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(item) as data, out.open("xb") as handle:
                    shutil.copyfileobj(data, handle)
    for relative in ("boCut.exe", "studio/web/dist/index.html", "circle_editor/app/ui/Main.qml", "apply_update.ps1"):
        if not (target / relative).is_file():
            raise ValueError(f"В обновлении отсутствует обязательный файл: {relative}")


def stage_update(expected: str) -> None:
    if not supported():
        raise ValueError("Автообновление доступно в установленной Windows-версии.")
    install = runtime.app_dir().resolve()
    helper = install / "apply_update.ps1"
    if not helper.is_file():
        raise ValueError("В этой сборке отсутствует модуль установки обновления.")
    scratch = Path(tempfile.mkdtemp(prefix=".bocut-update-", dir=install.parent))
    try:
        with httpx.Client(timeout=60, follow_redirects=True) as client:
            release, private = _latest(client)
            candidate = _candidate(release)
            if candidate is None or candidate[0] != expected:
                raise ValueError("Версия релиза изменилась. Снова проверьте обновления.")
            tag, name = candidate
            sums = _asset(client, private, tag, "SHA256SUMS.txt", scratch, 64 * 1024)
            line = re.search(rf"(?im)^([0-9a-f]{{64}}) +{re.escape(name)}\s*$", sums.read_text("utf-8-sig"))
            if not line:
                raise ValueError("Для ZIP отсутствует контрольная сумма SHA-256.")
            asset = _asset(client, private, tag, name, scratch, MAX_DOWNLOAD)
        with asset.open("rb") as handle:
            actual = hashlib.file_digest(handle, "sha256").hexdigest()
        published = next(item.get("digest") for item in release["assets"] if item["name"] == name)
        if actual != line[1].lower() or (published and published != f"sha256:{actual}"):
            raise ValueError("Контрольная сумма скачанного ZIP не совпадает.")
        _extract(asset, scratch / "app")
        asset.unlink()
        installer = scratch / helper.name
        shutil.copy2(helper, installer)
        powershell = Path(os.environ["SystemRoot"]) / "System32" / "WindowsPowerShell" / "v1.0" / "powershell.exe"
        subprocess.Popen(
            [str(powershell), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(installer),
             "-InstallDir", str(install), "-ParentId", str(os.getpid()),
             "-LogFile", str(runtime.user_data_dir().resolve() / "logs" / "update.log")],
            cwd=scratch, **runtime.subprocess_hidden_kwargs(),
        )
    except BaseException:
        shutil.rmtree(scratch, ignore_errors=True)
        raise
