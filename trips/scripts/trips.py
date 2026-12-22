"""足迹：python3 trips/scripts/trips.py <足迹 App 导出的 CSV>（仅在本机启用自动备份时同步公开的两个文件）
1. 每个定位点按市级行政区边界（DataV，首次运行自动下载到 ~/.cache/blog-data/geo/）归到城市；直辖市、香港、澳门各算一座。
2. 相邻两点在同一城市时，间隔（封顶 6 小时）计为停留；累计停留满 2 小时算“去过”，不满算“途经”（高铁、开车路过）。
3. 输出 trips/trips.json —— 公开用的简略数据：只有城市名、去过几天、首次 / 最近年月、市政府所在地坐标；
   不含任何原始定位点、时刻和停留时长。
4. 输出 trips/map.svg —— 自绘中国地图 + 南海诸岛小图，画地面轨迹和城市点。
原始 CSV 含精确住址轨迹，只在本机处理，不进仓库。"""
import csv, json, os, sys, math, subprocess, collections, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..')
GEO = os.path.expanduser('~/.cache/blog-data/geo'); os.makedirs(GEO, exist_ok=True)
for name in ('100000_full.json', '100000_full_city.json'):
    if not os.path.exists(f'{GEO}/{name}'):
        subprocess.run(['curl', '-sSfL', '-o', f'{GEO}/{name}', f'https://geo.datav.aliyun.com/areas_v3/bound/{name}'], check=True)
TZ = dt.timezone(dt.timedelta(hours=8))
STAY_H = 2
MUNI = {110000, 120000, 310000, 500000}
SAR = {810000: '香港', 820000: '澳门'}

prov_geo = json.load(open(f'{GEO}/100000_full.json'))['features']
city_geo = json.load(open(f'{GEO}/100000_full_city.json'))['features']
prov = {f['properties']['adcode']: f['properties']['name'] for f in prov_geo}
def short(n):
    if n.startswith('内蒙古'): return '内蒙古'
    for s in ('特别行政区', '维吾尔自治区', '壮族自治区', '回族自治区', '自治区', '省', '市'): n = n.replace(s, '')
    return n
def city_short(n):
    for s in ('藏族羌族自治州', '藏族自治州', '傣族自治州', '回族自治州', '自治州', '地区', '市'):
        if n.endswith(s): return n[:-len(s)]
    return n

def rings(g):
    if not g: return []
    return g['coordinates'] if g['type'] == 'MultiPolygon' else [g['coordinates']]

# 城市 = 地级行政区；直辖市、港澳整体算一座
units = {}
for f in city_geo:
    p = f['properties']; pa = p['parent']['adcode'] if p.get('parent') else None
    if pa in MUNI or pa in SAR:
        code = pa; name = SAR.get(pa) or prov[pa]
        center = next(x['properties']['center'] for x in prov_geo if x['properties']['adcode'] == pa)
    else:
        code = p['adcode']; name = p['name']; center = p.get('center') or p.get('centroid')
    u = units.setdefault(code, {'name': name, 'province': short(prov.get(pa, name)), 'polys': [], 'center': center})
    u['polys'] += rings(f['geometry'])

idx = [(min(c[0] for c in poly[0]), max(c[0] for c in poly[0]), min(c[1] for c in poly[0]), max(c[1] for c in poly[0]), poly[0], code)
       for code, u in units.items() for poly in u['polys']]
