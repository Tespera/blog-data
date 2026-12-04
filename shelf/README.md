# shelf：书影

每天从[豆瓣主页](https://www.douban.com/people/162368243/)同步一次（`.github/workflows/shelf.yml`）。只收录豆瓣上**非私密**的标记：某条改为私密后，下次同步会从数据中移除。

| 文件 | 内容 |
|---|---|
| `data.json` | 看过、在看；读过、在读、想读，按标记日期倒序 |
| `covers/` | 封面（原尺寸 webp） |
| `scripts/fetch.py` | 抓取脚本 |
| `heartbeat.json` | 每月更新一次，保证仓库长期有提交、定时任务不被停用 |

线上地址：`https://are.ink/blog-data/shelf/data.json`，封面为 `https://are.ink/blog-data/shelf/<cover>`。页面在 [are.ink/shelf](https://are.ink/shelf/)。2026-12 之前在单独的仓库 `Tespera/shelf-data`。

## data.json 字段

`items[]`：`id`、`source`（douban）、`kind`（movie / tv / book）、`status`（done 看过读过 / doing 在看在读 / wish 想读）、`title`、`year`、`meta`（地区、类型、主创的一行摘要）、`genres`、`marked_at`、`my_rating`（1–5，0 为未评分）、`my_comment`、`my_tags`、`douban_rating`、`url`、`cover`、`cover_w`、`cover_h`；书另有 `spine`、`ink`（书脊底色与字色，从封面取色）。

书还有按真实尺寸摆书架用的出版信息（缺失时页面用常见值代替）：`isbn`；`pages`（每册页数的数组，多册书如“3册(412;420;419页)”有几册就几项）；`height_cm`（高度）；`binding`（精装 / 平装）。书号、页数、装帧来自豆瓣；高度和分册页数来自[国家图书馆书目](http://opac.nlc.cn/)，以它为准。国家图书馆的检索服务经常断开连接，查不到的书每次同步补查一次（每次最多 10 本），查到后不再请求。

## 手动同步

```bash
uv run shelf/scripts/fetch.py                  # 本地（在仓库根目录）
gh workflow run shelf.yml -f probe=true        # Actions，顺带试下载一张封面
```
