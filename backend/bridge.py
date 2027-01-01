"""Fixed study allowlist and atomic, content-keyed local Slicer output."""

import hashlib, threading, subprocess, tempfile, os, shutil, sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / "engine"
keys = ("034", "000", "025", "035")
locks = {k: threading.Lock() for k in keys}
runtime = os.environ.get("SLICER_CONTENTS", "/Applications/Slicer.app/Contents")


def outputs(key):
    if key not in keys:
        raise LookupError()
    if not (Path(runtime) / "bin/python-real").is_file():
        raise RuntimeError(
            "Slicer 5.12 not found. Check SLICER_CONTENTS or install Slicer in Applications."
        )
    digest = hashlib.sha256()
    for p in sorted(
        [
            *source.glob("*.py"),
            source / "run.sh",
            source / "Cases/index.json",
            source / "Scenarios" / (key + ".json"),
            source / "Prediction" / (key + ".json"),
            source / "FullMRI/sources.json",
        ]
    ):
        digest.update(p.read_bytes())
    for p in (source / "Cases" / (key + ".npz"), Path(runtime) / "bin/python-real"):
        digest.update(str(p.stat().st_mtime_ns).encode())
    cache = root / ".local" / "slicer" / digest.hexdigest()[:16]
    dest = cache / key
    with locks[key]:
        if not (dest / "study").is_file():
            cache.mkdir(parents=True, exist_ok=True)
            tmp = Path(tempfile.mkdtemp(dir=cache))
            try:
                task = subprocess.run(
                    ["/bin/sh", str(source / "run.sh"), key, str(tmp)],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    timeout=480,
                )
                print(task.stdout.decode(errors="replace")[-2000:], flush=True)
                if task.returncode:
                    raise RuntimeError(
                        "Slicer reconstruction failed. Check the local launcher log."
                    )
                if not dest.exists():
                    os.rename(tmp, dest)
            except subprocess.TimeoutExpired:
                raise RuntimeError("Slicer processing timed out. Retry this study.")
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
    return dest


if __name__ == "__main__":
    for k in keys:
        print(outputs(k), flush=True)
