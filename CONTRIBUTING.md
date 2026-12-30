# Contributing to `sub-100nm-mems-antistiction-sim`

Thank you for reviewing or extending this in-silico Proof of Concept.

## Scope & Expectations
- **Preserve falsification honesty:** Do not remove Wilson 95% confidence intervals, quarantine counters, or `R0-R4` boundary disclosures when reporting simulation updates.
- **Separate proxies from measurements:** Clearly label any assumed `peel_uN_per_nJ` or charge-trap scaling constants as uncalibrated proxies unless backed by FEM or bench data.
- **GitHub rendering hygiene:** Use standard Markdown without MathJax/LaTeX dependencies in `README.md` and repository docs.

## Reporting Issues or Suggesting Improvements
1. Open an issue referencing the relevant module under `scripts/` or regime in `results/mc_5000_results_biphasic.csv`.
2. Include Python/NumPy/Pandas versions, random seed (`20261230` default), and exact parameter overrides.
3. For physics or calibration extensions, note whether the change targets nominal actuation, isolation/crosstalk, or post-recovery quarantine logic.

## Attribution
Contributions are licensed under the repository's **MIT License**. Developed by **Abhishek Singh** (`0009-0004-6913-096X`) with Google Gemini AI collaboration.
