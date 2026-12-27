# blog-data

[are.ink](https://are.ink/) 用到的数据。页面在博客主题里做，本仓库只放数据和生成数据的脚本。

线上地址：`https://are.ink/blog-data/<路径>`（GitHub Pages，和博客同域名），例如 `https://are.ink/blog-data/shelf/data.json`。

| 目录 | 内容 | 用在 | 怎么更新 |
|---|---|---|---|
| [`shelf/`](shelf/) | 豆瓣书影记录与封面 | [书影](https://are.ink/shelf/) | GitHub Actions 每天 03:17（北京时间） |
| [`github/`](github/) | GitHub 贡献、语言、提交时间、Star 等汇总 | [关于 · GitHub、项目](https://are.ink/about/) | GitHub Actions 每天 03:47 |
| [`ai/`](ai/) | Claude Code 与 Codex 用量汇总（AI 账单） | [关于 · AI 账单](https://are.ink/about/) | 作者本机每天一次（对话记录只在本机） |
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

## 同步与备份

GitHub main 保留历史版本。由 GitHub 定时生成的书影、GitHub 统计和本机生成的 AI 账单、足迹都进入同一条同步流程。独立的数据镜像只接收公开汇总和清单引用的封面。评论备份、原始足迹和对话记录不参与分发。

本机开启 `git config --local blogdata.syncTrips true` 后，成功生成足迹时会同步提交地图及汇总。仅本地预览时，在 CSV 文件名后加 `--local-only`。AI 账单继续由本机每天运行。备份工具检查目标、分支与暂存区，只提交指定文件。遇到分叉或未推送提交会停下，保留本地数据供检查。

镜像由发布机定时检查 main，按公开文件校验清单跳过重复上传。可用 `python3 scripts/export_public.py . <仓库外的新目录>` 复核导出，再运行 `python3 scripts/check_mirror.py <导出目录> <镜像地址>` 对照线上文件。已安装同步任务的 Mac 可设置 `git config --local blogdata.mirror true`，让本机提交后立即唤醒任务。
