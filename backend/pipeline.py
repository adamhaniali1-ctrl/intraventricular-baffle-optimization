"""Private, same-origin runs. Keep study and run IDs separate from the legacy loft catalog."""

import os, sys, time, json, subprocess, threading, tempfile, shutil, hashlib, re, uuid, csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
SRC = APP / "research"
STORE = APP / ".local" / "pipeline"
STUDIES = ("000", "025", "035", "034")
LOCK = threading.RLock()
POOL = ThreadPoolExecutor(2, thread_name_prefix="Plan")
tasks = {}
limits = {
    r["key"]: float(r["cap"])
    for r in csv.DictReader((SRC / "generator/decisions65.csv").open())
}


def revision():
    h = hashlib.sha256()
    for f in sorted(SRC.rglob("*")):
        if f.is_file() and f.suffix in {
            ".py",
            ".cpp",
            ".so",
            ".csv",
            ".npy",
            ".npz",
            ".json",
            ".pt",
        }:
            h.update(str(f.relative_to(SRC)).encode())
            h.update(f.read_bytes())
    for folder in ["Prediction", "Scenarios", "FullMRI"]:
        for f in sorted((APP / "engine" / folder).glob("*.json")):
            h.update(f.read_bytes())
    return h.hexdigest()[:16]


VERSION = revision()


def state(k):
    if k not in STUDIES:
        raise LookupError
    with LOCK:
        if k in tasks:
            return dict(tasks[k])
        ref = STORE / k / "current.json"
        if ref.exists():
            obj = json.loads(ref.read_text())
            if (
                obj.get("revision") == VERSION
                and (ref.parent / obj["run"] / "result.json").is_file()
            ):
                tasks[k] = obj
                return dict(obj)
        return dict(study=k, state="idle", stage=0, cap=limits[k], revision=VERSION)


def start(k, data):
    cap = data.get("cap")
    if cap is not None and (type(cap) not in (float, int) or not 0 < cap <= 10):
        raise ValueError
    with LOCK:
        current = state(k)
        if current["state"] in ("running", "queued"):
            return current
        obj = dict(
            study=k,
            state="queued",
            stage=0,
            run=uuid.uuid4().hex,
            revision=VERSION,
            cap=limits[k] if cap is None else cap,
            message="Queued for local processing",
        )
        tasks[k] = obj
        POOL.submit(process, k, obj)
        return dict(obj)


def process(k, obj):
    base = STORE / k
    job = base / obj["run"]

    def update(**kw):
        with LOCK:
            obj.update(kw)

    try:
        job.mkdir(parents=True, mode=0o700)
        update(
            state="running", stage=1, message="Opening full MRI", started=time.time()
        )
        env = dict(
            os.environ,
            OPENBLAS_NUM_THREADS="1",
            VECLIB_MAXIMUM_THREADS="1",
            OMP_NUM_THREADS="1",
        )
        for stage, args in [
            ("rim_stage.py", [job / "rim.json"]),
            ("plan_stage.py", [job, str(obj["cap"])]),
        ]:
            with (job / "worker.log").open("a") as log:
                proc = subprocess.Popen(
                    [sys.executable, "-Bu", str(SRC / stage), k, *args],
                    cwd=APP,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    env=env,
                )
                timer = threading.Timer(600, proc.kill)
                timer.start()
                try:
                    for line in proc.stdout:
                        log.write(line)
                        log.flush()
                        if re.match(r"^[123]\|", line):
                            update(stage=int(line[0]), message=line[2:].strip())
                    if proc.wait():
                        raise RuntimeError("Worker failed")
                finally:
                    timer.cancel()
        result = json.loads((job / "result.json").read_text())
        assert (
            result["study"] == k
            and result["consistent"]
            and result["cap"] == obj["cap"]
        )
        done = dict(
            obj, state="ready", stage=4, message=result["status"], ended=time.time()
        )
        result.update(run=done["run"], revision=VERSION, finished=done["ended"])
        (job / "result.json").write_text(json.dumps(result, allow_nan=False))
        tmp = job / "current.tmp"
        tmp.write_text(json.dumps(done))
        os.replace(tmp, base / "current.json")
        update(**done)
        # Preserve the previous run for an already open tab. Only remove old generated runs.
        prior = sorted(
            (
                p
                for p in base.iterdir()
                if re.fullmatch("[0-9a-f]{32}", p.name)
                and p != job
                and (p / "result.json").exists()
            ),
            key=lambda q: q.stat().st_mtime,
            reverse=True,
        )
        for p in prior[1:]:
            shutil.rmtree(p, ignore_errors=True)
    except Exception as exc:
        detail = (
            (job / "worker.log").read_text()[-1000:]
            if (job / "worker.log").exists()
            else str(exc)
        )
        print("Pipeline error", k, detail, flush=True)
        message = "Run stopped. See the local launcher log. No result released."
        if "ModuleNotFoundError" in detail:
            message = (
                "Python dependency missing. See the launcher for the package name."
            )
        if "MRI identity mismatch" in detail:
            message = "MRI identity mismatch. Review the case files."
        update(state="failed", message=message)


def artifact(k, run, name):
    if (
        k not in STUDIES
        or not re.fullmatch("[0-9a-f]{32}", run)
        or not re.fullmatch(r"(?:result|wall|rim|[BCU][0-9]{1,4})", name)
    ):
        raise LookupError
    root = STORE / k / run
    if not (root / "result.json").is_file() or not (root / (name + ".json")).is_file():
        raise LookupError
    if json.loads((root / "result.json").read_text())["revision"] != VERSION:
        raise LookupError
    return (root / (name + ".json")).read_bytes()
