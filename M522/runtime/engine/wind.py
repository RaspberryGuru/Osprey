"""Closed-ground-track and frozen-state gust tests for Osprey G025.

All directions are wind FROM relative to outbound ground track (routes) or
initial flight heading (gusts), clockwise viewed from above. No CFD is run.
"""
import csv
from functools import lru_cache
import json
from math import asin, atan, atan2, cos, degrees, floor, fsum, hypot, isfinite
from math import pi, radians, sin, sqrt
from pathlib import Path

HERE = Path(__file__).resolve().parent
TAS, LEG, R, LAPS, AGL = 15., 200., 100., 20, 60.
G = 9.80665
OTHER_SECONDS = 180.
DEFAULT_EXTRA = 25.  # Wh, assumed across all vertical flight and both transitions
DEFAULT_PREMIUM = .10  # applied to modeled total battery power only during arcs
BUDGET_WH = 216*.9*.8 - 2


def check(*values):
    if not all(type(x) in (int, float) and isfinite(x) for x in values):
        raise ValueError('Expected finite scalar inputs')


def heading(tas, wind, angle_rad):
    """Ground speed and heading correction in radians. Speeds in m/s."""
    check(tas, wind, angle_rad)
    if not 0 <= wind < tas:
        raise ValueError('At least one heading on a circuit is unreachable')
    cross = wind*sin(angle_rad)
    a = sqrt((tas-cross)*(tas+cross))
    return a-wind*cos(angle_rad), asin(cross/tas)


@lru_cache(maxsize=256)
def lap(wind_kmh, from_deg, tas=TAS, leg_m=LEG, radius_m=R, segments=360):
    """Two equal straights plus two semicircles, integrated in heading space.

    Unreachable or invalid tracks raise ValueError before scoring. Distinguish
    feasibility of this idealization from performance on an actual aircraft.
    """
    check(leg_m, radius_m, from_deg, wind_kmh, tas)
    if radius_m <= 0 or leg_m <= 0 or type(segments) is not int or segments < 16:
        raise ValueError('Positive dimensions and at least 16 panels required')
    w, a = wind_kmh/3.6, radians(from_deg)
    out, crab = heading(tas, w, a)
    back, _ = heading(tas, w, a+pi)
    step = pi/segments
    def seconds(start):
        return fsum(radius_m*step/heading(tas,w,a-start-step*(j+.5))[0]
                    for j in range(segments))
    t1, t2 = seconds(0), seconds(pi)
    straight = leg_m/out + leg_m/back
    time = straight+t1+t2
    distance = 2*leg_m + 2*pi*radius_m
    # Max TAS * heading rate occurs on the downwind tangent.
    peak = degrees(atan((tas+w)**2/(G*radius_m)))
    return dict(wind_kmh=wind_kmh, from_deg=from_deg, out_m_s=out, back_m_s=back,
                crab_deg=degrees(crab), lap_s=time, lap_m=distance,
                straight_s=straight, turn_s=t1+t2, second_half_s=leg_m/back+t2,
                peak_bank_deg=peak, factor=time*tas/distance)


def energy(power_W, leg_record, laps=LAPS, extra_Wh=DEFAULT_EXTRA,
           turn_premium=DEFAULT_PREMIUM, reserve=.2):
    """Apply a power scenario to a complete ground track. Surplus retains reserve."""
    check(power_W, extra_Wh, turn_premium, reserve)
    if not (power_W > 0 and type(laps) is int and laps>0 and extra_Wh>=0
            and turn_premium>=0 and 0<=reserve<1):
        raise ValueError('Invalid mission')
    available = 216*.9*(1-reserve)-2
    if available<0:
        raise ValueError("Reserve leaves insufficient ground energy")
    t, turn = leg_record['lap_s'], leg_record['turn_s']
    check(t, turn)
    if not 0<turn<t:
        raise ValueError('Invalid leg timing')
    equiv_h = (t+turn_premium*turn)/3600
    cost = power_W*equiv_h
    demand = laps*cost+extra_Wh
    max_laps = max(0, floor((available-extra_Wh)/cost + 1.e-12))
    return dict(wind_kmh=leg_record['wind_kmh'], from_deg=leg_record['from_deg'],
                airborne_min=(OTHER_SECONDS+laps*t)/60,
                required_Wh=demand, margin_Wh=available-demand,
                max_laps=max_laps, max_airborne_min=(OTHER_SECONDS+max_laps*t)/60 if max_laps else 0.,
                break_even_W=max(0.,available-extra_Wh)/(laps*equiv_h),
                extra_budget_Wh=available-laps*cost, available_Wh=available)


