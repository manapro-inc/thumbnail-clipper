#!/usr/bin/env python3
"""動画からサムネイル素材を切り出す。必要なもの: ffmpeg / ffprobe / Pillow

  scan     動画全体から候補を選び、一覧画像（コンタクトシート）を作る
  burst    指定時刻の前後を細かく並べ、一番よい瞬間を選べるようにする
  extract  指定時刻のフレームを元の解像度で書き出す

時刻は 83.5 / 1:23.5 / 0:01:23.5 のどれでもよい。元の動画は変更しない。
"""

import argparse
import io
import json
import math
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageStat
except ImportError:
    sys.exit("Pillow が必要です: python -m pip install Pillow")

ANALYSIS_SIZE = 640  # 採点に使う縮小フレームの長辺
CELL_SIZE = 384  # 一覧画像の1コマの長辺
SHEET_WIDTH = 1560
SHEET_HEIGHT = 1300
LABEL_HEIGHT = 30
HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


class ClipError(Exception):
    pass


# ---------- 時刻 ----------


def parse_time(text):
    try:
        parts = [float(p) for p in text.strip().split(":")]
    except ValueError:
        parts = []
    if not 1 <= len(parts) <= 3 or any(not math.isfinite(p) or p < 0 for p in parts):
        raise argparse.ArgumentTypeError(f"時刻を解釈できません: {text}")
    seconds = 0.0
    for part in parts:
        seconds = seconds * 60 + part
    return seconds


def format_time(seconds):
    ms = round(seconds * 1000)
    hours, ms = divmod(ms, 3_600_000)
    minutes, ms = divmod(ms, 60_000)
    secs, ms = divmod(ms, 1000)
    return f"{hours}:{minutes:02d}:{secs:02d}.{ms:03d}"


def parse_ratio(text):
    match = re.fullmatch(r"(\d+(?:\.\d+)?)[:x/](\d+(?:\.\d+)?)", text.strip())
    if not match or float(match[1]) == 0 or float(match[2]) == 0:
        raise argparse.ArgumentTypeError(f"比率は 16:9 のように指定してください: {text}")
    return float(match[1]) / float(match[2])


def parse_unit(text):
    try:
        value = float(text)
    except ValueError:
        value = -1
    if not 0 <= value <= 1:
        raise argparse.ArgumentTypeError(f"0〜1 で指定してください: {text}")
    return value


def parse_zoom(text):
    try:
        value = float(text)
    except ValueError:
        value = 0
    if not 1 <= value <= 8:
        raise argparse.ArgumentTypeError(f"1〜8 で指定してください: {text}")
    return value


def parse_positive(text):
    try:
        value = int(text)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError(f"1以上の整数で指定してください: {text}")
    return value


# ---------- ffmpeg ----------


def run(cmd):
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True)


def fraction(text):
    try:
        num, _, den = (text or "").partition("/")
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return 0.0


