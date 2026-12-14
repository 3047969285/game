"""Publish one self-contained directory for one textbook screenshot run."""
import argparse
import hashlib
import json
from html import escape
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

from make_textbook_grids import make_grids
from textbook_scene_contract import ROOT, read_unit


def package_images(unit, source=None, comparisons=(), *, section=None):
    qa = ROOT / "Saved/QA"
    report = qa / f"textbook-scenes-unit{unit:02d}.json"
    status = json.loads(report.read_text(encoding="utf-8"))
    story = read_unit(unit, source)
    articles = [article for article in story["articles"] if section is None or article["section"] == section]
    if not articles:
        raise ValueError("指定篇章没有机位")
    label = f"第 {unit} 单元" + (f" Text {section[-1].upper()}" if section else "")
    expected = [f'Saved/QA/scenes/{scene["id"]}/{shot["name"]}.png'
                for article in articles for scene in article["scenes"]
                for shot in scene["shots"]]
    shots = [item for scene in status["scenes"] for item in scene["captures"]]
    digest = hashlib.sha256(json.dumps(story, sort_keys=True).encode()).hexdigest()
    if status["scene_source_sha256"] != digest or [item["path"] for item in shots] != expected:
        raise ValueError("报告与所选范围的全部机位不一致，无法生成验收包")
    run_id = status["run_id"]
    if not run_id.isascii() or not run_id.isdigit():
        raise ValueError("无效拍摄批次号")
    if any(item["run_id"] != run_id or item["resolution"] != [2560, 1440] for item in shots):
        raise ValueError("截图批次或分辨率不一致")

    parent = qa / "image-review"
    parent.mkdir(parents=True, exist_ok=True)
    suffix = f"-{section[-1]}" if section else ""
    output = parent / f"unit{unit:02d}{suffix}-{run_id}"
    if output.exists():
        raise FileExistsError(output)
    with TemporaryDirectory(prefix=".review-", dir=parent) as temp:
        draft = Path(temp)
        pages = make_grids(report, draft, unit=unit)
        names = []
        for index, item in enumerate(shots, 1):
            path = Path(item["path"])
            name = f"{index:02d}-{path.parent.name}-{path.name}"
            copy2(ROOT / path, draft / name)
            names.append(name)
        for path in comparisons:
            path = Path(path)
            if path.suffix.lower() not in (".jpg", ".jpeg", ".png") or (draft / path.name).exists():
                raise ValueError(f"对照图格式无效或文件名重复：{path}")
            copy2(path, draft / path.name)
        copy2(report, draft / "验收数据.json")
        groups = []
        for i, page in enumerate(pages):
            first = i * 9
            selected = names[first:first + 9]
            links = "".join(f'<li><a href="{escape(name)}">{escape(name)}</a></li>' for name in selected)
            groups.append(f'<section><h2>第 {i + 1} 页 · {first + 1:02d}–{first + len(selected):02d}</h2>'
                          f'<a href="{page.name}"><img src="{page.name}" alt="第 {i + 1} 页九宫格"></a>'
                          f'<details><summary>查看本页 2K 原图</summary><ol start="{first + 1}">{links}</ol></details></section>')
        failed = sum(scene["quality"] == "FAIL" for scene in status["scenes"])
        comp_links = "".join(f'<li><a href="{escape(Path(p).name)}">{escape(Path(p).stem)}</a></li>' for p in comparisons)
        (draft / "index.html").write_text(
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            f'<title>{label}图片验收</title>'
            '<style>body{margin:28px auto;padding:0 16px;max-width:1120px;font:16px system-ui}'
            'img{width:100%;height:auto}section{margin-block:32px}details{margin-top:12px}</style>'
            f'<h1>{label}图片验收</h1><p>{len(shots)} 张 2560×1440 原图，{len(pages)} 页九宫格。</p>'
            f'<p>像素失败 {status["capture_failures"]} 张，美术未通过 {failed} 个场景。</p>'
            f'<p><a href="验收数据.json">查看验收数据</a></p>'
            + (f'<h2>前后对照</h2><ul>{comp_links}</ul>' if comp_links else "")
            + "".join(groups) + "</html>",
            encoding="utf-8",
        )
        draft.rename(output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--unit", type=int, default=1)
    parser.add_argument("--source")
    parser.add_argument("--section", choices=("section_a", "section_b", "section_c"))
    parser.add_argument("--comparison", type=Path, action="append", default=[])
    args = parser.parse_args()
    print(package_images(args.unit, args.source, args.comparison, section=args.section))
