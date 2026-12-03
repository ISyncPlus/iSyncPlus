#!/usr/bin/env python3
"""Generate self-hosted SVG cards from GitHub's contribution calendar and public repos."""
import argparse
import datetime as dt
import html
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DAY = dt.timedelta(days=1)
BG, BORDER, TEXT, MUTED, MINT, GOLD = '#101819', '#314143', '#eef4f1', '#a0b2b0', '#91c9ba', '#e8b86d'
COLORS = {'TypeScript':'#3178c6','JavaScript':'#f1e05a','HTML':'#e34c26','CSS':'#a78bfa','Python':'#478bc2','C#':'#78a965','Swift':'#f05138','Dart':'#00b4ab','Other':'#718481'}


def api(query, variables, token):
    payload = json.dumps({'query':query,'variables':variables}).encode()
    request = urllib.request.Request('https://api.github.com/graphql', data=payload, headers={
        'Authorization':f'Bearer {token}', 'Content-Type':'application/json', 'User-Agent':'isyncplus-profile-updater'})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=45) as response:
                result = json.load(response)
            if result.get('errors'):
                raise RuntimeError('GitHub GraphQL: ' + '; '.join(e['message'] for e in result['errors']))
            return result['data']
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f'GitHub API returned HTTP {e.code}') from None
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise RuntimeError('GitHub API connection failed') from None
        time.sleep(2 ** attempt)


def days_between(start, end):
    for i in range((end-start).days+1):
        yield start + i*DAY


def load_contributions(login, today, token):
    user = api('query($login:String!){user(login:$login){createdAt}}', {'login':login}, token)['user']
    if not user:
        raise RuntimeError(f'GitHub user {login} not found')
    start = dt.date.fromisoformat(user['createdAt'][:10])
    counts = {}
    query = '''query($login:String!,$from:DateTime!,$to:DateTime!){user(login:$login){contributionsCollection(from:$from,to:$to){contributionCalendar{weeks{contributionDays{date contributionCount}}}}}}'''
    for year in range(start.year, today.year+1):
        a,b = max(start,dt.date(year,1,1)),min(today,dt.date(year,12,31))
        data = api(query, {'login':login,'from':f'{a}T00:00:00Z','to':f'{b}T23:59:59Z'}, token)
        weeks = data['user']['contributionsCollection']['contributionCalendar']['weeks']
        for week in weeks:
            for item in week['contributionDays']:
                date = dt.date.fromisoformat(item['date'])
                if a <= date <= b:
                    count = item['contributionCount']
                    if not isinstance(count,int) or count < 0:
                        raise RuntimeError('Invalid contribution count')
                    counts[date] = count
        missing = [d for d in days_between(a,b) if d not in counts and d != today]
        if missing:
            raise RuntimeError(f'Incomplete contribution calendar for {year}; preserving previous cards')
    counts.setdefault(today,0)
    return start,counts


def load_languages(login, token):
    # Restrict to public, owned, non-fork repos even when an optional PAT can see private code.
    query = '''query($login:String!,$after:String){user(login:$login){repositories(first:50,after:$after,ownerAffiliations:[OWNER],privacy:PUBLIC,isFork:false){pageInfo{hasNextPage endCursor}nodes{name languages(first:100,orderBy:{field:SIZE,direction:DESC}){pageInfo{hasNextPage}edges{size node{name}}}}}}}'''
    counts, cursor = Counter(), None
    while True:
        repos = api(query, {'login':login,'after':cursor}, token)['user']['repositories']
        for repo in repos['nodes']:
            languages=repo['languages']
            if languages['pageInfo']['hasNextPage']:
                raise RuntimeError('A repository has more than 100 languages; refusing incomplete data')
            for edge in languages['edges']:
                size=edge['size']
                if not isinstance(size,int) or size < 0:
                    raise RuntimeError('Invalid language byte count')
                counts[edge['node']['name']] += size
        page=repos['pageInfo']
        if not page['hasNextPage']:
            return counts
        if not page['endCursor'] or page['endCursor']==cursor:
            raise RuntimeError('Invalid repository pagination')
        cursor=page['endCursor']


