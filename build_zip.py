"""アプリにアップロードするプラグインの zip を作る: python build_zip.py"""

import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLUGIN = ROOT / "plugins" / "thumbnail-clipper"
OUTPUT = ROOT / "dist" / "thumbnail-clipper.zip"


def main():
    OUTPUT.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(OUTPUT, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(PLUGIN.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                archive.write(path, path.relative_to(PLUGIN.parent).as_posix())
        for name in ("README.md", "docs/INSTALL.md", "LICENSE"):
            archive.write(ROOT / name, f"{PLUGIN.name}/{name}")
    print(OUTPUT)


if __name__ == "__main__":
    main()
