# github：GitHub 数据

`github.json` 由 `scripts/github.py` 生成，GitHub Actions 每天跑一次（`.github/workflows/github.yml`），用任务自带的令牌，只读公开信息。

主要字段：`stars`（名下原创仓库 + Gridea Pro 组织仓库的 Star 总数）、`by_year`（历年贡献）、`year`（近一年贡献、分项、活跃天数、最长连续）、`calendar`（近一年每天的贡献数）、`languages` / `commit_langs`（按代码字节 / 按提交数的语言）、`punch`（最近 1000 次提交的星期 × 小时分布）、`ai_commits`（提交信息里带 `Co-Authored-By: Claude` / `Codex` 的提交数）、`gridea_stars`（Gridea Pro 的 Star 累计曲线）、`projects`（各仓库的 Star、Fork 数）。

统计提交时排除发布网站、上传图片、同步数据这几个只有自动提交的仓库。