def probe(video):
    result = run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video),
    ])
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", "replace").strip()
        raise ClipError(f"動画を読み込めません: {video}\n{detail}")
    data = json.loads(result.stdout)
    streams = [
        s for s in data.get("streams", [])
        if s.get("codec_type") == "video" and not s.get("disposition", {}).get("attached_pic")
    ]
    if not streams:
        raise ClipError(f"映像が含まれていません: {video}")
    stream = streams[0]
    duration = float(stream.get("duration") or data.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise ClipError(f"動画の長さを取得できません: {video}")
    return {
        "index": stream["index"],
        "duration": duration,
        "fps": fraction(stream.get("avg_frame_rate")) or fraction(stream.get("r_frame_rate")) or 30.0,
        "height": stream.get("height", 0),
        "hdr": stream.get("color_transfer") in HDR_TRANSFERS,
        "color_space": stream.get("color_space", "unknown"),
    }


def build_filters(info, max_size=None):
    filters = []
    if info["hdr"]:
        # HDR をそのまま PNG にすると白っぽく眠い絵になるため SDR へ変換する
        filters.append(
            "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
            "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv444p"
        )
    # 非正方形ピクセルの動画を見た目どおりの比率に直す
    filters.append("scale=w='trunc(iw*if(gt(sar,0),sar,1)/2)*2':h=ih")
    if not info["hdr"] and info["color_space"] in ("unknown", "") and info["height"] >= 720:
        # 色情報のない HD 動画は BT.709 とみなす（色ずれ防止）
        filters[-1] += ":in_color_matrix=bt709"
    filters.append("setsar=1")
    if max_size:
        filters.append(
            f"scale={max_size}:{max_size}:force_original_aspect_ratio=decrease"
        )
    return ",".join(filters)


def grab(video, info, seconds, max_size=None):
    """指定時刻以降の最初のフレームを返す。取得できなければ None。"""
    result = run([
        "ffmpeg", "-v", "error", "-ss", f"{seconds:.3f}", "-i", str(video),
        "-map", f"0:{info['index']}", "-frames:v", "1",
        "-vf", build_filters(info, max_size), "-pix_fmt", "rgb24",
        "-c:v", "png", "-f", "image2pipe", "-",
    ])
    if not result.stdout:
        error = result.stderr.decode("utf-8", "replace").strip()
        if result.returncode != 0 and error:
            raise ClipError(f"{format_time(seconds)} のフレームを取得できません\n{error}")
        return None
    image = Image.open(io.BytesIO(result.stdout))
    image.load()
    return image


def grab_many(args, info, times):
    """一覧用の縮小フレームを並列で取り出す。--zoom があれば、その部分だけを大きく写す。"""
    def one(seconds):
        image = grab(args.video, info, seconds, round(ANALYSIS_SIZE * args.zoom))
        if image is None:
            return None
        return crop_view(image, None, args.zoom, args.focus_x, args.focus_y)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        images = pool.map(one, times)
        return [(t, image) for t, image in zip(times, images) if image is not None]


# ---------- 採点と選別 ----------


def measure(image):
    gray = image.convert("L")
    stat = ImageStat.Stat(gray)
    edges = gray.filter(ImageFilter.Kernel((3, 3), (0, 1, 0, 1, -4, 1, 0, 1, 0), scale=1, offset=128))
    # 画像の縁はフィルタがかからないので除く
    edges = edges.crop((1, 1, edges.width - 1, edges.height - 1))
    tiny = list(gray.resize((9, 8), Image.Resampling.BILINEAR).tobytes())
    fingerprint = 0
    for row in range(8):
        for col in range(8):
            fingerprint = fingerprint << 1 | (tiny[row * 9 + col] > tiny[row * 9 + col + 1])
    return {
        "brightness": stat.mean[0],
        "contrast": stat.stddev[0],
        "saturation": ImageStat.Stat(image.convert("HSV")).mean[1],
        "sharpness": ImageStat.Stat(edges).var[0],
        "fingerprint": fingerprint,
    }


def is_usable(frame):
    return 20 <= frame["brightness"] <= 235 and frame["contrast"] >= 12


def add_scores(frames):
    """動画ごとに画質が違うので、絶対値ではなく動画内の順位で採点する。"""
    for frame in frames:
        frame["score"] = 0.0
    for key, weight in (("sharpness", 0.6), ("contrast", 0.2), ("saturation", 0.2)):
        values = sorted(f[key] for f in frames)
        top = max(len(values) - 1, 1)
        for frame in frames:
            frame["score"] += weight * values.index(frame[key]) / top


def choose(frames, count, start, end):
    """時間を区切って各区間の最良を取り、足りない分は似た絵を避けて補う。"""
    bins = {}
    span = max(end - start, 0.001)
    for frame in frames:
        slot = min(int((frame["time"] - start) / span * count), count - 1)
        if slot not in bins or frame["score"] > bins[slot]["score"]:
            bins[slot] = frame

    # 定点の対談は全編が似た絵になるので、各区間の最良は似ていても必ず残す
    picked = list(bins.values())
    rest = sorted(frames, key=lambda f: -f["score"])
    for skip_similar in (True, False):
        for frame in rest:
            if len(picked) >= count:
                break
            if any(frame is p for p in picked):
                continue
            if skip_similar and any(
                bin(frame["fingerprint"] ^ p["fingerprint"]).count("1") <= 5 for p in picked
            ):
                continue
            picked.append(frame)
    return sorted(picked, key=lambda f: f["time"])


# ---------- 出力 ----------


def load_font(size):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # Pillow 10.1 未満
        return ImageFont.load_default()


def write_sheets(items, out_dir, prefix):
    """items: (ラベル, 画像) の列。1枚に収まらなければ複数枚に分ける。"""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob(f"{prefix}_*.jpg"):
        old.unlink()  # 前回の一覧が残ると番号を取り違える
    thumbs = []
    for label, image in items:
        thumb = image.copy()
        thumb.thumbnail((CELL_SIZE, CELL_SIZE))
        thumbs.append((label, thumb))
    cell_w = max(t.width for _, t in thumbs)
    cell_h = max(t.height for _, t in thumbs) + LABEL_HEIGHT
    cols = max(SHEET_WIDTH // (cell_w + 6), 1)
    rows = max(SHEET_HEIGHT // (cell_h + 6), 1)
    font = load_font(20)
    paths = []
    for page, first in enumerate(range(0, len(thumbs), cols * rows), 1):
        chunk = thumbs[first:first + cols * rows]
        used_cols = min(cols, len(chunk))
        used_rows = math.ceil(len(chunk) / cols)
        sheet = Image.new("RGB", (used_cols * (cell_w + 6), used_rows * (cell_h + 6)), "#181818")
        draw = ImageDraw.Draw(sheet)
        for i, (label, thumb) in enumerate(chunk):
            x = i % cols * (cell_w + 6) + 3
            y = i // cols * (cell_h + 6) + 3
            draw.text((x + 4, y + 2), label, fill="white", font=font)
            sheet.paste(thumb, (x, y + LABEL_HEIGHT))
        path = out_dir / f"{prefix}_{page:02d}.jpg"
        sheet.save(path, quality=90)
        paths.append(str(path.resolve()))
    return paths


def crop_view(image, ratio, zoom, focus_x, focus_y):
    """比率に合わせて切り抜き、さらに zoom 倍に寄る。中心が端に近いときは画面内に収める。"""
    width, height = image.size
    ratio = ratio or width / height
    if width / height > ratio:
        crop_w, crop_h = height * ratio, height
    else:
        crop_w, crop_h = width, width / ratio
    crop_w, crop_h = max(round(crop_w / zoom), 1), max(round(crop_h / zoom), 1)
    if (crop_w, crop_h) == (width, height):
        return image
    left = min(max(round(width * focus_x - crop_w / 2), 0), width - crop_w)
    top = min(max(round(height * focus_y - crop_h / 2), 0), height - crop_h)
    return image.crop((left, top, left + crop_w, top + crop_h))


def unused_path(path):
    candidate, number = path, 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}_{number}{path.suffix}")
        number += 1
    return candidate


def emit(data):
    print(json.dumps(data, ensure_ascii=False, indent=2))


# ---------- コマンド ----------


def cmd_scan(args, info, out_dir):
    start = args.start or 0.0
    end = min(args.end if args.end is not None else info["duration"], info["duration"])
    if start >= end:
        raise ClipError(f"範囲が不正です（動画の長さは {format_time(info['duration'])}）")
    span = end - start
    samples = args.samples or min(max(math.ceil(span * 2), 24), 240)
    samples = max(min(samples, math.ceil(span * info["fps"])), 1)
    # 各区間の中央を取ると、先頭の暗転と末尾の取得漏れを避けやすい
    times = [round(start + span * (i + 0.5) / samples, 3) for i in range(samples)]

    frames, images = [], {}
    for seconds, image in grab_many(args, info, times):
        frames.append({"time": seconds, **measure(image)})
        images[seconds] = image
    if not frames:
        raise ClipError("フレームを取得できませんでした")

    usable = [f for f in frames if is_usable(f)]
    warnings = []
    if not usable:
        warnings.append("暗すぎる・明るすぎる・単調なフレームしかないため、除外せずに選びました")
        usable = frames
    add_scores(usable)
    picked = choose(usable, args.count, start, end)
    sheets = write_sheets(
        [(f"#{i}  {format_time(f['time'])}", images[f["time"]]) for i, f in enumerate(picked, 1)],
        out_dir, "scan",
    )
    emit({
        "video": str(args.video.resolve()),
        "duration": format_time(info["duration"]),
        "hdr_converted": info["hdr"],
        "sampled": len(frames),
        "rejected": len(frames) - len(usable),
        "warnings": warnings,
        "sheets": sheets,
        "candidates": [
            {"id": i, "time": format_time(f["time"]), "score": round(f["score"], 2)}
            for i, f in enumerate(picked, 1)
        ],
    })


def cmd_burst(args, info, out_dir):
    step = max(args.window * 2 / max(args.count - 1, 1), 1 / info["fps"])
    offsets = [(i - (args.count - 1) / 2) * step for i in range(args.count)]
    times = sorted({
        round(args.at + o, 3) for o in offsets if 0 <= args.at + o < info["duration"]
    })
    grabbed = grab_many(args, info, times)
    if not grabbed:
        raise ClipError(f"動画の範囲外です（長さは {format_time(info['duration'])}）")
    frames = [{"time": t, "sharpness": measure(image)["sharpness"]} for t, image in grabbed]
    best = max(f["sharpness"] for f in frames) or 1
    prefix = f"burst_{round(args.at * 1000):08d}"
    sheets = write_sheets(
        [(f"#{i}  {format_time(t)}", image) for i, (t, image) in enumerate(grabbed, 1)],
        out_dir, prefix,
    )
    emit({
        "sheets": sheets,
        "frames": [
            {"id": i, "time": format_time(f["time"]), "sharpness": round(f["sharpness"] / best, 2)}
            for i, f in enumerate(frames, 1)
        ],
    })


def cmd_extract(args, info, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for seconds in args.at:
        image = grab(args.video, info, seconds)
        if image is None:
            raise ClipError(
                f"{format_time(seconds)} にフレームがありません（長さは {format_time(info['duration'])}）"
            )
        source_size = image.size
        name = f"{args.video.stem}_{format_time(seconds).replace(':', '-').replace('.', '-')}"
        ratio = parse_ratio(args.aspect) if args.aspect else None
        image = crop_view(image, ratio, args.zoom, args.focus_x, args.focus_y)
        if args.aspect:
            name += "_" + re.sub(r"[:/]", "x", args.aspect.strip())
        if args.zoom > 1:
            name += f"_zoom{args.zoom:g}"
        if args.width and args.width < image.width:
            height = max(round(image.height * args.width / image.width), 1)
            image = image.resize((args.width, height), Image.Resampling.LANCZOS)
        path = unused_path(out_dir / f"{name}.{args.format}")
        image.save(path, **({"quality": 95, "subsampling": 0} if args.format == "jpg" else {}))
        files.append({
            "file": str(path.resolve()),
            "time": format_time(seconds),
            "size": f"{image.width}x{image.height}",
            "source_size": f"{source_size[0]}x{source_size[1]}",
        })
    emit({"hdr_converted": info["hdr"], "files": files})


def build_parser():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    commands = parser.add_subparsers(dest="command", required=True)

    def add(name, func, help_text):
        sub = commands.add_parser(name, help=help_text)
        sub.set_defaults(func=func)
        sub.add_argument("video", type=Path)
        sub.add_argument("-o", "--out", type=Path, help="出力先（既定: ./thumbnails/<動画名>）")
        sub.add_argument("--zoom", type=parse_zoom, default=1.0, help="この倍率で寄る（例 2 で縦横半分の範囲）")
        sub.add_argument("--focus-x", type=parse_unit, default=0.5, help="切り抜き・拡大の中心 0=左 1=右")
        sub.add_argument("--focus-y", type=parse_unit, default=0.5, help="切り抜き・拡大の中心 0=上 1=下")
        return sub

    scan = add("scan", cmd_scan, "候補の一覧画像を作る")
    scan.add_argument("--count", type=parse_positive, default=24, help="候補の枚数（既定 24）")
    scan.add_argument("--start", type=parse_time, help="この時刻から")
    scan.add_argument("--end", type=parse_time, help="この時刻まで")
    scan.add_argument("--samples", type=parse_positive, help="調べるフレーム数（既定は長さから自動、最大 240）")

    burst = add("burst", cmd_burst, "指定時刻の前後を細かく並べる")
    burst.add_argument("--at", type=parse_time, required=True)
    burst.add_argument("--window", type=float, default=0.5, help="前後の秒数（既定 0.5）")
    burst.add_argument("--count", type=parse_positive, default=12, help="枚数（既定 12）")

    for sub in (scan, burst):
        sub.add_argument("--workers", type=parse_positive, default=4, help="並列数（既定 4）")

    extract = add("extract", cmd_extract, "元の解像度で書き出す")
    extract.add_argument("--at", type=parse_time, nargs="+", required=True, help="時刻（複数可）")
    extract.add_argument("--aspect", help="切り抜く比率（例 16:9、9:16、1:1）。省略時は切り抜かない")
    extract.add_argument("--width", type=parse_positive, help="この幅まで縮小する（拡大はしない）")
    extract.add_argument("--format", choices=("png", "jpg"), default="png")
    return parser


def main():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args()
    if getattr(args, "aspect", None):
        try:
            parse_ratio(args.aspect)
        except argparse.ArgumentTypeError as error:
            parser.error(str(error))
    if getattr(args, "window", 0) < 0:
        parser.error("--window は0以上で指定してください")
    try:
        for tool in ("ffmpeg", "ffprobe"):
            if not shutil.which(tool):
                raise ClipError(f"{tool} が見つかりません。https://ffmpeg.org/ からインストールしてください")
        if not args.video.is_file():
            raise ClipError(f"ファイルがありません: {args.video}")
        info = probe(args.video)
        if info["hdr"] and b" zscale " not in run(["ffmpeg", "-hide_banner", "-filters"]).stdout:
            raise ClipError(
                "HDR動画の変換に必要な機能（zscale）が、この ffmpeg にありません。"
                "macOS では brew install ffmpeg-full で入れられます"
            )
        args.func(args, info, args.out or Path("thumbnails") / args.video.stem)
    except ClipError as error:
        sys.exit(f"エラー: {error}")


if __name__ == "__main__":
    main()
