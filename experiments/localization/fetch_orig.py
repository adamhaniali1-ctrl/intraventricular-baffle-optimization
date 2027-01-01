import hashlib, json, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TEST = [20, 31, 42, 49, 38, 48, 27, 56, 28, 40, 46, 59]
TRAIN = [i for i in range(60) if i not in TEST]


def fetch(folder):
    folder.mkdir(exist_ok=True)
    manifest = json.load(open(Path(__file__).with_name("orig_hashes.json")))

    def get(name):
        p = folder / name

        def valid(x):
            return (
                x.is_file()
                and hashlib.sha256(x.read_bytes()).hexdigest() == manifest[name]
            )

        if valid(p):
            return True
        if p.exists():
            raise RuntimeError("Mismatched file " + name)
        with tempfile.TemporaryDirectory(dir=folder) as tmp:
            tmp = Path(tmp) / name
            for ext in ["", "?download=true"]:
                job = subprocess.run(
                    [
                        "curl",
                        "-fLsS",
                        "--max-time",
                        "150",
                        "--proto",
                        "=https",
                        "-o",
                        str(tmp),
                        "https://huggingface.co/datasets/MedOtter/HVSMR-2.0/resolve/main/orig/"
                        + name
                        + ext,
                    ],
                    capture_output=True,
                )
                if not job.returncode and valid(tmp):
                    tmp.replace(p)
                    print("verified", name, flush=True)
                    return True
            print("unavailable", name, job.stderr.decode()[:125], flush=True)
            return False

    priority = [0, 4, 16, 25, 30, 32, 33, 34, 35, 39, 41, 43, 47]
    order = TEST + priority + [i for i in TRAIN if i not in priority]
    with ThreadPoolExecutor(5) as pool:
        results = list(
            pool.map(
                get,
                [
                    f"pat{k}_orig{suffix}.nii.gz"
                    for k in order
                    for suffix in ("", "_seg")
                ],
            )
        )
    print(sum(results), "files verified")


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