def gust(from_deg, peak_kmh=30., start_kmh=0., alpha_deg=0., tas=TAS, vertical_m_s=0.):
    """Peak inflow before vehicle response, not steady trim.

    Start with vehicle TAS along the initial heading. At frozen ground velocity
    only the change between initial and peak wind affects relative flow.
    U_body is air velocity in body axes (+aft, +starboard, +up).
    """
    check(from_deg, peak_kmh, start_kmh, alpha_deg, tas, vertical_m_s)
    if not 0<=start_kmh<=peak_kmh or tas<=0:
        raise ValueError('Invalid initial or peak wind')
    w = (peak_kmh-start_kmh)/3.6
    a, b = radians(from_deg), radians(alpha_deg)
    f, y, z = tas + w*cos(a), -w*sin(a), vertical_m_s
    x, up = f*cos(b)-z*sin(b), f*sin(b)+z*cos(b)
    speed = hypot(x,y,up)
    if speed <= 1.e-12 or hypot(x,up)<=1.e-12:
        raise ValueError('Undefined inflow angle')
    return dict(from_deg=from_deg, speed_m_s=speed, q_ratio=(speed/tas)**2,
                beta_flow_deg=degrees(atan2(y,hypot(x,up))), alpha_deg=degrees(atan2(up,x)),
                U_body_m_s=[x,y,up])


def pulse(t, rise_s, hold_s):
    """0–1–0 raised-cosine wind envelope with equal rise and fall times."""
    check(t, rise_s, hold_s)
    if rise_s<=0 or hold_s<0:
        raise ValueError('Invalid pulse duration')
    u = max(0.,min(1.,t/rise_s,(2*rise_s+hold_s-t)/rise_s))
    return .5*(1-cos(pi*u))


def route_grid():
    return [lap(0,0)]+[lap(w,d) for w in (15,30) for d in (0,45,90,135,180)]


def build(path=None):
    if path is None:
        path = HERE/'evidence'/'comparison.csv'
        if not path.is_file():
            path = HERE.parent/'M5184'/'evidence'/'comparison.csv'
    with Path(path).open() as f:
        rows = list(csv.DictReader(f))
    if len(rows)!=6 or {r['case'] for r in rows}!={'s10c','s10cw2','r10c','r10cw2','s8c','r8c'}:
        raise ValueError('Unexpected panel')
    steady = route_grid()
    cases={}
    for r in rows:
        if (r['trim_pass']!='True' or float(r['speed_m_s'])!=TAS or
            abs(float(r['drive_585_W'])+40-float(r['total_585_W']))>1.e-7):
            raise ValueError('Power or trim evidence inconsistent')
        power=float(r['total_585_W'])
        cases[r['case']]=dict(power_W=power, routes=[energy(power,row) for row in steady],
                              wind_grade=None, gust_grade=None)
    ref=next(r for r in rows if r['case']=='s10c')
    if ref['direction']!='standard' or ref['prop']!='apce_12x10' or ref['mesh']!='primary':
        raise ValueError('Primary gust case changed')
    alpha = float(ref['body_alpha_deg'])
    def peaks(start):
        return [gust(d,start_kmh=start,alpha_deg=alpha) for d in range(0,360,30)]
    gusts = peaks(0)
    # This heading maximizes the magnitude of horizontal sideslip when wind < TAS.
    critical = degrees(pi/2+asin((30/3.6)/TAS))
    extreme = [gust(d,alpha_deg=alpha) for d in (critical,360-critical)]
    critical15 = degrees(pi/2+asin((15/3.6)/TAS))
    schedule = dict(from_deg=[p['from_deg'] for p in gusts]+[p['from_deg'] for p in extreme]+[critical15,360-critical15],
                    starting_wind_kmh=[0,15], peak_horizontal_kmh=30,
                    rise_s=[.25,1.,2.], hold_s=[0.,2.], decay='same as rise', observe_after_s=5.,
                    response='open', initial_alpha_deg=alpha, source='s10c', vertical_target=None)
    sensitivity = [dict(extra_Wh=extra,turn_premium=prem,reserve=reserve,
                        **energy(cases['s10c']['power_W'],lap(30,0),extra_Wh=extra,
                                 turn_premium=prem,reserve=reserve))
                   for extra in (0,25,50) for prem in (0,.10,.20) for reserve in (.10,.20,.30)]
    return dict(track=dict(leg_m=LEG,radius_m=R,altitude_m=AGL,laps=LAPS,lap_m=steady[0]['lap_m'],
                           tas=TAS,extra_Wh=DEFAULT_EXTRA,turn_premium=DEFAULT_PREMIUM,
                           max_horizontal_radius_m=LEG/2+R, observer_slant_m=hypot(LEG/2+R,AGL),
                           reserve=.2,available_Wh=BUDGET_WH,noncruise_s=OTHER_SECONDS),
                assumptions='Illustrative ground circuit and energy scenarios. Neither VLOS nor gust response verified.',
                sign='Wind FROM, clockwise. 0 headwind, 90 from starboard. Positive beta_flow is air toward starboard.',
                cases=cases, steady=steady, sensitivity=sensitivity, schedule=schedule, gusts=gusts,
                max_sideslip_peaks=extreme, gusts_from_15=peaks(15))


if __name__=='__main__':
    report=build()
    (HERE/'wind.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    for leg,route in zip(report['steady'],report['cases']['s10c']['routes']):
        print(f"{leg['wind_kmh']:2} km/h  {leg['from_deg']:3}°   {leg['lap_s']:.2f} s/lap  "
              f"{leg['peak_bank_deg']:.2f}° peak bank   {route['required_Wh']:.2f} Wh   "
              f"{route['margin_Wh']:+.2f} Wh  {route['max_laps']} complete laps")
