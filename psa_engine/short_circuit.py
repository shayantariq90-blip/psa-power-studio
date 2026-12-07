"""Short-Circuit / Fault Analysis using Zbus and Symmetrical Components (IEC/ANSI style)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal
import numpy as np
import pandas as pd

from psa_engine.models import PowerSystem
from psa_engine.ybus import build_sequence_ybus

FaultType = Literal["3P", "SLG", "LL", "DLG"]


@dataclass
class FaultResult:
    fault_bus_id: int
    fault_type: FaultType
    z_fault_pu: complex
    z1_thevenin: complex
    z2_thevenin: complex
    z0_thevenin: complex
    i_seq_pu: tuple[complex, complex, complex]  # (I0, I1, I2)
    i_phase_pu: tuple[complex, complex, complex]  # (Ia, Ib, Ic)
    i_phase_ka: tuple[float, float, float]
    i_fault_max_pu: float
    i_fault_max_ka: float
    fault_mva: float
    bus_voltages_df: pd.DataFrame
    branch_contributions_df: pd.DataFrame


def solve_fault(
    system: PowerSystem,
    fault_bus_id: int,
    fault_type: FaultType = "3P",
    z_fault_pu: complex = 0.0j,
    prefault_voltages: np.ndarray | None = None,
    c_factor: float = 1.0,
) -> FaultResult:
    """Compute fault currents, sequence networks, post-fault bus voltages, and branch contributions."""
    errors = system.validate()
    if errors:
        raise ValueError("Invalid power system: " + "; ".join(errors))

    buses = system.sorted_buses()
    idx_map = {b.bus_id: i for i, b in enumerate(buses)}
    if fault_bus_id not in idx_map:
        raise KeyError(f"Fault bus ID {fault_bus_id} not found.")
    k = idx_map[fault_bus_id]
    n = len(buses)

    y1 = build_sequence_ybus(system, 1)
    y2 = build_sequence_ybus(system, 2)
    y0 = build_sequence_ybus(system, 0)

    zbus1 = np.linalg.inv(y1)
    zbus2 = np.linalg.inv(y2)
    zbus0 = np.linalg.inv(y0)

    z1_kk = zbus1[k, k]
    z2_kk = zbus2[k, k]
    z0_kk = zbus0[k, k]

    if prefault_voltages is None:
        v_pre = np.full(n, c_factor + 0.0j, dtype=np.complex128)
    else:
        v_pre = np.asarray(prefault_voltages, dtype=np.complex128) * c_factor

    vf = v_pre[k]
    zf = complex(z_fault_pu)

    if fault_type == "3P":
        i1 = vf / (z1_kk + zf)
        i2 = 0.0j
        i0 = 0.0j
    elif fault_type == "SLG":
        i1 = vf / (z0_kk + z1_kk + z2_kk + 3.0 * zf)
        i2 = i1
        i0 = i1
    elif fault_type == "LL":
        i1 = vf / (z1_kk + z2_kk + zf)
        i2 = -i1
        i0 = 0.0j
    elif fault_type == "DLG":
        z_eq0 = z0_kk + 3.0 * zf
        z_par = (z2_kk * z_eq0) / (z2_kk + z_eq0)
        i1 = vf / (z1_kk + z_par)
        i2 = -i1 * (z_eq0 / (z2_kk + z_eq0))
        i0 = -i1 * (z2_kk / (z2_kk + z_eq0))
    else:
        raise ValueError(f"Unsupported fault type: {fault_type}")

    a = np.exp(1j * 2.0 * np.pi / 3.0)
    a_mat = np.array(
        [
            [1.0, 1.0, 1.0],
            [1.0, a**2, a],
            [1.0, a, a**2],
        ],
        dtype=np.complex128,
    )

    i_seq = np.array([i0, i1, i2], dtype=np.complex128)
    i_abc = a_mat @ i_seq

    base_kv_k = buses[k].base_kv
    i_base_ka = system.base_mva / (np.sqrt(3.0) * base_kv_k)

    i_phase_ka = (
        float(abs(i_abc[0]) * i_base_ka),
        float(abs(i_abc[1]) * i_base_ka),
        float(abs(i_abc[2]) * i_base_ka),
    )
    i_max_pu = float(max(abs(i_abc[0]), abs(i_abc[1]), abs(i_abc[2])))
    i_max_ka = float(i_max_pu * i_base_ka)
    fault_mva = float(np.sqrt(3.0) * base_kv_k * i_max_ka)

    # Post-fault bus voltages
    v1_post = v_pre - zbus1[:, k] * i1
    v2_post = -zbus2[:, k] * i2
    v0_post = -zbus0[:, k] * i0

    bus_rows = []
    v_abc_all = np.zeros((n, 3), dtype=np.complex128)
    for m, bus in enumerate(buses):
        v_seq_m = np.array([v0_post[m], v1_post[m], v2_post[m]], dtype=np.complex128)
        v_abc_m = a_mat @ v_seq_m
        v_abc_all[m, :] = v_abc_m
        bus_rows.append(
            {
                "Bus ID": bus.bus_id,
                "Name": bus.name,
                "Base kV": bus.base_kv,
                "|Va| (pu)": round(float(abs(v_abc_m[0])), 4),
                "|Vb| (pu)": round(float(abs(v_abc_m[1])), 4),
                "|Vc| (pu)": round(float(abs(v_abc_m[2])), 4),
                "|V1| (pu)": round(float(abs(v1_post[m])), 4),
                "|V2| (pu)": round(float(abs(v2_post[m])), 4),
                "|V0| (pu)": round(float(abs(v0_post[m])), 4),
            }
        )

    # Branch fault current contributions (positive-sequence and Phase A)
    branch_rows = []
    for br in system.branches:
        if not br.in_service:
            continue
        i = idx_map[br.from_bus]
        j = idx_map[br.to_bus]
        y_s1 = 1.0 / complex(br.r_pu, br.x_pu)
        t = br.tap_ratio * np.exp(1j * np.deg2rad(br.phase_shift_deg))

        i1_ij = (y_s1 / (br.tap_ratio**2)) * v1_post[i] - (y_s1 / np.conj(t)) * v1_post[j]
        i2_ij = (y_s1 / (br.tap_ratio**2)) * v2_post[i] - (y_s1 / np.conj(t)) * v2_post[j]

        # Zero-sequence branch contribution
        z0 = complex(br.effective_r0(), br.effective_x0())
        i0_ij = 0.0j
        if abs(z0) > 1e-12:
            y0 = 1.0 / z0
            if br.branch_type == "Line" or br.winding_config == "Line":
                i0_ij = y0 * (v0_post[i] - v0_post[j])
            elif br.winding_config == "Yg-Yg":
                i0_ij = (y0 / (br.tap_ratio**2)) * v0_post[i] - (y0 / br.tap_ratio) * v0_post[j]
            elif br.winding_config == "Yg-D":
                i0_ij = (y0 / (br.tap_ratio**2)) * v0_post[i]

        i_br_abc = a_mat @ np.array([i0_ij, i1_ij, i2_ij], dtype=np.complex128)
        i_base_from = system.base_mva / (np.sqrt(3.0) * buses[i].base_kv)
        branch_rows.append(
            {
                "Branch ID": br.branch_id,
                "From -> To": f"{br.from_bus} -> {br.to_bus}",
                "|Ia| (pu)": round(float(abs(i_br_abc[0])), 4),
                "|Ib| (pu)": round(float(abs(i_br_abc[1])), 4),
                "|Ic| (pu)": round(float(abs(i_br_abc[2])), 4),
                "|I_max| (kA)": round(float(max(abs(i_br_abc)) * i_base_from), 4),
            }
        )

    return FaultResult(
        fault_bus_id=fault_bus_id,
        fault_type=fault_type,
        z_fault_pu=zf,
        z1_thevenin=z1_kk,
        z2_thevenin=z2_kk,
        z0_thevenin=z0_kk,
        i_seq_pu=(complex(i0), complex(i1), complex(i2)),
        i_phase_pu=(complex(i_abc[0]), complex(i_abc[1]), complex(i_abc[2])),
        i_phase_ka=i_phase_ka,
        i_fault_max_pu=i_max_pu,
        i_fault_max_ka=i_max_ka,
        fault_mva=fault_mva,
        bus_voltages_df=pd.DataFrame(bus_rows),
        branch_contributions_df=pd.DataFrame(branch_rows),
    )
