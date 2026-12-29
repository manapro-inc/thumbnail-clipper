#!/usr/bin/env python3
"""静止画の明るさ・色・ライティングを整える。必要なもの: Pillow

元の画像は変更せず、調整後の画像と、調整前後を並べた比較画像を書き出す。
顔の形や表情は変えない。画像の生成もしない。
"""

import argparse
import json
import math
import sys
from pathlib import Path

try:
    from PIL import Image, ImageChops, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps, ImageStat
except ImportError:
    sys.exit("Pillow が必要です: python -m pip install Pillow")

# target は目標の明るさ、pull はそこへどれだけ近づけるか。
# 目標に完全には合わせない。合わせると、暗めの場面や濃い肌の色まで同じ明るさになってしまう。
LOOKS = {
    "natural": dict(target=0.50, pull=0.4, contrast=0.12, color=1.05, sharpen=0.4, light=0.25, vignette=0.0),
    "bright": dict(target=0.62, pull=0.7, contrast=0.18, color=1.10, sharpen=0.6, light=0.35, vignette=0.0),
    "focus": dict(target=0.55, pull=0.5, contrast=0.22, color=1.10, sharpen=0.6, light=0.60, vignette=0.5),
}
WHITE = 252  # これ以上を白飛びとみなす
MAX_WIDTH = 7680


class FinishError(Exception):
    pass


def number(low, high):
    def parse(text):
        try:
            value = float(text)
        except ValueError:
            value = math.nan
        if not low <= value <= high:
            raise argparse.ArgumentTypeError(f"{low}〜{high} で指定してください: {text}")
        return value
    return parse


def parse_light(text):
    try:
        x, y, radius = (float(part) for part in text.split(","))
    except ValueError:
        x = y = radius = math.nan
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < radius <= 1):
        raise argparse.ArgumentTypeError(f"光の位置は 0.6,0.35,0.25 のように「横,縦,半径」で指定してください: {text}")
    return x, y, radius


# ---------- 調整 ----------


def tone(image, func):
    table = [min(255, max(0, round(255 * func(i / 255)))) for i in range(256)]
    return image.point(table * 3)


def gamma(image, value):
    """真っ黒と真っ白を動かさずに、途中の明るさだけを変える。"""
    return tone(image, lambda v: v ** value)


def glow(size, lights, scale):
    """光の当たる範囲を、縁をぼかした白で表す。小さく作って引き伸ばすので大きな画像でも速い。"""
    ratio = min(1, 480 / max(size))
    width, height = (max(1, round(side * ratio)) for side in size)
    mask = Image.new("L", (width, height), 0)
    for index, (x, y, radius) in enumerate(lights):
        # 2つ目以降は弱く広く当てる。手などの小さなものは、背景に光の輪が見えやすい
        level, softness = (255, 0.45) if index == 0 else (130, 0.8)
        r = radius * height * scale
        one = Image.new("L", (width, height), 0)
        ImageDraw.Draw(one).ellipse(
            (x * width - r, y * height - r, x * width + r, y * height + r), fill=level
        )
        mask = ImageChops.lighter(mask, one.filter(ImageFilter.GaussianBlur(r * softness)))
    # わずかな粒を混ぜ、壁などのなだらかな面に縦すじが出るのを防ぐ
    return ImageChops.add(mask.resize(size, Image.BICUBIC), Image.effect_noise(size, 12), 1, -128)


def measure(image, lights):
    """明るさの平均（0〜1）を測る。光の位置があれば、その最初の範囲（ふつうは顔）で測る。"""
    mask = glow(image.size, lights[:1], 0.8) if lights else None
    return ImageStat.Stat(image.convert("L"), mask).mean[0] / 255


def white_ratio(image):
    red, green, blue = image.split()
    lightest = ImageChops.lighter(ImageChops.lighter(red, green), blue)
    return sum(lightest.histogram()[WHITE:]) / (image.width * image.height)


