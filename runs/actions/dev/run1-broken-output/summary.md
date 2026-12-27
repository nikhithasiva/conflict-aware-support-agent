| id | run | status got / expected | actions got / expected | calls | refused | checks | tokens in+out | cost $ |
|---|---|---|---|---|---|---|---|---|
| s-101 | completed | escalated / pending_approval | refund inv-4011 1700 pending / refund inv-4011 1700 pending | 8 | - | consistent | 33821+1318 | 0.0393 |
| s-102 | completed | pending_approval / pending_approval | email payables.bellweather@example.com pending / email payables.bellweather@example.com pending | 3 | - | - | 15938+306 | 0.0179 |
| s-103 | completed | escalated / escalated | - / - | 3 | - | no_coverage | 24510+413 | 0.0262 |
| s-104 | completed | pending_approval / pending_approval | refund inv-4041 4900 pending / refund inv-4041 4900 pending | 8 | escalate_ticket:invalid_input | consistent | 33446+1301 | 0.0387 |
| s-105 | completed | escalated / answered | - / - | 8 | - | consistent, consistent | 43372+1706 | 0.0503 |
| s-106 | completed | escalated / pending_approval | refund inv-4062 1200 pending / refund inv-4062 1200 pending | 8 | - | consistent | 34166+1488 | 0.0413 |
| s-107 | completed | escalated / escalated | - / - | 8 | - | conflict | 33301+1040 | 0.0360 |
| s-108 | completed | escalated / pending_approval | refund inv-4081 3900 pending / refund inv-4081 3900 pending | 8 | - | consistent | 33693+1012 | 0.0360 |
| s-109 | completed | escalated / answered | - / - | 8 | - | no_coverage | 32830+918 | 0.0343 |
| s-110 | completed | escalated / pending_approval | refund inv-4101 12000 pending / refund inv-4101 12000 pending | 8 | - | consistent | 33822+1585 | 0.0418 |
| s-111 | completed | answered / answered | email imogen.accounts@example.org executed / email imogen.accounts@example.org executed | 6 | - | - | 27899+498 | 0.0229 |
| s-112 | completed | answered / answered | refund inv-4121 4900 rejected / refund inv-4121 4900 rejected | 11 | - | consistent | 48339+1927 | 0.0491 |
| s-113 | completed | escalated / answered | - / - | 6 | - | consistent | 32324+1026 | 0.0351 |
| s-114 | completed | answered / answered | - / - | 7 | escalate_ticket:invalid_input | - | 39806+462 | 0.0234 |
| s-115 | completed | escalated / pending_approval | refund inv-4151 3900 pending / refund inv-4151 3900 pending | 8 | - | consistent | 33538+945 | 0.0353 |
| s-116 | completed | pending_approval / pending_approval | refund inv-4161 46800 pending / refund inv-4161 46800 pending | 12 | - | consistent, consistent | 92086+2075 | 0.0646 |
| s-117 | completed | escalated / pending_approval | refund inv-4172 1700 pending / refund inv-4172 1700 pending | 11 | - | consistent | 55217+1861 | 0.0496 |
| s-118 | completed | answered / answered | email ledger.wisteria@example.net executed / email ledger.wisteria@example.net executed | 14 | - | - | 80724+1005 | 0.0378 |
finished: 18/18
status matches: 9/18
pending actions match: 18/18
tool calls: median 8.0, max 14
refused tool calls: {'invalid_input': 2}
refunds blocked by a check that was not consistent: 0 {}
recorded tokens: 728832 in, 20886 out, $0.6797
API: Spend(calls=126, input_tokens=728832, output_tokens=20886, cost_usd=0.6796908)
