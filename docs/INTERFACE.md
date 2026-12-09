# Operation reference

| Operation | Request fields | Response |
|---|---|---|
| `open` | `weight`, optional `capacity` | Initial publication and revision 0. Replaces any previous session. |
| `summarize` | `origin`, `samples` | Worker part and sum of squared residuals. A sample uses integer `x` and `y`. |
| `assemble` | `ticket` (ID), `workers` | Usable ticket and per-worker squared residuals. Every worker has `worker` (ID), `origin`, and `samples`. |
| `packet_info` | `ticket` (object) | Summary of submitted field values and observed origins. |
| `round` | `tickets` (two ticket objects) | New revision, weight, adopted IDs and outstanding IDs. |
| `pending` | None | Names of outstanding tickets and current revision. |
| `confirm` | `ticket` (ID), `revision`, `x`, `expected` | Published revision, weight and adopted ID, or a rejection. |
| `probe` | `x`, optional `revision` | Prediction and revision actually read. |
| `compare` | `probes` | Predictions and optional observed residuals in input order. |
| `compare_revisions` | `source`, `target`, `probes` | Marginal and aggregate changes in predictions and absolute error between two revisions. |
| `lookup_tickets` | `tickets` (IDs), optional `unresolved_only` | Statuses in request order, including IDs never seen in the session. |
| `ticket` | `ticket` (ID) | Whether a ticket is pending or adopted and where the state originated. |
| `history` | Optional `after`, optional `limit` | Committed revisions newer than the cursor, earliest first. |
| `inspect` | None | Counters and remaining session capacity context. |
| `close` | None | Ticket and revision counters from the closed session. |

Every request includes `op`. In a group of probes, each item can name an `observed` signed integer and must include `x`. Items passed to `compare` can name an explicit `revision`. Items passed to `compare_revisions` inherit the two revision numbers from `source` and `target`. Residuals use observed minus predicted. A null history cursor signals the end of the results. Errors have `error`, `message`, and `revision` when a session is open; successful calls use the fields in the table.
