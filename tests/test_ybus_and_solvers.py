"""Tests for Ybus construction, analytical Jacobian, AC/DC solvers, and 3-to-30 bus scaling."""

import numpy as np
import pytest

from psa_engine.benchmarks import (
    PRESET_LOADERS,
    create_3bus_research_system,
    generate_n_bus_system,
)
from psa_engine.power_flow import (
    _build_polar_jacobian,
    _compute_injections,
    solve_dc_power_flow,
    solve_fast_decoupled,
    solve_gauss_seidel,
    solve_newton_raphson,
)
from psa_engine.ybus import build_ybus


def test_3bus_exact_ybus() -> None:
    sys = create_3bus_research_system()
    y = build_ybus(sys)
    assert y.shape == (3, 3)
    assert np.isclose(y[0, 0], complex(6.25, -18.695), atol=1e-9)
    assert np.isclose(y[0, 1], complex(-5.0, 15.0), atol=1e-9)
    assert np.isclose(y[0, 2], complex(-1.25, 3.75), atol=1e-9)
    assert np.isclose(y[1, 1], complex(20.0 / 3.0, -19.95), atol=1e-9)
    assert np.isclose(y[2, 2], complex(35.0 / 12.0, -8.705), atol=1e-9)


def test_analytical_jacobian_matches_finite_difference() -> None:
    sys = create_3bus_research_system()
    y = build_ybus(sys)
    buses = sys.sorted_buses()
    vm = np.array([b.vm_pu for b in buses], dtype=float)
    va = np.deg2rad([b.va_deg for b in buses])
    ns_idx = [1, 2]
    pq_idx = [2]

    p0, q0 = _compute_injections(y, vm, va)
    j_analytic = _build_polar_jacobian(y, vm, va, p0, q0, ns_idx, pq_idx)

    eps = 1e-7
    j_num = np.zeros_like(j_analytic)
    # Derivatives wrt delta_2, delta_3
    for col, idx in enumerate(ns_idx):
        va_p = va.copy()
        va_m = va.copy()
        va_p[idx] += eps
        va_m[idx] -= eps
        pp, qp = _compute_injections(y, vm, va_p)
        pm, qm = _compute_injections(y, vm, va_m)
        j_num[:2, col] = (pp[ns_idx] - pm[ns_idx]) / (2 * eps)
        j_num[2:, col] = (qp[pq_idx] - qm[pq_idx]) / (2 * eps)

    # Derivative wrt |V3|
    vm_p = vm.copy()
    vm_m = vm.copy()
    vm_p[2] += eps
    vm_m[2] -= eps
    pp, qp = _compute_injections(y, vm_p, va)
    pm, qm = _compute_injections(y, vm_m, va)
    j_num[:2, 2] = (pp[ns_idx] - pm[ns_idx]) / (2 * eps)
    j_num[2:, 2] = (qp[pq_idx] - qm[pq_idx]) / (2 * eps)

    assert np.allclose(j_analytic, j_num, atol=1e-6)


@pytest.mark.parametrize("name", list(PRESET_LOADERS.keys()))
def test_all_presets_nr_gs_fdlf_agree(name: str) -> None:
    sys = PRESET_LOADERS[name]()
    nr = solve_newton_raphson(sys, tol=1e-9)
    gs = solve_gauss_seidel(sys, tol=1e-7, max_iter=800)
    fd = solve_fast_decoupled(sys, tol=1e-8)
    dc = solve_dc_power_flow(sys)

    assert nr.converged
    assert gs.converged
    assert fd.converged
    assert dc.converged

    assert np.allclose(nr.bus_results["V (pu)"], fd.bus_results["V (pu)"], atol=1e-5)
    assert np.allclose(nr.bus_results["V (pu)"], gs.bus_results["V (pu)"], atol=1e-4)
    assert np.allclose(nr.bus_results["Angle (deg)"], fd.bus_results["Angle (deg)"], atol=1e-3)

    # Exact active power balance (accounting for any shunt G_mw)
    shunt_p = sum(
        (v ** 2) * b.g_shunt_mw
        for v, b in zip(nr.bus_results["V (pu)"], sys.sorted_buses())
    )
    assert nr.total_gen_mw == pytest.approx(nr.total_load_mw + nr.total_loss_mw + shunt_p, abs=1e-2)


@pytest.mark.parametrize("n_buses", [3, 5, 10, 18, 25, 30])
@pytest.mark.parametrize("topology", ["Meshed Transmission", "Radial Feeder", "Multi-Voltage Grid"])
def test_parametric_3_to_30_bus_convergence(n_buses: int, topology: str) -> None:
    sys = generate_n_bus_system(n_buses=n_buses, topology=topology)
    assert len(sys.buses) == n_buses
    assert sys.validate() == []
    res = solve_newton_raphson(sys)
    assert res.converged
    assert res.max_mismatch_pu < 1e-8