def streaks(counts, start, today):
    """An active streak can end today or yesterday; a missed day breaks it."""
    run = longest = 0
    run_start = longest_start = longest_end = None
    for date in days_between(start,today):
        if counts.get(date,0)>0:
            if run==0: run_start=date
            run+=1
            if run>longest:
                longest,longest_start,longest_end=run,run_start,date
        else:
            run=0
    end=today if counts.get(today,0)>0 else today-DAY
    current=0
    date=end
    while date>=start and counts.get(date,0)>0:
        current+=1
        date-=DAY
    return (current, date+DAY if current else None, end if current else None), (longest,longest_start,longest_end)


def esc(value): return html.escape(str(value),quote=True)
def text(x,y,value,size=16,color=TEXT,weight=400,anchor='start',extra=''):
    return f'<text x="{x}" y="{y}" font-family="Arial, Helvetica, sans-serif" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}" {extra}>{esc(value)}</text>'
def rect(x,y,w,h,fill,r=0,extra=''):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" {extra}/>'
def line(x1,y1,x2,y2): return f'<path d="M{x1} {y1}L{x2} {y2}" stroke="{BORDER}"/>'
def card(height,title,desc,body):
    background = rect(1,1,958,height-2,BG,14,'stroke="' + BORDER + '"')
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" role="img" aria-labelledby="title desc">\n<title id="title">{esc(title)}</title><desc id="desc">{esc(desc)}</desc>\n{background}\n{body}\n</svg>\n'


def short_date(d): return f'{d:%b} {d.day}, {d.year}'
def duration(n): return f'{n:,} day' if n == 1 else f'{n:,} days'
def date_range(a,b):
    if not a: return 'No contribution streak'
    return short_date(a) if a==b else f'{short_date(a)} – {short_date(b)}'


def summary(start,counts,today):
    current,longest=streaks(counts,start,today)
    total=sum(counts.values())
    b=text(28,34,'CONTRIBUTION SUMMARY',13,MINT,700,extra='letter-spacing="1.7"')+text(932,34,f'As of {short_date(today)} · UTC',13,MUTED,400,'end')
    b+=line(320,57,320,153)+line(640,57,640,153)
    for x,label,value,detail,color in [(160,'Total contributions',f'{total:,}',f'Since {short_date(start)}',MINT),(480,'Current streak',duration(current[0]),date_range(*current[1:]),GOLD),(800,'Longest streak',duration(longest[0]),date_range(*longest[1:]),MINT)]:
        b+=text(x,93,value,39,color,700,'middle')+text(x,119,label,17,TEXT,700,'middle')+text(x,143,detail,12,MUTED,400,'middle')
    return card(177,'GitHub contribution summary',f'{total} contributions; current streak {duration(current[0])}; longest streak {duration(longest[0])}. Visible GitHub contribution data.',b)


