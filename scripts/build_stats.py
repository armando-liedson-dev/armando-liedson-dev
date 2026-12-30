#!/usr/bin/env python3
"""Writes activity-{light,dark}.svg from real GitHub data. Standard library only.
In Actions: GITHUB_TOKEN set -> GraphQL. Without a token: reads the public contributions page."""
import datetime as dt, html, json, os, re, sys, urllib.request
from pathlib import Path
USER = os.environ.get('PROFILE_USER', 'armando-liedson-dev')
OUT = Path(__file__).resolve().parent.parent / 'assets/generated'

def get(url, data=None, headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, data, {'User-Agent': 'profile-stats', **(headers or {})}), timeout=30).read().decode()

def calendar():
    token = os.environ.get('GITHUB_TOKEN')
    if token:
        q = 'query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{weeks{contributionDays{date contributionCount contributionLevel}}}}}}'
        r = json.loads(get('https://api.github.com/graphql', json.dumps({'query': q, 'variables': {'u': USER}}).encode(), {'Authorization': f'bearer {token}'}))
        if r.get('errors'): sys.exit(f"GraphQL error: {r['errors'][0]['message']}")
        weeks = r['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
        return {d['date']: d['contributionCount'] for w in weeks for d in w['contributionDays']}
    page = get(f'https://github.com/users/{USER}/contributions')
    ids = {i: d for d, i in re.findall(r'data-date="([\d-]+)"[^>]*?id="([^"]+)"', page)}
    days = {}
    for i, text in re.findall(r'<tool-tip[^>]*?for="([^"]+)"[^>]*>([^<]+)</tool-tip>', page):
        if i in ids:
            n = text.split()[0].replace(',', '')
            days[ids[i]] = 0 if n == 'No' else int(n)
    return days

def repo_count():
    token = os.environ.get('GITHUB_TOKEN')
    if os.environ.get('PUBLIC_REPOS'): return int(os.environ['PUBLIC_REPOS'])
    return json.loads(get(f'https://api.github.com/users/{USER}', headers={'Authorization': f'bearer {token}'} if token else None))['public_repos']

def main():
    days = calendar()
    if len(days) < 300: sys.exit('Contribution data incomplete; keeping the previous files.')
    seq = [days[d] for d in sorted(days)]
    best = run = 0
    for n in seq:
        run = run + 1 if n else 0
        best = max(best, run)
    weeks = [sum(seq[i:i + 7]) for i in range(0, len(seq), 7)]
    stats = [(sum(seq), 'contributions'), (sum(1 for n in seq if n), 'active days'), (repo_count(), 'public repositories'), (best, 'longest streak, days')]
    last = max(days); OUT.mkdir(parents=True, exist_ok=True)
    for mode, ink, mute in (('light', '#101416', '#62665f'), ('dark', '#F6F5EE', '#a5a69f')):
        s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 300" width="840" height="300" role="img" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif">',
             f'<title>{html.escape(USER)}: ' + ', '.join(f'{v} {k}' for v, k in stats) + f' (past year, to {last})</title>']
        for i, (v, k) in enumerate(stats):
            x = 12 + i * 210
            s.append(f'<text x="{x}" y="56" font-size="44" fill="{ink}">{v}</text><text x="{x}" y="86" font-size="17" fill="{mute}">{k}</text>')
        top = max(weeks) or 1; step = 816 / len(weeks)
        for i, n in enumerate(weeks):
            h = max(2, 130 * n / top)
            s.append(f'<rect x="{12 + i * step:.1f}" y="{250 - h:.1f}" width="{step - 4:.1f}" height="{h:.1f}" fill="{ink if n else mute}"/>')
        s.append(f'<text x="12" y="282" font-size="14" fill="{mute}">Weekly contributions, past year</text><text x="828" y="282" text-anchor="end" font-size="14" fill="{mute}">Snapshot: {last}</text></svg>')
        (OUT / f'activity-{mode}.svg').write_text(''.join(s))
    print(dict((k, v) for v, k in stats), 'through', last)

if __name__ == '__main__': main()
