"""Manual public-link smoke check; distinguishes blocked requests from confirmed missing URLs."""
import concurrent.futures
import re
import urllib.error
import urllib.request
from update_profile import ROOT

def check(url):
    try:
        request=urllib.request.Request(url,method="GET",headers={"User-Agent":"Mozilla/5.0 profile-link-check"})
        with urllib.request.urlopen(request,timeout=20) as response:
            return response.status,url
    except urllib.error.HTTPError as e:return e.code,url
    except (urllib.error.URLError,TimeoutError):return "unreachable",url

if __name__=="__main__":
    links=set()
    for name in ("README.md","PROJECTS.md"):
        links.update(u.split("#")[0] for u in re.findall(r"\]\((https://[^)]+)\)",(ROOT/name).read_text()))
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        results=list(pool.map(check,sorted(links)))
    for status,url in results:print(status,url)
    raise SystemExit(1 if any(s in (404,410) for s,_ in results) else 0)
