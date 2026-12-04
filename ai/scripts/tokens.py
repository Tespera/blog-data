"""AI 账单：python3 ai/scripts/tokens.py → ai/tokens.json（只含汇总数字）
数据源：~/.claude/projects/**/*.jsonl —— Claude Code 每条回复都记着用量（输入、输出、缓存写入 5 分钟 / 1 小时、缓存读取）。
为什么不用 ~/.claude/stats-cache.json：它只在运行 /stats 时才更新（会停在某一天），每天只有“总 token 数”、
不分输入 / 输出 / 缓存，算不出费用（缓存读取比输入便宜 10–40 倍，混在一起会差出数量级）。
费用按 Anthropic 官方 API 价目折算（订阅制实际不按这个付费，页面上写“折合 API 价”）。
同一条回复在流式写入时会记多行，按 message.id + requestId 去重（和 ccusage 一致）。
对话记录只在本机，所以由本机 launchd 每天跑 ai/bin/AI Bill Sync：生成后推到本仓库，关于页读取。"""
import json, glob, os, collections, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..')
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
    while m and m not in PRICE: m = m.rsplit('-', 1)[0] if '-' in m else ''   # 去掉日期后缀
    return PRICE.get(m), m
def pretty(m):  # claude-opus-5-5 → Opus 5.5
    p = m.replace('claude-', '').split('-'); return NAME.get(p[0], p[0]) + ' ' + '.'.join(p[1:])

seen = set(); unknown = collections.Counter()
day = collections.defaultdict(lambda: collections.Counter())          # 日期 → 指标
model_day = collections.defaultdict(lambda: collections.Counter())    # 日期 → 模型 → 费用
model_tot = collections.defaultdict(lambda: collections.Counter())
sessions_day = collections.defaultdict(set)
for f in glob.glob(os.path.expanduser('~/.claude/projects/**/*.jsonl'), recursive=True):
    with open(f, errors='ignore') as fh:
        for line in fh:
            if '"usage"' not in line or '"assistant"' not in line: continue
            try: d = json.loads(line)
            except ValueError: continue
            msg = d.get('message') or {}; u = msg.get('usage'); model = msg.get('model', '')
            if not u or not model or model.startswith('<'): continue
            key = (msg.get('id'), d.get('requestId'))
            if key in seen: continue
            seen.add(key)
            p, m = price(model)
            if not p: unknown[model] += 1; continue
            cc = u.get('cache_creation') or {}
            w5 = cc.get('ephemeral_5m_input_tokens', u.get('cache_creation_input_tokens', 0) if not cc else 0); w1 = cc.get('ephemeral_1h_input_tokens', 0)
            inp, out, rd = u.get('input_tokens', 0), u.get('output_tokens', 0), u.get('cache_read_input_tokens', 0)
            cost = (inp * p[0] + out * p[1] + rd * p[2] + w5 * p[0] * 1.25 + w1 * p[0] * 2) / 1e6
            t = dt.datetime.fromisoformat(d['timestamp'].replace('Z', '+00:00')).astimezone(TZ); k = t.date().isoformat()
            c = day[k]; c['input'] += inp; c['output'] += out; c['cache_read'] += rd; c['cache_write'] += w5 + w1; c['cost'] += cost; c['replies'] += 1
            model_day[k][m] += cost; sessions_day[k].add(d.get('sessionId'))
            mt = model_tot[m]; mt['cost'] += cost; mt['tokens'] += inp + out + rd + w5 + w1

def tok(c): return c['input'] + c['output'] + c['cache_read'] + c['cache_write']
months = collections.OrderedDict()
for k in sorted(day):
    mo = months.setdefault(k[:7], collections.Counter()); c = day[k]
    for x in ('input', 'output', 'cache_read', 'cache_write', 'cost', 'replies'): mo[x] += c[x]
    mo['days'] += 1; mo['sessions'] += len(sessions_day[k])
    if c['cost'] > mo['top_cost']: mo['top_cost'] = c['cost']; mo['top_day'] = k
total = collections.Counter()
for mo in months.values():
    for x in ('input', 'output', 'cache_read', 'cache_write', 'cost', 'replies', 'days', 'sessions'): total[x] += mo[x]
top = max(day, key=lambda k: day[k]['cost'])
out = {
    'updated': dt.date.today().isoformat(), 'since': min(day), 'basis': 'Anthropic API 官方价目折算',
    'total': {'cost': round(total['cost'], 2), 'tokens': tok(total), 'output': total['output'], 'cache_read': total['cache_read'],
              'days': total['days'], 'sessions': total['sessions'], 'replies': total['replies'], 'top_day': top, 'top_cost': round(day[top]['cost'], 2)},
    'months': [{'month': m, 'cost': round(c['cost'], 2), 'tokens': tok(c), 'output': c['output'], 'days': c['days'], 'sessions': c['sessions'],
                'top_day': c['top_day'], 'top_cost': round(c['top_cost'], 2)} for m, c in months.items()],
    'models': [{'model': pretty(m), 'id': m, 'cost': round(c['cost'], 2), 'tokens': c['tokens']} for m, c in sorted(model_tot.items(), key=lambda x: -x[1]['cost'])],
    'daily': [[k, round(day[k]['cost'], 2), {pretty(m): round(v, 2) for m, v in model_day[k].items() if v >= .01}] for k in sorted(day)],
}
json.dump(out, open(os.path.join(D, 'tokens.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
print(out['total']); print([(m['month'], m['cost']) for m in out['months']]); print([(m['model'], m['cost']) for m in out['models']]); print('unknown', unknown.most_common(5))
