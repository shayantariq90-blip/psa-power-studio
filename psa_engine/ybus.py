"""Admittance matrix (Ybus) builders for power flow and sequence fault networks."""

from __future__ import annotations

import numpy as np

from psa_engine.models import PowerSystem


def build_ybus(
    system: PowerSystem,
    include_shunts: bool = True,
    include_gen_admittance: bool = False,
) -> np.ndarray:
    """Build the complex N x N positive-sequence nodal admittance matrix Ybus.

    Uses the standard MATPOWER / IEEE off-nominal transformer pi-model with complex tap
    t = a * exp(j * theta_shift) on the from_bus side:
        Y_ii += (y_s + y_sh) / |t|^2
        Y_jj += (y_s + y_sh)
        Y_ij -= y_s / conj(t)
        Y_ji -= y_s / t
    """
    buses = system.sorted_buses()
    idx_map = {b.bus_id: i for i, b in enumerate(buses)}
    n = len(buses)
    ybus = np.zeros((n, n), dtype=np.complex128)

    for br in system.branches:
        if not br.in_service:
            continue
        i = idx_map[br.from_bus]
        j = idx_map[br.to_bus]
        z_s = complex(br.r_pu, br.x_pu)
        y_s = 1.0 / z_s
        y_sh = complex(0.0, 0.5 * br.b_total_pu) if include_shunts else 0.0j

        phi = np.deg2rad(br.phase_shift_deg)
        t = br.tap_ratio * np.exp(1j * phi)
        t_mag_sq = br.tap_ratio ** 2

        ybus[i, i] += (y_s + y_sh) / t_mag_sq
        ybus[j, j] += y_s + y_sh
        ybus[i, j] -= y_s / np.conj(t)
        ybus[j, i] -= y_s / t

    if include_shunts:
        for i, bus in enumerate(buses):
            if bus.g_shunt_mw != 0.0 or bus.b_shunt_mvar != 0.0:
                ybus[i, i] += complex(bus.g_shunt_mw, bus.b_shunt_mvar) / system.base_mva

    if include_gen_admittance:
        for i, bus in enumerate(buses):
            if bus.bus_type in ("Slack", "PV") or bus.p_gen_mw > 0.0:
                if bus.gen_x1_pu > 0:
                    ybus[i, i] += 1.0 / complex(0.0, bus.gen_x1_pu)

    return ybus


def build_sequence_ybus(
    system: PowerSystem,
    sequence: int,
    include_load_admittance: bool = False,
) -> np.ndarray:
    """Build sequence Ybus (1=Positive, 2=Negative, 0=Zero) for fault analysis.

    For sequence 1 and 2, generator subtransient/negative-sequence admittances are
    included at Slack/PV/generating buses. For sequence 0, transformer winding
    connections (Yg-Yg, Yg-D, D-Yg, D-D, Y-Y) and generator grounding (Xn) are modeled.
    """
    if sequence not in (0, 1, 2):
        raise ValueError("Sequence must be 0 (Zero), 1 (Positive), or 2 (Negative).")

    if sequence == 1:
        ybus = build_ybus(system, include_shunts=True, include_gen_admittance=True)
    elif sequence == 2:
        buses = system.sorted_buses()
        idx_map = {b.bus_id: i for i, b in enumerate(buses)}
        n = len(buses)
        ybus = build_ybus(system, include_shunts=True, include_gen_admittance=False)
        for i, bus in enumerate(buses):
            if bus.bus_type in ("Slack", "PV") or bus.p_gen_mw > 0.0:
                if bus.gen_x2_pu > 0:
                    ybus[i, i] += 1.0 / complex(0.0, bus.gen_x2_pu)
    else:
        buses = system.sorted_buses()
        idx_map = {b.bus_id: i for i, b in enumerate(buses)}
        n = len(buses)
        ybus = np.zeros((n, n), dtype=np.complex128)

        for br in system.branches:
            if not br.in_service:
                continue
            i = idx_map[br.from_bus]
            j = idx_map[br.to_bus]
            z0 = complex(br.effective_r0(), br.effective_x0())
            if abs(z0) < 1e-12:
                continue
            y0 = 1.0 / z0
            cfg = br.winding_config

            if br.branch_type == "Line" or cfg == "Line":
                y_sh0 = complex(0.0, 0.3 * br.b_total_pu)
                ybus[i, i] += y0 + y_sh0
                ybus[j, j] += y0 + y_sh0
                ybus[i, j] -= y0
                ybus[j, i] -= y0
            elif cfg == "Yg-Yg":
                t_mag_sq = br.tap_ratio ** 2
                ybus[i, i] += y0 / t_mag_sq
                ybus[j, j] += y0
                ybus[i, j] -= y0 / br.tap_ratio
                ybus[j, i] -= y0 / br.tap_ratio
            elif cfg == "Yg-D":
                # Zero-sequence path from from_bus through transformer impedance to ground
                ybus[i, i] += y0 / (br.tap_ratio ** 2)
            elif cfg == "D-Yg":
                # Zero-sequence path from to_bus through transformer impedance to ground
                ybus[j, j] += y0
            elif cfg in ("D-D", "Y-Y"):
                # Open in zero-sequence network
                pass

        for i, bus in enumerate(buses):
            if bus.bus_type in ("Slack", "PV") or bus.p_gen_mw > 0.0:
                if bus.gen_grounded and (bus.gen_x0_pu + 3.0 * bus.gen_xn_pu) > 0:
                    z_g0 = complex(0.0, bus.gen_x0_pu + 3.0 * bus.gen_xn_pu)
                    ybus[i, i] += 1.0 / z_g0
            if bus.b_shunt_mvar != 0.0 or bus.g_shunt_mw != 0.0:
                ybus[i, i] += complex(bus.g_shunt_mw, bus.b_shunt_mvar) / system.base_mva

        # Ensure non-singularity for completely isolated zero-sequence islands
        for i in range(n):
            if abs(ybus[i, i]) < 1e-12:
                ybus[i, i] += complex(0.0, 1e-9)

    if include_load_admittance:
        buses = system.sorted_buses()
        for i, bus in enumerate(buses):
            if bus.p_load_mw != 0.0 or bus.q_load_mvar != 0.0:
                v2 = max(bus.vm_pu ** 2, 0.25)
                y_load = np.conj(complex(bus.p_load_mw, bus.q_load_mvar) / system.base_mva) / v2
                ybus[i, i] += y_load

    return ybus


