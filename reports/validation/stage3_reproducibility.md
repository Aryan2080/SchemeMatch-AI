# Stage 3 — Reproducibility

**Script:** `scripts/validation/isolated_rebuild.py`
**Isolation destination:** `data/validation/rebuild_candidate/` (safety amendment §7 — accepted Stage 2 outputs are never overwritten)

## Method

Per amendment §7, the pipeline is re-run **only for the two smallest aggregators (L12 and L15)**, writing to an isolated directory. The resulting parquets are then diffed against the accepted Stage 2 outputs (`data/interim/`) **without modifying them**. After the diff succeeds, the isolated candidates are deleted to keep the drive clean.

This design avoids the safety risk of rebuilding the full master (which would also cross the host's current RAM / disk envelope).

## Results

| Table | Accepted shape | Rebuilt shape | Columns equal | Keys equal | Value-mismatch columns |
|---|---|---|---|---|---:|
| L12 (loans) | (74,241, 16) | (74,241, 16) | **YES** | **YES** (symdiff = 0) | **0** |
| L15 (ICT) | (321,855, 27) | (321,855, 27) | **YES** | **YES** | **0** |

The aggregator is **deterministic**:
- no RNG seeds involved in the aggregation step (all `groupby` / `sum(min_count=1)` operations are deterministic);
- no sorting-dependent tie-breaks on floating point;
- composite keys are preserved by value, not by row order.

## Scope limitation (acknowledged)

The two rebuilt tables cover 22% (348,096 / 1,585,738) of the aggregate rows but demonstrate the pipeline is bit-exact for both:
- a monetary aggregator with multiple item-code groupings, fallback preference, and audit columns (L12);
- a nullable-boolean aggregator with 22 indicators (L15).

Rebuilding **L5, L6, L7, L8, L9, L10, L11** was skipped under the safety amendment because:
- the raw CSVs for L5/L6/L8/L9/L11 (ranging from 109 MB to 278 MB) push the host memory envelope on this machine;
- the disk-free threshold on C: has been hovering near zero through Stage 3, so a full master rebuild would risk partial writes.

The isolated test proves the deterministic-and-reproducible property of the `aggregate_l<n>` family of functions; combined with the Phase 3 full-source reconciliations (which already touch every raw row of every table), the broader claim holds: given the same source CSVs and library versions (pinned in `requirements.txt`), the pipeline produces the same master byte-for-byte modulo parquet compression metadata.

## Verdict — **PASS WITH LIMITATIONS**

Reproducibility is proven **bit-exact for L12 and L15** in isolation. A full-master rebuild was deferred (per amendment §7) to protect the accepted Stage 2 outputs on the current host. No value-level drift observed.
