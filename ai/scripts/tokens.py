"""从本机 Claude Code 与 Codex 会话提取用量，只输出按日、月、模型汇总的数字。"""
import collections
import datetime as dt
import json
import os
from pathlib import Path
import re
import tempfile

TZ = dt.timezone(dt.timedelta(hours=8))
# 每百万 token 美元：输入、输出、缓存读取（缓存写入 = 输入 × 1.25（5 分钟）/ × 2（1 小时））
PRICE = {
    'claude-fable-5-2': (8, 40, .20), 'claude-fable-5-1': (10, 50, .25), 'claude-fable-5': (10, 50, 1),
    'claude-opus-5-5': (4, 20, .20), 'claude-opus-5': (5, 25, .5), 'claude-opus-4-8': (5, 25, .5), 'claude-opus-4-7': (5, 25, .5),
    'claude-opus-4-6': (5, 25, .5), 'claude-opus-4-5': (5, 25, .5), 'claude-opus-4-1': (15, 75, 1.5), 'claude-opus-4': (15, 75, 1.5),
    'claude-sonnet-5-5': (2, 10, .10), 'claude-sonnet-5': (2, 10, .2), 'claude-sonnet-4-6': (3, 15, .3), 'claude-sonnet-4-5': (3, 15, .3),
    'claude-sonnet-4': (3, 15, .3), 'claude-haiku-5-5': (.1, .5, .01), 'claude-haiku-4-5': (1, 5, .1),
}
NAME = {'fable': 'Fable', 'opus': 'Opus', 'sonnet': 'Sonnet', 'haiku': 'Haiku'}


def price(model):
    m = model.split('[')[0]
    m = re.sub(r"-[0-9]{8}$", "", m)
    return PRICE.get(m), m


def pretty(m):  # claude-opus-5-5 → Opus 5.5
    parts = m.removeprefix('claude-').split('-')
    return NAME.get(parts[0], parts[0]) + ' ' + '.'.join(parts[1:])


# OpenAI Standard 每百万 token 美元，输入、输出、缓存读取。
# https://developers.openai.com/api/docs/pricing
CODEX = {
    "gpt-6.3-astra": (8, 40, .4),
    "gpt-6.2-sol": (2, 10, .1),
    "gpt-5.6-sol": (5, 30, .5),
    "gpt-5.6-terra": (2, 12, .2),
    "gpt-5.5": (5, 30, .5),
}


def date_of(event):
    return dt.datetime.fromisoformat(event["timestamp"]).astimezone(TZ).date().isoformat()


def claude_records():
    seen = set()
    for path in (Path.home() / ".claude/projects").rglob("*.jsonl"):
        with path.open(errors="ignore") as stream:
            for line in stream:
                if '"usage"' not in line or '"assistant"' not in line:
                    continue
                try:
                    event = json.loads(line)
                except ValueError:
                    continue
                message = event.get("message") or {}
                usage = message.get("usage")
                model = message.get("model", "")
                if not usage or not model.startswith("claude-"):
                    continue
                key = (message.get("id"), event.get("requestId"))
                if key in seen:
                    continue
                seen.add(key)
                rates, name = price(model)
                if not rates:
                    name = "其他 Claude 模型"
                creation = usage.get("cache_creation") or {}
                short = creation.get("ephemeral_5m_input_tokens", usage.get("cache_creation_input_tokens", 0) if not creation else 0)
                long = creation.get("ephemeral_1h_input_tokens", 0)
                inp = usage.get("input_tokens", 0)
                out = usage.get("output_tokens", 0)
                cached = usage.get("cache_read_input_tokens", 0)
                cost = None
                if rates:
                    cost = (inp * rates[0] + out * rates[1] + cached * rates[2] +
                            (short * 1.25 + long * 2) * rates[0]) / 1e6
                yield date_of(event), event.get("sessionId"), name, inp + out + cached + short + long, out, cached, cost


def codex_cost(model, usage):
    inp = usage["input_tokens"]
    cached = usage.get("cached_input_tokens", 0)
    written = usage.get("cache_write_input_tokens", 0)
    if model not in CODEX or written or cached > inp:
        # 账单保留完整用量，未知计价规则时只汇总已知费用。
        return None
    input_price, output_price, cache_price = CODEX[model]
    if model.startswith("gpt-6.") and inp > 272000:
        input_price *= 2
        output_price *= 1.5
        cache_price *= 2
    return ((inp - cached) * input_price + cached * cache_price + usage["output_tokens"] * output_price) / 1e6


