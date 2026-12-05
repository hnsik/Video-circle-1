"""Versioned Windows media tools. Switching versions only changes a manifest."""
from __future__ import annotations

import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import httpx
from filelock import FileLock

from core import runtime

MAX_ASSET_BYTES = 256 * 1024 * 1024
VERSION = re.compile(r"v?\d+(?:\.\d+){1,3}")


@dataclass(frozen=True)
class Component:
    repo: str
    asset: str
    binaries: tuple[str, ...]
    version_flag: str = "--version"


COMPONENTS = {
    "yt-dlp": Component("yt-dlp/yt-dlp", "yt-dlp.exe", ("yt-dlp",)),
    "deno": Component("denoland/deno", "deno-x86_64-pc-windows-msvc.zip", ("deno",)),
    "ffmpeg": Component(
        "GyanD/codexffmpeg", "ffmpeg-{tag}-essentials_build.zip",
        ("ffmpeg", "ffprobe"), "-version",
    ),
}
BINARY_OWNERS = {binary: name for name, spec in COMPONENTS.items() for binary in spec.binaries}


def _root() -> Path:
    return runtime.user_data_dir() / "components"


def _history(name: str) -> list[str]:
    manifest = _root() / name / "versions.json"
    if not manifest.is_file():
        return []
    data = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(data, list) or not all(
        isinstance(tag, str) and (tag == "" or VERSION.fullmatch(tag)) for tag in data
    ):
        raise ValueError("Повреждена история версий")
    return data


def managed_binary(binary: str) -> str | None:
    name = BINARY_OWNERS.get(binary)
    if not name:
        return None
    try:
        history = _history(name)
        if history and history[0]:
            candidate = _root() / name / history[0] / f"{binary}.exe"
            if candidate.is_file():
                return str(candidate)
    except (OSError, ValueError):
        pass
    return None


def _supported() -> bool:
    return sys.platform == "win32" and platform.machine().lower() in {"amd64", "x86_64"}


