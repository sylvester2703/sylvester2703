"""Read public GitHub data; generate deterministic profile files. No repository code is executed."""
from __future__ import annotations
import collections
import datetime as dt
import json
import os
from pathlib import Path
import re
import tempfile
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from html import escape

USER = "sylvester2703"
ROOT = Path(__file__).resolve().parents[1]
API = "https://api.github.com"
OWNER = f"https://github.com/{USER}"
SAFE_NAME = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
CATEGORIES = {
    "Data analytics & business intelligence": {
        "Sales-Trend-Analysis-and-Revenue-Forecasting-System": "Retail sales preparation, trend analysis and Holt-Winters forecasting; Power BI report.",
        "Hospital-Patient-Data-Analysis-and-Treatment-Insights": "Healthcare data cleaning, EDA, visualization and Power BI report.",
        "Personal-Finance-and-Investment-Analytics-System": "Transaction analysis, MySQL ingestion and Power BI.",
        "Student-Lifestyle-vs-Academic-Performance-Analyzer": "Student lifestyle analysis with SQL and Power BI.",
        "AI-Based-Road-Accident-Risk-Prediction-and-Safety-Analytics-System": "Road accident EDA and safety dashboard."
    },
    "AI & system design": {
        "LexSphere": "Collaborative legal research workspace with hybrid retrieval and citation workstreams.",
        "Digital-AI-Assistant": "Student and career productivity application with a FastAPI backend."
    },
    "Web development & applications": {
        "SEMESTER-Personalized-Academic-Planning-Exam-Season-Workspace": "Academic planner with scheduling and cloud persistence.",
        "SFXAltarServers": "Parish administration web application.",
        "ADI-S-CREATION": "Product catalogue and enquiry management website.",
        "portfolio_new": "Personal data analytics portfolio."
    },
    "Academic projects & experiments": {
        "TieIt": "Early static price comparison interface.",
        "Expert-Hospital-System": "Educational Tkinter rule-based hospital prototype; not a clinical product."
    }
}
INFO = {n: (c, desc) for c, rs in CATEGORIES.items() for n, desc in rs.items()}

def api(path, query=None):
    token = os.getenv("GITHUB_TOKEN")
    headers = {"Accept":"application/vnd.github+json","User-Agent":"sylvester-profile-updater","X-GitHub-Api-Version":"2022-11-28"}
    if token: headers["Authorization"] = f"Bearer {token}"
    if path == "/graphql" and not token:
        raise RuntimeError("GraphQL requires GITHUB_TOKEN")
    request = urllib.request.Request(API + path, headers=headers, data=json.dumps(query).encode() if query else None)
    if query: request.add_header("Content-Type","application/json")
    with urllib.request.urlopen(request, timeout=30) as response:
        data = json.load(response)
    if isinstance(data, dict) and ("errors" in data or "message" in data):
        raise RuntimeError("GitHub API returned an error")
    return data

def all_repos():
    result=[]
    for page in range(1,101):
        batch=api(f"/users/{USER}/repos?type=owner&per_page=100&page={page}")
        if not isinstance(batch,list): raise ValueError("Invalid repository response")
        result.extend(batch)
        if len(batch)<100: return result
    raise RuntimeError("Pagination limit reached")

def calendar():
    q = """query($login:String!) { user(login:$login) { contributionsCollection { totalCommitContributions totalPullRequestContributions totalIssueContributions contributionCalendar { totalContributions weeks { contributionDays { date contributionCount contributionLevel } } } } } }"""
    c = api("/graphql", {"query":q,"variables":{"login":USER}})["data"]["user"]["contributionsCollection"]
    grid = c["contributionCalendar"]
    levels = {"NONE":0,"FIRST_QUARTILE":1,"SECOND_QUARTILE":2,"THIRD_QUARTILE":3,"FOURTH_QUARTILE":4}
    days = [{"date":d["date"],"count":d["contributionCount"],"level":levels[d["contributionLevel"]]} for w in grid["weeks"] for d in w["contributionDays"]]
    return days, {"commits":c["totalCommitContributions"],"prs":c["totalPullRequestContributions"],"issues":c["totalIssueContributions"],"total":grid["totalContributions"]}

def public_repos(repos):
    out=[]
    for r in repos:
        if not isinstance(r,dict) or not SAFE_NAME.fullmatch(str(r.get("name",""))) or r.get("owner",{}).get("login","").lower()!=USER:
            raise ValueError("Unexpected repo identity")
        if not r.get("private") and not r.get("archived") and not r.get("disabled") and r.get("size",0)>0:
            out.append(r)
    return out

def plain(value, limit=150):
    # Escapes Markdown and HTML from untrusted descriptions (including links/images).
    value=" ".join(str(value or "").split())[:limit]
    value = escape(value,quote=False)
    return re.sub(r'([\\`*_\[\]()!|#~])',r'\\\1',value).replace('@','&#64;')

def day(value):
    return dt.date.fromisoformat(str(value)[:10]).isoformat()

def repo_url(r):
    return f"{OWNER}/{urllib.parse.quote(r['name'],safe='')}"