def codex_records():
    seen = set()
    for folder in ("sessions", "archived_sessions"):
        for path in (Path.home() / ".codex" / folder).rglob("*.jsonl"):
            session = path.stem
            model = ""
            with path.open(errors="ignore") as stream:
                for line in stream:
                    if not any(key in line for key in ('"token_count"', '"turn_context"', '"session_meta"')):
                        continue
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    payload = event.get("payload") or {}
                    if event.get("type") == "session_meta":
                        session = payload.get("id") or session
                    elif event.get("type") == "turn_context":
                        model = payload.get("model", "")
                    elif event.get("type") == "event_msg" and payload.get("type") == "token_count":
                        info = payload.get("info")
                        if not info:
                            continue
                        # 同一累计值会因额度刷新重复出现，归档和活动目录也可能短暂重叠。
                        key = (session, info["total_token_usage"]["total_tokens"])
                        if key in seen:
                            continue
                        seen.add(key)
                        usage = info["last_token_usage"]
                        # 缓存已计入输入，推理已计入输出。使用客户端记录的总量。
                        yield (date_of(event), session, model if model in CODEX else "其他模型",
                               usage["total_tokens"], usage["output_tokens"], usage.get("cached_input_tokens", 0),
                               codex_cost(model, usage))


def aggregate(records):
    daily = collections.defaultdict(collections.Counter)
    sessions = collections.defaultdict(set)
    model_day = collections.defaultdict(collections.Counter)
    models = collections.defaultdict(collections.Counter)
    for date, session, model, tokens, output, cached, cost in records:
        if not tokens:
            continue
        sessions[date].add(session)
        for bucket in (daily[date], models[model]):
            bucket.update(tokens=tokens, output=output, cache_read=cached, replies=1, cost=cost or 0)
            if cost is None:
                bucket["unpriced"] += tokens
        model_day[date][model] += cost or 0
    return daily, sessions, model_day, models


def label(model):
    return pretty(model) if model.startswith("claude-") else model


def summary(values):
    result = {**values, "cost": round(values["cost"], 2)}
    if "top_cost" in result:
        result["top_cost"] = round(result["top_cost"], 2)
    return result


def build():
    sources = {"Claude Code": aggregate(claude_records()), "Codex": aggregate(codex_records())}
    dates = sorted(set().union(*(source[0] for source in sources.values())))
    if not dates:
        raise ValueError("没有可统计的用量")
    months = collections.defaultdict(collections.Counter)
    total = collections.Counter()
    models = {}
    daily = []
    for date in dates:
        current = collections.Counter()
        by_model = {}
        split = {}
        for name, (days, sessions, costs, _) in sources.items():
            if date not in days:
                continue
            entry = days[date]
            current.update(entry)
            current["sessions"] += len(sessions[date])
            split[name] = {"tokens": entry["tokens"], "cost": round(entry["cost"], 2),
                           "unpriced": entry["unpriced"]}
            by_model.update({label(m): round(v, 2) for m, v in costs[date].items() if v >= .01})
        current["days"] = 1
        for group in (months[date[:7]], total):
            group.update(current)
            if "top_day" not in group or current["cost"] > group["top_cost"]:
                group["top_cost"] = current["cost"]
                group["top_day"] = date
        daily.append([date, round(current["cost"], 2), by_model, split])
    for _, _, _, entries in sources.values():
        models.update(entries)
    return {
        "updated": dt.datetime.now(TZ).date().isoformat(), "since": dates[0],
        "basis": "Anthropic API 与 OpenAI Standard API 价目折算",
        "total": summary(total),
        "months": [{"month": m, **summary(c)} for m, c in months.items()],
        "models": [{"model": label(m), "id": m, **summary(c)}
                   for m, c in sorted(models.items(), key=lambda pair: -pair[1]["cost"])],
        "daily": daily,
    }


if __name__ == "__main__":
    result = build()
    target = Path(__file__).resolve().parents[1] / "tokens.json"
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        output = Path(temp) / target.name
        output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
        os.replace(output, target)
    print(result["total"])