def reduce_noise(image, strength):
    """輪郭を残し、平らな部分のざらつきだけをならす。"""
    smooth = image.filter(ImageFilter.GaussianBlur(1.6))
    edges = ImageChops.difference(image, smooth).convert("L").filter(ImageFilter.MaxFilter(3))
    flat = edges.point([round(255 * strength * max(0, 1 - i / 14)) for i in range(256)])
    return Image.composite(smooth, image, flat.filter(ImageFilter.GaussianBlur(1)))


def finish(image, setting, lights):
    before = max(0.02, min(0.98, measure(image, lights)))
    auto = 1 + (math.log(setting["target"]) / math.log(before) - 1) * setting["pull"]
    value = min(1.25, max(0.65, auto)) * 2 ** -setting["brightness"]

    if setting["denoise"]:
        image = reduce_noise(image, setting["denoise"])
    image = gamma(image, value)
    if setting["warmth"]:
        red, green, blue = image.split()
        shift = 2 ** (setting["warmth"] * 0.25)
        image = Image.merge("RGB", (
            red.point([round(255 * (i / 255) ** (1 / shift)) for i in range(256)]),
            green,
            blue.point([round(255 * (i / 255) ** shift) for i in range(256)]),
        ))
    amount = setting["contrast"]
    image = tone(image, lambda v: v + amount * (v * v * (3 - 2 * v) - v))
    image = ImageEnhance.Color(image).enhance(setting["color"])
    if lights and setting["light"]:
        image = Image.composite(gamma(image, 1 - 0.45 * setting["light"]), image, glow(image.size, lights, 1))
    if lights and setting["vignette"]:
        dark = tone(image, lambda v: v ** (1 + 0.6 * setting["vignette"]) * (1 - 0.35 * setting["vignette"]))
        image = Image.composite(image, dark, glow(image.size, lights, 2.6))
    if setting["sharpen"]:
        image = image.filter(ImageFilter.UnsharpMask(1.6, round(100 * setting["sharpen"]), 3))
    return image


# ---------- 入出力 ----------


def open_image(path):
    try:
        with Image.open(path) as source:
            profile = source.info.get("icc_profile") if source.mode in ("RGB", "RGBA") else None
            image = ImageOps.exif_transpose(source)
            has_alpha = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
            if has_alpha and image.convert("RGBA").getchannel("A").getextrema()[0] < 255:
                raise FinishError(f"透過のある画像には対応していません: {path}")
            return image.convert("RGB"), profile
    except (OSError, Image.DecompressionBombError) as error:
        raise FinishError(f"画像を開けません: {path}（{error}）") from error


