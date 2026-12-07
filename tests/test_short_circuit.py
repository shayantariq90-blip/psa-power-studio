"""Tests for Zbus Symmetrical Components Short-Circuit Analysis."""

import pytest

from psa_engine.benchmarks import create_3bus_research_system, create_ieee_9bus_system
from psa_engine.short_circuit import solve_fault


@pytest.mark.parametrize("fault_type", ["3P", "SLG", "LL", "DLG"])
def test_3bus_fault_boundary_conditions(fault_type: str) -> None:
    sys = create_3bus_research_system()
    res = solve_fault(sys, fault_bus_id=3, fault_type=fault_type, z_fault_pu=0.0j)  # type: ignore[arg-type]
    assert res.i_fault_max_ka > 1.0
    row = res.bus_voltages_df.loc[res.bus_voltages_df["Bus ID"] == 3].iloc[0]

    if fault_type == "3P":
        assert row["|Va| (pu)"] == pytest.approx(0.0, abs=1e-4)
        assert row["|Vb| (pu)"] == pytest.approx(0.0, abs=1e-4)
        assert row["|Vc| (pu)"] == pytest.approx(0.0, abs=1e-4)
    elif fault_type == "SLG":
        assert row["|Va| (pu)"] == pytest.approx(0.0, abs=1e-4)
        assert abs(res.i_phase_pu[1]) == pytest.approx(0.0, abs=1e-6)
        assert abs(res.i_phase_pu[2]) == pytest.approx(0.0, abs=1e-6)
    elif fault_type == "LL":
        assert abs(res.i_phase_pu[0]) == pytest.approx(0.0, abs=1e-6)
        assert row["|Vb| (pu)"] == pytest.approx(row["|Vc| (pu)"], abs=1e-4)
    elif fault_type == "DLG":
        assert abs(res.i_phase_pu[0]) == pytest.approx(0.0, abs=1e-6)
        assert row["|Vb| (pu)"] == pytest.approx(0.0, abs=1e-4)
        assert row["|Vc| (pu)"] == pytest.approx(0.0, abs=1e-4)


def test_ieee9_transformer_zero_sequence_isolation() -> None:
    sys = create_ieee_9bus_system()
    res = solve_fault(sys, fault_bus_id=8, fault_type="SLG")
    assert res.i_fault_max_ka > 0.5
    assert res.z0_thevenin.imag > 0
