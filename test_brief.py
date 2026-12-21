"""Run: python test_brief.py"""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import html
import json
import random
import tempfile
import xml.etree.ElementTree as ET
from unittest import mock
import brief as b

random.seed(1)
days = [(date(2026, 1, 1) + timedelta(i)).isoformat() for i in range(80)]
moves = [random.gauss(0, 1) for _ in days]
def build(ms):
    level, out = 100, {}
    for d, m in zip(days, ms):
        level *= 1 + m / 100
        out[d] = level
    return out
us, lagged = build(moves), build([0] + moves[:-1])
assert b.same_day(us, us) == 1
assert b.us_then_next(us, lagged) == 1          # follows the US one day later
assert abs(b.same_day(us, lagged)) < 0.4
assert b.same_day({}, us) is None
assert list(b.finished({"closes": {"2026-01-01": 1, "2026-01-02": 2}, "open": True})) == ["2026-01-01"]
assert not b.snapshot({"closes": build([0.5, -0.5] * 40), "open": False})["shock"]
assert b.snapshot({"closes": build([0.5, -0.5] * 39 + [0.5, -4]), "open": False})["shock"]

feed = b"""<rss xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<item><title>Fresh &amp;amp; new</title><link>https://x.test/a</link><atom:link href="https://x.test/a"/><description>&lt;b&gt;Hi&lt;/b&gt;</description><pubDate>Thu, 17 Dec 2026 08:00:00 GMT</pubDate></item>
<item><title>Old</title><link>https://x.test/b</link><pubDate>Thu, 10 Dec 2026 08:00:00 GMT</pubDate></item>
<item><title>Bad</title><link>javascript:alert(1)</link></item></channel></rss>"""
items = b.parse_feed(feed, "X", datetime(2026, 12, 16, tzinfo=timezone.utc))
assert [(i["title"], i["blurb"]) for i in items] == [("Fresh & new", "Hi")]
for clock, part in (("00:05", "morning"), ("10:59", "morning"), ("11:00", "midday"), ("15:44", "midday"), ("15:45", "close")):
    assert b.session(datetime.fromisoformat(f"2026-12-22T{clock}")) == part
def fake_prices(symbol):
    if symbol == "down":
        raise ValueError
    return {"closes": us if symbol == "good" else {"2026-01-01": 1}, "open": False}
with mock.patch.object(b, "get_prices", fake_prices):
    trouble = []
    assert list(b.fetch_all({"A": "good", "B": "down", "C": "short"}, trouble)) == ["A"] and len(trouble) == 2

picked = b.pick_events([{"headlines": [0, 0, 7], "topic": "economy"}, {"headlines": [0], "topic": "economy"},
                        {"headlines": [99], "topic": "economy"}], items)
assert picked == [{"sources": items, "topic": "economy"}]  # real headlines only, each used once
def event(name, impact, affected=("US",), severity="none"):
    return {"headline": name, "impact": impact, "affected": list(affected), "sectors": ["IT", "IT"], "severity": severity, "place": "India"}
out = b.rank_events([event("small", 2, severity="major"), event("wide", 5, ["US", "India", "US"]), event("big", 5, severity="major")])
assert [e["headline"] for e in out] == ["wide", "big", "small"] and out[0]["affected"] == ["US", "India"] and out[0]["sectors"] == ["IT"]
assert [e["severity"] for e in out] == ["none", "major", "watch"]  # a small event cannot be major
assert (out[0]["region"], out[0]["lon"], out[0]["lat"]) == ("India", 78, 22)
b.link_events(out, [{"first": f, "second": s, "reason": "r"} for f, s in ((1, 2), (2, 1), (3, 3), (0, 1), (1, 9))])
assert [e["links"] for e in out] == [[{"to": 1, "reason": "r"}], [], []]
assert set(b.PLACES) == set(b.MARKETS) and all(abs(lon) <= 180 and abs(lat) <= 90 for lon, lat in b.WHERE.values())
move = {"change": -0.65, "normal": 0.9, "day": "2026-12-21", "level": 25562.6}
assert b.in_words("Nifty 50", move) == "Nifty 50 fell 0.65% on Monday, an ordinary move."
assert "rupee weakened 2.00%" in b.in_words("USD/INR", {**move, "change": 2}) and "unusually large" in b.in_words("X", {**move, "change": 2})

assert [b.strength(r) for r in (0.6, 0.4, 0.2, 0.19, -0.4)] == [
    "usually move the same way", "often move the same way", "sometimes move the same way",
    "mostly go their own way", "often move in opposite directions"]
text = " ".join(b.explain_links({"US": {"US": None, "Japan": 0.1}, "Japan": {"US": 0.1, "Japan": None}},
                                {"Japan": 0.5, "India": 0.2, "China": 0.1, "Europe": 0.9}))
