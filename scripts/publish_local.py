"""只提交本机生成的汇总文件，明确限制仓库、分支和备份范围。"""
import os
from pathlib import Path
import subprocess as sp
import sys
import tempfile

from export_public import export

ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "https://github.com/Tespera/blog-data.git"
FILES = {"ai": ["ai/tokens.json"], "trips": ["trips/trips.json", "trips/map.svg"]}


def git(*args):
    return sp.check_output(["git", *args], cwd=ROOT, text=True).strip()


def publish(kind):
    paths = FILES[kind]
    if git("remote", "get-url", "--push", "origin") != ORIGIN or git("branch", "--show-current") != "main":
        raise ValueError("发布目标不匹配")
    if git("diff", "--cached", "--name-only"):
        raise ValueError("已有暂存修改，暂停自动备份")
    git("fetch", "-q", "origin", "refs/heads/main:refs/remotes/origin/main")
    if git("rev-list", "origin/main..HEAD"):
        raise ValueError("已有未推送提交，暂停自动备份")
    git("merge", "--ff-only", "--quiet", "origin/main")
    if git("diff", "--name-only", "--", *paths):
        with tempfile.TemporaryDirectory() as tmp:
            export(ROOT, Path(tmp) / "validate")
        message = {"ai": "ai: 更新 AI 账单", "trips": "trips: 更新足迹汇总和地图"}[kind]
        git("commit", "-q", "-m", message, "--only", "--", *paths)
        print(git("log", "-1", "--oneline"))
        commit = git("rev-parse", "HEAD")
        if git("rev-list", "origin/main.." + commit) != commit or not set(
            git("diff", "--name-only", "origin/main", commit).splitlines()
        ) <= set(paths):
            raise ValueError("存在其他待推送修改")
        git("push", "origin", commit + ":refs/heads/main")
        print("公开数据已备份到 GitHub")
    else:
        print("GitHub 已是最新版本")
    if sys.platform == "darwin" and git("config", "--local", "--default", "false", "--get", "blogdata.mirror") == "true":
        sp.run(["launchctl", "kickstart", f"gui/{os.getuid()}/com.eric.are-ink-mirror"], check=True)


if __name__ == "__main__":
    publish(sys.argv[1])
