# Architecture Specification: Forward-Monotone Anti-Stiction Controller

## 1. State Machine States
- `HOLD_VERIFY`: Nominal settled/latched verification state.
- `NO_GO_TRIP`: Non-bypassable safety fault state; drive output forced to `0.0`.
- `GATED_RECOVERY`: Bounded recovery burst (`biphasic_electrostatic` primary proxy) under active isolation.
- `POST_CHECK`: Post-pulse verification of disengagement, `|delta V_PI|` drift, and re-stick margin.
- `QUARANTINE`: Terminal lockout state for the current cycle; requires explicit external reset/recalibration.

## 2. Guard Limits (`GuardConfig`)
| Parameter | Default | Role |
| :--- | :---: | :--- |
| `min_gap_ratio` | `0.12` | Hard no-go gap floor relative to `d0` |
| `vpi_drift_tol_pct` | `1.0` | Maximum allowed `|delta V_PI|` drift (%) |
| `witness_defer_ratio` | `0.75` | Quarantine/defer threshold on `prior_latched` or `witness` |
| `restick_ratio` | `0.60` | Re-stick risk fraction of `vpi_drift_tol_pct` |
| `max_retries` | `3` | Hard monotonic retry cap per fault event |
| `pos_tol_nm` | `1.2` | Maximum allowed positional drift on non-target channels |

## 3. Non-Bypassability & Symmetry Rules
1. **Supervisor priority:** Gap, thermal, and drift trip-wires execute before any waveform or recovery command.
2. **Forward-only progression:** No backward rollback into unverified actuation; retries increment monotonically up to `max_retries`.
3. **Explicit role indexing:** Channels are tracked by explicit roles (`prior_latched`, `active_target`, `witness`) with configurable `role_perm` tuples rather than ad-hoc variable swaps.
