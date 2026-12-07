"""AC and DC Power Flow solvers (Newton-Raphson, Gauss-Seidel, Fast Decoupled, DC)."""

from __future__ import annotations

from dataclasses import dataclass, field
import time
import numpy as np
import pandas as pd

from psa_engine.models import PowerSystem
from psa_engine.ybus import (
    build_dc_matrices,
    build_fast_decoupled_matrices,
    build_ybus,
)


@dataclass
class IterationRecord:
    iteration: int
    max_mismatch_pu: float
    max_dp_pu: float
    max_dq_pu: float
    vm_pu: np.ndarray
    va_deg: np.ndarray


@dataclass
class PowerFlowResult:
    method: str
    converged: bool
    iterations: int
    max_mismatch_pu: float
    elapsed_ms: float
    base_mva: float
    ybus: np.ndarray
    bus_ids: list[int]
    bus_results: pd.DataFrame
    branch_results: pd.DataFrame
    iteration_history: list[IterationRecord] = field(default_factory=list)
    first_jacobian: np.ndarray | None = None
    last_jacobian: np.ndarray | None = None
    jacobian_labels: list[str] = field(default_factory=list)
    initial_mismatch_vector: np.ndarray | None = None
    total_gen_mw: float = 0.0
    total_gen_mvar: float = 0.0
    total_load_mw: float = 0.0
    total_load_mvar: float = 0.0
    total_loss_mw: float = 0.0
    total_loss_mvar: float = 0.0
    warnings: list[str] = field(default_factory=list)