def _version(executable: str | None, spec: Component) -> str:
    if not executable:
        return ""
    try:
        result = subprocess.run(
            [executable, spec.version_flag], capture_output=True, text=True,
            timeout=10, check=True, **runtime.subprocess_hidden_kwargs(),
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    match = re.match(r"^(?:ff(?:mpeg|probe) version |deno )?(\S+)", result.stdout.strip())
    return match.group(1) if match else ""


def _current(name: str, spec: Component) -> str:
    managed = managed_binary(name)
    if name == "yt-dlp" and not managed and not runtime.is_frozen():
        from importlib.metadata import PackageNotFoundError, version
        try:
            return version("yt-dlp")
        except PackageNotFoundError:
            return ""
    return _version(runtime.find_binary(name), spec)


def _get_client() -> httpx.Client:
    from core.downloader import _system_proxy

    proxy = _system_proxy()
    return httpx.Client(
        follow_redirects=True, timeout=30, headers={"User-Agent": "boCut-Studio"},
        **({"proxy": proxy} if proxy else {}),
    )


def _release(client: httpx.Client, spec: Component) -> tuple[str, str, str]:
    response = client.get(f"https://api.github.com/repos/{spec.repo}/releases/latest")
    response.raise_for_status()
    release = response.json()
    tag = release.get("tag_name", "")
    if not VERSION.fullmatch(tag):
        raise ValueError("Формат версии поставщика изменился")
    asset_name = spec.asset.format(tag=tag)
    asset = next((a for a in release["assets"] if a["name"] == asset_name), {})
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Поставщик не опубликовал SHA-256 для этой сборки")
    url = f"https://github.com/{spec.repo}/releases/download/{tag}/{asset_name}"
    return tag, url, digest.removeprefix("sha256:")


def _numbers(version: str) -> tuple[int, ...]:
    numbers = tuple(map(int, version.lstrip("v").split(".")))
    return numbers + (0,) * (4 - len(numbers))


def _newer(tag: str, current: str) -> bool:
    # FFmpeg's bundled git build can have a revision instead of a release number.
    comparable = re.match(r"^\d+(?:\.\d+){1,3}", current)
    return not comparable or _numbers(tag) > _numbers(comparable.group())


def _status(name: str, check: bool) -> dict:
    spec = COMPONENTS[name]
    history = _history(name)
    current = _current(name, spec)
    row = {
        "id": name, "current": current, "available": "", "can_install": False,
        "can_rollback": bool(_supported() and len(history) > 1),
        "rollback_target": (history[1] or "исходная версия") if len(history) > 1 else "",
        "error": "",
    }
    if check and _supported():
        try:
            with _get_client() as client:
                tag, _, _ = _release(client, spec)
            row["available"] = tag
            row["can_install"] = _newer(tag, current)
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            row["error"] = f"Не удалось проверить релиз: {exc}"
    return row


def list_components(check: bool = False) -> dict:
    with ThreadPoolExecutor(max_workers=len(COMPONENTS)) as pool:
        rows = list(pool.map(lambda name: _status(name, check), COMPONENTS))
    return {"supported": _supported(), "components": rows}


def _download(client: httpx.Client, url: str, digest: str, target: Path) -> None:
    sha = hashlib.sha256()
    size = 0
    with client.stream("GET", url) as response, target.open("wb") as output:
        response.raise_for_status()
        for chunk in response.iter_bytes(256 * 1024):
            size += len(chunk)
            if size > MAX_ASSET_BYTES:
                raise ValueError("Файл компонента превышает допустимый размер")
            sha.update(chunk)
            output.write(chunk)
    if sha.hexdigest() != digest:
        raise ValueError("SHA-256 скачанного компонента не совпадает")


def _sha256(path: Path) -> bytes:
    with path.open("rb") as binary:
        return hashlib.file_digest(binary, "sha256").digest()


def _stage(source: Path, destination: Path, spec: Component, tag: str) -> None:
    destination.mkdir()
    if spec.asset.endswith(".zip"):
        with ZipFile(source) as archive:
            for binary in spec.binaries:
                filename = f"{binary}.exe"
                matches = [
                    item for item in archive.infolist()
                    if not item.is_dir() and PurePosixPath(item.filename).name == filename
                ]
                if len(matches) != 1 or matches[0].file_size > MAX_ASSET_BYTES:
                    raise ValueError(f"Некорректный архив: {filename}")
                with archive.open(matches[0]) as entry, (destination / filename).open("wb") as output:
                    shutil.copyfileobj(entry, output)
    else:
        shutil.move(source, destination / f"{spec.binaries[0]}.exe")

    for binary in spec.binaries:
        actual = _version(str(destination / f"{binary}.exe"), spec)
        if not re.match(rf"^{re.escape(tag.lstrip('v'))}(?:$|[^.\d])", actual):
            raise ValueError(f"{binary} сообщил неожиданную версию: {actual or 'неизвестно'}")


def change_component(name: str, action: str, expected: str = "") -> None:
    if name not in COMPONENTS or action not in {"install", "rollback"}:
        raise ValueError("Неизвестная операция с компонентом")
    if not _supported():
        raise ValueError("Обновление компонентов доступно для Windows x64")
    spec = COMPONENTS[name]
    folder = _root() / name
    folder.mkdir(parents=True, exist_ok=True)
    with FileLock(str(folder / "update.lock"), timeout=0), TemporaryDirectory(dir=folder) as temporary:
        scratch = Path(temporary)
        history = _history(name)
        if action == "rollback":
            if len(history) < 2:
                raise ValueError("Не найдена предыдущая версия компонента")
            target = history[1]
            if (target or "исходная версия") != expected:
                raise ValueError("История изменилась. Проверьте версии ещё раз")
            if target and not all((folder / target / f"{binary}.exe").is_file() for binary in spec.binaries):
                raise ValueError("Файлы прошлой версии недоступны")
            history = history[1:]
        else:
            with _get_client() as client:
                tag, url, digest = _release(client, spec)
                current = _current(name, spec)
                if tag != expected or not _newer(tag, current):
                    raise ValueError("Релиз изменился. Проверьте обновления ещё раз")
                source = scratch / "download"
                _download(client, url, digest, source)
            staged = scratch / "staged"
            _stage(source, staged, spec, tag)
            target_dir = folder / tag
            if not target_dir.exists():
                staged.replace(target_dir)
            elif any(
                _sha256(target_dir / exe.name) != _sha256(exe) for exe in staged.iterdir()
            ):
                raise ValueError("У поставщика изменились файлы уже сохранённой версии")
            history = [tag, *(history or ([""] if current else []))]
        manifest = scratch / "versions.json"
        manifest.write_text(json.dumps(history), encoding="utf-8")
        manifest.replace(folder / "versions.json")