def build_fast_decoupled_matrices(
    system: PowerSystem,
    non_slack_indices: list[int],
    pq_indices: list[int],
) -> tuple[np.ndarray, np.ndarray]:
    """Build B' and B'' susceptance matrices (XB version) for Fast Decoupled Load Flow.

    B' omits series resistances, shunts, and off-nominal taps (for P-theta subproblem).
    B'' omits phase shifts and builds susceptance matrix for Q-V subproblem.
    """
    buses = system.sorted_buses()
    idx_map = {b.bus_id: i for i, b in enumerate(buses)}
    n = len(buses)
    b_prime_full = np.zeros((n, n), dtype=np.float64)
    b_double_full = np.zeros((n, n), dtype=np.float64)

    for br in system.branches:
        if not br.in_service:
            continue
        i = idx_map[br.from_bus]
        j = idx_map[br.to_bus]
        # XB formulation: B' uses 1/X
        b_x = -1.0 / br.x_pu
        b_prime_full[i, i] -= b_x
        b_prime_full[j, j] -= b_x
        b_prime_full[i, j] += b_x
        b_prime_full[j, i] += b_x

        # B'' uses full Ybus imaginary part (without phase shift)
        y_s = 1.0 / complex(br.r_pu, br.x_pu)
        b_s = np.imag(y_s)
        b_sh = 0.5 * br.b_total_pu
        t2 = br.tap_ratio ** 2
        b_double_full[i, i] += (b_s + b_sh) / t2
        b_double_full[j, j] += b_s + b_sh
        b_double_full[i, j] -= b_s / br.tap_ratio
        b_double_full[j, i] -= b_s / br.tap_ratio

    for i, bus in enumerate(buses):
        if bus.b_shunt_mvar != 0.0:
            b_double_full[i, i] += bus.b_shunt_mvar / system.base_mva

    bp = b_prime_full[np.ix_(non_slack_indices, non_slack_indices)]
    bpp = -b_double_full[np.ix_(pq_indices, pq_indices)]
    return bp, bpp


def build_dc_matrices(system: PowerSystem) -> tuple[np.ndarray, np.ndarray]:
    """Build B_dc matrix and phase-shift power offset vector for DC Power Flow."""
    buses = system.sorted_buses()
    idx_map = {b.bus_id: i for i, b in enumerate(buses)}
    n = len(buses)
    b_dc = np.zeros((n, n), dtype=np.float64)
    p_shift = np.zeros(n, dtype=np.float64)

    for br in system.branches:
        if not br.in_service:
            continue
        i = idx_map[br.from_bus]
        j = idx_map[br.to_bus]
        b_ij = 1.0 / (br.x_pu * br.tap_ratio)
        b_dc[i, i] += b_ij
        b_dc[j, j] += b_ij
        b_dc[i, j] -= b_ij
        b_dc[j, i] -= b_ij

        if abs(br.phase_shift_deg) > 1e-12:
            shift_rad = np.deg2rad(br.phase_shift_deg)
            p_shift[i] += -b_ij * shift_rad
            p_shift[j] += b_ij * shift_rad

    return b_dc, p_shift
