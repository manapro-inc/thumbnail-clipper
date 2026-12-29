"""実行: python -m unittest discover -s tests

テスト用の動画は ffmpeg で毎回生成するので、素材ファイルは不要。
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from PIL import Image

PLUGIN = Path(__file__).resolve().parents[1] / "plugins" / "thumbnail-clipper"
SCRIPT = PLUGIN / "skills" / "clip" / "scripts" / "clip.py"


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def clip(*args):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, args)],
        capture_output=True, encoding="utf-8",
    )


class ClipTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.dir = Path(cls.temp.name)
        # 0-2秒: 黒 / 2-5秒: くっきり / 5-8秒: ぼけ
        cls.video = cls.dir / "テスト 動画.mp4"
        ffmpeg(
            "-f", "lavfi", "-i", "color=black:s=1280x720:r=30:d=2",
            "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=6",
            "-filter_complex",
            "[1]gblur=sigma=12:enable='gte(t,3)'[b];[0][b]concat=n=2,format=yuv420p",
            cls.video,
        )

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def ok(self, *args):
        result = clip(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    @staticmethod
    def seconds(text):
        hours, minutes, secs = text.split(":")
        return int(hours) * 3600 + int(minutes) * 60 + float(secs)

    def test_scan_rejects_black_and_prefers_sharp(self):
        data = self.ok("scan", self.video, "-o", self.dir / "scan", "--count", 5)
        self.assertEqual(len(data["candidates"]), 5)
        self.assertGreater(data["rejected"], 0)
        self.assertTrue(all(self.seconds(c["time"]) > 1.9 for c in data["candidates"]))
        best = max(data["candidates"], key=lambda c: c["score"])
        self.assertLess(self.seconds(best["time"]), 5)
        self.assertTrue(all(Path(s).is_file() for s in data["sheets"]))

    def test_scan_keeps_similar_looking_section(self):
        # 前半は変化の大きい絵、後半は定点のように似た絵。後半が候補から落ちないこと
        video = self.dir / "sections.mp4"
        ffmpeg(
            "-f", "lavfi", "-i", "mandelbrot=s=640x360:r=30",
            "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30",
            "-filter_complex",
            "[0]trim=duration=6[a];[1]trim=duration=6[b];[a][b]concat=n=2,format=yuv420p",
            video,
        )
        data = self.ok("scan", video, "-o", self.dir / "sections", "--count", 8)
        late = [c for c in data["candidates"] if self.seconds(c["time"]) >= 6]
        self.assertGreaterEqual(len(late), 4)

    def test_scan_range(self):
        data = self.ok("scan", self.video, "-o", self.dir / "range", "--start", "0:03", "--end", "4")
        self.assertTrue(all(3 <= self.seconds(c["time"]) <= 4 for c in data["candidates"]))

    def test_scan_all_black_warns(self):
        video = self.dir / "black.mp4"
        ffmpeg("-f", "lavfi", "-i", "color=black:s=320x180:d=2", "-pix_fmt", "yuv420p", video)
        data = self.ok("scan", video, "-o", self.dir / "black", "--count", 3)
        self.assertTrue(data["warnings"])
        self.assertEqual(len(data["candidates"]), 3)

    def test_burst(self):
        data = self.ok("burst", self.video, "--at", "3.5", "-o", self.dir / "burst")
        self.assertEqual(len(data["frames"]), 12)

    def test_extract_full_resolution_and_no_overwrite(self):
        args = ("extract", self.video, "--at", "2.5", "3.5", "-o", self.dir / "full")
        first, second = self.ok(*args), self.ok(*args)
        self.assertEqual([f["size"] for f in first["files"]], ["1280x720"] * 2)
        paths = {f["file"] for f in first["files"] + second["files"]}
        self.assertEqual(len(paths), 4)

    def test_extract_crop(self):
        data = self.ok(
            "extract", self.video, "--at", "3", "--aspect", "9:16", "--focus-x", "1",
            "--format", "jpg", "-o", self.dir / "crop",
        )
        with Image.open(data["files"][0]["file"]) as image:
            self.assertEqual(image.size, (405, 720))

    def test_zoom(self):
        data = self.ok(
            "extract", self.video, "--at", "3", "--zoom", "2", "--focus-x", "0", "-o", self.dir / "zoom",
        )
        self.assertEqual(data["files"][0]["size"], "640x360")
        full = self.ok("extract", self.video, "--at", "3", "-o", self.dir / "zoom")
        with Image.open(data["files"][0]["file"]) as near, Image.open(full["files"][0]["file"]) as far:
            self.assertEqual(near.tobytes(), far.crop((0, 180, 640, 540)).tobytes())
        for command in (("scan", "--count", 3), ("burst", "--at", "3")):
            sheets = self.ok(command[0], self.video, *command[1:], "--zoom", "2", "-o", self.dir / "zoom")
            self.assertTrue(Path(sheets["sheets"][0]).is_file())

    def test_width_never_upscales(self):
        data = self.ok("extract", self.video, "--at", "3", "--width", "4000", "-o", self.dir / "wide")
        self.assertEqual(data["files"][0]["size"], "1280x720")

    def test_rotated_video_is_upright(self):
        video = self.dir / "rotated.mp4"
        ffmpeg("-display_rotation", "90", "-i", self.video, "-c", "copy", video)
        data = self.ok("extract", video, "--at", "3", "-o", self.dir / "rotated")
        self.assertEqual(data["files"][0]["size"], "720x1280")

    def test_hdr_is_converted(self):
        video = self.dir / "hdr.mp4"
        ffmpeg(
            "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2", "-pix_fmt", "yuv420p10le",
            "-c:v", "libx265", "-x265-params",
            "log-level=error:colorprim=bt2020:transfer=arib-std-b67:colormatrix=bt2020nc",
            "-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc",
            video,
        )
        data = self.ok("extract", video, "--at", "1", "-o", self.dir / "hdr")
        self.assertTrue(data["hdr_converted"])
        self.assertEqual(data["files"][0]["size"], "640x360")

    def test_errors_are_readable(self):
        for args in (
            ("scan", self.dir / "missing.mp4"),
            ("scan", SCRIPT),
            ("extract", self.video, "--at", "99"),
            ("extract", self.video, "--at", "abc"),
            ("extract", self.video, "--at", "1", "--aspect", "wide"),
        ):
            with self.subTest(args=args):
                result = clip(*args, "-o", self.dir / "errors")
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
