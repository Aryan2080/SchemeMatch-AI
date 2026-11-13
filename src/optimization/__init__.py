"""Stage 3 PSO / GA centroid optimisation for SchemeMatch.

Modules:
  objective   — chunked SSE evaluator (project-canonical MiniBatch K-Means objective).
  pso         — numpy PSO over flattened k*d centroid vectors.
  ga          — numpy GA over flattened k*d centroid vectors.
  refinement  — MiniBatch K-Means refinement that accepts supplied initial centroids.

All modules are numpy-only, deterministic under a numpy Generator seed, and
operate inside the configured float64 matrix. No sklearn dependency.
"""
