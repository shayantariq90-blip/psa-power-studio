"""N-1 Contingency Screening & Voltage Stability Analysis."""

from __future__ import annotations

from dataclasses import dataclass
import pandas as pd

from psa_engine.models import PowerSystem
from psa_engine.power_flow import solve_newton_raphson


@dataclass
class ContingencyResult:
    summary_df: pd.DataFrame
    total_contingencies: int
    secure_count: int
    violation_count: int
    non_converged_count: int


def _is_connected(system: PowerSystem) -> bool:
    bus_ids = [b.bus_id for b in system.buses]
    adj: dict[int, set[int]] = {bid: set() for bid in bus_ids}
    for br in system.branches:
        if br.in_service:
            adj[br.from_bus].add(br.to_bus)
            adj[br.to_bus].add(br.from_bus)
    visited: set[int] = set()
    stack = [bus_ids[0]]
    while stack:
        curr = stack.pop()
        if curr in visited:
            continue
        visited.add(curr)
        stack.extend(adj[curr] - visited)
    return len(visited) == len(bus_ids)


def run_n_minus_1_screening(system: PowerSystem) -> ContingencyResult:
    """Outage each in-service branch one at a time and solve full AC Newton-Raphson."""
    rows = []
    secure_count = 0
    violation_count = 0
    non_converged = 0

    for idx, br in enumerate(system.branches):
        if not br.in_service:
            continue

        cloned = system.clone()
        cloned.branches[idx].in_service = False
        label = f"Outage Br {br.branch_id} ({br.from_bus}-{br.to_bus})"

        if not _is_connected(cloned):
            non_converged += 1
            rows.append(
                {
                    "Contingency": label,
                    "Converged": False,
                    "Min V (pu)": None,
                    "Max V (pu)": None,
                    "Max Loading (%)": None,
                    "Loss (MW)": None,
                    "Status": "Network Islanded",
                }
            )
            continue

        try:
            res = solve_newton_raphson(cloned, tol=1e-7, max_iter=40)
            if not res.converged:
                non_converged += 1
                rows.append(
                    {
                        "Contingency": label,
                        "Converged": False,
                        "Min V (pu)": None,
                        "Max V (pu)": None,
                        "Max Loading (%)": None,
                        "Loss (MW)": None,
                        "Status": "Did Not Converge",
                    }
                )
                continue

            v_min = float(res.bus_results["V (pu)"].min())
            v_max = float(res.bus_results["V (pu)"].max())
            max_load = float(res.branch_results["Loading (%)"].max())
            v_viol = (res.bus_results["Status"] != "Normal").any()
            b_viol = (res.branch_results["Status"] != "Normal").any()

            if v_viol or b_viol:
                violation_count += 1
                status = "Violation"
                if v_viol and b_viol:
                    status = "Voltage + Thermal Violation"
                elif v_viol:
                    status = "Voltage Violation"
                else:
                    status = "Thermal Overload"
            else:
                secure_count += 1
                status = "Secure"

            rows.append(
                {
                    "Contingency": label,
                    "Converged": True,
                    "Min V (pu)": round(v_min, 4),
                    "Max V (pu)": round(v_max, 4),
                    "Max Loading (%)": round(max_load, 2),
                    "Loss (MW)": round(res.total_loss_mw, 4),
                    "Status": status,
                }
            )
        except Exception as exc:
            non_converged += 1
            rows.append(
                {
                    "Contingency": label,
                    "Converged": False,
                    "Min V (pu)": None,
                    "Max V (pu)": None,
                    "Max Loading (%)": None,
                    "Loss (MW)": None,
                    "Status": f"Error: {exc}",
                }
            )

    return ContingencyResult(
        summary_df=pd.DataFrame(rows),
        total_contingencies=len(rows),
        secure_count=secure_count,
        violation_count=violation_count,
        non_converged_count=non_converged,
    )
