"""3-task single-die anti-stiction non-interference harness (Task A, B, C)."""

import numpy as np
import pandas as pd

from scripts.two_mems_pilot_beam import CASIMIR_CONST, EPS0


def make_task_node(name, role, d0_nm=82.26, k_eff=12.0, a_eff=1e-10, a_h=1.5e-19, eps_r=1.0):
    d0 = d0_nm * 1e-9
    v_pi0 = np.sqrt((8.0 * k_eff * (d0**3)) / (27.0 * EPS0 * eps_r * a_eff))
    return {
        "name": name,
        "role": role,
        "d0": d0,
        "k_eff": k_eff,
        "a_eff": a_eff,
        "a_h": a_h,
        "eps_r": eps_r,
        "v_pi0": v_pi0,
        "gap_ratio_hold": 0.35 if role == "latched_prior" else (0.10 if role == "stuck_target" else 1.00),
        "v_trap_cum_v": 0.0,
        "pos_drift_nm": 0.0,
    }


def run_three_task_non_interference(
    recovery_power_mw=2.5,
    pulse_duration_ns=500.0,
    shroud_attenuation_db=28.0,
    substrate_coupling=0.08,
    max_retries=3,
    pos_tol_nm=1.2,
    vpi_drift_tol_pct=1.0,
    peel_uN_per_nJ=45.0,
    n_mc=200,
    seed=20261230,
):
    rng = np.random.default_rng(seed)
    leak_ratio = 10.0 ** (-shroud_attenuation_db / 10.0)
    e_nj = (recovery_power_mw * 1e-3) * (pulse_duration_ns * 1e-9) * 1e9
    f_release_uN = peel_uN_per_nJ * e_nj

    records = []
    for _ in range(n_mc):
        task_a = make_task_node("Task_A_Prior", "latched_prior")
        task_b = make_task_node("Task_B_Target", "stuck_target")
        task_c = make_task_node("Task_C_Witness", "idle_witness")

        g_b = task_b["d0"] * task_b["gap_ratio_hold"]
        f_vdw = (task_b["a_h"] * task_b["a_eff"]) / (6.0 * np.pi * (g_b**3))
        f_cas = (CASIMIR_CONST * task_b["a_eff"]) / (g_b**4)
        f_restore = task_b["k_eff"] * (task_b["d0"] - g_b)
        f_hold_uN = max(0.0, (f_vdw + f_cas - f_restore) * 1e6)

        recovered_b = False
        retries_used = 0
        for _ in range(max_retries):
            retries_used += 1
            cal_err = np.clip(1.0 + rng.normal(0.0, 0.06), 0.80, 1.20)
            p_b = recovery_power_mw * cal_err
            p_a = recovery_power_mw * substrate_coupling * cal_err
            p_c = recovery_power_mw * max(leak_ratio, 0.5 * substrate_coupling) * cal_err

            task_a["v_trap_cum_v"] += 0.0018 * p_a
            task_b["v_trap_cum_v"] += 0.0025 * p_b
            task_c["v_trap_cum_v"] += 0.0018 * p_c

            task_a["pos_drift_nm"] += (0.45 * p_a) + rng.normal(0.0, 0.08)
            task_c["pos_drift_nm"] += (0.35 * p_c) + rng.normal(0.0, 0.06)

            if (f_release_uN * cal_err) >= f_hold_uN:
                recovered_b = True
                break

        drift_a = 100.0 * task_a["v_trap_cum_v"] / task_a["v_pi0"]
        drift_b = 100.0 * task_b["v_trap_cum_v"] / task_b["v_pi0"]
        drift_c = 100.0 * task_c["v_trap_cum_v"] / task_c["v_pi0"]

        a_ok = (abs(task_a["pos_drift_nm"]) <= pos_tol_nm) and (drift_a <= vpi_drift_tol_pct)
        c_ok = (abs(task_c["pos_drift_nm"]) <= pos_tol_nm) and (drift_c <= vpi_drift_tol_pct)
        b_ok = recovered_b and (drift_b <= vpi_drift_tol_pct)

        records.append({
            "recovered_B": recovered_b,
            "A_stable": a_ok,
            "C_stable": c_ok,
            "all_pass": b_ok and a_ok and c_ok,
            "retries_used": retries_used,
            "drift_A_pct": drift_a,
            "drift_C_pct": drift_c,
        })

    df = pd.DataFrame(records)
    summary = pd.DataFrame([{
        "recovery_power_mw": recovery_power_mw,
        "pulse_duration_ns": pulse_duration_ns,
        "shroud_db": shroud_attenuation_db,
        "B_disengage_rate": round(float(df["recovered_B"].mean()), 3),
        "A_prior_stable_rate": round(float(df["A_stable"].mean()), 3),
        "C_witness_stable_rate": round(float(df["C_stable"].mean()), 3),
        "joint_stable_pass_rate": round(float(df["all_pass"].mean()), 3),
        "mean_retries": round(float(df["retries_used"].mean()), 2),
        "max_drift_A_pct": round(float(df["drift_A_pct"].max()), 3),
        "max_drift_C_pct": round(float(df["drift_C_pct"].max()), 3),
    }])
    return df, summary


if __name__ == "__main__":
    rows = []
    for p_mw, t_ns, db in [(0.5, 50.0, 20.0), (2.5, 500.0, 28.0), (5.0, 500.0, 32.0)]:
        _, s = run_three_task_non_interference(recovery_power_mw=p_mw, pulse_duration_ns=t_ns, shroud_attenuation_db=db)
        rows.append(s)
    print(pd.concat(rows, ignore_index=True).to_string(index=False))
