# Full optimal face experiment

This is a public description of the design. The original protocol and associated run metadata are archived separately.

Use 512, 1024 and 1600 weights, 0.25, 0.50 and 0.75 load, binary or mixed patterns and eight replicates per cell. Keep all 144 cases. NumPy PCG64 initializes from SeedSequence([2026112104, kind, N, P, rep]) with kind = 1 for binary and 3 for mixed. Generate the P by N matrix first, then the sign target. Divide the matrix by sqrt(N). Mixed patterns are independent standard normal before scaling.

Maximize the storage margin under the box constraints. Maximize the target response on the zero-response slice, then maximize the margin on the full optimal face. The ratio kplateau/kmax is the normalized plateau width. Compare the regenerated instance outputs to the frozen CSV by ID. Do not drop failures or replace seeds. The provided initial solver may require numerical repairs for difficult cases. The published CSV includes the accepted repaired solutions. Residual summaries do not suffice for recertification.
