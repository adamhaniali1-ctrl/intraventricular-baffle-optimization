from pathlib import Path
import zipfile, tempfile, sys, subprocess, shutil

dest = Path("../../outputs")
for f in [Path("Baffle-Stage-6.5.pdf"), Path("preview65/Baffle-Stage-6.5.html")]:
    shutil.copyfile(f, dest / f.name)
file = dest / "Baffle-Stage-6.5-Experiments.zip"
with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
    for f in Path(".").iterdir():
        if not f.is_file() or f.name in ("e65.py", "inspect65.py", "package65.py"):
            continue
        if f.name in "Baffle-Stage-6.5.pdf README.md compile.sh flow.cpp scanwide.py rim6.py ranked.csv fine.csv".split() or (
            "65" in f.name and f.suffix in [".py", ".html", ".csv", ".json"]
        ):
            z.write(f)
    for parent in [
        "base",
        "fits",
        "Prediction",
        "Scenarios",
        "cases",
        "tiles",
        "proposals",
        "preview65",
    ]:
        for f in Path(parent).rglob("*"):
            if f.is_file() and not f.name.startswith(".") and f.suffix != ".pyc":
                z.write(f)
with tempfile.TemporaryDirectory() as d, zipfile.ZipFile(file) as z:
    assert z.testzip() is None
    z.extractall(d)
    print(len(z.namelist()), file.stat().st_size)

    def run(*cmd):
        subprocess.run(cmd, cwd=d, check=True)

    run(sys.executable, "verify65.py")
    run("sh", "compile.sh")
    run(
        sys.executable,
        "-c",
        """from summary65 import *
row=next(a for a in json.load(open('rerun65.json')) if a['key']=='025' and a['D']==4 and a['side']=='A' and a['index']==0 and a['wall']==1)
n,t,amp=config('025')
new=solve65(('025',n,sources['025'],t,amp,1,4,'A',[0],'verification'))[0]
assert new['passed'] and abs(new['value']-row['value'])<1e-6
print(new['value'],row['value'])""",
    )
