"""GitHub 数据：python3 github/scripts/github.py → github/github.json（只存汇总数字，关于页直接读）
由本仓库的 GitHub Actions 每天跑一次（.github/workflows/github.yml），用 gh 命令行和任务自带的令牌，只读公开信息。
- 账号：注册时间、关注者
- 历年贡献：注册以来每年的贡献总数（GraphQL contributionsCollection）
- 近一年：贡献日历（热力图）、提交 / PR / Issue / Review 分项
- 语言：自己名下原创仓库 + Gridea Pro 组织仓库，按代码字节数
- 写代码的时间：最近 1000 次提交的作者时间（按提交里记录的时区），星期 × 小时
- 和 AI 合写：提交信息里带 Co-Authored-By: Claude / Codex 的提交数
- Gridea Pro 的 Star 增长：每天的累计数（在上次的曲线上增量更新，见下文）
- 各项目的 Star / Fork 数（关于页“项目”卡片用）"""
import json, os, sys, subprocess, time, collections, datetime as dt

HERE = os.path.dirname(os.path.abspath(__file__)); D = os.path.join(HERE, '..')
USER = 'Tespera'
AUTO = ['Tespera/tespera.github.io', 'Tespera/Assets', 'Tespera/shelf-data', 'Tespera/blog-data']   # 发布网站、传图片、同步书影数据的自动提交，不算写代码
NOT_AUTO = ' '.join('-repo:' + r for r in AUTO)
ORG_REPOS = ['Gridea-Pro/gridea-pro', 'Gridea-Pro/gridea-pro-themes', 'Gridea-Pro/theme-builder-skill']

def gh(*a, paginate=False):
    for attempt in range(4):   # search 接口每分钟限 30 次，撞到限流就等一分钟再试
        r = subprocess.run(['gh', 'api', *(['--paginate', '--slurp'] if paginate else []), *a], capture_output=True, text=True, timeout=120)
        if r.returncode == 0: break
        msg = (r.stdout + r.stderr).strip()[:300]
        print(f'gh api 失败（第 {attempt + 1} 次）：{a}\n{msg}', file=sys.stderr, flush=True)   # 走 stderr：工作流把 stdout 丢掉了
        if attempt == 3: r.check_returncode()
        time.sleep(65)
    out = r.stdout
    d = json.loads(out)
    return [x for page in d for x in page] if paginate else d
def gql(q): return gh('graphql', '-f', f'query={q}')['data']

user = gh(f'users/{USER}')
joined = dt.date.fromisoformat(user['created_at'][:10]); today = dt.date.today()

years = gql(f'{{user(login:"{USER}"){{contributionsCollection{{contributionYears}}}}}}')['user']['contributionsCollection']['contributionYears']
by_year = {}
for y in sorted(years):
    q = f'{{user(login:"{USER}"){{contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{contributionCalendar{{totalContributions}}}}}}}}'
    by_year[y] = gql(q)['user']['contributionsCollection']['contributionCalendar']['totalContributions']

c = gql(f'''{{user(login:"{USER}"){{
  contributionsCollection{{totalCommitContributions totalPullRequestContributions totalIssueContributions totalPullRequestReviewContributions totalRepositoriesWithContributedCommits
    contributionCalendar{{totalContributions weeks{{contributionDays{{date contributionCount}}}}}}}}
  pullRequests(states:MERGED){{totalCount}} repositoriesContributedTo(contributionTypes:[COMMIT,PULL_REQUEST]){{totalCount}} }}}}''')['user']
cc = c['contributionsCollection']; days = [d for w in cc['contributionCalendar']['weeks'] for d in w['contributionDays']]
streak = best = 0
for d in days:
    streak = streak + 1 if d['contributionCount'] else 0; best = max(best, streak)
cur = 0
for d in reversed(days):
    if d['contributionCount']: cur += 1
    elif d['date'] != today.isoformat(): break

repos = gh(f'users/{USER}/repos?per_page=100&type=owner', paginate=True)
own = [r for r in repos if not r['fork']]
langs = collections.Counter()
for full in [r['full_name'] for r in own] + ORG_REPOS:
    try:
        for k, v in gh(f'repos/{full}/languages').items(): langs[k] += v
    except subprocess.CalledProcessError: pass   # 个别仓库接口偶发失败，按字节的语言只作参考
