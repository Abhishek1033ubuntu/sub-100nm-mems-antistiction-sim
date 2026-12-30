"""5,000-shot forward-monotone Monte Carlo stress audit and CSV exporter."""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
import numpy as np
import pandas as pd

from scripts.two_mems_pilot_beam import CASIMIR_CONST, EPS0


class State(str, Enum):
    HOLD_VERIFY = "HOLD_VERIFY"
    NO_GO_TRIP = "NO_GO_TRIP"
    GATED_RECOVERY = "GATED_RECOVERY"
    POST_CHECK = "POST_CHECK"
    QUARANTINE = "QUARANTINE"


@dataclass(frozen=True)
class GuardConfig:
    min_gap_ratio: float = 0.12
    vpi_drift_tol_pct: float = 1.0
    witness_defer_ratio: float = 0.75
    restick_ratio: float = 0.60
    max_retries: int = 3
    pos_tol_nm: float = 1.2


def wilson_ci95(k, n):
    if n == 0:
        return (0.0, 0.0)
    z = 1.959963984540054
    p = k / n
    denom = 1.0 + z**2 / n
    center = (p + z**2 / (2.0 * n)) / denom
    half = (z * np.sqrt((p * (1.0 - p) + z**2 / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def physics_sanity_audit(d0_nm=82.26, k_eff=12.0, a_eff=1e-10, a_h=1.5e-19, gap_ratio=0.10, p_mw=2.5, t_ns=500.0):
    d0 = d0_nm * 1e-9
    g = gap_ratio * d0
    f_vdw = (a_h * a_eff) / (6.0 * np.pi * (g**3))
    f_cas = (CASIMIR_CONST * a_eff) / (g**4)
    f_restore = k_eff * (d0 - g)
    net_hold_uN = max(0.0, (f_vdw + f_cas - f_restore) * 1e6)
    e_nj = (p_mw * 1e-3) * (t_ns * 1e-9) * 1e9
    break_even_peel_uN_per_nJ = net_hold_uN / max(e_nj, 1e-12)
    return pd.DataFrame([{
        "d0_nm": d0_nm,
        "k_eff_N_m": k_eff,
        "gap_ratio": gap_ratio,
        "f_vdw_uN": round(f_vdw * 1e6, 4),
        "f_cas_uN": round(f_cas * 1e6, 4),
        "f_restore_uN": round(f_restore * 1e6, 4),
        "net_hold_uN": round(net_hold_uN, 4),
        "pulse_energy_nJ": round(e_nj, 4),
        "break_even_peel_uN_per_nJ": round(break_even_peel_uN_per_nJ, 4),
    }])


def run_forward_mc_campaign(
    n_mc=5000,
    seed=20261230,
    recovery_source="biphasic_electrostatic",
    peel_uN_per_nJ=45.0,
    guards: GuardConfig = GuardConfig(),
):
    regimes = [
        {"name": "R0_nominal",        "p_mw": 2.5, "t_ns": 500.0, "iso_db": 28.0, "sub_coup": 0.08, "adh_mult": 1.0, "trap_mult": 1.0, "iso_drop_db": 0.0, "role_perm": (0, 1, 2)},
        {"name": "R1_order_perm_A",   "p_mw": 2.5, "t_ns": 500.0, "iso_db": 28.0, "sub_coup": 0.08, "adh_mult": 1.0, "trap_mult": 1.0, "iso_drop_db": 0.0, "role_perm": (1, 0, 2)},
        {"name": "R1_order_perm_B",   "p_mw": 2.5, "t_ns": 500.0, "iso_db": 28.0, "sub_coup": 0.08, "adh_mult": 1.0, "trap_mult": 1.0, "iso_drop_db": 0.0, "role_perm": (2, 1, 0)},
        {"name": "R2_crosstalk_stress", "p_mw": 2.5, "t_ns": 500.0, "iso_db": 28.0, "sub_coup": 0.20, "adh_mult": 1.1, "trap_mult": 1.2, "iso_drop_db": 6.0, "role_perm": (0, 1, 2)},
        {"name": "R3_rough_weld_cliff", "p_mw": 2.5, "t_ns": 500.0, "iso_db": 28.0, "sub_coup": 0.14, "adh_mult": 1.5, "trap_mult": 1.5, "iso_drop_db": 4.0, "role_perm": (0, 1, 2)},
        {"name": "R4_fatigue_thermal",  "p_mw": 2.5, "t_ns": 500.0, "iso_db": 28.0, "sub_coup": 0.12, "adh_mult": 1.2, "trap_mult": 2.2, "iso_drop_db": 3.0, "role_perm": (0, 1, 2)},
    ]

    src_trap_scale = {
        "biphasic_electrostatic": 0.65,
        "piezo_impulse_dither": 0.85,
        "thermal_drain_pulse": 1.25,
    }.get(recovery_source, 1.0)

    d0 = 82.26e-9
    k_eff = 12.0
    a_eff = 1e-10
    a_h = 1.5e-19
    v_pi0 = np.sqrt((8.0 * k_eff * (d0**3)) / (27.0 * EPS0 * a_eff))
    g_b = 0.10 * d0
    f_base_uN = max(0.0, ((a_h * a_eff) / (6.0 * np.pi * (g_b**3)) + (CASIMIR_CONST * a_eff) / (g_b**4) - k_eff * (d0 - g_b)) * 1e6)

    out_rows = []
    for reg in regimes:
        rng = np.random.default_rng(seed)
        e_nj = (reg["p_mw"] * 1e-3) * (reg["t_ns"] * 1e-9) * 1e9
        f_rel_base = peel_uN_per_nJ * e_nj

        joint_ok, quarantined, deferred_count, recovered_count, retries_arr = [], [], [], [], []
        for _ in range(n_mc):
            cal_err = np.clip(1.0 + rng.normal(0.0, 0.08), 0.70, 1.30)
            iso_eff = max(6.0, reg["iso_db"] - reg["iso_drop_db"] + rng.normal(0.0, 2.5))
            leak_ratio = 10.0 ** (-iso_eff / 10.0)
            f_hold_uN = f_base_uN * reg["adh_mult"] * np.clip(1.0 + rng.normal(0.0, 0.12), 0.6, 1.6)

            trap = np.zeros(3)
            pos = np.zeros(3)
            state = [State.HOLD_VERIFY, State.NO_GO_TRIP, State.HOLD_VERIFY]
            idx_prior, idx_target, idx_witness = reg["role_perm"]

            retries = 0
            deferred = 0
            recovered = False

            while retries < guards.max_retries and state[idx_target] != State.QUARANTINE:
                drift_pct = 100.0 * trap / v_pi0
                if (
                    drift_pct[idx_prior] >= guards.witness_defer_ratio * guards.vpi_drift_tol_pct
                    or drift_pct[idx_witness] >= guards.witness_defer_ratio * guards.vpi_drift_tol_pct
                ):
                    state[idx_target] = State.QUARANTINE
                    deferred += 1
                    break

                retries += 1
                state[idx_target] = State.GATED_RECOVERY

                p_target = reg["p_mw"] * cal_err
                p_prior = reg["p_mw"] * reg["sub_coup"] * cal_err
                p_witness = reg["p_mw"] * max(leak_ratio, 0.5 * reg["sub_coup"]) * cal_err

                trap[idx_target] += 0.0025 * reg["trap_mult"] * src_trap_scale * p_target
                trap[idx_prior] += 0.0018 * reg["trap_mult"] * src_trap_scale * p_prior
                trap[idx_witness] += 0.0018 * reg["trap_mult"] * src_trap_scale * p_witness

                pos[idx_prior] += abs(0.45 * p_prior + rng.normal(0.0, 0.10))
                pos[idx_witness] += abs(0.35 * p_witness + rng.normal(0.0, 0.08))

                state[idx_target] = State.POST_CHECK
                drift_after = 100.0 * trap / v_pi0
                disengaged = (f_rel_base * cal_err) >= f_hold_uN
                restick_risk = drift_after[idx_target] > (guards.restick_ratio * guards.vpi_drift_tol_pct)

                if disengaged and (not restick_risk) and (drift_after[idx_target] <= guards.vpi_drift_tol_pct):
                    state[idx_target] = State.HOLD_VERIFY
                    recovered = True
                    break
                if retries >= guards.max_retries:
                    state[idx_target] = State.QUARANTINE

            drift_final = 100.0 * trap / v_pi0
            prior_ok = (pos[idx_prior] <= guards.pos_tol_nm) and (drift_final[idx_prior] <= guards.vpi_drift_tol_pct)
            witness_ok = (pos[idx_witness] <= guards.pos_tol_nm) and (drift_final[idx_witness] <= guards.vpi_drift_tol_pct)
            target_ok = recovered and (drift_final[idx_target] <= guards.vpi_drift_tol_pct)

            joint_ok.append(prior_ok and witness_ok and target_ok)
            quarantined.append(state[idx_target] == State.QUARANTINE)
            deferred_count.append(deferred)
            recovered_count.append(recovered)
            retries_arr.append(retries)

        k_pass = int(np.sum(joint_ok))
        lo, hi = wilson_ci95(k_pass, n_mc)
        out_rows.append({
            "regime": reg["name"],
            "source": recovery_source,
            "n_mc": n_mc,
            "recovered": round(float(np.mean(recovered_count)), 4),
            "quarantined": round(float(np.mean(quarantined)), 4),
            "deferred": round(float(np.mean(deferred_count)), 4),
            "joint_pass": round(k_pass / n_mc, 4),
            "ci95_lo": round(lo, 4),
            "ci95_hi": round(hi, 4),
            "mean_retries": round(float(np.mean(retries_arr)), 2),
        })
    return pd.DataFrame(out_rows)


if __name__ == "__main__":
    out_dir = Path("results")
    out_dir.mkdir(parents=True, exist_ok=True)
    audit_df = physics_sanity_audit()
    mc_df = run_forward_mc_campaign(n_mc=5000, recovery_source="biphasic_electrostatic")
    audit_df.to_csv(out_dir / "physics_sanity_audit.csv", index=False)
    mc_df.to_csv(out_dir / "mc_5000_results_biphasic.csv", index=False)
    print(mc_df.to_string(index=False))
