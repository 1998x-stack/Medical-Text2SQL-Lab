# P08 — Online Text2SQL Agent

## Goal
Deliver a bounded, explainable local query assistant that can abstain, clarify and enforce permissions. This is a target architecture, not a production deployment.

## State machine
```mermaid
stateDiagram-v2
 [*] --> Authorize
 Authorize --> Refuse: denied
 Authorize --> Intent
 Intent --> Clarify: ambiguous
 Intent --> Retrieve: grounded
 Retrieve --> Abstain: missing data
 Retrieve --> Plan
 Plan --> Generate
 Generate --> Validate
 Validate --> Execute: allowed
 Validate --> Refuse: forbidden
 Validate --> Repair: repairable
 Execute --> Repair: candidate error
 Execute --> Abstain: infra fault
 Execute --> Respond: valid result
 Repair --> Generate: within budget
 Repair --> Abstain: exhausted
 Respond --> [*]
 Clarify --> [*]
 Refuse --> [*]
 Abstain --> [*]
```

## State and interfaces
AgentState includes request_id, authenticated principal, ACL scope, question, as_of, intent, context IDs/version, approved join plan, SQL candidate, validation decision, attempt count, deadline, execution status and safe trace. User identity is bound by trusted middleware, not model input. Never store unrestricted raw result or sensitive prompt in trace.

| Module | Contract |
|---|---|
| intent.py | structured metric, grain, time, dimensions, filters, ambiguities |
| planner.py | authorized join path and relational operations |
| generator.py | ContextBundle → SQL or abstention |
| policy.py | principal + AST + approved scope → allow/deny |
| executor.py | P03 bounded worker adapter |
| repair.py | sanitized errors, capped retry; no policy bypass |
| workflow.py | explicit state transitions and deadline |
| trace.py | sanitized evidence and timing |
| service/app.py | typed API, authentication, concurrency and rate limits |

## API examples (proposed)
POST /v1/query {question, as_of, mode: "preview"|"execute"}. Server chooses principal and allowed snapshot; never accept database filesystem paths. Return status (ok/clarify/unanswerable/denied/error), optional SQL, typed rows or aggregate, metric definitions, provenance, trace_id and warning. Preview never executes. Risky queries require explicit authorized human review.

## Safety architecture
Enforce row/column authorization outside model, preferably database-native policies/views and scoped credentials. Do not rely on prompt or AST alone. Reject unauthorized joins, arbitrary functions and exports; suppress small cells using institution-approved policy, with differencing and repeated-query risk controls. Encrypt data and logs, minimize retention, audit approvals, restrict egress and manage model access. Synthetic lab is not HIPAA or any regulatory certification. Production requires institution-specific legal/security review.

## Runtime and recovery
Default one generation + at most two repair attempts under global deadline; only repair syntax/schema mistakes. Execution success cannot certify semantic correctness without gold; use approved metric and join rules, disclose uncertainty. Clarify ambiguous definitions; abstain if actual ingestion, lifetime history or missing source cannot be inferred. Rate limits, cancellation, circuit breaker, backpressure and fail-closed behavior. No unbounded agent loop.

## Evaluation and launch gate
Offline benchmark → shadow deployment on synthetic environment → reviewed low-risk aggregate queries → approved pilot only after independent security review. Evaluate task success, EX on hidden oracle tasks, abstention, unauthorized access tests (zero observed violations required, not proof of safety), latency percentiles, timeout recovery, repair cost and user acceptance. Fail gates block release; rollback to last validated model/index/policy version. See [deployment contract](../agent/DEPLOYMENT.md).

## Status
Design only; actual service, model, authentication, deployment and production tests are not delivered by this documentation revision.
