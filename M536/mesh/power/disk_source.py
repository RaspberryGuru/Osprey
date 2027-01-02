"""M5.18.2. Conservative annular loads on cell centres, in SI units.

The exported source acts on the fluid. See DISK.md for signs and limits.
Requires Python 3 and NumPy. No CFD solver is invoked.
"""
import argparse
import json
from pathlib import Path
import numpy as np


def _weights(base, columns):
    """Positive quadrature weights closest to base in relative entropy.

    Require the weighted mean of each dimensionless column to vanish.
    Rank-deficient (e.g. planar) supports are permitted when consistent.
    """
    features = np.column_stack(columns)
    b = base / base.sum()
    w = b
    for _ in range(30):
        mean = w @ features
        err = np.linalg.norm(mean)
        if err < 2e-12:
            if 1.0 / (w @ w) < 8 - 1e-8 or np.max(w / b) > 20:
                raise ValueError("unbalanced support requires excessive redistribution")
            return w
        c = features - mean
        cov = (c.T * w) @ c
        delta = features @ np.linalg.lstsq(cov, mean, rcond=1e-12)[0]
        # Damped Newton step on the normalized positive weights.
        for k in range(18):
            log_step = -delta * (0.5**k)
            trial = w * np.exp(np.maximum(-100.0, log_step - log_step.max()))
            trial /= trial.sum()
            if np.linalg.norm(trial @ features) < err:
                w = trial
                break
        else:
            break
    raise ValueError("cannot centre a positive source on this support")


def _check_ring(x, y, z, r, vol, outer, half):
    if len(r) < 12:
        raise ValueError("fewer than 12 cell centres in a loaded annulus")
    angle = np.sort(np.arctan2(z, y))
    gap = float(np.max(np.diff(np.r_[angle, angle[0] + 2*np.pi])))
    if gap > np.pi/2 + 1e-10:
        raise ValueError("angular gap exceeds 90 degrees")
    # Half-open radial annuli. Raised cosine over the axial slab.
    s = x / half
    base = vol * np.cos((np.pi/2)*s)**2
    if np.any(base <= 0) or not np.isfinite(base.sum()):
        raise ValueError("invalid quadrature weights")
    axial = _weights(base, [y / outer, z / outer, s])
    # Also cancel cross-axis moments from swirl away from the disk plane.
    swirl = _weights(base, [y/r, z/r, s*y/r, s*z/r, s])
    return axial, swirl, np.degrees(gap), base.sum()


def _audit(f, rel, thrust, q):
    total = f.sum(axis=0)
    moment = np.cross(rel, f).sum(axis=0)
    df = total - np.array([thrust, 0.0, 0.0])
    dm = moment - np.array([q, 0.0, 0.0])
    fe, me = np.linalg.norm(df), np.linalg.norm(dm)
    if not np.isfinite([fe, me]).all() or fe > 1e-9*max(1., abs(thrust)) or me > 1e-9*max(1., abs(q)):
        raise ValueError("source failed force or moment conservation")
    return dict(force_N=total.tolist(), moment_Nm=moment.tolist(),
                target_thrust_N=thrust, target_signed_torque_Nm=q,
                force_error_N=float(fe), moment_error_Nm=float(me))


