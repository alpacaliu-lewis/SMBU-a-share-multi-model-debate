"""Original stock-level rules. Scores are integer percentages at input."""


def score(a):
    return sum(i[0] for i in a) / 3


def gap(a):
    return max(v[0] for v in a) - min(v[0] for v in a)


def opp(a):
    return min(v[0] for v in a) < 50 < max(v[0] for v in a)


def choose(d, k):
    order = sorted(d, key=lambda u: (round(d[u], 8), u))
    return sorted(order[:k]), sorted(order[-k:])


def screen(a, cut):
    b = {u: score(z) for u, z in a.items()}
    prev = {k: choose(b, k) for k in [1, 3]}
    res = {}
    for uid, notes in a.items():
        v = {"wide": gap(notes) > cut, "cross": opp(notes), "k1": False, "k3": False}
        for j in range(3):
            alt = b | {uid: sum(p[0] for i, p in enumerate(notes) if i != j) / 2}
            for k in [1, 3]:
                if choose(alt, k) != prev[k]:
                    v["k" + str(k)] = True
        res[uid] = v
    return res
