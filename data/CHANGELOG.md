# Test data changelog

## 2026-12-28

### What changed

A second round of action scenarios was added: 30 test scenarios in `scenarios.hard.test.jsonl` and 12 development scenarios in `scenarios.hard.dev.jsonl`, with their fixtures in `seeds/scenarios-hard/` and their review sheet in `SCENARIO_REVIEW_HARD.md`. They are graded by the same rules and the same handbook as round 1. Round 1 was not changed.

### Why

Round 2 was written after the round-1 baseline run, in which the first, untuned agent passed 48 to 49 of the 50 test scenarios. That set is too easy to show a difference between agents. The author of round 2 was told only that aggregate: not which scenarios failed, and nothing of the agent's prompts, results or traces.

### Status

Not reviewed and not frozen. A person must review `SCENARIO_REVIEW_HARD.md` and the files must be frozen before any run on them. Because round 2 was written with knowledge of the baseline score, its results must be reported separately from round 1 and described that way.

## 2026-12-21

### What changed

The refund windows in the help centre now follow one policy: refunds are available within 14 days of payment on monthly plans and within 30 days of payment on annual plans, counted from the payment date. The articles `refunds-policy` and `billing-faq` were edited to say this, and both now have the updated date 2026-11-24. No other article states a refund window.

The old contradiction `c-03` (the `refunds-policy` and `billing-faq` refund windows, 14 days against 30 days) was replaced. The new `c-03` is a numeric contradiction between `account-recovery` ("We email a reset link that works for 1 hour.") and `password-policy` ("If you have forgotten your password instead, a password reset link stays valid for 24 hours, and after that you must ask for a new one."). One sentence was added to `password-policy` to plant it. The `updated` date of `password-policy` was not changed.

Test ticket `t-017` was rewritten to ask whether a password reset link will still work the next day. Its category is now `accounts` and its expected articles are `account-recovery` and `password-policy`. Its group, action and conflict id are unchanged.

No other ticket was changed. Every other refund ticket (`t-004`, `t-014`, `t-015`, `t-018`, `d-003`, `d-005`) was checked and none depends on a refund window.

### Why

The next phase gives the agent a refund tool that may only be used after a consistent policy check. With the old articles every refund question was a conflict, so no refund could ever be proposed.

### Status

This change was made before any test-split run. The test file must be re-reviewed by a person and re-frozen.