def map_disks(config, centers, volumes, thickness=0.020):
    """Return dense source fields, zero-based indices and per-ring audits.

    centers is an (N,3) array in metres. volumes is (N,) in cubic metres.
    thickness is the total streamwise spread, in metres.
    """
    C = np.asarray(centers, dtype=np.float64)
    V = np.asarray(volumes, dtype=np.float64)
    if (C.ndim != 2 or C.shape[1] != 3 or not len(C) or V.shape != (len(C),)
            or not np.isfinite(C).all() or not np.isfinite(V).all() or (V <= 0).any()):
        raise ValueError("expected finite centers (N,3) and positive volumes (N,)")
    rho = float(config['rho'])
    half = float(thickness) / 2
    if not np.isfinite([rho, half]).all() or min(rho, half) <= 0:
        raise ValueError("density and thickness must be finite and positive")
    disks = config['disks']
    if not isinstance(disks, list) or not disks:
        raise ValueError("expected one or more cruise disks")
    force = np.zeros_like(C)
    owner = np.full(len(C), -1, dtype=np.int32)
    index = owner.copy()
    audit, ids = [], set()
    for i, disk in enumerate(disks):
        name = disk['id']
        if not isinstance(name, str) or not name or name in ids:
            raise ValueError("disk id must be a nonempty unique string")
        ids.add(name)
        center = np.asarray(disk['center'], dtype=float)
        T, Q, spin = (float(disk[k]) for k in ('thrust', 'torque', 'spin'))
        if (center.shape != (3,) or not np.isfinite(center).all()
                or not np.isfinite([T,Q]).all() or min(T,Q) < 0 or spin not in (-1,1)):
            raise ValueError(f"{name} requires finite center, nonnegative totals, spin ±1")
        rings = disk['rings']
        if not isinstance(rings, list) or not rings:
            raise ValueError(f"{name} has no radial loads")
        vals = np.array([[row[k] for k in ('r0','r1','dT','dQ')] for row in rings], dtype=float)
        if (not np.isfinite(vals).all() or np.any(vals[:,0] < 0)
                or np.any(vals[:,1] <= vals[:,0]) or np.any(vals[1:,0] < vals[:-1,1] - 1e-12)):
            raise ValueError(f"{name} has invalid or overlapping annuli")
        # Canonicalize round-off at shared edges so no centre is assigned twice.
        for j in range(1,len(vals)):
            if abs(vals[j,0] - vals[j-1,1]) <= 1e-12:
                vals[j,0] = vals[j-1,1]
        if not np.allclose(vals[:,2:].sum(axis=0), [T,Q], rtol=1e-10, atol=1e-11):
            raise ValueError(f"{name} annular loads disagree with disk totals")
        ix = np.flatnonzero(np.abs(C[:,0] - center[0]) < half)
        R = np.hypot(C[ix,1]-center[1], C[ix,2]-center[2])
        detail = []
        for j, (inner, outer, dT, dQ) in enumerate(vals):
            local = np.flatnonzero((R >= inner) & (R < outer) & (R > 0))
            p = ix[local]
            if not dT and not dQ:
                detail.append(dict(index=j, cells=0, unloaded=True))
                continue
            if (owner[p] >= 0).any():
                raise ValueError("disk source cells overlap")
            rel = C[p] - center
            x,y,z = rel.T
            r = R[local]
            try:
                w, u, gap, quad = _check_ring(x, y, z, r, V[p], outer, half)
            except ValueError as err:
                raise ValueError(f"{name}, annulus {j}: {err}") from err
            # Force basis vectors (+X) and (+X cross r_hat).
            tangential = (spin*dQ / (u @ r)) * u
            f = np.column_stack((w*dT, -tangential*z/r, tangential*y/r))
            force[p], owner[p], index[p] = f, i, j
            volume_ratio = quad / (np.pi*(outer**2-inner**2)*half)
            detail.append(dict(index=j, cells=len(p), max_gap_deg=float(gap),
                               quadrature_volume_ratio=float(volume_ratio),
                               **_audit(f,rel,dT,spin*dQ)))
        p = np.flatnonzero(owner==i)
        audit.append(dict(id=name, center_m=center.tolist(), cells=len(p), rings=detail,
                          **_audit(force[p],C[p]-center,T,spin*Q)))
    density = force / V[:,None]
    acceleration = density/rho
    if not np.isfinite(acceleration).all() or not np.isfinite(density).all():
        raise ValueError("nonfinite source density")
    return dict(force_N=force, force_density_N_m3=density, acceleration_m_s2=acceleration,
                disk_index=owner, ring_index=index, diagnostics=audit)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('config', type=Path, help='M5.18.2 disk-source JSON')
    p.add_argument('mesh', type=Path, help='NPZ arrays centers (N,3) and volumes (N,), SI')
    p.add_argument('output', type=Path, help='new NPZ file, preserving cell order')
    p.add_argument('--thickness', type=float, default=.02, help='total slab thickness, metres')
    args=p.parse_args()
    try:
        cfg=json.loads(args.config.read_text())
        with np.load(args.mesh, allow_pickle=False) as mesh:
            result=map_disks(cfg,mesh['centers'],mesh['volumes'],args.thickness)
        audit=result.pop('diagnostics')
        with args.output.open('xb') as out:
            np.savez_compressed(out, **result, rho=cfg['rho'], thickness_m=args.thickness,
                                diagnostics_json=json.dumps(audit,allow_nan=False))
        for d in audit:
            print(f"{d['id']} · {d['cells']:,} cells · force error {d['force_error_N']:.3g} N"
                  f" · moment error {d['moment_error_Nm']:.3g} N m")
    except (ValueError, OSError, KeyError, TypeError) as err:
        p.error(str(err))


if __name__ == '__main__':
    main()
