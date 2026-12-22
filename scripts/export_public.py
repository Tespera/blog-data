"""从 blog-data 检出目录导出博客需要的公开数据，只写新建目录。"""

import argparse
import hashlib
import xml.etree.ElementTree as ET
import json
from pathlib import Path
import shutil
import tempfile


def export(source: Path, target: Path) -> None:
    source = source.resolve(strict=True)
    target = target.resolve()
    if target.exists() or target.is_relative_to(source):
        raise ValueError("请使用数据仓库以外的新目录")
    files = {"shelf/data.json", "github/github.json", "trips/trips.json", "ai/tokens.json", "trips/map.svg"}
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        stage = Path(tmp) / "blog-data"

        def copy(name: str) -> Path:
            src = source / name
            if src.resolve(strict=True) != src or not src.is_file():
                raise ValueError(f"文件缺失或指向链接 {name}")
            dest = stage / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(src, dest)
            return dest

        for name in sorted(files):
            path = copy(name)
            if path.suffix == ".json":
                json.loads(path.read_bytes())
        items = json.loads((stage / "shelf/data.json").read_bytes())["items"]
        for item in items:
            cover = item.get("cover")
            if not cover:
                continue
            path = Path(cover)
            if path.parent != Path("covers") or path.suffix not in {".webp", ".jpg", ".jpeg", ".png"}:
                raise ValueError(f"封面路径不合法 {cover}")
            name = "shelf/" + str(path)
            if name not in files:
                copy(name)
                files.add(name)
        size = sum((stage / name).stat().st_size for name in files)
        if not items or not any(item.get("cover") for item in items):
            raise ValueError("书影清单没有封面，停止发布")
        svg = ET.parse(stage / "trips/map.svg").getroot()
        if svg.tag.split("}")[-1] != "svg":
            raise ValueError("足迹地图格式错误")
        for node in svg.iter():
            if node.tag.split("}")[-1].lower() in {"script", "foreignobject", "image", "iframe", "a"}:
                raise ValueError("足迹地图含非绘图内容")
            if any(k.lower().startswith("on") or k.endswith("href") for k in node.attrib):
                raise ValueError("足迹地图含外部引用或事件")
        hashes = {name: hashlib.sha256((stage / name).read_bytes()).hexdigest() for name in sorted(files)}
        (stage / "manifest.json").write_text(json.dumps(hashes, sort_keys=True))
        (stage / "index.html").write_text('<!doctype html><meta charset="utf-8"><meta name="robots" content="noindex"><title>述尔</title><a href="https://are.ink/">述尔</a>')
        config = {"headers": [{"source": "/*", "headers": [
            {"key": "Access-Control-Allow-Origin", "value": "*"},
            {"key": "X-Content-Type-Options", "value": "nosniff"},
            {"key": "X-Robots-Tag", "value": "noindex"},
            {"key": "Cache-Control", "value": "public, max-age=300"}
        ]}]}
        (stage / "edgeone.json").write_text(json.dumps(config))
        stage.rename(target)
        print(f"导出 {len(files)} 个公开文件，共 {size} 字节")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", type=Path)
    args = parser.parse_args()
    export(args.source, args.target)
