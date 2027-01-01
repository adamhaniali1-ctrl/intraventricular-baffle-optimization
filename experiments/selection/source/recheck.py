# Run in a fresh copy of the diversity archive, beside simulate_pool.py.
from simulate_pool import batch, rows

if __name__ == "__main__":
    records = []
    for k in ["000", "025", "035"]:
        g = sorted(
            (a for a in rows("designs") if a["key"] == k),
            key=lambda a: (-float(a["roomB"]), a["id"]),
        )[:4]
        for a in g:
            if a["set"] == "expanded":
                n, j = a["id"].split("/")
                records.append(
                    dict(key=k, rail=n, source=j, amplitude=a["height_scale"])
                )
    print(records, flush=True)
    batch(records, [0, 1], "recheck", workers=4)
