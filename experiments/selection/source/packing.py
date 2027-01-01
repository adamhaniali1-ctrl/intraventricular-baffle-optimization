from enumerate_pool import *


def upper(D, threshold):
    # Proper coloring of graph with edges for large distances. Each group
    # has pairwise distances below threshold, bounding any separated subset.
    N = len(D)
    close = D < threshold
    order = np.argsort(close.sum(1), kind="stable")
    ok = np.empty((N, N), bool)
    size = 0
    label = np.zeros(N, int)
    for i in order:
        may = np.flatnonzero(ok[:size, i])
        if len(may):
            j = may[0]
            ok[j] &= close[i]
        else:
            j = size
            ok[j] = close[i]
            size += 1
        label[i] = j
    assert all(D[np.ix_(label == j, label == j)].max() < threshold for j in range(size))
    return size, label


def counts():
    totals = []
    for k in valid_keys:
        r = rows(k + "-pool")
        D = np.load(k + "-D.npy").astype(float)
        seq = np.load(k + "-seq.npy")
        print(k, "fixed", sum(int(q["rail"]) == config(k)[0] for q in r))
        groups = []
        for threshold in [0.05, 0.075, 0.10, 0.125, 0.15, 0.20, 0.25]:
            chosen = []
            for i in seq:
                if chosen and D[i, chosen].min() < threshold:
                    break
                chosen.append(i)
            u, L = upper(D, threshold)
            groups.append(L)
            totals.append(
                dict(
                    key=k,
                    count=len(D),
                    distance=threshold,
                    separated=len(chosen),
                    upper=u,
                )
            )
            print(k, threshold, len(chosen), u, flush=True)
        np.savetxt(
            k + "-clusters.csv",
            np.array(groups).T,
            fmt="%d",
            delimiter=",",
            header="5,7.5,10,12.5,15,20,25",
            comments="",
        )
    csvwrite("packing.csv", totals)


if __name__ == "__main__":
    counts()