assert "Japan often rises" in text and "next day in India" in text and "little about the next day in China" in text
assert "Europe" not in text and "pairs" not in text
assert b.explain_links({}, {}) == []

with tempfile.TemporaryDirectory() as d:
    b.STATE = Path(d) / "state.json"
    b.STATE.write_bytes(bytes(54))
    state = b.load_state()
    assert state["alerted"] == [] and (Path(d) / "state.damaged").exists()
    state["alerted"].append("x")
    b.save_state(state)
    assert b.load_state() == state

course = [{"slug": s} for s in "abc"]
state = {}
order = [b.next_lesson(state, day, course)["slug"] for day in ("d1", "d1", "d2", "d3", "d4")]
assert order == ["a", "a", "b", "c", "a"]               # one a day, then round again
assert b.next_lesson({"featured": {"day": "d1", "slug": "gone"}}, "d1", course)["slug"] == "a"

folder = b.ROOT / "course"
units = json.loads((folder / "course.json").read_text("utf-8"))
slugs = [l["slug"] for u in units for l in u["lessons"]]
assert len(set(slugs)) == len(slugs) and {f"{s}.html" for s in slugs} == {p.name for p in folder.glob("*.html")}
for s in slugs:                                         # every lesson is well-formed, so its formulas will show
    text = (folder / f"{s}.html").read_text("utf-8")
    ET.fromstring(f"<div>{html.unescape(text.replace('&lt;', '').replace('&gt;', '').replace('&amp;', '+'))}</div>")
    assert "<h2>" in text and "Worked example" in text, s
words = [w.lower() for n, t in json.loads((folder / "glossary.json").read_text("utf-8")).items() for w in (n, *t["also"])]
assert len(set(words)) == len(words)

class Reply:
    def __init__(self, text):
        self.text = text
    def raise_for_status(self):
        pass
    def json(self):
        return {"message": {"content": self.text}}
def talk(replies, job):
    """Runs job with the model's answers replaced by canned ones."""
    queue = [r if isinstance(r, str) else json.dumps(r) for r in replies]
    with mock.patch.object(b.requests, "post", lambda *a, **k: Reply(queue.pop(0))):
        return job()
assert talk(['{"a": "cut o', {"a": 1}], lambda: b.ask("t", {})) == {"a": 1}  # asks again after a cut-off answer
try:
    talk(["{", "{"], lambda: b.ask("t", {}))
    assert False
except ValueError:
    pass
story = {**event("H", 3), "summary": "S [0].", "why_it_matters": "", "how_it_spreads": "", "india_effect": "", "is_new": True}
heads = [{"title": t, "link": t, "source": "S"} for t in ("bees", "rates", "war", "deal", "storm")]
levels = talk([{"major": [2], "watch": [4, 2], "market": [1, 4]}], lambda: b.sort_headlines(heads))
assert levels == {"war": "major", "storm": "watch", "rates": "market"}  # the more urgent list wins
groups = b.group_headlines(heads, {"levels": levels, "events": [{"severity": "watch", "sources": [heads[3]]}]})
assert [(g[0], [n["title"] for n in g[2]]) for g in groups] == [
    ("major", ["war"]), ("watch", ["deal", "storm"]), ("market", ["rates"]), ("other", ["bees"])]
assert [g[0] for g in b.group_headlines([{"title": "Tariffs rise", "link": "x"}, heads[0]], None)] == ["watch", "other"]
summary = {"overview": "O", "whats_new": "invented", "india": {"summary": "", "watch": []}, "interactions": "",
           "links": [{"first": 1, "second": 5, "reason": "r"}], "lesson_example": "E"}
made = talk([{"events": [{"what": "w", "headlines": [0], "topic": "economy"}]}, story, summary,
             {"major": [], "watch": [], "market": [0]}],
            lambda: b.write_brief(items, "", [], "", [], [], ""))
assert made["events"][0]["summary"] == "S." and made["events"][0]["sources"] == items
assert made["whats_new"] == "" and "links" not in made  # nothing earlier today, so nothing can be new

assert b.tidy({"a": ["Fell [12], then rose [3, 4]."], "sources": [12]}) == {"a": ["Fell, then rose."], "sources": [12]}

def run_daily(*results):
    sent = []
    with mock.patch.object(b, "main", side_effect=results) as m, mock.patch.object(b.time, "sleep"), \
            mock.patch.object(b, "notify", lambda title, body: sent.append(body)):
        b.daily()
    return m.call_count, sent
assert run_daily({"events": [{"headline": "H"}]}) == (1, ["Top story: H"])
assert run_daily({"events": []}) == (1, ["No big market news today."])
assert "AI summary is missing" in run_daily(None)[1][0]
print("ok")