def directory(repos):
    groups=collections.defaultdict(list)
    for r in public_repos(repos):
        n=r["name"]
        if n==USER: continue
        c,description=INFO.get(n,("Other public repositories",r.get("description") or "Description not provided."))
        if r.get("fork"): c="Forks (upstream work)"
        groups[c].append((r,description))
    order=list(CATEGORIES)+["Other public repositories","Forks (upstream work)"]
    out=["# Project directory","","Public, non-archived, non-empty repositories, organized by focus. Dates are last code pushes, not review dates. Stars reflect GitHub’s repository metadata.",""]
    for c in order:
        if not groups[c]:continue
        out.extend([f"## {c}",""])
        for r,description in sorted(groups[c],key=lambda a:a[0]["pushed_at"],reverse=True):
            out.extend([f"- **[{plain(r['name'])}]({repo_url(r)})** — {plain(description)}",f"  - {plain(r.get('language') or 'Language not detected')} · pushed {day(r['pushed_at'])} · {int(r['stargazers_count'])} {'star' if int(r['stargazers_count'])==1 else 'stars'}"+(" · fork" if r.get("fork") else "")])
        out.append("")
    out.extend([f"[Back to profile](README.md) · [All repositories]({OWNER}?tab=repositories)",""])
    return "\n".join(out)

def activity_name(n):
    aliases={"SEMESTER-Personalized-Academic-Planning-Exam-Season-Workspace":"SEMESTER", "AI-Based-Road-Accident-Risk-Prediction-and-Safety-Analytics-System":"Road Accident Safety Analytics"}
    return plain(aliases.get(n,n))

def recent(repos,events):
    items=[]; seen=set()
    allowed={r["name"]:r for r in public_repos(repos) if r["name"]!=USER}
    event_types={"PushEvent":"Code pushed","PullRequestEvent":"Pull request activity","IssuesEvent":"Issue activity","ReleaseEvent":"Release activity","CreateEvent":"Repository created","PublicEvent":"Repository made public"}
    for e in sorted(events,key=lambda a:a.get("created_at",""),reverse=True):
        name=e.get("repo",{}).get("name","")
        owner,sep,n=name.partition("/")
        if owner.lower()!=USER or n not in allowed or n in seen or e.get("actor",{}).get("login","").lower()!=USER:continue
        t=e.get("type")
        if t not in event_types:continue
        payload=e.get("payload",{})
        if t=="CreateEvent" and payload.get("ref_type")!="repository":continue
        url=repo_url(allowed[n])
        if t=="PushEvent":
            head=payload.get("head","")
            url+=f"/commit/{head}" if re.fullmatch(r"[0-9a-f]{40}",head) else "/commits"
        elif t in {"PullRequestEvent","IssuesEvent"}:
            number=payload.get("number") or payload.get("issue",{}).get("number")
            url+= ("/pull/" if t=="PullRequestEvent" else "/issues/")+str(number) if isinstance(number,int) and number>0 else ""
        elif t=="ReleaseEvent":url+="/releases"
        seen.add(n);items.append((e["created_at"],f"- [{event_types[t]} — {activity_name(n)}]({url}) · {day(e['created_at'])}"))
    for r in sorted(allowed.values(),key=lambda a:a["pushed_at"],reverse=True):
        if r["name"] not in seen:
            items.append((r["pushed_at"],f"- [Recently pushed — {activity_name(r['name'])}]({repo_url(r)}/commits) · {day(r['pushed_at'])}"))
    return "\n".join([x[1] for x in sorted(items,reverse=True)[:5]]) or "No recent public repository activity available."

def validate_days(days,stats):
    if not 350<=len(days)<=370: raise ValueError("Unexpected calendar length")
    parsed=[]
    for d in days:
        date=dt.date.fromisoformat(d["date"]); count=d["count"];level=d["level"]
        if type(count)!=int or count<0 or type(level)!=int or not 0<=level<=4 or (count==0)!=(level==0):raise ValueError("Invalid calendar value")
        parsed.append((date,count,level))
    parsed.sort()
    if any(b[0]-a[0]!=dt.timedelta(days=1) for a,b in zip(parsed,parsed[1:])):raise ValueError("Noncontiguous calendar")
    if sum(d[1] for d in parsed)!=stats["total"]:raise ValueError("Calendar count mismatch")
    return parsed

PALETTES={
    "dark":("#0D1117","#E6EDF3","#8B949E",["#21262D","#12483F","#17775F","#22A88B","#2DD4BF"],"#58A6FF"),
    "light":("#FFFFFF","#24292F","#57606A",["#EBEDF0","#C2EBD9","#72CBA8","#26876C","#085C47"],"#0969DA")
}

