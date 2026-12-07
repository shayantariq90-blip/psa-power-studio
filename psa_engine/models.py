"""Core data models for 3-to-30 bus power system networks."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

BusType = Literal["Slack", "PV", "PQ"]
BranchType = Literal["Line", "Transformer"]
WindingConfig = Literal["Line", "Yg-Yg", "Yg-D", "D-Yg", "D-D", "Y-Y"]


@dataclass
class Bus:
    """Represents a network bus (node) with generation, load, shunt, and fault data."""

    bus_id: int
    name: str
    bus_type: BusType = "PQ"
    base_kv: float = 138.0
    vm_pu: float = 1.0
    va_deg: float = 0.0
    p_gen_mw: float = 0.0
    q_gen_mvar: float = 0.0
    p_load_mw: float = 0.0
    q_load_mvar: float = 0.0
    q_min_mvar: float = -9999.0
    q_max_mvar: float = 9999.0
    g_shunt_mw: float = 0.0
    b_shunt_mvar: float = 0.0
    v_min_pu: float = 0.95
    v_max_pu: float = 1.05
    # Sequence reactances on system MVA base for short-circuit studies (when generator/source present)
    gen_x1_pu: float = 0.15
    gen_x2_pu: float = 0.15
    gen_x0_pu: float = 0.05
    gen_xn_pu: float = 0.0
    gen_grounded: bool = True
    # Optional 2D layout coordinates for Single-Line Diagram (normalized 0..100)
    x_pos: float | None = None
    y_pos: float | None = None

    def net_p_pu(self, base_mva: float) -> float:
        return (self.p_gen_mw - self.p_load_mw) / base_mva

    def net_q_pu(self, base_mva: float) -> float:
        return (self.q_gen_mvar - self.q_load_mvar) / base_mva


@dataclass
class Branch:
    """Represents a transmission line (pi-model) or two-winding transformer."""

    branch_id: int
    from_bus: int
    to_bus: int
    branch_type: BranchType = "Line"
    r_pu: float = 0.02
    x_pu: float = 0.08
    b_total_pu: float = 0.02
    r0_pu: float | None = None
    x0_pu: float | None = None
    tap_ratio: float = 1.0
    phase_shift_deg: float = 0.0
    winding_config: WindingConfig = "Line"
    rate_a_mva: float = 250.0
    length_km: float = 0.0
    in_service: bool = True
    name: str = ""

    def effective_r0(self) -> float:
        if self.r0_pu is not None:
            return self.r0_pu
        return self.r_pu if self.branch_type == "Transformer" else 2.5 * self.r_pu

    def effective_x0(self) -> float:
        if self.x0_pu is not None:
            return self.x0_pu
        return self.x_pu if self.branch_type == "Transformer" else 3.0 * self.x_pu


@dataclass
class PowerSystem:
    """Complete container for a power network (3 to 30+ buses)."""

    name: str = "Untitled Power System"
    base_mva: float = 100.0
    frequency_hz: float = 60.0
    description: str = ""
    buses: list[Bus] = field(default_factory=list)
    branches: list[Branch] = field(default_factory=list)

    def sorted_buses(self) -> list[Bus]:
        return sorted(self.buses, key=lambda b: b.bus_id)

    def bus_index_map(self) -> dict[int, int]:
        return {bus.bus_id: idx for idx, bus in enumerate(self.sorted_buses())}

    def get_bus(self, bus_id: int) -> Bus:
        for b in self.buses:
            if b.bus_id == bus_id:
                return b
        raise KeyError(f"Bus ID {bus_id} not found.")

    def validate(self) -> list[str]:
        """Validate topology and electrical parameters, returning any errors."""
        errors: list[str] = []
        if self.base_mva <= 0:
            errors.append("System Base MVA must be positive.")
        if len(self.buses) < 2:
            errors.append("System must contain at least 2 buses.")
        bus_ids = [b.bus_id for b in self.buses]
        if len(bus_ids) != len(set(bus_ids)):
            errors.append("Duplicate Bus IDs detected.")
        slack_buses = [b for b in self.buses if b.bus_type == "Slack"]
        if len(slack_buses) != 1:
            errors.append(
                f"System must have exactly 1 Slack (Swing) bus; found {len(slack_buses)}."
            )
        id_set = set(bus_ids)
        active_branches = [br for br in self.branches if br.in_service]
        if not active_branches:
            errors.append("System must have at least one in-service branch.")
        adj: dict[int, set[int]] = {bid: set() for bid in bus_ids}
        for br in active_branches:
            if br.from_bus not in id_set or br.to_bus not in id_set:
                errors.append(
                    f"Branch {br.branch_id} references unknown bus ({br.from_bus} -> {br.to_bus})."
                )
                continue
            if br.from_bus == br.to_bus:
                errors.append(f"Branch {br.branch_id} has identical from/to bus {br.from_bus}.")
            if abs(br.r_pu) < 1e-12 and abs(br.x_pu) < 1e-12:
                errors.append(f"Branch {br.branch_id} has zero series impedance (R=0, X=0).")
            if br.tap_ratio <= 0:
                errors.append(f"Branch {br.branch_id} tap_ratio must be > 0.")
            adj[br.from_bus].add(br.to_bus)
            adj[br.to_bus].add(br.from_bus)

        # Connectivity check (BFS)
        if bus_ids:
            visited: set[int] = set()
            stack = [bus_ids[0]]
            while stack:
                curr = stack.pop()
                if curr in visited:
                    continue
                visited.add(curr)
                stack.extend(adj.get(curr, set()) - visited)
            isolated = sorted(id_set - visited)
            if isolated:
                errors.append(f"Islanded/disconnected bus(es) detected: {isolated}.")
        return errors

    def clone(self) -> PowerSystem:
        return PowerSystem(
            name=self.name,
            base_mva=self.base_mva,
            frequency_hz=self.frequency_hz,
            description=self.description,
            buses=[Bus(**vars(b)) for b in self.buses],
            branches=[Branch(**vars(br)) for br in self.branches],
        )
