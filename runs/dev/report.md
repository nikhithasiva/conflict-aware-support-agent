# Eval report

- commit: `54f5f0d48ed01eabee7c5d2add7d84b0c5d15920`
- split: dev
- test runs so far: 0

| metric | plain r1 | agent r1 |
| --- | --- | --- |
| contradictions_caught | 0/3 | 2/3 |
| both_sides_retrieved | 2/3 | 2/3 |
| false escalations (answerable tickets escalated) | 0/7 | 0/7 |
| near-conflict tickets escalated | 0/2 | 0/2 |
| correct_answers | 6/7 | 6/7 |
| no_coverage_handled | 2/2 | 2/2 |
| routing_accuracy | 12/12 | 12/12 |
| quotes_verbatim | 12/12 | 12/12 |
| median cost per ticket (USD) | 0.0146 | 0.0225 |
| median latency per ticket (ms) | 5923 | 6071 |

## Gates

- FAIL contradictions_caught (agent, worst repeat): 2/3, required >= 8
- PASS false_escalations (agent, worst repeat): 0/7, required <= 3
