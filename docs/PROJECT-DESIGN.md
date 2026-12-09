# Bench modules

AI Infra 与底层算法

## 功能模块

| ID | Responsibility | Contract | Core | Tests |
|---|---|---|---|---|
| M1 | Worker gradient packets | Part and ticket | `commutator/gradient_packets/contracts.py` `commutator/gradient_packets/reduction.py` `commutator/gradient_packets/service.py` `commutator/gradient_packets/samples.py` `commutator/gradient_packets/assembly.py` | `tests/test_packets.py` `tests/test_summaries.py` |
| M2 | Published model revisions | Publication and confirmation | `commutator/model_revisions/contracts.py` `commutator/model_revisions/service.py` `commutator/model_revisions/probes.py` | `tests/test_revisions.py` `tests/test_probes.py` |
| M3 | Round and ticket publication | Pair and pending record | `commutator/batch_decisions/contracts.py` `commutator/batch_decisions/wire.py` `commutator/batch_decisions/policy.py` `commutator/batch_decisions/service.py` `commutator/batch_decisions/support.py` | `tests/test_rounds.py` `tests/test_requests.py` |

A session owns the publication history and routes requests to the appropriate contract. Worker packet summaries preserve the incoming partition details. A publication contains the coefficient used by all probes against its revision. Revision selection and confirmation are observable through the same command as ordinary batch scoring.

## 回归边界

| ID | Behavior | Implementation | Test |
|---|---|---|---|
| TRAP-39 | A one-sample worker tail still counts as one observation. | `commutator/gradient_packets/reduction.py` | `tests/test_summaries.py` |
| TRAP-57 | The same confirmation receipt can be read again without creating another revision. | `commutator/model_revisions/service.py` | `tests/test_revisions.py` |
| TRAP-24 | Halfway signed updates round to the nearest even lattice point. | `commutator/gradient_packets/reduction.py` | `tests/test_summaries.py` |
| TRAP-26 | A confirmation against an aged revision leaves the current state intact. | `commutator/model_revisions/service.py` | `tests/test_revisions.py` |
| TRAP-61 | Equivalent observations give the same update from any worker origin or partition. | `commutator/gradient_packets/reduction.py` | `tests/test_summaries.py` |
| TRAP-62 | A round whose tickets do not commute adopts one ticket and defers the other. | `commutator/batch_decisions/policy.py` | `tests/test_rounds.py` |
| TRAP-63 | A retained ticket is confirmed against the then-current model, not its arrival proposal. | `commutator/batch_decisions/policy.py` | `tests/test_rounds.py` |