def save_compare(before, after, path):
    """横長なら上下、縦長なら左右に並べる。"""
    before = before.resize(after.size, Image.LANCZOS)
    tiles = []
    for label, image in (("BEFORE", before), ("AFTER", after)):
        tile = ImageOps.contain(image, (1200, 1000))
        draw = ImageDraw.Draw(tile)
        try:
            font = ImageFont.load_default(24)
        except TypeError:  # 古い Pillow
            font = ImageFont.load_default()
        box = draw.textbbox((14, 10), label, font=font)
        draw.rectangle((box[0] - 8, box[1] - 6, box[2] + 8, box[3] + 6), fill="black")
        draw.text((14, 10), label, font=font, fill="white")
        tiles.append(tile)
    width, height = tiles[0].size
    offset = (0, height + 8) if width >= height else (width + 8, 0)
    sheet = Image.new("RGB", (width + offset[0], height + offset[1]), "white")
    sheet.paste(tiles[0], (0, 0))
    sheet.paste(tiles[1], offset)
    sheet.save(path, quality=92)


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("images", type=Path, nargs="+", help="画像（複数可）")
    parser.add_argument("--look", choices=LOOKS, default="natural",
                        help="natural=自然に bright=明るく focus=顔を目立たせる（既定 natural）")
    parser.add_argument("--light", type=parse_light, action="append", default=[], metavar="横,縦,半径",
                        help="光を当てる位置。横と縦は0〜1、半径は画像の高さに対する割合。複数回指定でき、最初は顔にする")
    parser.add_argument("--brightness", type=number(-1, 1), default=0.0, help="明るさの上乗せ（既定 0）")
    parser.add_argument("--warmth", type=number(-1, 1), default=0.0, help="色味。+で暖かく -で涼しく（既定 0）")
    parser.add_argument("--denoise", type=number(0, 1), default=0.0, help="ざらつきの軽減（既定 0）")
    for name, high, text in (
        ("contrast", 1, "明暗の差"), ("color", 2, "色の濃さ。1で変化なし"), ("sharpen", 2, "くっきり感"),
        ("light-strength", 1, "光の強さ"), ("vignette", 1, "周りを暗くする強さ"),
    ):
        parser.add_argument(f"--{name}", type=number(0, high), help=f"{text}（既定は --look による）")
    parser.add_argument("--width", type=int, help="この幅に拡大・縮小する。拡大しても細部は増えない")
    parser.add_argument("--format", choices=("png", "jpg"), default="png")
    parser.add_argument("-o", "--out", type=Path, help="出力先（既定: 画像と同じ場所の finished フォルダ）")
    return parser


def process(path, args):
    original, profile = open_image(path)
    setting = {**LOOKS[args.look], "brightness": args.brightness, "warmth": args.warmth, "denoise": args.denoise}
    for key in ("contrast", "color", "sharpen", "vignette"):
        if getattr(args, key) is not None:
            setting[key] = getattr(args, key)
    if args.light_strength is not None:
        setting["light"] = args.light_strength

    source = original
    if args.width and args.width != source.width:
        height = max(1, round(source.height * args.width / source.width))
        source = source.resize((args.width, height), Image.LANCZOS)
    result = finish(source, setting, args.light)

    out = args.out or path.parent / "finished"
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{path.stem}_{args.look}.{args.format}"
    if target.resolve() in {p.resolve() for p in args.images}:
        raise FinishError(f"元の画像を上書きしてしまうため中止しました。-o で別の出力先を指定してください: {target}")
    options = {"icc_profile": profile} if profile else {}
    if args.format == "jpg":
        options.update(quality=95, subsampling=0)
    result.save(target, **options)
    compare = out / f"{path.stem}_{args.look}_compare.jpg"
    save_compare(original, result, compare)

    before, after = white_ratio(source), white_ratio(result)
    report = {
        "source": str(path.resolve()), "file": str(target.resolve()), "compare": str(compare.resolve()),
        "size": f"{result.width}x{result.height}",
        "brightness": [round(measure(source, args.light), 2), round(measure(result, args.light), 2)],
        "white_percent": [round(before * 100, 2), round(after * 100, 2)],
        "warnings": [],
    }
    if after - before > 0.01:
        report["warnings"].append("白飛びが増えています。--brightness を下げてください")
    if args.width and args.width > original.width:
        report["warnings"].append("元の画像より大きくしました。細部は増えていません")
    return report


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()
    if args.width is not None and not 1 <= args.width <= MAX_WIDTH:
        parser.error(f"--width は 1〜{MAX_WIDTH} で指定してください")
    if not args.light and (args.look == "focus" or args.light_strength or args.vignette):
        parser.error("光を当てる位置が必要です。--light 0.6,0.35,0.25 のように顔の位置を指定してください")
    names = [path.stem for path in args.images]
    if args.out and len(set(names)) < len(names):
        parser.error("同じ名前の画像があり、結果が上書きされます。1枚ずつ実行してください")
    try:
        results = [process(path, args) for path in args.images]
    except (FinishError, OSError) as error:
        sys.exit(f"エラー: {error}")
    print(json.dumps({"look": args.look, "files": results}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
