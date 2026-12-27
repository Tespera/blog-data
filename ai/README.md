# ai：AI 账单

`tokens.json` 由 `scripts/tokens.py` 读取本机 Claude Code 与 Codex 的用量记录生成，只含汇总数字，不含任何对话内容。对话记录只在作者本机，所以由本机每天跑一次 `bin/AI Bill Sync`（launchd，标签 `com.eric.blog-data-ai`，每天 23:50），有变化就提交推送。文件名就是系统“登录项与扩展”里显示的名字，所以起了可读的名字。手动同步：`"ai/bin/AI Bill Sync"`。

- Claude Code 每条回复都记着用量（输入、输出、缓存写入、缓存读取）；同一条回复流式写入时会记多行，按 message.id + requestId 去重。
- Claude Code 按 Anthropic 官方 API 价目折算。Codex 按 OpenAI Standard API 价目折算。订阅实际扣费以订阅账单为准。

主要字段：`total`（总费用、Tokens、有用量的天数、会话数、回复数、最忙的一天）、`months`（按月）、`models`（按模型）、`daily`（每天的费用和前几个模型）。


Claude Code 保留原有 Claude 模型口径。Codex 读取 `~/.codex/sessions` 和 `~/.codex/archived_sessions` 下的 JSONL，按会话与累计用量去重，只汇总每次新增用量。缓存读取已包含在输入中，推理包含在输出中。新模型或未知缓存写入价格保留用量，单列未计价部分。日期按 UTC+8 归属。

`daily` 的前三列沿用原格式，第四列按工具列出当日 Tokens、折合费用和未计价 Tokens。首页显示截至昨天的 7 个完整自然日，旧版数据只展示有记录的折合费用。
