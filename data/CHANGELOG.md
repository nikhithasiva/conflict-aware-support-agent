# Test data changelog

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
