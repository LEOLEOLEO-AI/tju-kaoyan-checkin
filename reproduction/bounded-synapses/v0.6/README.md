# Bounded-synapse readout • numerical reproduction v0.6

Supporting calculations for *Storage margin and residual plasticity of a linear readout with bounded synapses*. This directory is self-contained and has no dependency on the application at the root of the repository.

## Start with the stored results

From this directory run `python3 -B check.py` with Python 3.9 or later. No network connection or third-party package is needed for this step. Use LF line endings for the file checks. SHA256SUMS covers every file except the checksum list itself.

| Quantity | Input | Check |
|---|---|---|
| Normalized plateau widths | data/instance_summary.csv, data/cell_summary.csv | 144 ratios grouped into 18 cells of eight, mean, sample SD, median and extremes |
| Saved audit | data/certificate_residuals.csv | Coverage and recorded pass flags for 468 solver records. This does not recompute certificates from the full primal and dual vectors. |
| Figure 2, low load | data/fig2_replay.csv, data/fig2_summary.csv | Two reconstructed gains per margin. Compare mean and population SD with the historical four-decimal output. The original job only logged aggregates. |
| Supplementary Table S1 | data/table_s1.csv, data/s1_reference.json | 60 gains to five places and the first loss above 1e-5 in each of ten instances |
| Frontier comparisons | data/frontier.csv | Verify fractional margin coordinates for 18 instances. Each row also contains LP and replica estimates. |

The curves, Gaussian endpoints and Appendix C calculations are in data/curves.json, data/endpoints.json and data/appendix_c.json. The B and C batches are in data/appendix_b_checks.json and data/s3_checks.json. Non-finite outputs are stored as null. The basic checker does not solve these systems.

## Optional numerical runs

Use an isolated Python environment with the reference versions in requirements.txt. Run these commands from this directory. Check the smaller cases before scaling up.

~~~sh
python3 -B check.py --solve-s1
python3 -B code/endpoints.py
python3 -B code/large_plateau_revision.py --workers 1 --limit 1
python3 -B code/fig2_low_load_replay.py code/lp_absolute.py run-fig2 --workers 1
~~~

The last command requires a fresh output directory and runs six large LPs. Compare the gains in run-fig2/fig2_low_load_replay.json by instance and margin with data/fig2_replay.csv. With the plateau script, omit --limit 1 for the whole grid. It writes under data/large_plateau_revision/ without replacing the reference CSV files. Solver versions and numerical repairs can affect individual cases, as discussed in evidence/large_plateau_protocol.md. The endpoint script solves the two scalar endpoint systems for each load.

This compact release includes numerical inputs, summaries and selected regeneration routines. The full vector archive, manuscript, editorial files, raw job logs and machine metadata are excluded. No journal decision or additional license is asserted. Cite the specific Git commit when referring to these files.
