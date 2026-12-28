"""Offline lint: marker/heading structure, local links, and XML integrity."""
from pathlib import Path
import re
import xml.etree.ElementTree as ET
from urllib.parse import unquote
from update_profile import ROOT, USER

def validate(root=ROOT):
    readme=(root/"README.md").read_text()
    assert len(re.findall(r"^# ",readme,re.M))==1
    assert readme.index("## Featured projects")<readme.index("## GitHub at a glance")
    for label in ("ACTIVITY","METRICS"):
        assert readme.count(f"<!-- {label}:START -->")==readme.count(f"<!-- {label}:END -->")==1
    for p in [root/"README.md",root/"PROJECTS.md"]:
        content=p.read_text()
        assert not re.search(r"<(?:script|style|iframe)\b",content,re.I)
        urls=re.findall(r'\]\(([^)]+)\)|(?:src|srcset)="([^"]+)"',content)
        for a,b in urls:
            link=a or b
            if link.startswith(("https://","mailto:","#")):continue
            assert (p.parent/unquote(link.split("#")[0])).is_file(),f"Missing local link: {link}"
    for name in ("calendar","snake"):
        for theme in ("light","dark"):
            file=root/f"assets/metrics/{name}-{theme}.svg"
            svg=ET.parse(file).getroot()
            assert USER in file.read_text()
            assert svg.get("viewBox")
            assert "<script" not in file.read_text()
            if name=="snake":assert "animateMotion" in file.read_text()
    assert "Platane/snk/output/" not in readme
    print("Profile structure, local links, theme assets and SVG XML validated.")

if __name__=="__main__":validate()
