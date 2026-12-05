"""Windows release smoke test for the same bridge used by the editor button."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import sys
import time
from pathlib import Path
from unittest.mock import patch

from studio import desktop


def main() -> None:
    exe = Path(sys.argv[1]).resolve()
    user32 = ctypes.windll.user32
    callback = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    observed = []

    @callback
    def find_editor(hwnd, _):
        title = ctypes.create_unicode_buffer(256)
        user32.GetWindowTextW(hwnd, title, len(title))
        if title.value.startswith("Video Circle Studio") and user32.IsWindowVisible(hwnd):
            observed.append(hwnd)
        return True

    with patch.object(desktop.sys, "executable", str(exe)), \
            patch.object(desktop.runtime, "app_dir", return_value=exe.parent), \
            patch.object(desktop.runtime, "is_frozen", return_value=True):
        desktop.StudioApi().open_circle_editor()
        try:
            for _ in range(100):
                user32.EnumWindows(find_editor, 0)
                if observed:
                    print("The circle editor opened a visible Windows window through the Studio bridge.")
                    break
                time.sleep(.1)
            else:
                raise RuntimeError("The Studio bridge did not open a visible editor window.")
        finally:
            for hwnd in observed:
                user32.PostMessageW(hwnd, 0x0010, 0, 0)  # WM_CLOSE


if __name__ == "__main__":
    main()