org = {r: gh(f'repos/{r}') for r in ORG_REPOS}
stars_own = sum(r['stargazers_count'] for r in own); stars_org = sum(o['stargazers_count'] for o in org.values())
projects = {r['full_name']: [r['stargazers_count'], r['forks_count']] for r in [*own, *org.values()]}

commits = []
for page in range(1, 11):
    res = gh('-X', 'GET', 'search/commits', '-f', f'q=author:{USER} {NOT_AUTO}', '-f', 'sort=author-date', '-f', 'order=desc', '-f', 'per_page=100', '-f', f'page={page}')
    commits += res['items']
    if len(res['items']) < 100: break
punch = [[0] * 24 for _ in range(7)]
repo_lang = {r['full_name']: r['language'] for r in repos}
for full, o in org.items(): repo_lang[full] = o['language']
commit_langs = collections.Counter()
for it in commits:
    t = dt.datetime.fromisoformat(it['commit']['author']['date'].replace('Z', '+00:00'))
    if t.utcoffset() == dt.timedelta(0): t = t.astimezone(dt.timezone(dt.timedelta(hours=8)))  # 没记时区的按北京时间
    punch[t.weekday()][t.hour] += 1
    full = it['repository']['full_name']
    if full not in repo_lang: repo_lang[full] = gh(f'repos/{full}').get('language')
    if repo_lang[full]: commit_langs[repo_lang[full]] += 1
def count(q): return gh('-X', 'GET', 'search/commits', '-f', f'q={q}', '-f', 'per_page=1')['total_count']
ai = {'Claude': count(f'author:{USER} "Co-Authored-By: Claude" {NOT_AUTO}'), 'Codex': count(f'author:{USER} "Co-Authored-By: Codex" {NOT_AUTO}')}
total_commits = count(f'author:{USER} {NOT_AUTO}'); auto_commits = count(f'author:{USER}') - total_commits

# Gridea Pro 的 Star 曲线（每天的累计数）。每个 Star 的时间 Actions 自带的令牌读不到（REST、GraphQL 都返回 Resource not accessible by integration），
# 所以在上次的曲线上按天增量更新：今天的累计数取仓库当前的 Star 总数，和曲线末尾不同就记一个点。
# 曲线不存在时（首次）在本机用个人令牌逐个读 Star 时间重建：删掉 github.json 里的 gridea_stars 再运行。
OUT = os.path.join(D, 'github.json')
prev = json.load(open(OUT, encoding='utf-8')).get('gridea_stars') if os.path.exists(OUT) else None
if prev:
    curve = [p for p in prev if p[0] < today.isoformat()]
    now = org['Gridea-Pro/gridea-pro']['stargazers_count']
    if not curve or curve[-1][1] != now: curve.append([today.isoformat(), now])
else:
    stars = gh('repos/Gridea-Pro/gridea-pro/stargazers?per_page=100', '-H', 'Accept: application/vnd.github.star+json', paginate=True)
    star_days = collections.Counter(x['starred_at'][:10] for x in stars)
    run, curve = 0, []
    for d in sorted(star_days):
        run += star_days[d]; curve.append([d, run])

out = {
    'updated': today.isoformat(), 'login': USER, 'joined': joined.isoformat(), 'followers': user['followers'],
    'repos': len(own), 'stars': stars_own + stars_org, 'by_year': by_year,
    'year': {'total': cc['contributionCalendar']['totalContributions'], 'commits': cc['totalCommitContributions'], 'prs': cc['totalPullRequestContributions'],
             'issues': cc['totalIssueContributions'], 'reviews': cc['totalPullRequestReviewContributions'], 'repos': cc['totalRepositoriesWithContributedCommits'],
             'active': sum(1 for d in days if d['contributionCount']), 'best_streak': best, 'current_streak': cur},
    'merged_prs': c['pullRequests']['totalCount'], 'contributed_to': c['repositoriesContributedTo']['totalCount'],
    'calendar': [[d['date'], d['contributionCount']] for d in days],
    'languages': [[k, v] for k, v in langs.most_common()], 'commit_langs': commit_langs.most_common(),
    'punch': punch, 'punch_sample': len(commits), 'commits_total': total_commits, 'auto_commits': auto_commits, 'ai_commits': ai,
    'gridea_stars': curve, 'projects': projects,
}
json.dump(out, open(OUT, 'w'), ensure_ascii=False, separators=(',', ':'))
print({k: v for k, v in out.items() if k not in ('calendar', 'punch', 'gridea_stars', 'languages')})
print(out['commit_langs'][:8], len(curve))
