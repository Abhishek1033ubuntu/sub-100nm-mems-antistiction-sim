"""Paired 2-MEMS pilot-beam sweep and safe operating window evaluator."""

import numpy as np
import pandas as pd

EPS0 = 8.854187817e-12
HBAR = 1.054571817e-34
C0 = 299792458.0
CASIMIR_CONST = (np.pi**2 * HBAR * C0) / 240.0


def make_mems_twin(d0=82.26e-9, k_eff=12.0, a_eff=1e-10, a_h=1.5e-19, eps_r=1.0):
    v_pi0 = np.sqrt((8.0 * k_eff * (d0**3)) / (27.0 * EPS0 * eps_r * a_eff))
    return {
        "d0": d0,
        "k_eff": k_eff,
        "a_eff": a_eff,
        "a_h": a_h,
        "eps_r": eps_r,
        "v_pi0": v_pi0,
        "g_contact": 0.10 * d0,
    }


def simulate_two_mems_pilot_beam(
    mems_a,
    mems_b,
    powers_mw=None,
    pulse_duration_ns=50.0,
    shroud_attenuation_db=20.0,
    v_patch_stuck=0.08,
    thermal_limit_k=45.0,
    vpi_drift_limit_pct=1.0,
):
    if powers_mw is None:
        powers_mw = np.linspace(0.05, 5.0, 120)

    t_pulse_s = pulse_duration_ns * 1e-9
    leakage_ratio = 10.0 ** (-shroud_attenuation_db / 10.0)

    g = mems_a["g_contact"]
    f_vdw = (mems_a["a_h"] * mems_a["a_eff"]) / (6.0 * np.pi * (g**3))
    f_cas = (CASIMIR_CONST * mems_a["a_eff"]) / (g**4)
    f_patch = (EPS0 * mems_a["eps_r"] * mems_a["a_eff"] * (v_patch_stuck**2)) / (2.0 * (g**2))
    f_restore = mems_a["k_eff"] * (mems_a["d0"] - g)
    net_stick_force_n = max(0.0, (f_vdw + f_cas + f_patch) - f_restore)

    # PoC proxy coupling constants (flag as uncalibrated until FEM/bench measured)
    k_peel_n_per_mj = 1.6e10
    k_charge_v_per_mw = 0.012
    k_temp_k_per_mw = 11.5

    rows = []
    for p_mw in powers_mw:
        e_mj = (p_mw * 1e-3) * t_pulse_s * 1e3
        bleed = 1.0 - np.exp(-0.95 * p_mw)
        f_patch_rem = f_patch * ((1.0 - bleed) ** 2)
        f_hold_after = max(0.0, (f_vdw + f_cas + f_patch_rem) - f_restore)
        f_release_assist = k_peel_n_per_mj * e_mj

        disengaged_a = bool(f_release_assist >= f_hold_after)
        dt_a_k = k_temp_k_per_mw * p_mw
        vpi_drift_a_pct = 100.0 * (k_charge_v_per_mw * (p_mw**1.35)) / mems_a["v_pi0"]
        harm_a = bool((dt_a_k >= thermal_limit_k) or (vpi_drift_a_pct >= vpi_drift_limit_pct))

        p_b_mw = p_mw * leakage_ratio
        dt_b_k = k_temp_k_per_mw * p_b_mw
        vpi_drift_b_pct = 100.0 * (k_charge_v_per_mw * (p_b_mw**1.35)) / mems_b["v_pi0"]
        harm_b = bool((dt_b_k >= thermal_limit_k) or (vpi_drift_b_pct >= vpi_drift_limit_pct))

        rows.append({
            "power_mw": p_mw,
            "f_hold_after_uN": f_hold_after * 1e6,
            "f_release_uN": f_release_assist * 1e6,
            "disengaged_A": disengaged_a,
            "vpi_drift_A_pct": vpi_drift_a_pct,
            "vpi_drift_B_pct": vpi_drift_b_pct,
            "harm_A": harm_a,
            "harm_B": harm_b,
            "safe_window": bool(disengaged_a and (not harm_a) and (not harm_b)),
        })

    df = pd.DataFrame(rows)
    p_dis_min = df.loc[df["disengaged_A"], "power_mw"].min()
    p_harm_a = df.loc[df["harm_A"], "power_mw"].min()
    p_harm_b = df.loc[df["harm_B"], "power_mw"].min()
    p_harm_min = np.nanmin([p_harm_a, p_harm_b]) if (pd.notna(p_harm_a) or pd.notna(p_harm_b)) else np.nan

    summary = {
        "net_stick_force_uN": round(net_stick_force_n * 1e6, 3),
        "P_disengage_min_mW": round(float(p_dis_min), 3) if pd.notna(p_dis_min) else None,
        "P_harm_A_mW": round(float(p_harm_a), 3) if pd.notna(p_harm_a) else None,
        "P_harm_B_mW": round(float(p_harm_b), 3) if pd.notna(p_harm_b) else None,
        "window_exists": bool(pd.notna(p_dis_min) and (pd.isna(p_harm_min) or p_dis_min < p_harm_min)),
    }
    return df, summary


if __name__ == "__main__":
    mems_a = make_mems_twin(d0=82.26e-9, k_eff=12.0)
    mems_b = make_mems_twin(d0=82.26e-9, k_eff=12.0)
    _, summary = simulate_two_mems_pilot_beam(mems_a, mems_b)
    print("2-MEMS Pilot-Beam Summary:", summary)
