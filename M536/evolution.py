"""Fresh components, constrained mating and local experiments. Scores only come from trials."""

import math, random
from collections import Counter
import numpy as np
import pop517 as pop, founders519, structure519
from pods520 import MODULES
from scipy.spatial.distance import cdist
from scipy.linalg import cho_factor, cho_solve

GROUPS = {
    "wing": "span chord taper foil inc twist sweep dihedral tip tipCamber design",
    "mount": "arch boom station pivotX pivotZ nacelle fillet local",
    "tail": "tailX tailZ tailInc tailChord elev",
    "vertical": "fin rudder finShape finTC",
    "pod": "width height shape nose after v",
    "saddle": "blend crown wingZ",
    "bridge": "rearX rearZ beamFair boomFair",
    "camera": "camX cam tiltCam",
    "duct": "podShape duct inW inH inShape boreW boreH boreShape outW outH outShape outDX outY splitPct route aX bX aY bY aZ bZ",
    "vanes": "fins finX toe finH finL finSweep",
    "drive": "spin pitch",
    "balance": "packX",
}
GROUPS = {k: v.split() for k, v in GROUPS.items()}
LIMITS = dict(pop.BOUNDS, packX=(-114, -82, 1))
BOUNDS = {k: v for k, v in LIMITS.items() if k not in ("prop", "rearProp")}
STEPS = dict(
    cam=(5, 1),
    camX=(40, 5),
    outW=(6, 1),
    outH=(3, 1),
    outDX=(14, 2),
    inW=(4, 1),
    inH=(2, 1),
    twist=(0.4, 0.05),
    inc=(0.4, 0.05),
    span=(50, 10),
    chord=(10, 2),
    tailX=(30, 6),
    tailInc=(0.4, 0.05),
    fin=(10, 2),
    elev=(0.03, 0.005),
    boom=(25, 5),
    packX=(6, 2),
    tip=(8, 2),
    nose=(0.05, 0.01),
    after=(0.04, 0.01),
    finX=(35, 5),
    toe=(4, 1),
    finH=(3, 1),
)
LABELS = {
    "arch": "ABC",
    "foil": pop.CHOICES["foil"],
    "finShape": pop.FIN_SHAPES,
    "podShape": pop.POD_SHAPES,
    "duct": pop.CHOICES["duct"],
    "spin": (-1, 1),
    "pitch": (8, 10),
    "fins": (0, 2, 4),
    "wing": ("stock", "mount", "wash", "lift", "tip"),
    "route": pop.CHOICES["route"],
}
LABELS.update({k: pop.SHAPES for k in ("inShape", "boreShape", "outShape")})


from specialists import specialists
from feasibility import fingerprint, forecast


def canonical(p):
    p = pop.normalized(p)
    if p["arch"] != "A":
        p["fillet"] = 1.0
    if p["foil"] != "G4":
        p["tipCamber"] = 1.0
    if p["finShape"] == "stock":
        p["finTC"] = 9
    d = p["design"]
    if d["wing"] == "stock":
        p["design"] = {**d, "mix": 0}
    return p


