# ai：AI 账单

`tokens.json` 由 `scripts/tokens.py` 读取本机 Claude Code 的对话记录（`~/.claude/projects/**/*.jsonl`）生成，只含汇总数字，不含任何对话内容。对话记录只在作者本机，所以由本机每天跑一次 `scripts/sync.sh`（launchd），有变化就提交推送。

- 每条回复都记着用量（输入、输出、缓存写入、缓存读取）；同一条回复流式写入时会记多行，按 message.id + requestId 去重。
- “折合 API 费用”按 Anthropic 官方 API 价目折算。实际用的是 Max 订阅，不按这个付费。

主要字段：`total`（总费用、Tokens、有用量的天数、会话数、回复数、最忙的一天）、`months`（按月）、`models`（按模型）、`daily`（每天的费用和前几个模型）。
