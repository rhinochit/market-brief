"""Run: python test_brief.py"""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import html
import io
import json
import random
import re
import tempfile
import xml.etree.ElementTree as ET
import zipfile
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
assert items[0]["when"] == "2026-12-17T13:30+05:30"  # stored in India time
timed = [{"title": str(h), "link": str(h), "when": f"2026-12-22T{h:02}:00+05:30"} for h in (3, 9, 6)] + [{"title": "x", "link": "x", "when": ""}]
seen = b.latest_news(timed, [("major", "", [timed[1]])], datetime(2026, 12, 22, 10, tzinfo=b.IST), k=2)
assert [(n["title"], n["level"], n["at"]) for n in seen] == [("9", "major", "09:00"), ("6", "other", "06:00")]
assert b.latest_news(timed[:1], [], datetime(2026, 12, 23, tzinfo=b.IST))[0]["at"] == "Tue 03:00"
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
s = b.spark([1, 3, 2], 100, 20)
assert s["line"] == "0.0,17.0 50.0,3.0 100.0,10.0" and s["up"] and round(s["change"]) == 100
assert b.spark([5, 5, 5], 10, 20)["line"] == "0.0,10.0 5.0,10.0 10.0,10.0" and b.spark([5], 10, 20) is None
assert not b.spark([3, 1], 10, 20)["up"]
def ratio(style):
    bg, fg = (tuple(map(int, re.findall(r"\d+", part))) for part in style.split(";"))
    x, y = sorted((b.lum(bg), b.lum(fg)))
    return (y + 0.05) / (x + 0.05)
assert all(ratio(b.shade(c, k / 20)) >= 4.5 for c in ((21, 128, 61), (220, 38, 38), (37, 99, 235), (194, 65, 12)) for k in range(21))
assert b.heat({"change": -9, "normal": 1}) == b.shade((220, 38, 38), 1) and "255" not in b.heat({"change": 3, "normal": 1}).split(";")[0]
ist = lambda s: datetime.fromisoformat(s).replace(tzinfo=b.IST)
assert [b.last_session(ist(s)) for s in ("2026-12-22T07:17", "2026-12-22T16:07", "2026-12-21T09:00", "2026-12-20T10:00")] == [
    "2026-12-21", "2026-12-22", "2026-12-18", "2026-12-18"]  # Tue morning, Tue close, Mon morning, Sunday
# NSE futures and options
part = ('""Participant wise Open Interest (no. of contracts) in Equity Derivatives as on Dec 18, 2026"",,,\n'
        'Client Type,Future Index Long,Future Index Short,Future Stock Long,Future Stock Short       ,Total Long Contracts      \n'
        'Client,171363,72725,1,2,3\nFII,46339,141284,1,2,3\nTOTAL,289554,289554,1,2,3\n')
p = b.read_participants(part)
assert list(p) == ["Client", "FII"] and p["FII"]["net"] == -94945 and p["FII"]["long_share"] == 24.7
def bhav(rows):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("fo.csv", "TradDt,TckrSymb,XpryDt,StrkPric,OptnTp,UndrlygPric,OpnIntrst\n" + "\n".join(rows))
    return out.getvalue()
o = b.read_options(bhav(["2026-12-22,NIFTY,2026-12-22,25700.00,CE,25728.55,999999",   # expires today: skipped
                         "2026-12-22,NIFTY,2026-12-29,25700.00,CE,25728.55,100", "2026-12-22,NIFTY,2026-12-29,25700.00,PE,25728.55,300",
                         "2026-12-22,NIFTY,2026-12-29,25750.00,CE,25728.55,50", "2026-12-22,NIFTY,2026-12-29,26000.00,CE,25728.55,400",
                         "2026-12-22,NIFTY,2027-01-05,26000.00,PE,25728.55,700", "2026-12-22,BANKNIFTY,2026-12-29,60000.00,CE,63910,5",
                         "2026-12-22,NIFTY,2026-12-29,0.00,XX,25728.55,7"]))
assert o["expiry"] == "2026-12-29" and o["call_wall"] == 26000 and o["put_wall"] == 25700 and o["pcr"] == 0.55
assert [k["strike"] for k in o["strikes"]] == [25700, 26000] and o["top"] == 400 and o["pcr_all"] == round(1000 / 550, 2)
assert b.read_options(bhav(["2026-12-22,BANKNIFTY,2026-12-29,60000.00,CE,63910,5"])) is None
assert b.vix_rank({f"2026-{m:02}-{d:02}": v for (m, d), v in zip([(m, d) for m in range(1, 3) for d in range(1, 29)], list(range(55)) + [10])}) == 18
assert b.vix_rank({"2026-01-01": 1}) is None
def fake_nse(path):
    if path.startswith("fo/"):
        return bhav(["2026-12-18,NIFTY,2026-12-22,25700.00,CE,25728.55,10"])
    if "18122026" in path or "16122026" in path:
        return part.replace("46339", "50000" if "18" in path else "46339").encode()
    raise b.requests.HTTPError("404")
trouble = []
with mock.patch.object(b, "nse_file", fake_nse):  # Mon 21 not out yet, Fri 18 found, Thu 17 a holiday, Wed 16 found
    f = b.get_fno(datetime(2026, 12, 22, 7, 17, tzinfo=b.IST), trouble)
assert f["day"] == "2026-12-18" and f["groups"]["FII"]["change"] == 50000 - 46339 and f["options"]["expiry"] == "2026-12-22" and not trouble
words = b.fno_words(f, 40)
assert words[0].startswith("In Indian index futures at the close on Friday 18 December, individuals and companies (Client)") and "India VIX is higher than on 40%" in words[-1]
with mock.patch.object(b, "nse_file", mock.Mock(side_effect=b.requests.ConnectionError())):
    assert b.get_fno(datetime(2026, 12, 22, 7, 17, tzinfo=b.IST), trouble) is None and "unavailable" in trouble[-1]
assert b.fno_words(None) == []
print("ok")