def _compute_injections(
    ybus: np.ndarray, vm: np.ndarray, va_rad: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Compute bus active (P) and reactive (Q) power injections in pu."""
    v_complex = vm * np.exp(1j * va_rad)
    i_inj = ybus @ v_complex
    s_inj = v_complex * np.conj(i_inj)
    return np.real(s_inj), np.imag(s_inj)


def _build_polar_jacobian(
    ybus: np.ndarray,
    vm: np.ndarray,
    va_rad: np.ndarray,
    p_calc: np.ndarray,
    q_calc: np.ndarray,
    non_slack_idx: list[int],
    pq_idx: list[int],
) -> np.ndarray:
    """Construct exact analytical polar Newton-Raphson Jacobian J = [[J1, J2], [J3, J4]]."""
    g = np.real(ybus)
    b = np.imag(ybus)
    n_ns = len(non_slack_idx)
    n_pq = len(pq_idx)

    j1 = np.zeros((n_ns, n_ns), dtype=np.float64)
    j2 = np.zeros((n_ns, n_pq), dtype=np.float64)
    j3 = np.zeros((n_pq, n_ns), dtype=np.float64)
    j4 = np.zeros((n_pq, n_pq), dtype=np.float64)

    for row, i in enumerate(non_slack_idx):
        for col, m in enumerate(non_slack_idx):
            if i == m:
                j1[row, col] = -q_calc[i] - b[i, i] * (vm[i] ** 2)
            else:
                theta = va_rad[i] - va_rad[m]
                j1[row, col] = vm[i] * vm[m] * (
                    g[i, m] * np.sin(theta) - b[i, m] * np.cos(theta)
                )

        for col, m in enumerate(pq_idx):
            if i == m:
                j2[row, col] = p_calc[i] / vm[i] + g[i, i] * vm[i]
            else:
                theta = va_rad[i] - va_rad[m]
                j2[row, col] = vm[i] * (
                    g[i, m] * np.cos(theta) + b[i, m] * np.sin(theta)
                )

    for row, i in enumerate(pq_idx):
        for col, m in enumerate(non_slack_idx):
            if i == m:
                j3[row, col] = p_calc[i] - g[i, i] * (vm[i] ** 2)
            else:
                theta = va_rad[i] - va_rad[m]
                j3[row, col] = -vm[i] * vm[m] * (
                    g[i, m] * np.cos(theta) + b[i, m] * np.sin(theta)
                )

        for col, m in enumerate(pq_idx):
            if i == m:
                j4[row, col] = q_calc[i] / vm[i] - b[i, i] * vm[i]
            else:
                theta = va_rad[i] - va_rad[m]
                j4[row, col] = vm[i] * (
                    g[i, m] * np.sin(theta) - b[i, m] * np.cos(theta)
                )

    return np.block([[j1, j2], [j3, j4]])


def _finalize_results(
    system: PowerSystem,
    method: str,
    converged: bool,
    iterations: int,
    max_mismatch: float,
    elapsed_ms: float,
    ybus: np.ndarray,
    vm: np.ndarray,
    va_rad: np.ndarray,
    history: list[IterationRecord],
    first_jacobian: np.ndarray | None = None,
    last_jacobian: np.ndarray | None = None,
    jacobian_labels: list[str] | None = None,
    initial_mismatch_vector: np.ndarray | None = None,
    warnings: list[str] | None = None,
) -> PowerFlowResult:
    """Compute final bus powers, branch flows, line losses, and assemble DataFrames."""
    buses = system.sorted_buses()
    idx_map = {b.bus_id: i for i, b in enumerate(buses)}
    base_mva = system.base_mva
    p_calc, q_calc = _compute_injections(ybus, vm, va_rad)

    bus_rows = []
    total_gen_mw = 0.0
    total_gen_mvar = 0.0
    total_load_mw = 0.0
    total_load_mvar = 0.0

    for i, b in enumerate(buses):
        p_net_mw = p_calc[i] * base_mva
        q_net_mvar = q_calc[i] * base_mva
        p_load = b.p_load_mw
        q_load = b.q_load_mvar

        if b.bus_type == "Slack":
            p_gen = p_net_mw + p_load
            q_gen = q_net_mvar + q_load
        elif b.bus_type == "PV":
            p_gen = b.p_gen_mw
            q_gen = q_net_mvar + q_load
        else:
            p_gen = b.p_gen_mw
            q_gen = b.q_gen_mvar

        total_gen_mw += p_gen
        total_gen_mvar += q_gen
        total_load_mw += p_load
        total_load_mvar += q_load

        v_pu = float(vm[i])
        v_kv = v_pu * b.base_kv
        status = "Normal"
        if v_pu < b.v_min_pu:
            status = "Undervoltage"
        elif v_pu > b.v_max_pu:
            status = "Overvoltage"

        bus_rows.append(
            {
                "Bus ID": b.bus_id,
                "Name": b.name,
                "Type": b.bus_type,
                "Base kV": b.base_kv,
                "V (pu)": round(v_pu, 6),
                "V (kV)": round(v_kv, 4),
                "Angle (deg)": round(float(np.rad2deg(va_rad[i])), 4),
                "P Gen (MW)": round(p_gen, 4),
                "Q Gen (MVAR)": round(q_gen, 4),
                "P Load (MW)": round(p_load, 4),
                "Q Load (MVAR)": round(q_load, 4),
                "P Net (MW)": round(p_net_mw, 4),
                "Q Net (MVAR)": round(q_net_mvar, 4),
                "Status": status,
            }
        )

    v_complex = vm * np.exp(1j * va_rad)
    branch_rows = []
    total_loss_mw = 0.0
    total_loss_mvar = 0.0

    for br in system.branches:
        if not br.in_service:
            continue
        i = idx_map[br.from_bus]
        j = idx_map[br.to_bus]
        z_s = complex(br.r_pu, br.x_pu)
        y_s = 1.0 / z_s
        y_sh = complex(0.0, 0.5 * br.b_total_pu)
        phi = np.deg2rad(br.phase_shift_deg)
        t = br.tap_ratio * np.exp(1j * phi)

        i_ij = ((y_s + y_sh) / (br.tap_ratio ** 2)) * v_complex[i] - (y_s / np.conj(t)) * v_complex[j]
        i_ji = (y_s + y_sh) * v_complex[j] - (y_s / t) * v_complex[i]

        s_ij = v_complex[i] * np.conj(i_ij) * base_mva
        s_ji = v_complex[j] * np.conj(i_ji) * base_mva
        s_loss = s_ij + s_ji

        total_loss_mw += float(np.real(s_loss))
        total_loss_mvar += float(np.imag(s_loss))

        s_max_mva = max(abs(s_ij), abs(s_ji))
        loading_pct = (100.0 * s_max_mva / br.rate_a_mva) if br.rate_a_mva > 0 else 0.0
        i_mag_ka = abs(i_ij) * (base_mva / (np.sqrt(3.0) * buses[i].base_kv))

        branch_rows.append(
            {
                "Branch ID": br.branch_id,
                "Name": br.name or f"{br.from_bus}-{br.to_bus}",
                "Type": br.branch_type,
                "From": br.from_bus,
                "To": br.to_bus,
                "P From (MW)": round(float(np.real(s_ij)), 4),
                "Q From (MVAR)": round(float(np.imag(s_ij)), 4),
                "P To (MW)": round(float(np.real(s_ji)), 4),
                "Q To (MVAR)": round(float(np.imag(s_ji)), 4),
                "P Loss (MW)": round(float(np.real(s_loss)), 5),
                "Q Loss (MVAR)": round(float(np.imag(s_loss)), 5),
                "S Flow (MVA)": round(float(s_max_mva), 4),
                "I From (kA)": round(float(i_mag_ka), 4),
                "Loading (%)": round(float(loading_pct), 2),
                "Status": "Overload" if loading_pct > 100.0 else "Normal",
            }
        )

    return PowerFlowResult(
        method=method,
        converged=converged,
        iterations=iterations,
        max_mismatch_pu=float(max_mismatch),
        elapsed_ms=float(elapsed_ms),
        base_mva=base_mva,
        ybus=ybus,
        bus_ids=[b.bus_id for b in buses],
        bus_results=pd.DataFrame(bus_rows),
        branch_results=pd.DataFrame(branch_rows),
        iteration_history=history,
        first_jacobian=first_jacobian,
        last_jacobian=last_jacobian,
        jacobian_labels=jacobian_labels or [],
        initial_mismatch_vector=initial_mismatch_vector,
        total_gen_mw=round(total_gen_mw, 4),
        total_gen_mvar=round(total_gen_mvar, 4),
        total_load_mw=round(total_load_mw, 4),
        total_load_mvar=round(total_load_mvar, 4),
        total_loss_mw=round(total_loss_mw, 5),
        total_loss_mvar=round(total_loss_mvar, 5),
        warnings=warnings or [],
    )


def solve_newton_raphson(
    system: PowerSystem,
    tol: float = 1e-8,
    max_iter: int = 50,
    flat_start: bool = False,
    enforce_q_limits: bool = False,
) -> PowerFlowResult:
    """Solve AC Power Flow using full polar Newton-Raphson with analytical Jacobian."""
    t0 = time.perf_counter()
    errors = system.validate()
    if errors:
        raise ValueError("Invalid power system: " + "; ".join(errors))

    buses = system.sorted_buses()
    n = len(buses)
    ybus = build_ybus(system)

    vm = np.array(
        [1.0 if (flat_start and b.bus_type == "PQ") else b.vm_pu for b in buses],
        dtype=np.float64,
    )
    va_rad = np.array(
        [0.0 if (flat_start and b.bus_type != "Slack") else np.deg2rad(b.va_deg) for b in buses],
        dtype=np.float64,
    )
    slack_angle = np.deg2rad(next(b.va_deg for b in buses if b.bus_type == "Slack"))
    for i, b in enumerate(buses):
        if b.bus_type == "Slack":
            va_rad[i] = slack_angle

    p_spec = np.array([b.net_p_pu(system.base_mva) for b in buses], dtype=np.float64)
    q_spec = np.array([b.net_q_pu(system.base_mva) for b in buses], dtype=np.float64)

    bus_types = [b.bus_type for b in buses]
    warnings: list[str] = []
    history: list[IterationRecord] = []
    first_jacobian = None
    last_jacobian = None
    jac_labels: list[str] = []
    initial_mismatch_vec = None
    converged = False
    iteration = 0
    max_mismatch = np.inf

    for it in range(max_iter):
        non_slack_idx = [i for i, t in enumerate(bus_types) if t != "Slack"]
        pq_idx = [i for i, t in enumerate(bus_types) if t == "PQ"]

        p_calc, q_calc = _compute_injections(ybus, vm, va_rad)
        dp = p_spec[non_slack_idx] - p_calc[non_slack_idx]
        dq = q_spec[pq_idx] - q_calc[pq_idx]
        mismatch = np.concatenate([dp, dq])

        max_dp = float(np.max(np.abs(dp))) if len(dp) else 0.0
        max_dq = float(np.max(np.abs(dq))) if len(dq) else 0.0
        max_mismatch = max(max_dp, max_dq)

        history.append(
            IterationRecord(
                iteration=it,
                max_mismatch_pu=max_mismatch,
                max_dp_pu=max_dp,
                max_dq_pu=max_dq,
                vm_pu=vm.copy(),
                va_deg=np.rad2deg(va_rad),
            )
        )

        if it == 0:
            initial_mismatch_vec = mismatch.copy()
            jac_labels = (
                [f"d{buses[i].bus_id}" for i in non_slack_idx]
                + [f"V{buses[i].bus_id}" for i in pq_idx]
            )

        if max_mismatch < tol:
            # Optional PV Q-limit enforcement after voltage convergence
            if enforce_q_limits:
                switched = False
                for i, b in enumerate(buses):
                    if bus_types[i] == "PV":
                        q_gen_mvar = q_calc[i] * system.base_mva + b.q_load_mvar
                        if q_gen_mvar > b.q_max_mvar:
                            bus_types[i] = "PQ"
                            q_spec[i] = (b.q_max_mvar - b.q_load_mvar) / system.base_mva
                            warnings.append(
                                f"Bus {b.bus_id} hit Qmax ({b.q_max_mvar:.2f} MVAR); switched PV -> PQ."
                            )
                            switched = True
                        elif q_gen_mvar < b.q_min_mvar:
                            bus_types[i] = "PQ"
                            q_spec[i] = (b.q_min_mvar - b.q_load_mvar) / system.base_mva
                            warnings.append(
                                f"Bus {b.bus_id} hit Qmin ({b.q_min_mvar:.2f} MVAR); switched PV -> PQ."
                            )
                            switched = True
                if switched:
                    continue
            converged = True
            iteration = it
            break

        j_mat = _build_polar_jacobian(ybus, vm, va_rad, p_calc, q_calc, non_slack_idx, pq_idx)
        if first_jacobian is None:
            first_jacobian = j_mat.copy()
        last_jacobian = j_mat.copy()

        try:
            dx = np.linalg.solve(j_mat, mismatch)
        except np.linalg.LinAlgError:
            warnings.append("Singular Jacobian encountered; stopping Newton-Raphson.")
            iteration = it
            break

        n_ns = len(non_slack_idx)
        d_delta = dx[:n_ns]
        d_vm = dx[n_ns:]

        va_rad[non_slack_idx] += d_delta
        vm[pq_idx] += d_vm
        vm[pq_idx] = np.clip(vm[pq_idx], 0.2, 2.0)
        iteration = it + 1

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return _finalize_results(
        system=system,
        method="Newton-Raphson (Polar)",
        converged=converged,
        iterations=iteration,
        max_mismatch=max_mismatch,
        elapsed_ms=elapsed_ms,
        ybus=ybus,
        vm=vm,
        va_rad=va_rad,
        history=history,
        first_jacobian=first_jacobian,
        last_jacobian=last_jacobian,
        jacobian_labels=jac_labels,
        initial_mismatch_vector=initial_mismatch_vec,
        warnings=warnings,
    )


def solve_gauss_seidel(
    system: PowerSystem,
    tol: float = 1e-7,
    max_iter: int = 500,
    accel_factor: float = 1.4,
    flat_start: bool = False,
) -> PowerFlowResult:
    """Solve AC Power Flow using accelerated Gauss-Seidel method."""
    t0 = time.perf_counter()
    errors = system.validate()
    if errors:
        raise ValueError("Invalid power system: " + "; ".join(errors))

    buses = system.sorted_buses()
    n = len(buses)
    ybus = build_ybus(system)

    vm = np.array(
        [1.0 if (flat_start and b.bus_type == "PQ") else b.vm_pu for b in buses],
        dtype=np.float64,
    )
    va_rad = np.array(
        [0.0 if (flat_start and b.bus_type != "Slack") else np.deg2rad(b.va_deg) for b in buses],
        dtype=np.float64,
    )
    v = vm * np.exp(1j * va_rad)
    v_mag_sched = vm.copy()

    p_spec = np.array([b.net_p_pu(system.base_mva) for b in buses], dtype=np.float64)
    q_spec = np.array([b.net_q_pu(system.base_mva) for b in buses], dtype=np.float64)

    non_slack_idx = [i for i, b in enumerate(buses) if b.bus_type != "Slack"]
    pq_idx = [i for i, b in enumerate(buses) if b.bus_type == "PQ"]

    history: list[IterationRecord] = []
    converged = False
    iteration = 0
    max_mismatch = np.inf

    for it in range(max_iter):
        vm_cur = np.abs(v)
        va_cur = np.angle(v)
        p_calc, q_calc = _compute_injections(ybus, vm_cur, va_cur)
        dp = p_spec[non_slack_idx] - p_calc[non_slack_idx]
        dq = q_spec[pq_idx] - q_calc[pq_idx]
        max_dp = float(np.max(np.abs(dp))) if len(dp) else 0.0
        max_dq = float(np.max(np.abs(dq))) if len(dq) else 0.0
        max_mismatch = max(max_dp, max_dq)

        if it < 100 or it % 5 == 0 or max_mismatch < tol:
            history.append(
                IterationRecord(
                    iteration=it,
                    max_mismatch_pu=max_mismatch,
                    max_dp_pu=max_dp,
                    max_dq_pu=max_dq,
                    vm_pu=vm_cur.copy(),
                    va_deg=np.rad2deg(va_cur),
                )
            )

        if max_mismatch < tol:
            converged = True
            iteration = it
            break

        for i, b in enumerate(buses):
            if b.bus_type == "Slack":
                continue

            sum_yv = np.dot(ybus[i, :], v) - ybus[i, i] * v[i]
            if b.bus_type == "PV":
                i_i = ybus[i, :] @ v
                q_i = -np.imag(np.conj(v[i]) * i_i)
                s_sch = complex(p_spec[i], q_i)
                v_new = (np.conj(s_sch) / np.conj(v[i]) - sum_yv) / ybus[i, i]
                # Preserve scheduled voltage magnitude on PV bus
                v[i] = v_mag_sched[i] * (v_new / max(abs(v_new), 1e-12))
            else:
                s_sch = complex(p_spec[i], q_spec[i])
                v_calc = (np.conj(s_sch) / np.conj(v[i]) - sum_yv) / ybus[i, i]
                v[i] = v[i] + accel_factor * (v_calc - v[i])
        iteration = it + 1

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return _finalize_results(
        system=system,
        method=f"Gauss-Seidel (alpha={accel_factor:.2f})",
        converged=converged,
        iterations=iteration,
        max_mismatch=max_mismatch,
        elapsed_ms=elapsed_ms,
        ybus=ybus,
        vm=np.abs(v),
        va_rad=np.angle(v),
        history=history,
    )


def solve_fast_decoupled(
    system: PowerSystem,
    tol: float = 1e-8,
    max_iter: int = 100,
    flat_start: bool = False,
) -> PowerFlowResult:
    """Solve AC Power Flow using Stott-Alsac Fast Decoupled Load Flow (XB)."""
    t0 = time.perf_counter()
    errors = system.validate()
    if errors:
        raise ValueError("Invalid power system: " + "; ".join(errors))

    buses = system.sorted_buses()
    ybus = build_ybus(system)
    vm = np.array(
        [1.0 if (flat_start and b.bus_type == "PQ") else b.vm_pu for b in buses],
        dtype=np.float64,
    )
    va_rad = np.array(
        [0.0 if (flat_start and b.bus_type != "Slack") else np.deg2rad(b.va_deg) for b in buses],
        dtype=np.float64,
    )
    p_spec = np.array([b.net_p_pu(system.base_mva) for b in buses], dtype=np.float64)
    q_spec = np.array([b.net_q_pu(system.base_mva) for b in buses], dtype=np.float64)

    non_slack_idx = [i for i, b in enumerate(buses) if b.bus_type != "Slack"]
    pq_idx = [i for i, b in enumerate(buses) if b.bus_type == "PQ"]
    bp, bpp = build_fast_decoupled_matrices(system, non_slack_idx, pq_idx)

    history: list[IterationRecord] = []
    converged = False
    iteration = 0
    max_mismatch = np.inf

    for it in range(max_iter):
        p_calc, q_calc = _compute_injections(ybus, vm, va_rad)
        dp = p_spec[non_slack_idx] - p_calc[non_slack_idx]
        dq = q_spec[pq_idx] - q_calc[pq_idx]
        max_dp = float(np.max(np.abs(dp))) if len(dp) else 0.0
        max_dq = float(np.max(np.abs(dq))) if len(dq) else 0.0
        max_mismatch = max(max_dp, max_dq)

        history.append(
            IterationRecord(
                iteration=it,
                max_mismatch_pu=max_mismatch,
                max_dp_pu=max_dp,
                max_dq_pu=max_dq,
                vm_pu=vm.copy(),
                va_deg=np.rad2deg(va_rad),
            )
        )

        if max_mismatch < tol:
            converged = True
            iteration = it
            break

        # P-theta half-iteration
        if len(non_slack_idx):
            d_delta = np.linalg.solve(bp, dp / vm[non_slack_idx])
            va_rad[non_slack_idx] += d_delta

        # Q-V half-iteration with updated angles
        if len(pq_idx):
            _, q_calc_mid = _compute_injections(ybus, vm, va_rad)
            dq_mid = q_spec[pq_idx] - q_calc_mid[pq_idx]
            d_vm = np.linalg.solve(bpp, dq_mid / vm[pq_idx])
            vm[pq_idx] = np.clip(vm[pq_idx] + d_vm, 0.2, 2.0)

        iteration = it + 1

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return _finalize_results(
        system=system,
        method="Fast Decoupled (XB)",
        converged=converged,
        iterations=iteration,
        max_mismatch=max_mismatch,
        elapsed_ms=elapsed_ms,
        ybus=ybus,
        vm=vm,
        va_rad=va_rad,
        history=history,
    )


def solve_dc_power_flow(system: PowerSystem) -> PowerFlowResult:
    """Solve linearized DC Power Flow (Vm = 1.0 pu, lossless P = B_dc * theta)."""
    t0 = time.perf_counter()
    errors = system.validate()
    if errors:
        raise ValueError("Invalid power system: " + "; ".join(errors))

    buses = system.sorted_buses()
    n = len(buses)
    ybus = build_ybus(system)
    b_dc, p_shift = build_dc_matrices(system)

    non_slack_idx = [i for i, b in enumerate(buses) if b.bus_type != "Slack"]
    slack_idx = next(i for i, b in enumerate(buses) if b.bus_type == "Slack")

    p_spec = np.array([b.net_p_pu(system.base_mva) for b in buses], dtype=np.float64)
    rhs = p_spec[non_slack_idx] - p_shift[non_slack_idx]

    va_rad = np.zeros(n, dtype=np.float64)
    va_rad[slack_idx] = np.deg2rad(buses[slack_idx].va_deg)

    b_sub = b_dc[np.ix_(non_slack_idx, non_slack_idx)]
    theta_ns = np.linalg.solve(b_sub, rhs) + va_rad[slack_idx]
    va_rad[non_slack_idx] = theta_ns

    vm = np.array([b.vm_pu if b.bus_type != "PQ" else 1.0 for b in buses], dtype=np.float64)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    history = [
        IterationRecord(
            iteration=0,
            max_mismatch_pu=0.0,
            max_dp_pu=0.0,
            max_dq_pu=0.0,
            vm_pu=vm.copy(),
            va_deg=np.rad2deg(va_rad),
        )
    ]

    return _finalize_results(
        system=system,
        method="DC Power Flow (Linearized)",
        converged=True,
        iterations=1,
        max_mismatch=0.0,
        elapsed_ms=elapsed_ms,
        ybus=ybus,
        vm=vm,
        va_rad=va_rad,
        history=history,
    )
