"""M5.29.5–6. Group dependent sweeps on the device, never reuse solved fields."""

import math
from lanes import engine, np, F
from pcg import PressurePlan


def next_block(err, tol, previous):
    width = 0 if err <= tol else 4 if err > 12 * tol else 2 if err > 2 * tol else 1
    return width, bool(width and previous is not None and err >= 0.98 * previous)


class DevicePressure(PressurePlan):
    def solve(self):
        g, c = self.g, self.cpu
        g.write("pcg_gate", np.zeros(6, F))
        g.run(self.refresh + [self.initial_op])
        src, bd, norm, state = g.packed((self.src, self.bd, self.norm, "pcg_gate"), "coarse_norm")
        last = c.levels[-1]
        c.call("pr_factor", last.off, last.col, src, bd, c.factor)
        g.write(self.factor, c.factor)
        scale = float(norm[0]) + 1e-30
        if not math.isfinite(scale) or scale <= 0:
            raise ArithmeticError("Pressure normalization")
        initial = float(state[5]) / scale
        target = max(1e-7, initial * 0.01)
        cycles = restarts = 0
        previous = None
        while True:
            err = float(state[5]) / scale
            if err < 0 or not np.isfinite(state).all():
                raise ArithmeticError("PCG breakdown")
            width, restart = int(state[2]), bool(state[3])
            # Reject any FP32 threshold discrepancy instead of silently changing the trajectory.
            if (width, restart) != next_block(err, target, previous):
                raise ArithmeticError(
                    f"Pressure gate disagreement at {cycles} cycles, error {err}, target {target}"
                )
            if not width or cycles == 48:
                break
            while cycles + width > 48:
                width //= 2
            restarts += int(restart)
            previous = err
            g.run((self.restart if restart else []) + self.blocks[width] + [self.update_op])
            cycles += width
            state = g.read("pcg_gate")
        return dict(
            initial=initial,
            final=err,
            cycles=cycles,
            restarts=restarts,
            target=target,
            converged=err <= target,
        )


def decode_prefix(history, dim, depth):
    if history[0] != depth + 1:
        raise ArithmeticError("Incomplete SGS prefix")
    target = history[4 : 4 + dim] * F(0.1)
    mask = np.array([1, 1, 1, dim, 0], np.int32)
    count = np.zeros(dim, np.int32)
    log = dict(raw=[], target=target.tolist(), checks=[], guarded_components=[])
    for j in range(depth + 1):
        err = history[4 + 3 * j : 4 + 3 * j + dim]
        if not np.isfinite(err).all():
            raise ArithmeticError("Nonfinite SGS residual")
        log["raw"].append(err.tolist())
        mask[:dim] &= err > target
        active = history[16 + 3 * j : 16 + 3 * j + dim]
        if not np.array_equal(mask[:dim], active):
            raise ArithmeticError("SGS mask disagreement")
        if not mask[:dim].any():
            break
        if j < depth:
            count += mask[:dim]
    return mask, count, target, log


class DeviceEngine(engine.Engine):
    def transport(self, field, pre):
        g = self.g
        dim = 3 if field == "u" else 1
        depth = 3 if dim == 3 else 2
        residual = [self.op("residual", "off edge flow eq mask " + field + " res")] + self.sum
        g.write("mask", np.array([1, 1, 1, dim, 0], np.int32))
        g.write("sgs_gate", np.zeros(28, F))
        check = residual + [self.mask_op]
        # Each residual updates the mask before the next sweep writes any component.
        g.run(pre + check + (self.sweeps[field] + check) * depth)
        mask, count, tol, log = decode_prefix(g.read("sgs_gate"), dim, depth)
        self.sgs[field] = log
        # Continue on the original adaptive path if any component remains active.
        j = depth
        while mask[:dim].any():
            if j >= 3:
                mask[4] = 1
                g.write("mask", mask)
                g.run(residual)
                defect = g.read(self.res)[:dim]
                mask[4] = 0
                if not np.isfinite(defect).all() or np.any(defect >= 3.4e38):
                    raise ArithmeticError(field + " invalid FP32 correction")
                log["checks"].append(dict(sweep=j, guarded=defect.tolist()))
                accepted = np.flatnonzero((mask[:dim] != 0) & (defect <= tol))
                log["guarded_components"].extend(accepted.tolist())
                mask[accepted] = 0
                if not mask[:dim].any():
                    break
            if j >= 8:
                raise ArithmeticError(field + " exceeded SGS cap")
            count += mask[:dim]
            j += 1
            g.write("mask", mask)
            g.run(self.sweeps[field] + residual)
            err = g.read(self.res)[:dim]
            if not np.isfinite(err).all():
                raise ArithmeticError(field + " nonfinite SGS residual")
            log["raw"].append(err.tolist())
            mask[:dim] &= err > tol
        return count.tolist()


def variant(original):
    """Alternate drivers over the same prewarmed allocation, only used sequentially."""
    e = DeviceEngine.__new__(DeviceEngine)
    e.__dict__.update(original.__dict__)
    p = e.pcg = DevicePressure.__new__(DevicePressure)
    p.__dict__.update(original.pcg.__dict__)
    g = e.g
    for name in ("transport_gate", "pressure_gate"):
        g.install(name)
    g.buf("pcg_gate", 6)
    g.buf("sgs_gate", 28)
    g.tags.update(pcg_gate="pressure", sgs_gate="transport")
    e.mask_op = g.kernel("transport_gate", 1, e.res, "mask", "sgs_gate")
    p.initial_op = g.kernel("pressure_gate", 1, p.err, p.norm, "pcg_gate")
    p.update_op = g.kernel("pressure_gate", 1, p.summary, p.norm, "pcg_gate")
    return e
