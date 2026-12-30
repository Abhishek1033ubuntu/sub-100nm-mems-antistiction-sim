# Case Study Notes: Sub-100 nm MEMS Actuation & Forward-Monotone Anti-Stiction

## 1. Executive Summary
This repository (`sub-100nm-mems-antistiction-sim`) documents an in-silico Proof of Concept for preventing and safely recovering from stiction in sub-100 nm electrostatic MEMS/NEMS actuators without disturbing neighboring tasks on the same die.

- **Nominal baseline:** Twin-MEMS model (`k_eff = 12.00 N/m`, vacuum-equivalent `d0 = 82.26 nm`, `eps_r = 1.0`) with passive dimple standoffs, slew-limited ramping (`t_ramp = 12`), and curved braking (`curved_brake`).
- **Control architecture:** Forward-monotone, non-bypassable state machine (`HOLD_VERIFY -> NO_GO_TRIP -> GATED_RECOVERY -> POST_CHECK -> HOLD_VERIFY | QUARANTINE`), capped at `max_retries = 3` with explicit role-indexed channel descriptors (`prior_latched`, `active_target`, `witness`).
- **Primary recovery source:** Biphasic electrostatic pull-off and charge-bleed conditioning (`2.5 mW / 500 ns`, `1.25 nJ` nominal proxy, `28+ dB` isolation), selected over optical/X-ray beams to avoid oxide ionization trapping.

---

![MEMS Package & Cavity Context](figures/mems_package_cavity_architecture.png) | **Packaging Context:** Illustrates hermetic cavity framing, standoff dimples, capacitive readout feedback, and sub-100 nm gap constraints. |
| ![MEMS Actuator Modalities](figures/mems_actuator_modalities.png) | **Actuation & Recovery Context:** Compares electrostatic parallel-plate, comb-drive, bimorph, and micro-magnetic architectures alongside non-beam recovery options. |

---

## 2. Final 5,000-Shot Monte Carlo Operating Envelope (R0–R4)
Source: `biphasic_electrostatic` (`n_mc = 5,000` per regime, Wilson 95% confidence intervals).

| Regime | Recovered | Quarantined | Joint Pass (95% CI) | Mean Retries | Envelope Status |
| :--- | :---: | :---: | :---: | :---: | :--- |
| `R0_nominal` | 1.0000 | 0.0000 | 1.0000 (0.9992–1.0000) | 1.00 | Qualified nominal recovery |
| `R1_order_perm_A` | 1.0000 | 0.0000 | 1.0000 (0.9992–1.0000) | 1.00 | Permutation-invariant (lumped model) |
| `R1_order_perm_B` | 1.0000 | 0.0000 | 1.0000 (0.9992–1.0000) | 1.00 | Permutation-invariant (lumped model) |
| `R2_crosstalk_stress` | 0.9998 | 0.0002 | 0.9998 (0.9989–1.0000) | 1.00 | Qualified under coupling/isolation stress |
| `R3_rough_weld_cliff` | 0.9674 | 0.0326 | 0.9674 (0.9621–0.9720) | 1.07 | Conditional recovery; 3.26% quarantined |
| `R4_fatigue_thermal` | 0.5124 | 0.4876 | 0.5124 (0.4985–0.5262) | 1.98 | Hard ceiling; requires recalibration/lockout |

## 3. Key Limitations & Falsification Gates
- **Proxy coupling constants:** `peel_uN_per_nJ` (break-even floor `23.15 uN/nJ` at `2.5 mW / 500 ns` against the `28.94 uN` worst-case `g = 0.10 * d0` Casimir/vdW bound) and charge-trap scaling factors require FEM/bench calibration before fabrication.
- **Physical layout symmetry:** Earlier `R1_order_reversed` (`0.7058`) highlighted bus/role sensitivity; physical layout parasitic extraction and thermal coupling checks remain required before tape-out.
- **No thermal/fatigue immunity:** `R4_fatigue_thermal` proves that severe cumulative drift must trigger `QUARANTINE` rather than repeated forcing.
- **Scope boundary:** `project-nest` integration is out of scope; this study covers switching and gap-control mitigations, not inertial or gravity sensing.

## 4. Attribution & IP Notice
- **Author:** Abhishek Singh (ORCID: `0009-0004-6913-096X`, GitHub: `Abhishek1033ubuntu`).
- **AI Collaboration:** Developed with Google Gemini AI assistance; see `References.md` for IP-protection citation policy.
