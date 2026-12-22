"""将线上摘要和公开数据逐字节核对。封面抽检一张，其余封面校验清单。"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import subprocess
import sys


def read(base, name):
    return subprocess.check_output([
        "curl", "-fsS", "--compressed", "--retry", "2", "--max-time", "22",
        base.rstrip("/") + "/" + name,
    ])


def verify(folder, url):
    path = Path(folder)
    expected = json.loads((path / "manifest.json").read_bytes())
    if json.loads(read(url, "manifest.json")) != expected:
        raise ValueError("线上版本与本次导出不一致")
    sample = next(name for name in expected if name.startswith("shelf/covers/"))
    names = [name for name in expected if not name.startswith("shelf/covers/")] + [sample]

    def check(name):
        if hashlib.sha256(read(url, name)).hexdigest() != expected[name]:
            raise ValueError("内容不一致 " + name)
        print("已核对", name)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(check, names))


if __name__ == "__main__":
    verify(*sys.argv[1:])
