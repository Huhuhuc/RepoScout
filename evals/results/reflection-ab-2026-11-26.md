# Offline reflection comparison

Offline reuse of frozen 24-run results; no new model calls, not a statistical benchmark

| Engine | Group | Runs | Gaps | Resolved | Strict grounded |
|---|---|---:|---:|---:|---:|
| langgraph | baseline | 12 | None | 0 | 10 |
| langgraph | reflection | 12 | 3 | 0 | 10 |
| langgraph | reflection+verifier | 12 | 3 | 0 | 10 |
| legacy | baseline | 12 | None | 0 | 10 |
| legacy | reflection | 12 | 4 | 0 | 10 |
| legacy | reflection+verifier | 12 | 4 | 0 | 10 |

## Per-run details

| Task | Engine | Group | Gaps | Revised | Unknown before/after | Grounded |
|---|---|---|---:|---:|---|---:|
| httpx-sync-async | legacy | baseline | None | 0 | 0/0 | 1 |
| httpx-sync-async | legacy | reflection | 0 | 0 | 0/0 | 1 |
| httpx-sync-async | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| httpx-sync-async | langgraph | baseline | None | 0 | 0/0 | 1 |
| httpx-sync-async | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| httpx-sync-async | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| httpx-default-http2 | langgraph | baseline | None | 0 | 0/0 | 1 |
| httpx-default-http2 | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| httpx-default-http2 | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| httpx-default-http2 | legacy | baseline | None | 0 | 0/0 | 1 |
| httpx-default-http2 | legacy | reflection | 0 | 0 | 0/0 | 1 |
| httpx-default-http2 | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| httpx-force-http2 | legacy | baseline | None | 0 | 0/0 | 1 |
| httpx-force-http2 | legacy | reflection | 0 | 0 | 0/0 | 1 |
| httpx-force-http2 | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| httpx-force-http2 | langgraph | baseline | None | 0 | 0/0 | 1 |
| httpx-force-http2 | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| httpx-force-http2 | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| httpx-vector | langgraph | baseline | None | 0 | 1/1 | 1 |
| httpx-vector | langgraph | reflection | 1 | 0 | 1/1 | 1 |
| httpx-vector | langgraph | reflection+verifier | 1 | 0 | 1/1 | 1 |
| httpx-vector | legacy | baseline | None | 0 | 1/1 | 1 |
| httpx-vector | legacy | reflection | 1 | 0 | 1/1 | 1 |
| httpx-vector | legacy | reflection+verifier | 1 | 0 | 1/1 | 1 |
| pydantic-strict | legacy | baseline | None | 0 | 0/0 | 1 |
| pydantic-strict | legacy | reflection | 0 | 0 | 0/0 | 1 |
| pydantic-strict | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| pydantic-strict | langgraph | baseline | None | 0 | 0/0 | 1 |
| pydantic-strict | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| pydantic-strict | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| pydantic-default-strict | langgraph | baseline | None | 0 | 0/0 | 1 |
| pydantic-default-strict | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| pydantic-default-strict | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| pydantic-default-strict | legacy | baseline | None | 0 | 0/0 | 1 |
| pydantic-default-strict | legacy | reflection | 0 | 0 | 0/0 | 1 |
| pydantic-default-strict | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| pydantic-json-date | legacy | baseline | None | 0 | 0/0 | 1 |
| pydantic-json-date | legacy | reflection | 0 | 0 | 0/0 | 1 |
| pydantic-json-date | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| pydantic-json-date | langgraph | baseline | None | 0 | 0/0 | 1 |
| pydantic-json-date | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| pydantic-json-date | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| pydantic-pdf | langgraph | baseline | None | 0 | 1/1 | 0 |
| pydantic-pdf | langgraph | reflection | 1 | 0 | 1/1 | 0 |
| pydantic-pdf | langgraph | reflection+verifier | 1 | 0 | 1/1 | 0 |
| pydantic-pdf | legacy | baseline | None | 0 | 1/1 | 1 |
| pydantic-pdf | legacy | reflection | 1 | 0 | 1/1 | 1 |
| pydantic-pdf | legacy | reflection+verifier | 1 | 0 | 1/1 | 1 |
| fastapi-websocket | legacy | baseline | None | 0 | 0/0 | 0 |
| fastapi-websocket | legacy | reflection | 0 | 0 | 0/0 | 0 |
| fastapi-websocket | legacy | reflection+verifier | 0 | 0 | 0/0 | 0 |
| fastapi-websocket | langgraph | baseline | None | 0 | 0/0 | 0 |
| fastapi-websocket | langgraph | reflection | 0 | 0 | 0/0 | 0 |
| fastapi-websocket | langgraph | reflection+verifier | 0 | 0 | 0/0 | 0 |
| fastapi-websocket-process | langgraph | baseline | None | 0 | 0/0 | 1 |
| fastapi-websocket-process | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| fastapi-websocket-process | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| fastapi-websocket-process | legacy | baseline | None | 0 | 0/0 | 1 |
| fastapi-websocket-process | legacy | reflection | 0 | 0 | 0/0 | 1 |
| fastapi-websocket-process | legacy | reflection+verifier | 0 | 0 | 0/0 | 1 |
| fastapi-background | legacy | baseline | None | 0 | 1/1 | 0 |
| fastapi-background | legacy | reflection | 1 | 0 | 1/1 | 0 |
| fastapi-background | legacy | reflection+verifier | 1 | 0 | 1/1 | 0 |
| fastapi-background | langgraph | baseline | None | 0 | 0/0 | 1 |
| fastapi-background | langgraph | reflection | 0 | 0 | 0/0 | 1 |
| fastapi-background | langgraph | reflection+verifier | 0 | 0 | 0/0 | 1 |
| fastapi-exactly-once | langgraph | baseline | None | 0 | 1/1 | 1 |
| fastapi-exactly-once | langgraph | reflection | 1 | 0 | 1/1 | 1 |
| fastapi-exactly-once | langgraph | reflection+verifier | 1 | 0 | 1/1 | 1 |
| fastapi-exactly-once | legacy | baseline | None | 0 | 1/1 | 1 |
| fastapi-exactly-once | legacy | reflection | 1 | 0 | 1/1 | 1 |
| fastapi-exactly-once | legacy | reflection+verifier | 1 | 0 | 1/1 | 1 |

## Limitations

- Rule-based structure checks, not LLM self-critique or independent model verification.
- No automatic factual changes: zero resolved gaps is a valid outcome.
- Default verifier rechecks the same structural rules; it cannot validate semantic false positives.
- Baseline gaps_detected is null (not measured), not evidence of zero defects.
- Existing matrix_eval.py is an uncommitted local dependency; include/review it before publishing.
- Exact accepted-quote scoring is a proxy; labels have no independent review.
- No new model calls; historical costs are separate from offline processing.
