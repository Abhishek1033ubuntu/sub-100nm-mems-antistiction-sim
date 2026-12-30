"""Unit-consistent 2-MEMS bug challenge and multi-cycle charge-trap fatigue test."""

import numpy as np
import pandas as pd

from scripts.two_mems_pilot_beam import CASIMIR_CONST, EPS0, make_mems_twin


def run_bug_challenge_2mems(
    mems_a,
    mems_b,
    powers_mw=None,
    pulse_duration_ns=50.0,
    shroud_attenuation_db=20.0,
    v_patch_stuck=0.08,
    n_retry_cycles=10,
    peel_uN_per_nJ=12.0,
    thermal_limit_k=45.0,
    vpi_drift_limit_pct=1.0,
    n_mc=200,
    seed=20261230,
):
    if powers_mw is None:
        powers_mw = np.geomspace(0.001, 5.0, 140)

    rng = np.random.default_rng(seed)
    t_pulse_s = pulse_duration_ns * 1e-9

    g = mems_a["g_contact"]
    f_vdw = (mems_a["a_h"] * mems_a["a_eff"]) / (6.0 * np.pi * (g**3))
    f_cas = (CASIMIR_CONST * mems_a["a_eff"]) / (g**4)
    f_patch_0 = (EPS0 * mems_a["eps_r"] * mems_a["a_eff"] * (v_patch_stuck**2)) / (2.0 * (g**2))
    f_restore = mems_a["k_eff"] * (mems_a["d0"] - g)
    net_stick_uN = max(0.0, (f_vdw + f_cas + f_patch_0) - f_restore) * 1e6

    rows = []
    for p_mw in powers_mw:
        e_nj = p_mw * 1e-3 * t_pulse_s * 1e9
        f_release_uN = peel_uN_per_nJ * e_nj
        dis_ok, safe_1, safe_cum = [], [], []

        for _ in range(n_mc):
            leak_db = max(5.0, shroud_attenuation_db + rng.normal(0.0, 3.0))
            leak_ratio = 10.0 ** (-leak_db / 10.0)
            cal_err = np.clip(1.0 + rng.normal(0.0, 0.08), 0.75, 1.25)

            bleed = 1.0 - np.exp(-0.95 * p_mw)
            f_patch_rem = f_patch_0 * ((1.0 - bleed) ** 2)
            f_hold_uN = max(0.0, (f_vdw + f_cas + f_patch_rem) - f_restore) * 1e6
            d_ok = (f_release_uN * cal_err) >= f_hold_uN

            dt_a = 11.5 * p_mw * cal_err
            vpi_a_1 = 100.0 * (0.012 * (p_mw**1.35) * cal_err) / mems_a["v_pi0"]
            harm_a = (dt_a >= thermal_limit_k) or (vpi_a_1 >= vpi_drift_limit_pct)

            p_b = p_mw * leak_ratio
            dt_b = 11.5 * p_b * cal_err
            vpi_b_1 = 100.0 * (0.012 * (p_b**1.35) * cal_err) / mems_b["v_pi0"]
            harm_b = (dt_b >= thermal_limit_k) or (vpi_b_1 >= vpi_drift_limit_pct)

            v_trap_cum = n_retry_cycles * 0.0015 * p_mw * cal_err
            vpi_a_cum = 100.0 * v_trap_cum / mems_a["v_pi0"]
            cum_ok = (vpi_a_cum < vpi_drift_limit_pct) and (not harm_a) and (not harm_b)

            dis_ok.append(d_ok)
            safe_1.append(d_ok and (not harm_a) and (not harm_b))
            safe_cum.append(d_ok and cum_ok)

        rows.append({
            "power_mw": p_mw,
            "p_disengage": float(np.mean(dis_ok)),
            "p_safe_1shot": float(np.mean(safe_1)),
            "p_safe_cum": float(np.mean(safe_cum)),
        })

    df = pd.DataFrame(rows)
    best_1 = df.loc[df["p_safe_1shot"].idxmax()]
    best_cum = df.loc[df["p_safe_cum"].idxmax()]
    return df, net_stick_uN, best_1, best_cum


if __name__ == "__main__":
    mems_a = make_mems_twin(d0=82.26e-9, k_eff=12.0)
    mems_b = make_mems_twin(d0=82.26e-9, k_eff=12.0)
    _, stick_uN, best_1, best_cum = run_bug_challenge_2mems(mems_a, mems_b)
    print(f"Net stick force: {stick_uN:.3f} uN | Best 1-shot yield: {best_1['p_safe_1shot']:.3f} | Best 10-cycle yield: {best_cum['p_safe_cum']:.3f}")
