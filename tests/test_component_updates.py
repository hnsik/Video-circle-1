import hashlib
from unittest.mock import patch

import httpx
import pytest

from core import component_updates as updates, runtime


def test_release_install_rollback_and_failed_download(tmp_path):
    url = "https://github.com/yt-dlp/yt-dlp/releases/download/2026.11.10/yt-dlp.exe"
    payload = b"verified installed version"
    release = {
        "tag_name": "2026.11.10",
        "assets": [{"name": "yt-dlp.exe", "digest": "sha256:" + hashlib.sha256(payload).hexdigest()}],
    }

    def response(request):
        if request.url.host == "api.github.com":
            return httpx.Response(200, json=release)
        assert str(request.url) == url.replace("2026.11.10", release["tag_name"])
        return httpx.Response(200, content=payload)

    def tool_version(path, spec):
        return path.replace("\\", "/").split("/")[-2] if "staged" not in path else release["tag_name"]

    def client():
        return httpx.Client(transport=httpx.MockTransport(response))

    with patch.object(runtime, "user_data_dir", return_value=tmp_path), \
            patch.object(updates, "_supported", return_value=True), \
            patch.object(updates, "_get_client", side_effect=client), \
            patch.object(updates, "_current", return_value="2026.10.01"), \
            patch.object(updates, "_version", side_effect=tool_version):
        updates.change_component("yt-dlp", "install", "2026.11.10")
        installed = runtime.find_ytdlp()
        assert installed and "2026.11.10" in installed
        assert updates._history("yt-dlp") == ["2026.11.10", ""]

        release["tag_name"] = "2026.11.11"
        release["assets"][0]["digest"] = "sha256:" + "0" * 64
        with pytest.raises(ValueError, match="SHA-256"):
            updates.change_component("yt-dlp", "install", "2026.11.11")
        assert runtime.find_ytdlp() == installed

        updates.change_component("yt-dlp", "rollback", "исходная версия")
        assert updates.managed_binary("yt-dlp") is None
        assert updates._history("yt-dlp") == [""]
