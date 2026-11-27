"""Render each page from its nine original photographs in report order."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def make_grids(report, output, *, unit=1):
    data = json.loads(report.read_text(encoding="utf-8"))
    captures = [capture for scene in data["scenes"] for capture in scene["captures"]]
    if not captures or len({capture["path"] for capture in captures}) != len(captures):
        raise ValueError("截图为空或存在重复文件")
    if any(capture["run_id"] != data["run_id"] for capture in captures):
        raise ValueError("截图包含不同批次")
    output.mkdir(parents=True, exist_ok=True)
    font = ImageFont.load_default(size=22)
    pages = []
    for start in range(0, len(captures), 9):
        canvas = Image.new("RGB", (2560, 1536), "#151821")
        draw = ImageDraw.Draw(canvas)
        for slot, capture in enumerate(captures[start:start + 9]):
            path = ROOT / capture["path"]
            with Image.open(path) as shot:
                if shot.size != (2560, 1440):
                    raise ValueError(f"原图分辨率不符：{path}")
                thumb = shot.convert("RGB").resize((824, 463), Image.Resampling.LANCZOS)
            x = 20 + (slot % 3) * 848
            y = 12 + (slot // 3) * 510
            draw.text((x, y), f"{start + slot + 1:02d}  {path.parent.name}/{path.stem}",
                      font=font, fill="#f1f4fa")
            canvas.paste(thumb, (x, y + 30))
        page = output / f"unit{unit:02d}-grid-{start // 9 + 1:02d}.jpg"
        canvas.save(page, quality=94, optimize=True)
        pages.append(page)
    return pages


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, default=ROOT/"Saved/QA/textbook-scenes-unit01.json")
    parser.add_argument("--output", type=Path, default=ROOT/"Saved/QA/scenes/grids")
    options = parser.parse_args()
    for page in make_grids(options.report, options.output):
        print(page)