def sample(r, i):
    p = founders519.fresh(r, i)
    for group in structure519.GROUPS:
        if r.random() < 0.65:
            p.update(structure519.structure(r.choice(group), p, r, i))
    p.update(
        spin=r.choice([-1, 1]),
        pitch=r.choice([8, 10]),
        packX=r.randint(-114, -82),
        finTC=r.choice([8, 9, 10, 12]),
        finShape=r.choice(pop.FIN_SHAPES),
    )
    sections = [[0] * 4 for _ in range(6)]
    for _ in range(r.randrange(4)):
        j = r.randrange(4)
        sections[r.randrange(6)][j] = round(r.choice([-0.5, 0.5]) * [0.7, 5, 1, 1][j], 2)
    p["design"] = dict(wing=r.choice(LABELS["wing"]), mix=r.choice([0.5, 1]), sections=sections)
    if i % 7 == 0:
        p["span"] = 1300 + 100 * ((i // 7) % 6)
        p["chord"] = min(320, round(260 + (1800 - p["span"]) * 0.12))
    if i % 11 == 1:
        for k in (
            "span",
            "chord",
            "taper",
            "twist",
            "sweep",
            "dihedral",
            "inc",
            "tip",
            "nose",
            "height",
            "after",
            "blend",
            "boomFair",
            "tailInc",
        ):
            p[k] = r.choice(BOUNDS[k][:2])
    if i % 4 == 0:
        p["podShape"] = r.choice(list(MODULES))
    else:
        p.update(
            tiltCam=28,
            camX=r.choice([-350, 74, r.randint(-365, 305)]),
            cam=r.choice([0, 4, 10, 15, 20, 25, 30, r.randint(0, 12)]),
        )
        if r.random() < 0.52:
            p.update(
                fins=r.choice([2, 4]),
                finX=r.choice([295, 230, r.randint(-355, 310)]),
                finH=r.randint(13, 22),
                finL=r.randint(65, 100),
                toe=r.randint(-10, 10),
                finSweep=r.randint(10, 35),
            )
        p["duct"] = r.choice(("off", "off", "off", "fair", "scoop", "nose", "twin"))
        if p["duct"] in ("nose", "twin", "scoop"):
            twin = p["duct"] != "nose"
            p.update(
                camX=r.randint(-80, 85) if p["duct"] == "scoop" else r.randint(-360, -225),
                cam=r.randint(0, 7),
                inW=r.randint(24, 27) if p["duct"] == "scoop" else r.randint(30, 40),
                inH=r.randint(16, 22),
                boreW=21 if p["duct"] == "scoop" else r.randint(28, 38),
                boreH=r.randint(12, 16),
                outW=r.randint(18, 25) if twin else r.randint(26, 36),
                outH=r.randint(12, 18),
                outDX=r.randint(84, 128),
                outY=r.randint(26, 42),
                splitPct=r.randint(55, 76),
                route=r.choice(("arc", "arc", "line", "manual")),
                aX=r.randint(30, 49),
                bX=r.randint(68, 90),
                aZ=r.randint(-177, -150),
                bZ=r.randint(-180, -158),
            )
            for k in ["inShape", "boreShape", "outShape"]:
                p[k] = r.choice(pop.SHAPES)
    return canonical(p)


def cross(a, b, r):
    keys = r.sample(list(GROUPS), r.randint(2, 5))
    child = {**a, **{k: b[k] for group in keys for k in GROUPS[group]}}
    return canonical(child)


def tags(p):
    return [
        f"{k}={p[k]}"
        for k in ("foil", "finShape", "podShape", "arch", "fins", "duct", "spin", "pitch")
    ] + [
        "span=" + str((p["span"] - 1300) // 100),
        "sections=" + p["design"]["wing"],
        "cam=" + str(p["cam"] // 6),
    ]


def vector(p):
    flat = {**p, **{"v" + str(i): v for i, v in enumerate(p["v"])}, "wing": p["design"]["wing"]}
    return (
        [(flat[k] - lo) / (hi - lo) for k, (lo, hi, _) in BOUNDS.items()]
        + [float(flat[k] == v) * 0.65 for k, vs in LABELS.items() for v in vs]
        + [p["design"]["mix"], p["finTC"] / 4]
        + [v / [1, 5, 2, 1][i] for row in p["design"]["sections"] for i, v in enumerate(row)]
    )


def matrix(rows):
    return np.array([vector(x["p"]) for x in rows], dtype=float)


def posterior(X, train):
    # Kernel ridge / Gaussian process with a fixed RBF length and observation noise.
    if len(train) < 6:
        return np.zeros(len(X)), np.ones(len(X))
    Z = matrix(train[-256:])
    scores = np.array([a["score"] for a in train[-256:]])

    def kernel(a, b):
        return np.exp(-cdist(a, b, "sqeuclidean") / 10)

    factor = cho_factor(kernel(Z, Z) + 0.12 * np.eye(len(Z)))
    weights = cho_solve(factor, (scores - scores.mean()) / max(scores.std(), 2))
    pred = []
    sig = []
    for batch in np.array_split(X, max(1, math.ceil(len(X) / 2048))):
        k = kernel(batch, Z)
        pred.extend(k @ weights)
        sig.extend(np.sqrt(np.maximum(0, 1 - (k * cho_solve(factor, k.T).T).sum(1))))
    return np.array(pred), np.array(sig)


def elite(rows):
    valid = sorted((x for x in rows if x.get("eligible")), key=lambda x: -x["score"])
    if not valid:
        return []
    best = valid[0]
    return [
        x
        for x in valid
        if best["score"] - x["score"] <= max(1.5, min(3, best["noise"] + x["noise"]))
    ]


def election(rows):
    core = elite([x for x in rows if x.get("final")])
    extra, reasons = specialists([x for x in rows if x.get("eligible") and x.get("final")], core)
    return core + extra, reasons


def parents(history):
    # Preserve distinct near ties and one historical incumbent. HOLD cannot breed.
    if not history:
        return []
    pool, _ = election(history[-1]["rows"])
    prev = [g["leader"] for g in history if g["leader"]]
    if prev:
        pool.append(max(prev, key=lambda x: x["score"]))
    return list({x["key"]: x for x in pool}.values())


def recommend(row, k, v):
    lo, hi, step = BOUNDS[k]
    p = canonical({**row["p"], k: round(max(lo, min(hi, lo + round((v - lo) / step) * step)), 6)})
    return p


def plan(g, seed, history, n=32768):
    r = random.Random(f"{seed}-{g}")
    pool = parents(history)
    appointed = election(history[-1]["rows"])[1] if history else {}
    dedicated = list(appointed)
    counts = Counter(tag for h in history[-4:] for x in h["rows"] for tag in tags(x["p"]))
    rare = lambda p: sum(1 / math.sqrt(1 + counts[k]) for k in tags(p)) / len(tags(p))
    guides = [x for h in history[-3:] for x in h["recommendations"] if x["use"]]
    train = [x for h in history for x in h["rows"] if x.get("eligible")]
    allrows = []
    seen = {x["key"] for h in history for x in h["rows"]}
    menu = [sample(r, i) for i in range(640)]
    if pool:
        dist = cdist(matrix(pool), matrix(pool))
        weights = [
            0.5 * math.exp((x["score"] - max(y["score"] for y in pool)) / 3)
            + 0.25 * min(1, dist[i].mean() / 3)
            + 0.15 * rare(x["p"])
            + 0.10 / (1 + x["noise"])
            for i, x in enumerate(pool)
        ]

    def add(p, source, ps, guide=None):
        key = fingerprint(p)
        if key in seen:
            return
        seen.add(key)
        allrows.append(
            dict(
                id=f"g{g:03d}x{len(allrows):05d}",
                key=key,
                p=p,
                origin=source,
                parents=ps,
                guide=guide,
                heuristic=pop.heuristic(p),
            )
        )

    direct = set()
    for guide in reversed(guides):
        base = guide["base"]
        direct.add(len(allrows))
        add(
            recommend(base, guide["parameter"], guide["next"]),
            "gradient",
            [base["id"]],
            guide["parameter"],
        )
    direct.discard(len(allrows))
    attempts = 0
    while len(allrows) < n:
        attempts += 1
        if attempts > 3 * n:
            raise RuntimeError("Duplicate proposal saturation")
        a, b = r.sample(menu, 2)
        ps = []
        source = "cross"
        guide = None
        if attempts % 8 == 0:
            source = "immigrant"
            p = sample(r, attempts)
        elif guides and attempts % 5 == 1:
            rec = r.choice(guides)
            base = rec["base"]
            guide = rec["parameter"]
            child = cross(base["p"], b, r)
            p = recommend(dict(p=child), guide, rec["next"])
            if p[guide] != rec["next"]:
                continue
            ps = [base["id"]]
            source = "gradient"
        else:
            if pool and r.random() < 0.8:
                mother = r.choices(pool, weights)[0]
                a = mother["p"]
                ps = [mother["id"]]
                mates = [
                    m
                    for m in pool
                    if m["id"] != mother["id"]
                    and m["id"] not in mother["parents"]
                    and mother["id"] not in m["parents"]
                    and not set(mother["parents"]) & set(m["parents"])
                ]
                if mates and r.random() < 0.55:
                    father = r.choice(mates)
                    b = father["p"]
                    ps.append(father["id"])
            p = cross(a, b, r)
            if sum(any(a[k] != p[k] for k in keys) for keys in GROUPS.values()) < 2:
                continue
        add(p, source, ps, guide)
    X = matrix(allrows)
    # A separate, low-weight prior from *all* initial screens. Never pool
    # their scores with trimmed data, and never promote them to parents.
    early = [x for h in history[-6:] for x in h.get("screens", [])]
    signal, _ = posterior(X, early)
    mean, sigma = posterior(X, train)
    for i, x in enumerate(allrows):
        x.update(
            early_pred=float(signal[i]),
            pred=float(mean[i]),
            uncertainty=float(sigma[i]),
            mesh_forecast=forecast(x["p"]),
            priority=float(x["heuristic"] + 2 * signal[i] + 6 * mean[i] + 3 * sigma[i]),
            rare=rare(x["p"]),
        )
        # Geometric risk is only a soft bias. Independent immigrants bypass it.
        if x["origin"] == "cross":
            x["priority"] -= sum(
                0.45 if flag in ("tail_sweep", "thin_tip") else 2.5
                for flag in x["mesh_forecast"]["flags"]
            )
    offers = []
    taken = set()
    use = Counter()
    pairs = set()
    traits = Counter()
    gradient = 6 if guides else 0
    roles = (
        ["gradient"] * gradient + ["cross"] * (16 - gradient) + ["minority"] * 6 + ["immigrant"] * 4
    )
    indices = sorted(range(n), key=lambda i: -allrows[i]["priority"])
    for slot, role in enumerate(roles):
        candidate = [
            i
            for i in indices
            if i not in taken and (role == "minority" or allrows[i]["origin"] == role)
        ]
        if role == "gradient":
            candidate.sort(key=lambda i: (i not in direct, i if i in direct else 0))
        if role == "immigrant":
            r.shuffle(candidate)
            if slot == 22:
                candidate.sort(key=lambda i: not allrows[i]["p"]["fins"])
        if role == "minority":

            def priority(i):
                a = allrows[i]
                return (
                    a["priority"] * 0.12
                    + 8 * a["rare"]
                    + sum(1 / (1 + traits[t]) for t in tags(a["p"]))
                )

            candidate.sort(key=lambda i: -priority(i))

        def allowed(i):
            ps = allrows[i]["parents"]
            return all(use[a] < 5 for a in ps) and (len(ps) < 2 or tuple(sorted(ps)) not in pairs)

        candidate = [i for i in candidate if allowed(i)]
        if role == "cross" and 0 <= slot - gradient < len(dedicated):
            donor = dedicated[slot - gradient]
            candidate.sort(
                key=lambda i: (donor not in allrows[i]["parents"], len(allrows[i]["parents"]) != 2)
            )
        if not candidate:
            role = "cross"
            candidate = [
                i
                for i in indices
                if i not in taken and not allrows[i]["parents"] and allrows[i]["origin"] == "cross"
            ]
        if slot == 22:
            candidate = [i for i in candidate if allrows[i]["p"]["fins"]]
        # Disjoint retry queues prevent accidentally solving the same proposal twice.
        batch = candidate[:24]
        taken.update(batch)
        first = allrows[batch[0]]
        traits.update(tags(first["p"]))
        use.update(first["parents"])
        pairs.add(tuple(sorted(first["parents"])))
        offers.append(
            [
                {
                    **allrows[i],
                    "role": role,
                    "specialist_donors": {
                        k: appointed[k] for k in allrows[i]["parents"] if k in appointed
                    },
                }
                for i in batch
            ]
        )
    return dict(
        generation=g,
        count=n,
        offers=offers,
        train=len(train),
        early_train=len(early),
        parents=[x["id"] for x in pool],
    )


def available(x):
    p = x["p"]
    keys = set(STEPS)
    if p["podShape"] != "legacy":
        keys -= set(MODULES[p["podShape"]])
    if p["duct"] not in ("nose", "scoop", "twin"):
        keys -= set(GROUPS["duct"])
    if not p["fins"]:
        keys -= set(GROUPS["vanes"])
    return sorted(keys)


def sweep_points(parent, k, h, count):
    start = parent["p"][k]
    points = []
    for i in range(1, 12):
        for sign in (-1, 1):
            p = recommend(parent, k, start + sign * h * i)
            if p[k] != start and p[k] not in points:
                points.append(p[k])
            if len(points) == count:
                return points
    return points


def screening_signals(screens):
    """Estimate associations within the 26 same-fidelity screens, then test locally."""
    if len(screens) < 6:
        return {}
    score = np.array([x["score"] for x in screens])
    score -= score.mean()
    result = {}
    for k in sorted(STEPS):
        keep = [i for i, x in enumerate(screens) if k in available(x)]
        if len(keep) < 6:
            continue
        x = np.array([screens[i]["p"][k] for i in keep], float)
        x -= x.mean()
        y = score[keep] - score[keep].mean()
        # Shrink sparse groups. Confounding is expected in the main panel.
        result[k] = float(
            (x @ y) / max(1e-9, np.linalg.norm(x) * np.linalg.norm(y)) * len(keep) / len(screens)
        )
    return result


def experiments(g, rows, history, screens=()):
    # Use the difference from an actual parent where possible. In G1 compare
    # against the closest other G1 finalist. Attribution is a hypothesis.
    best = sorted(rows, key=lambda x: (not x["eligible"], -x["score"]))
    if not best:
        return []
    known = {x["id"]: x for h in history for x in h["rows"]}
    last = {x["parameter"]: x for h in history for x in h["recommendations"]}
    signal = screening_signals(screens)
    options = []
    for rank, x in enumerate(best):
        others = [known[a] for a in x["parents"] if a in known] or [y for y in best if y != x]
        if others:
            z = others[int(np.argmin(cdist(matrix([x]), matrix(others))))]
        else:
            z = x
        for k in available(x):
            lo, hi, _ = BOUNDS[k]
            delta = abs(x["p"][k] - z["p"][k]) / (hi - lo)
            history_gain = last.get(k, {}).get("gain", 0)
            utility = (max(x["score"] - z["score"], 0) + 1) * delta / (
                1 + rank
            ) + 0.25 * history_gain
            utility += 2 * abs(signal.get(k, 0)) / (1 + rank)
            if not x["eligible"]:
                utility *= 0.1
            options.append((utility, k, x, z))
    options.sort(key=lambda t: (not t[2]["eligible"], -t[0]))
    choices = []
    for u, k, x, z in options:
        if all(c[1] != k for c in choices):
            choices.append((u, k, x, z))
        if len(choices) == 3:
            break
    if len(choices) < 3:
        raise RuntimeError("Missing active axes")
    allocation = [4, 2] if choices[0][0] > 2 * max(0.5, choices[1][0]) else [2, 2, 2]
    tested = {a["key"] for a in [*rows, *screens]}
    slots = []
    for (u, k, x, z), count in zip(choices, allocation):
        h = last.get(k, {}).get("step", STEPS[k][0])
        # Disjoint same-parent retries, including smaller steps near a boundary.
        points = []
        for step in (h, max(STEPS[k][1], h / 2), STEPS[k][1], h * 2):
            for v in sweep_points(x, k, step, 12):
                if v not in points and fingerprint(recommend(x, k, v)) not in tested:
                    points.append(v)
        for j in range(count):
            offers = []
            for v in points[j::count]:
                p = recommend(x, k, v)
                key = fingerprint(p)
                if key in tested:
                    continue
                tested.add(key)
                offers.append(
                    dict(
                        p=p,
                        key=key,
                        role="refine",
                        origin="refine",
                        parents=[x["id"]],
                        guide=k,
                        id=f"g{g:03d}r{len(slots) + 1:02d}v{len(offers)}",
                        reference=z["id"],
                        hypothesis=u,
                        screen_association=signal.get(k),
                        step=h,
                    )
                )
            if not offers:
                # Very small discrete domains can be exhausted by prior slots.
                # Avoid a duplicate case, try another matched axis on this parent.
                for alt in available(x):
                    h2 = STEPS[alt][0]
                    for v in sweep_points(x, alt, h2, 6):
                        p = recommend(x, alt, v)
                        key = fingerprint(p)
                        if key in tested:
                            continue
                        tested.add(key)
                        offers.append(
                            dict(
                                p=p,
                                key=key,
                                role="refine",
                                origin="refine",
                                parents=[x["id"]],
                                guide=alt,
                                id=f"g{g:03d}r{len(slots) + 1:02d}v{len(offers)}",
                                reference=z["id"],
                                hypothesis=0,
                                step=h2,
                            )
                        )
                    if offers:
                        break
            if not offers:
                raise RuntimeError("No distinct refinement settings")
            slots.append(offers)
    return slots


def analysis(rows):
    recs = []
    for name, k in sorted({(x["parents"][0], x["guide"]) for x in rows if x["role"] == "refine"}):
        base = next(x for x in rows if x["id"] == name)
        panel = [base] + [
            x for x in rows if x["role"] == "refine" and x["parents"] == [name] and x["guide"] == k
        ]
        valid = [x for x in panel if x["eligible"]]
        rec = dict(
            parameter=k,
            anchor=name,
            step=panel[1]["step"],
            use=False,
            gain=0,
            samples=[
                dict(id=x["id"], value=x["p"][k], score=x["score"], eligible=x["eligible"])
                for x in panel
            ],
        )
        recs.append(rec)
        if not base["eligible"] or len(valid) < 3:
            continue
        best = max(valid, key=lambda x: x["score"])
        delta = np.array([x["p"][k] - base["p"][k] for x in valid])
        fits = {
            f: np.polyfit(delta, [x[f] for x in valid], 2).tolist()
            for f in (
                "score",
                "support",
                "reserve",
                "efficiency",
                "drag",
                "watts",
                "alpha",
                "elevator",
            )
        }
        a, b, _ = fits["score"]
        gain = best["score"] - base["score"]
        interior = a < -1e-10 and delta.min() < -b / (2 * a) < delta.max()
        h = rec["step"]
        direction = np.sign(best["p"][k] - base["p"][k])
        optimum = base["p"][k] - b / (2 * a) if interior else best["p"][k] + h * 0.5 * direction
        reliable = gain > max(0.25, base["noise"] + best["noise"])
        step = max(
            STEPS[k][1], min(2 * STEPS[k][0], h * (1.2 if reliable and not interior else 0.5))
        )
        proposal = recommend(best, k, optimum)[k]
        rec.update(
            fits=fits,
            gradient=b,
            curvature=2 * a,
            interior=bool(interior),
            gain=gain,
            step=step,
            next=proposal,
            use=bool(reliable),
            base={f: best[f] for f in ["id", "p", "parents"]},
        )
    return recs
