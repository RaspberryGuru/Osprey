"""Fresh airframes. All variable aerodynamic blocks originate here or in the
wing/structure samplers. No fitted geometry or previous winners are imported."""

import random
import wing519, structure519
import pop517 as pop

MISSION = dict(
    foam=0.55, skin=0.55, infill=0.035, battery=850, fpga=500, packX=-96, tilt=0, **pop.DRIVE
)


def fresh(rng, i, shape=None, pair=False):
    r = rng.randint
    # Fixed items are the mission, manufacturing assumptions and propulsion.
    p = dict(**MISSION, **pop.POD)
    p.update(
        tip=r(18, 63),
        tipCamber=r(75, 115) / 100,
        nose=r(96, 119) / 100,
        shape=r(282, 337) / 100,
        width=r(101, 106) / 100,
        height=r(100, 105) / 100,
        after=r(90, 106) / 100,
        blend=r(124, 160) * 2 + 1,
        wingZ=r(-124, -112) / 2,
        crown=r(0, 12) / 2,
        tailX=r(399, 434) * 2,
        tailZ=-78,
        tailInc=r(18, 55) / 20,
        tailChord=r(97, 121),
        elev=r(52, 67) / 200,
        fin=r(126, 169),
        rudder=r(26, 38),
        boomFair=r(6, 18) / 20,
        beamFair=r(82, 118) / 100,
        nacelle=r(93, 112) / 100,
        fillet=r(94, 117) / 100,
        local=r(1, 14) / 4,
        rearX=r(538, 557),
        rearZ=r(-34, -20),
        v=[r(-60, 60) / 100 for _ in range(6)],
    )
    arch = "continuous-boom" if pair else rng.choice(structure519.GROUPS[0])
    p.update(structure519.structure(arch, p, rng, i))
    p.update(wing519.wing(shape or rng.choice(wing519.FAMILIES), p, rng, i))
    return pop.normalized(p)


def experiment(seed=520):
    # Same new airframe for both cases; the treatments differ only on the belly.
    p = fresh(random.Random(seed), 11, "long-wing", pair=True)
    q = pop.normalized(
        {
            **p,
            "duct": "nose",
            "inW": 40,
            "inH": 21,
            "boreW": 38,
            "boreH": 14,
            "outW": 36,
            "outH": 16,
            "outDX": 100,
            "camX": -350,
            "cam": 4,
            "tiltCam": 28,
            "finX": 295,
            "fins": 4,
        }
    )
    return p, q
