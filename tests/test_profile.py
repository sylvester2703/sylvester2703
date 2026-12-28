import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import update_profile as p

def repo(name="example",**changes):
    return dict(name=name,owner={"login":p.USER},private=False,archived=False,disabled=False,size=1,description="example",language="Python",pushed_at="2026-01-01T00:00:00Z",stargazers_count=0,forks_count=0,fork=False)|changes

class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.days=[dict(date=(dt.date(2025,12,28)+dt.timedelta(days=i)).isoformat(),count=i%2,level=i%2) for i in range(365)]
        self.stats={"total":sum(x["count"] for x in self.days)}
    def test_calendar_total(self):
        self.assertEqual(len(p.validate_days(self.days,self.stats)),365)
    def test_bad_total(self):
        with self.assertRaises(ValueError):p.validate_days(self.days,{"total":0})
    def test_missing_day(self):
        with self.assertRaises(ValueError):p.validate_days(self.days[:100]+self.days[101:],self.stats)
    def test_svg_xml(self):
        grid=p.validate_days(self.days,self.stats)
        for theme in p.PALETTES:
            for snake in [True,False]:
                xml=p.svg_calendar(grid,theme,snake)
                ET.fromstring(xml)
                self.assertEqual("animateMotion" in xml,snake)
    def test_empty_and_archived_excluded(self):
        self.assertEqual(p.public_repos([repo(size=0),repo(archived=True),repo(private=True)]),[])
    def test_forks_and_unknown_description(self):
        d=p.directory([repo(fork=True,description=None)])
        self.assertIn("Forks (upstream work)",d)
        self.assertIn("Description not provided",d)
    def test_description_sanitized(self):
        x=p.plain('<img src=x> [click](https://bad.site) @everyone')
        self.assertNotIn("<img",x);self.assertNotIn("@everyone",x);self.assertIn(r"\[click\]",x)
    def test_empty_activity(self):
        self.assertIn("No recent",p.recent([],[]))
    def test_other_account_not_included(self):
        with self.assertRaises(ValueError):p.public_repos([repo(owner={"login":"other"})])
    def test_marker_integrity(self):
        with self.assertRaises(ValueError):p.replace_block("bad","ACTIVITY","value")
    def test_rate_limit_failure(self):
        with patch.object(p,"api",side_effect=RuntimeError("rate limit")):
            with self.assertRaises(RuntimeError):p.all_repos()
    def test_pagination(self):
        with patch.object(p,"api",side_effect=[[repo() for _ in range(100)],[repo("more")]]):
            self.assertEqual(len(p.all_repos()),101)
    def test_profile_bot_excluded(self):
        self.assertNotIn("Code pushed",p.recent([repo(p.USER)],[{"repo":{"name":p.USER+"/"+p.USER},"actor":{"login":p.USER},"type":"PushEvent","created_at":"2026-01-01"}]))

if __name__=="__main__":unittest.main()