def activity(counts,today):
    start=today-dt.timedelta(days=364)
    first_sunday=start-dt.timedelta(days=(start.weekday()+1)%7)
    recent=[counts.get(d,0) for d in days_between(start,today)]
    positive=sorted(n for n in recent if n>0)
    palette=['#223233','#305550','#477e70','#6aab97','#a0d4bd']
    def level(n):
        if not n:return 0
        # Rank against observed nonzero days; equal counts always use the same shade.
        import bisect
        return max(1,min(4,(4*bisect.bisect_left(positive,n))//len(positive)+1))
    b=text(28,33,'CONTRIBUTION ACTIVITY',13,MINT,700,extra='letter-spacing="1.7"')+text(932,33,f'{sum(recent):,} contributions · past 365 days',13,MUTED,400,'end')
    for label,row in [('Mon',1),('Wed',3),('Fri',5)]: b+=text(28,82+row*14,label,11,MUTED)
    last_label=-10
    for d in days_between(start,today):
        offset=(d-first_sunday).days; week,row=divmod(offset,7)
        x,y=75+week*16,72+row*14
        n=counts.get(d,0)
        if (d==start or d.day==1) and week-last_label>=3:
            b+=text(x,61,d.strftime('%b'),11,MUTED);last_label=week
        b+=f'<g><title>{d.isoformat()}: {n} contributions</title>{rect(x,y,13,11,palette[level(n)],2)}</g>'
    b+=text(28,191,f'{short_date(start)} – {short_date(today)}',12,MUTED)
    b+=text(772,191,'Less',11,MUTED)
    for i,c in enumerate(palette):b+=rect(805+16*i,181,13,11,c,2)
    b+=text(932,191,'More',11,MUTED,400,'end')
    return card(210,'Contribution activity',f'GitHub calendar for the past 365 days: {sum(recent)} contributions.',b)


def languages(counts):
    b=text(28,33,'TOP LANGUAGES',13,MINT,700,extra='letter-spacing="1.7"')+text(932,33,'Public, owned, non-fork repositories · code bytes',13,MUTED,400,'end')
    total=sum(counts.values())
    if not total:
        return card(110,'Top languages','No public language data available.',b+text(28,75,'No public language data available.',18,MUTED))
    top=sorted(((k,v) for k,v in counts.items() if v>0),key=lambda pair:(-pair[1],pair[0]))
    items=top[:5]; other=sum(v for _,v in top[5:])
    if other:items.append(('Other',other))
    x=28; fallback=['#79a6ac','#bb85ff','#e8b86d','#d28b82','#82a675']
    for i,(name,n) in enumerate(items):
        color=COLORS.get(name,fallback[i%len(fallback)])
        w=904*n/total
        b+=rect(round(x,3),52,round(w,3),11,color,0);x+=w
        col,row=i%3,i//3; lx,ly=28+col*302,91+row*28
        label=name if len(name)<=24 else name[:23]+'…'
        b+=rect(lx,ly-10,11,11,color,3)+text(lx+20,ly,label,14,TEXT,700)+text(lx+280,ly,f'{100*n/total:.1f}%',13,MUTED,400,'end')
    height=116 if len(items)<=3 else 145
    return card(height,'Top languages',', '.join(f'{name}: {100*n/total:.1f}%' for name,n in items),b)


def pending(title):
    return card(110,title,'Waiting for first successful GitHub data refresh.',text(28,34,title.upper(),13,MINT,700,extra='letter-spacing="1.7"')+text(28,76,'Waiting for the first GitHub data refresh.',19,TEXT))


def write_cards(output,cards):
    # Validate all files before replacing any. An API or rendering failure leaves last good cards intact.
    for value in cards.values(): ET.fromstring(value)
    output.mkdir(parents=True,exist_ok=True)
    for name,value in cards.items():
        path=output/name
        tmp=path.with_suffix('.svg.tmp')
        tmp.write_text(value,encoding='utf-8');tmp.replace(path)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--user',default='ISyncPlus')
    parser.add_argument('--output',type=Path,default=ROOT/'assets')
    parser.add_argument('--pending',action='store_true',help='Generate explicitly pending cards (no network)')
    args=parser.parse_args()
    if args.pending:
        cards={name:pending(title) for name,title in [('github-stats.svg','Contribution summary'),('activity-graph.svg','Contribution activity'),('top-languages.svg','Top languages')]}
    else:
        token=os.getenv('PROFILE_STATS_TOKEN') or os.getenv('GITHUB_TOKEN')
        if not token: raise RuntimeError('Set GITHUB_TOKEN or PROFILE_STATS_TOKEN; never commit a token')
        today=dt.datetime.now(dt.timezone.utc).date()
        start,counts=load_contributions(args.user,today,token)
        language_counts=load_languages(args.user,token)
        cards={'github-stats.svg':summary(start,counts,today),'activity-graph.svg':activity(counts,today),'top-languages.svg':languages(language_counts)}
    write_cards(args.output,cards)
    print('Generated 3 validated SVG cards.')


if __name__=='__main__':
    try:main()
    except (RuntimeError,KeyError,ValueError) as e:
        print(f'Profile update failed: {e}',file=sys.stderr);sys.exit(1)
