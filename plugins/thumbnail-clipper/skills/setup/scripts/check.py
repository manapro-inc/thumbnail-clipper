#!/usr/bin/env python3
"""切り抜きに必要なソフトを調べ、足りないものと導入コマンドを表示する。

調べるだけで、インストールや設定変更はしない。標準ライブラリだけで動く。
"""

import importlib.util
import json
import shutil
import subprocess
import sys
import sysconfig
import tempfile
from pathlib import Path

CLIP = Path(__file__).resolve().parents[2] / "clip" / "scripts" / "clip.py"


def run(cmd):
    return subprocess.run(
        cmd, stdin=subprocess.DEVNULL, capture_output=True, encoding="utf-8", errors="replace"
    )


def ffmpeg_command():
    if sys.platform == "win32":
        return "winget install --id Gyan.FFmpeg --exact"
    if sys.platform == "darwin":
        return "brew install ffmpeg"
    return "sudo apt install ffmpeg"


def pillow_command():
    # Homebrew や Debian の Python は pip での追加を禁止しているため、OS 側の方法を使う
    if (Path(sysconfig.get_path("stdlib")) / "EXTERNALLY-MANAGED").exists():
        return "brew install pillow" if sys.platform == "darwin" else "sudo apt install python3-pil"
    # 「/」区切りで引用符なしなら、PowerShell と Bash のどちらでもそのまま動く
    python = Path(sys.executable).as_posix()
    return f'"{python}" -m pip install Pillow' if " " in python else f"{python} -m pip install Pillow"


def try_clip():
    """小さなテスト動画を作り、切り抜きまで通るかを確かめる。"""
    with tempfile.TemporaryDirectory() as temp:
        video = Path(temp) / "test.mp4"
        made = run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=320x180:r=10:d=1",
            "-pix_fmt", "yuv420p", str(video),
        ])
        if made.returncode != 0:
            return made.stderr.strip() or "テスト動画を作れませんでした"
        result = run([sys.executable, str(CLIP), "extract", str(video), "--at", "0.5", "-o", temp])
        if result.returncode != 0:
            return result.stderr.strip() or "切り抜きに失敗しました"
    return None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    checks, install = [], []

    def add(name, ok, command=None, note=None):
        checks.append({"name": name, "ok": ok, **({"note": note} if note else {})})
        if not ok and command and command not in install:
            install.append(command)

    version = ".".join(map(str, sys.version_info[:3]))
    python_ok = sys.version_info >= (3, 9)
    add("Python 3.9以上", python_ok, note=f"{version} ({sys.executable})")
    add("Pillow", importlib.util.find_spec("PIL") is not None, pillow_command())
    for tool in ("ffmpeg", "ffprobe"):
        add(tool, shutil.which(tool) is not None, ffmpeg_command())

    if all(c["ok"] for c in checks):
        error = try_clip()
        add("テスト動画の切り抜き", error is None, note=error)
        filters = run(["ffmpeg", "-hide_banner", "-filters"]).stdout
        if " zscale " not in filters:
            # なくても通常の動画は扱えるので、不合格にはしない
            checks.append({
                "name": "HDR動画の変換", "ok": True,
                "note": "この ffmpeg は zscale 非対応のため、HDR動画だけ切り抜けません。macOS では brew install ffmpeg-full のあと brew link --overwrite --force ffmpeg-full で対応できます",
            })

    ready = all(c["ok"] for c in checks)
    print(json.dumps(
        {"ready": ready, "checks": checks, "install_commands": install},
        ensure_ascii=False, indent=2,
    ))
    sys.exit(0 if ready else 1)


if __name__ == "__main__":
    main()
