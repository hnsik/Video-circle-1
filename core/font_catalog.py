"""Fonts shared by the subtitle renderer and the circle editor."""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from core import runtime

BUNDLED = {
    "Roboto": "roboto", "Montserrat": "montserrat", "Noto Sans": "notosans",
    "PT Sans": "ptsans", "Oswald": "oswald", "Inter": "inter", "Poppins": "poppins",
    "EB Garamond": "ebgaramond", "Libre Baskerville": "librebaskerville",
    "Playfair Display": "playfairdisplay", "Open Sans": "opensans", "Fira Code": "firacode",
    "IBM Plex Sans": "ibmplexsans", "Rubik": "rubik", "Lora": "lora",
    "Fixel Text": "fixel", "Arsenal": "arsenal", "Comfortaa": "comfortaa",
}
OPTIONAL = ("Helvetica", "Futura", "Garamond", "Baskerville", "TT Norms Pro")


@lru_cache(maxsize=1)
def installed_fonts() -> dict[str, tuple[Path, int]]:
    from PIL import ImageFont

    if os.name == "nt":
        folders = [Path(os.environ["WINDIR"]) / "Fonts"]
        if os.environ.get("LOCALAPPDATA"):
            folders.append(Path(os.environ["LOCALAPPDATA"]) / "Microsoft" / "Windows" / "Fonts")
    else:
        folders = [
            Path("/usr/share/fonts"), Path("/usr/local/share/fonts"), Path("/Library/Fonts"),
            Path.home() / ".local" / "share" / "fonts", Path.home() / "Library" / "Fonts",
        ]
    wanted = {name.casefold(): name for name in OPTIONAL}
    found = {}
    for folder in folders:
        for path in folder.rglob("*"):
            if path.suffix.lower() not in {".ttc", ".ttf", ".otf", ".otc"}:
                continue
            for index in range(32 if path.suffix.lower() in {".ttc", ".otc"} else 1):
                try:
                    family, style = ImageFont.truetype(str(path), 12, index=index).getname()
                except OSError:
                    break
                name = wanted.get(family.casefold())
                if name and (name not in found or re.fullmatch(r"regular|book|roman", style, re.I)):
                    found[name] = (path, index)
    return found


def available_fonts() -> list[str]:
    return sorted([*BUNDLED, *installed_fonts()])


def font_file(name: str) -> tuple[Path, int]:
    if name in BUNDLED:
        return runtime.fonts_dir() / f"{BUNDLED[name]}.ttf", 0
    return installed_fonts().get(name, (runtime.fonts_dir() / "roboto.ttf", 0))
