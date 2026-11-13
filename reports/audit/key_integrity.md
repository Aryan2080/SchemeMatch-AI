# Cross-table composite-key integrity vs. L2

Composite key: `(fsu, segno, sss, estno)` as strings.

| table    |   n_unique_keys |   keys_matching_L2 |   keys_only_in_aux |   L2_keys_absent_from_aux |   coverage_of_L2_pct |
|:---------|----------------:|-------------------:|-------------------:|--------------------------:|---------------------:|
| asuseL3  |          712651 |             712651 |                  0 |                         0 |              100     |
| asuseL6  |          729054 |             712651 |              16403 |                         0 |              100     |
| asuseL7  |          111442 |             111442 |                  0 |                    601209 |               15.638 |
| asuseL9  |          712651 |             712651 |                  0 |                         0 |              100     |
| asuseL11 |          699189 |             699189 |                  0 |                     13462 |               98.111 |
| asuseL12 |           74241 |              74241 |                  0 |                    638410 |               10.418 |

## Interpretation

**Orphan keys detected** — rows in auxiliary tables whose composite key is NOT present in L2:

- `asuseL6` has 16,403 unique keys with no L2 match (729,054 total)

This indicates that `(fsu, segno, sss, estno)` alone is not globally unique across the ASUSE frame, or that the auxiliary tables cover establishments beyond those in L2. The join strategy must widen the key (candidate: add `sch`, `sec`, `nssreg`, `dist`, `strm`, `sstrm`, `subrnd`) or filter aux rows to L2-matching keys before aggregation.
