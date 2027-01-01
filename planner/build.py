"""Assemble the standalone planner from source and the checksummed study bundle."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = ("render", "sheet", "slices", "dicom-parser", "workspace", "routes", "export", "import")


def source(name):
    return (HERE / name).read_bytes().decode("utf-8")


def build(bundle):
    packed = bundle.read_bytes()
    if hashlib.sha256(packed).hexdigest() != source("studies.sha256").split()[0]:
        raise ValueError("Unexpected study bundle. Use studies.json.gz from release v1.0.0.")
    data = gzip.decompress(packed).decode("utf-8")
    blobs = json.loads(data)
    for case in ("000", "025", "034", "035"):
        for item in ("meta", "mesh", "labels", "vsd", "volume", "routes"):
            if case + item not in blobs:
                raise ValueError(f"Missing {case}{item}")
    scripts = "const embedded=" + data + ";\n" + "".join(source(s + ".js") for s in SCRIPTS)
    css = source("viewer.css").replace("/*@fonts*/", source("fonts.css"))
    return source("template.html").replace("/*@css*/", css).replace("/*@scripts*/", scripts)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bundle", type=Path)
    cli.add_argument("--output", type=Path, default=Path("Surgical-Baffle-Planner.html"))
    args = cli.parse_args()
    if args.output.suffix.lower() != ".html" or args.output.resolve() == HERE / "template.html":
        cli.error("Choose an output .html file outside the source template.")
    args.output.write_bytes(build(args.bundle).encode("utf-8"))
    print(args.output)
