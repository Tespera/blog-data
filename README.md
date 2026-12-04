# blog-data

[are.ink](https://are.ink/) 用到的数据。页面在博客主题里做，本仓库只放数据和生成数据的脚本。

线上地址：`https://are.ink/blog-data/<路径>`（GitHub Pages，和博客同域名），例如 `https://are.ink/blog-data/shelf/data.json`。

| 目录 | 内容 | 用在 | 怎么更新 |
|---|---|---|---|
| [`shelf/`](shelf/) | 豆瓣书影记录与封面 | [书影](https://are.ink/shelf/) | GitHub Actions 每天 03:17（北京时间） |
| [`github/`](github/) | GitHub 贡献、语言、提交时间、Star 等汇总 | [关于 · GitHub、项目](https://are.ink/about/) | GitHub Actions 每天 03:47 |
| [`ai/`](ai/) | Claude Code 用量汇总（AI 账单） | [关于 · AI 账单](https://are.ink/about/) | 作者本机每天一次（对话记录只在本机） |
| [`trips/`](trips/) | 去过的城市与地面轨迹地图 | [关于 · 足迹](https://are.ink/about/) | 导出新的足迹记录时手动运行 |

所有文件都只含汇总后的数字，不含原始记录：AI 账单没有对话内容；足迹没有原始定位点和时刻，常住城市里的轨迹不画，其余轨迹坐标取到约 1 公里。

## 手动运行

```bash
uv run shelf/scripts/fetch.py                      # 书影
GH_TOKEN=$(gh auth token) python3 github/scripts/github.py
python3 ai/scripts/tokens.py                       # 只能在作者本机
python3 trips/scripts/trips.py <足迹 App 导出的 CSV>
gh workflow run shelf.yml                          # 让 Actions 立即同步一次
```
