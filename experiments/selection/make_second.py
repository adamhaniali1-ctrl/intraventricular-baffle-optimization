"""Produce parallel scripts so the discovery audit remains unchanged."""

from pathlib import Path

p = Path("compare7.py").read_text()
p = (
    p.replace("range(1,11)", "range(11,21)")
    .replace("runs7", "runs8")
    .replace("prior7", "prior7b")
)
p = p.replace(
    "def choose(c,cap,observe,plan):",
    """plans.update(compact=('no_grid','both',1.),compact_matched=('no_grid','matched',1.),
             compact_four=('no_grid',*main[1:]),tuned5=('simple75','soft3u',12.),
             scalar5=('simple','greedy',1.),geometry5=('simple75','greedy',1.))
def choose(c,cap,observe,plan):""",
)
p = p.replace(
    "if plan in ('both','matched','five')", "if method in ('both','matched','always')"
).replace("method,4,scale", "method,5 if plan.endswith('5') else 4,scale")
p = p.replace(
    "if name in ('matched','both')", "if method in ('matched','both')"
).replace(
    "else:rules=[(method,scale,4)]",
    "else:rules=[(method,scale,5 if name.endswith('5') else 4)]",
)
p = p.replace(
    "+[('both','matched')]",
    "+[('both','matched'),('compact','compact_matched'),('compact','both'),('both','tuned5'),('both','scalar5'),('both','geometry5'),('compact','tuned5'),('compact','geometry5'),('compact','scalar5')]",
)
for stem in ("paths", "summary", "perwall", "paired"):
    p = p.replace(stem + "7", stem + "7b")
Path("compare7b.py").write_text(p)
v = (
    Path("verify7.py")
    .read_text()
    .replace("compare7", "compare7b")
    .replace("maps7", "maps8")
    .replace("designs7", "designs8")
    .replace("paths7", "paths7b")
)
v = (
    v.replace(
        "['matched','both','five']",
        "['matched','both','five','compact','compact_matched','geometry5','scalar5','tuned5']",
    )
    .replace("if name=='both':", "if name in ('both','compact'):")
    .replace("y[i],'matched'", "y[i],'matched' if name=='both' else 'compact_matched'")
)
Path("verify7b.py").write_text(v)
Path("predict7b.py").write_text(
    Path("predict7.py")
    .read_text()
    .replace("maps7", "maps8")
    .replace("designs7", "designs8")
    .replace("prior7", "prior7b")
)
Path("bands7b.py").write_text(
    Path("bands7.py")
    .read_text()
    .replace("compare7", "compare7b")
    .replace("bands7", "bands7b")
)