def pip(x, y, ring):
    ins = False; j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i]; xj, yj = ring[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi: ins = not ins
        j = i
    return ins
cache = {}
def where(x, y):
    k = (round(x, 2), round(y, 2))
    if k not in cache: cache[k] = next((c for a, b, c0, d, r, c in idx if a <= x <= b and c0 <= y <= d and pip(x, y, r)), None)
    return cache[k]

raw = sorted((int(r['dataTime']), float(r['longitude']), float(r['latitude'])) for r in csv.DictReader(open(sys.argv[1])))
raw = [(t, x, y, where(x, y)) for t, x, y in raw]
pts = [(t, c) for t, x, y, c in raw]
dwell = collections.Counter(); days = collections.defaultdict(set); first, last = {}, {}
for (t0, c0), (t1, c1) in zip(pts, pts[1:]):
    if c0 and c0 == c1: dwell[c0] += min(t1 - t0, 6 * 3600)
for t, c in pts:
    if not c: continue
    days[c].add(dt.datetime.fromtimestamp(t, TZ).date()); first.setdefault(c, t); last[c] = t
ym = lambda t: dt.datetime.fromtimestamp(t, TZ).strftime('%Y-%m')
cities = [{'name': city_short(units[c]['name']), 'full': units[c]['name'], 'province': units[c]['province'], 'adcode': c,
           'kind': 'stay' if dwell[c] >= STAY_H * 3600 else 'pass', 'days': len(days[c]), 'first': ym(first[c]), 'last': ym(last[c]),
           'center': units[c]['center']} for c in days]
cities.sort(key=lambda c: (c['kind'] != 'stay', -dwell[c['adcode']]))
stay = [c for c in cities if c['kind'] == 'stay']
data = {'updated': dt.date.today().isoformat(), 'since': ym(pts[0][0])[:4], 'home': '深圳',
        'summary': {'cities': len(stay), 'passed': len(cities) - len(stay), 'provinces': len({c['province'] for c in stay}),
                    'days_away': len({d for c in stay if c['name'] != '深圳' for d in days[c['adcode']]})},
        'cities': cities}
json.dump(data, open(os.path.join(D, 'trips.json'), 'w'), ensure_ascii=False, separators=(',', ':'))

# ── 地图 ──
K = math.cos(math.radians(36))
def rdp(pts, eps):
    if len(pts) < 3: return pts
    (x1, y1), (x2, y2) = pts[0], pts[-1]; dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1e-12
    i, dmax = 0, 0
    for k in range(1, len(pts) - 1):
        d = abs(dy * pts[k][0] - dx * pts[k][1] + x2 * y1 - y2 * x1) / L
        if d > dmax: i, dmax = k, d
    if dmax <= eps: return [pts[0], pts[-1]]
    return rdp(pts[:i + 1], eps)[:-1] + rdp(pts[i:], eps)

MAIN = (73, 135.5, 17.5, 54)          # 本土范围（经度、纬度）
S = 10                                 # 1 度纬度 = 10 个单位
def P(lng, lat, box=MAIN, s=S, ox=0, oy=0): return ((lng - box[0]) * K * s + ox, (box[3] - lat) * s + oy)
W = (MAIN[1] - MAIN[0]) * K * S; H = (MAIN[3] - MAIN[2]) * S
INSET = (106, 123, 3, 24.5); IS = 4.4  # 南海诸岛小图，放右下角
IW, IH = (INSET[1] - INSET[0]) * K * IS, (INSET[3] - INSET[2]) * IS
IX, IY = W - IW - 1, H - IH - 1

def path(polys, eps, box=MAIN, s=S, ox=0, oy=0, clip=None, closed=True, minspan=0):
    out = []
    for poly in polys:
        ring = poly[0]
        if minspan and max(max(x for x, _ in ring) - min(x for x, _ in ring), max(y for _, y in ring) - min(y for _, y in ring)) < minspan: continue  # 小岛不画
        if clip and not any(clip[0] <= x <= clip[1] and clip[2] <= y <= clip[3] for x, y in ring): continue
        h = len(ring) // 2; r = rdp(ring[:h + 1], eps)[:-1] + rdp(ring[h:], eps)  # 首尾重合的闭环要拆两半，否则整圈被简化掉
        if closed and len(r) < 4: continue
        out.append('M' + 'L'.join('%.1f %.1f' % P(x, y, box, s, ox, oy) for x, y in r) + ('Z' if closed else ''))
    return ''.join(out)

provinces = [f for f in prov_geo if f['properties']['adcode'] != '100000_JD']
prov_main = ''.join(path(rings(f['geometry']), .05, clip=MAIN, minspan=.25) for f in provinces)
prov_inset = ''.join(path(rings(f['geometry']), .05, INSET, IS, IX, IY, clip=INSET) for f in provinces)
jd = next(f for f in prov_geo if f['properties']['adcode'] == '100000_JD')
jd_inset = path(rings(jd['geometry']), .02, INSET, IS, IX, IY)

labels, placed = [], []
for c in stay:
    x, y = P(*c['center'])
    if any(math.hypot(x - a, y - b) < 36 for a, b in placed): continue
    placed.append((x, y)); home = c['name'] == data['home']
    labels.append(f'<g class="tm-label{" tm-home" if home else ""}" transform="translate({x:.1f} {y:.1f})"><circle r="{2.4 if home else 1.6}"/>'
                  f'<text x="4" y="2.3">{c["name"]}</text></g>')
    if len(placed) >= 10: break
print('stay', len(stay), 'pass', len(cities) - len(stay), 'provinces', data['summary']['provinces'])

# ── 地面轨迹 + 城市点 ──
# 隐私：常住或常回的城市（累计 ≥ 30 天，即深圳、张掖）里的轨迹一律不画；其余轨迹坐标取到 0.01°（约 1 公里）再简化。
PRIVATE = {c['adcode'] for c in cities if c['days'] >= 30}
def km(a, b): return math.hypot((a[0] - b[0]) * 111 * math.cos(math.radians(a[1])), (a[1] - b[1]) * 111)
segs, cur = [], []
for (t0, x0, y0, c0), (t1, x1, y1, c1) in zip(raw, raw[1:]):
    d = km((x0, y0), (x1, y1))   # 地面交通：两点间平均时速 < 250 公里、间隔 < 300 公里；更快的是飞机，不画
    ok = c0 and c1 and c0 not in PRIVATE and c1 not in PRIVATE and d < 300 and (d < 2 or d / max(t1 - t0, 1) * 3600 < 250)
    if ok:
        if not cur: cur = [(x0, y0)]
        cur.append((x1, y1))
    elif cur: segs.append(cur); cur = []
if cur: segs.append(cur)
def track_path(eps=.015):
    out = []
    for sg in segs:
        r = rdp([(round(x, 2), round(y, 2)) for x, y in sg], eps)
        if len(r) < 2 or sum(km(a, b) for a, b in zip(r, r[1:])) < 3: continue   # 原地打转的不画
        out.append('M' + 'L'.join('%.1f %.1f' % P(x, y) for x, y in r))
    return ''.join(out)

def frame(inner, cls):
    CLIP = cls
    return (f'<svg class="tm-svg {cls}" viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="足迹地图">{inner}'
            f'<g class="tm-inset"><clipPath id="tmclip-{CLIP}"><rect x="{IX:.1f}" y="{IY:.1f}" width="{IW:.1f}" height="{IH:.1f}" rx="2"/></clipPath><rect class="tm-inset-bg" x="{IX:.1f}" y="{IY:.1f}" width="{IW:.1f}" height="{IH:.1f}" rx="2"/><g clip-path="url(#tmclip-{CLIP})"><path class="tm-prov" d="{prov_inset}"/>'
            f'<path class="tm-jd" d="{jd_inset}"/></g><text x="{IX + IW - 4:.1f}" y="{IY + IH - 5:.1f}" text-anchor="end">南海诸岛</text></g>'
            f'<g class="tm-labels">{"".join(labels)}</g></svg>')
def dots(cs, r_of, cls):
    out = []
    for c in cs:
        x, y = P(*c['center'])
        tip = f'{c["name"]}　{"去过" if c["kind"] == "stay" else "途经"}' + (f' {c["days"]} 天' if c['kind'] == 'stay' else '')
        out.append(f'<g class="tm-hit" data-tip="{tip}"><circle class="tm-hit__area" cx="{x:.1f}" cy="{y:.1f}" r="{max(r_of(c), 3.2):.1f}"/>'
                   f'<circle class="{cls}" cx="{x:.1f}" cy="{y:.1f}" r="{r_of(c):.2f}"/></g>')
    return ''.join(out)

tp = track_path()
route = frame(f'<path class="tm-prov" d="{prov_main}"/><path class="tm-glow" d="{tp}"/><path class="tm-route" d="{tp}"/>'
              + dots([c for c in cities if c['kind'] == 'pass'], lambda c: .9, 'tm-pin-pass') + dots(stay, lambda c: 1.3, 'tm-dot'), 'tm--route')
open(os.path.join(D, 'map.svg'), 'w').write(route)
print('segs', len(segs), 'map', round(len(route) / 1024), 'KB')

# 仅在拥有者明确启用的检出目录备份。CSV 始终留在本机。
if "--local-only" not in sys.argv and os.path.isdir(os.path.join(D, "..", ".git")):
    enabled = subprocess.check_output(["git", "-C", D, "config", "--local", "--default", "false", "--get", "blogdata.syncTrips"], text=True)
    if enabled.strip() == "true":
        subprocess.run([sys.executable, "-B", os.path.join(D, "..", "scripts", "publish_local.py"), "trips"], check=True)
