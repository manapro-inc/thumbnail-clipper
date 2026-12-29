"""仕上げ（finish.py）のテスト。生成した画像だけを使う。"""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageStat

SCRIPT = Path(__file__).resolve().parents[1] / "plugins/thumbnail-clipper/skills/finish/scripts/finish.py"


def level(image, box=None):
    return ImageStat.Stat((image.crop(box) if box else image).convert("L")).mean[0]


class FinishTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.image = self.dir / "写真 1.png"
        # 暗めの横グラデーション
        ramp = Image.linear_gradient("L").rotate(90).resize((640, 360)).point(lambda v: 30 + v // 3)
        Image.merge("RGB", (ramp, ramp.point(lambda v: v * 9 // 10), ramp.point(lambda v: v * 8 // 10))).save(self.image)

    def run_script(self, *args):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, encoding="utf-8"
        )

    def ok(self, *args):
        result = self.run_script(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["files"]

    def test_original_is_kept_and_result_is_brighter(self):
        digest = hashlib.sha256(self.image.read_bytes()).hexdigest()
        levels = []
        for look in ("natural", "bright"):
            data = self.ok(self.image, "--look", look)[0]
            self.assertTrue(Path(data["compare"]).is_file())
            self.assertEqual(data["size"], "640x360")
            with Image.open(data["file"]) as image:
                levels.append(level(image))
        with Image.open(self.image) as image:
            self.assertLess(level(image), levels[0])
        self.assertLess(levels[0], levels[1])
        self.assertEqual(hashlib.sha256(self.image.read_bytes()).hexdigest(), digest)

    def test_light_brightens_the_chosen_side(self):
        flat = self.dir / "flat.png"
        Image.new("RGB", (640, 360), (110, 100, 95)).save(flat)
        data = self.ok(flat, "--look", "focus", "--light", "0.25,0.5,0.25")[0]
        with Image.open(data["file"]) as image:
            self.assertGreater(level(image, (120, 140, 200, 220)), level(image, (560, 0, 640, 60)) + 20)

    def test_white_is_not_blown_out(self):
        light = self.dir / "light.png"
        Image.linear_gradient("L").resize((400, 400)).point(lambda v: 150 + v * 95 // 255).convert("RGB").save(light)
        data = self.ok(light, "--look", "bright")[0]
        self.assertEqual(data["warnings"], [])
        self.assertLess(data["white_percent"][1], 1)

    def test_options(self):
        data = self.ok(
            self.image, "--width", "1280", "--format", "jpg", "--warmth", "0.5", "--denoise", "0.5",
            "--brightness", "0.1", "-o", self.dir / "out",
        )[0]
        self.assertEqual(data["size"], "1280x720")
        self.assertEqual(Path(data["file"]).suffix, ".jpg")
        self.assertEqual(len(data["warnings"]), 1)

    def test_phone_photo_is_upright(self):
        photo = self.dir / "photo.jpg"
        exif = Image.Exif()
        exif[0x0112] = 6
        Image.new("RGB", (400, 300), (90, 80, 70)).save(photo, exif=exif)
        data = self.ok(photo)[0]
        self.assertEqual(data["size"], "300x400")
        with Image.open(data["file"]) as image:
            self.assertEqual(image.getexif().get(0x0112, 1), 1)

    def test_errors(self):
        clear = self.dir / "clear.png"
        Image.new("RGBA", (50, 50), (0, 0, 0, 0)).save(clear)
        broken = self.dir / "broken.png"
        broken.write_text("not an image", encoding="utf-8")
        for args, message in (
            ((self.image, "--look", "focus"), "--light"),
            ((self.image, "--light", "2,0,1"), "横,縦,半径"),
            ((self.image, "--brightness", "nan"), "-1〜1"),
            ((self.image, "--width", "0"), "--width"),
            ((clear,), "透過"),
            ((broken,), "開けません"),
            ((self.dir / "none.png",), "開けません"),
        ):
            result = self.run_script(*args)
            self.assertNotEqual(result.returncode, 0, args)
            self.assertIn(message, result.stderr)
            self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
