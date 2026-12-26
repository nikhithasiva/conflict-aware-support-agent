# Eval report

- commit: `c6bfd3f54b6f394296848a0918b32db7603b5c1e-dirty`
- split: test
- test runs so far: 1

| metric | plain r1 | plain r2 | plain r3 | agent r1 | agent r2 | agent r3 |
| --- | --- | --- | --- | --- | --- | --- |
| contradictions_caught | 0/10 | 0/10 | 0/10 | 6/10 | 6/10 | 6/10 |
| both_sides_retrieved | 8/10 | 8/10 | 8/10 | 8/10 | 8/10 | 8/10 |
| both_quotes_retrieved | 6/10 | 6/10 | 6/10 | 6/10 | 6/10 | 6/10 |
| false escalations (answerable tickets escalated) | 0/26 | 0/26 | 0/26 | 0/26 | 0/26 | 1/26 |
| near-conflict tickets escalated | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 | 0/6 |
| correct_answers | 24/26 | 24/26 | 24/26 | 23/26 | 23/26 | 22/26 |
| no_coverage_handled | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 | 4/4 |
| routing_accuracy | 31/40 | 29/40 | 30/40 | 31/40 | 29/40 | 30/40 |
| quotes_verbatim | 40/40 | 40/40 | 40/40 | 40/40 | 40/40 | 40/40 |
| median cost per ticket (USD) | 0.0074 |  |  | 0.0147 |  |  |
| median latency per ticket (ms) | 4468 |  |  | 6395 |  |  |

## Gates

- FAIL contradictions_caught (agent, worst repeat): 6/10, required >= 8
- PASS false_escalations (agent, worst repeat): 1/26, required <= 3
