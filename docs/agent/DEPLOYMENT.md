# Deployment and operational acceptance

## Topology
Local API gateway → authenticated orchestrator → local retrieval and model service → policy validator → isolated read-only SQL workers. Separate control plane (catalog, model registry, audit) from data plane. Offline training has no production connectivity. Version model, schema, metric catalog, policy and index together; incompatible versions fail preflight.

## Acceptance tests
| Test | Expected |
|---|---|
| unauthorized table/column / user-supplied path | denied before execution |
| prompt injection in question or retrieved metadata | cannot change ACL or tool policy |
| invalid SQL and known repairable error | bounded repair |
| long-running query / worker death | deadline and recovery |
| ambiguous metric / missing data | clarification or abstention |
| small aggregate / repeated differencing | governed by disclosure policy |
| model/index mismatch | reject startup or route to compatible version |
| high concurrency | bounded queue; predictable rejection |
| regression against frozen benchmark | compare to approved release |

Define SLOs on measured hardware, not arbitrary promises. Record p50/p95/p99 latency, availability, timeout, refusal, retry count, user review and errors. Runbooks include kill switch, revoke credentials, disable model, roll back version tuple and incident evidence preservation. Human review required for material business decisions.

## Release checklist
Approved data governance, model evaluation, access review, threat model, security tests, monitoring, retention, incident response and rollback drill. All are pending for this research documentation release.