def svg_calendar(parsed, theme, snake=False):
    bg,fg,muted,colors,accent=PALETTES[theme]
    origin=parsed[0][0]-dt.timedelta(days=(parsed[0][0].weekday()+1)%7)
    last=parsed[-1][0]; weeks=(last-origin).days//7+1
    width=760; step=13; start=43
    kind="Contribution trail" if snake else "Contribution calendar"
    total=sum(x[1] for x in parsed)
    bits=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} 178" role="img" aria-labelledby="title desc" font-family="Arial, sans-serif">',f'<title id="title">{kind} — {USER}</title>',f'<desc id="desc">{total} contributions from {parsed[0][0]} to {last}. Each square represents one day; darker or brighter teal indicates more contributions.</desc>',f'<rect width="{width}" height="178" rx="8" fill="{bg}"/>',f'<text x="18" y="23" font-size="14" font-weight="600" fill="{fg}">{kind}</text>',f'<text x="742" y="23" font-size="12" text-anchor="end" fill="{muted}">{total} contributions</text>']
    last_month=None; points=[]
    for date,count,level in parsed:
        offset=(date-origin).days; col,row=divmod(offset,7); x=start+col*step;y=48+row*step
        if date.day<=7 and date.month!=last_month and (last_month is None or col>=2):
            bits.append(f'<text x="{x}" y="41" font-size="10" fill="{muted}">{date.strftime("%b")}</text>');last_month=date.month
        bits.append(f'<rect x="{x}" y="{y}" width="10" height="10" rx="2" fill="{colors[level]}"><title>{date}: {count} contributions</title></rect>')
        if count: points.append((x+5,y+5))
    for text,y in [('Mon',66),('Wed',92),('Fri',118)]:
        bits.append(f'<text x="12" y="{y}" font-size="9" fill="{muted}">{text}</text>')
    bits.append(f'<text x="18" y="163" font-size="11" fill="{muted}">{parsed[0][0]} – {last} · GitHub-visible activity</text>')
    bits.append(f'<text x="612" y="163" font-size="10" fill="{muted}">Less</text>')
    for i,c in enumerate(colors):bits.append(f'<rect x="{638+i*14}" y="154" width="10" height="10" rx="2" fill="{c}"/>')
    bits.append(f'<text x="711" y="163" font-size="10" fill="{muted}">More</text>')
    if snake and len(points)>1:
        # Real active days in chronological order. A small animated trail, not a fabricated activity series.
        path="M "+" L ".join(f"{x} {y}" for x,y in points)
        bits.append(f'<g fill="{accent}" opacity=".85">')
        for i in range(5):
            bits.append(f'<circle r="{4-i*.45}"><animateMotion path="{path}" dur="38s" begin="{i*.36}s" repeatCount="indefinite"/></circle>')
        bits.append('</g>')
    bits.append('</svg>')
    return "".join(bits)+"\n"

def metric_text(repos,parsed,stats):
    n=len(repos); stars=sum(int(r["stargazers_count"]) for r in repos);forks=sum(int(r["forks_count"]) for r in repos)
    lang=collections.Counter(r["language"] for r in public_repos(repos) if r.get("language") and not r.get("fork") and r["name"]!=USER)
    lines=[f"**{n} public owned repositories** · **{stars} {'star' if stars==1 else 'stars'} received** · **{forks} forks received**", "",f"**{stats['total']} visible contributions** · {parsed[0][0]} to {parsed[-1][0]}"]
    if all(k in stats for k in ("commits","prs","issues")):
        lines.append(f"GitHub contribution collection: {int(stats['commits'])} commit contributions · {int(stats['prs'])} pull requests · {int(stats['issues'])} issues")
    if lang:
        lines.extend(["","Primary languages by repository count (not proficiency): "+ " · ".join(f"{plain(k)} ({v})" for k,v in lang.most_common())])
    return "\n".join(lines)

def replace_block(text,label,value):
    start=f"<!-- {label}:START -->";end=f"<!-- {label}:END -->"
    if text.count(start)!=1 or text.count(end)!=1 or text.index(start)>text.index(end):raise ValueError("Invalid README markers")
    a,b=text.split(start);_,c=b.split(end)
    return a+start+"\n"+value+"\n"+end+c

def build(repos,events,days,stats,root=ROOT):
    if not isinstance(repos,list) or not repos or not isinstance(events,list):raise ValueError("Invalid input")
    parsed=validate_days(days,stats)
    public_repos(repos)
    readme=(root/"README.md").read_text()
    readme=replace_block(readme,"ACTIVITY",recent(repos,events))
    readme=replace_block(readme,"METRICS",metric_text(repos,parsed,stats))
    files={"README.md":readme, "PROJECTS.md":directory(repos)}
    for theme in PALETTES:
        for kind in ("calendar","snake"):
            content=svg_calendar(parsed,theme,kind=="snake")
            ET.fromstring(content)
            files[f"assets/metrics/{kind}-{theme}.svg"]=content
    # Finish all generation/validation before replacing any file. Each replacement is atomic.
    for name,content in files.items():
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True)
        if p.exists() and p.read_text()==content:continue
        with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=p.parent,delete=False) as f:
            f.write(content);tmp=Path(f.name)
        tmp.replace(p)

def main():
    repos=all_repos();events=api(f"/users/{USER}/events/public?per_page=100")
    days,stats=calendar()
    build(repos,events,days,stats)
    print("Public profile assets generated successfully")

if __name__=="__main__":
    main()
