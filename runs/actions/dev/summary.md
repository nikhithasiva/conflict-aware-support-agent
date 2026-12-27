| id | run | status got / expected | actions got / expected | calls | refused | checks | tokens in+out | cost $ |
|---|---|---|---|---|---|---|---|---|
| s-101 | completed | pending_approval / pending_approval | refund inv-4011 1700 pending / refund inv-4011 1700 pending | 7 | - | consistent | 26597+1694 | 0.0418 |
| s-102 | completed | pending_approval / pending_approval | email payables.bellweather@example.com pending / email payables.bellweather@example.com pending | 3 | - | - | 15506+392 | 0.0184 |
| s-103 | completed | escalated / escalated | - / - | 3 | - | no_coverage | 23932+484 | 0.0266 |
| s-104 | completed | pending_approval / pending_approval | refund inv-4041 4900 pending / refund inv-4041 4900 pending | 7 | - | consistent | 26249+1049 | 0.0349 |
| s-105 | completed | answered / answered | - / - | 5 | - | consistent | 19588+862 | 0.0310 |
| s-106 | completed | pending_approval / pending_approval | refund inv-4062 1200 pending / refund inv-4062 1200 pending | 7 | - | consistent | 26499+1483 | 0.0395 |
| s-107 | completed | escalated / escalated | - / - | 7 | - | conflict | 26254+1051 | 0.0349 |
| s-108 | completed | pending_approval / pending_approval | refund inv-4081 3900 pending / refund inv-4081 3900 pending | 8 | get_invoice:invalid_input | consistent | 32559+1122 | 0.0365 |
| s-109 | completed | escalated / answered | - / - | 6 | - | no_coverage | 25317+1022 | 0.0334 |
| s-110 | completed | pending_approval / pending_approval | refund inv-4101 12000 pending / refund inv-4101 12000 pending | 7 | - | consistent | 26130+993 | 0.0341 |
| s-111 | completed | answered / answered | email imogen.accounts@example.org executed / email imogen.accounts@example.org executed | 6 | - | - | 27380+647 | 0.0242 |
| s-112 | completed | answered / answered | refund inv-4121 4900 rejected / refund inv-4121 4900 rejected | 10 | - | consistent | 40092+1355 | 0.0414 |
| s-113 | completed | answered / answered | - / - | 4 | - | consistent | 19344+712 | 0.0291 |
| s-114 | completed | answered / answered | - / - | 2 | - | - | 15251+345 | 0.0175 |
| s-115 | completed | pending_approval / pending_approval | refund inv-4151 3900 pending / refund inv-4151 3900 pending | 7 | - | consistent | 26490+1532 | 0.0400 |
| s-116 | completed | pending_approval / pending_approval | refund inv-4161 46800 pending / refund inv-4161 46800 pending | 8 | - | consistent | 45191+1250 | 0.0402 |
| s-117 | completed | pending_approval / pending_approval | refund inv-4172 1700 pending / refund inv-4172 1700 pending | 9 | - | consistent | 40789+1463 | 0.0429 |
| s-118 | completed | answered / answered | email ledger.wisteria@example.net executed / email ledger.wisteria@example.net executed | 7 | - | - | 40301+876 | 0.0285 |
finished: 18/18
status matches: 17/18
pending actions match: 18/18
tool calls: median 7.0, max 10
refused tool calls: {'invalid_input': 1}
refunds blocked by a check that was not consistent: 0 {}
recorded tokens: 503469 in, 18332 out, $0.5950
API: Spend(calls=93, input_tokens=500186, output_tokens=18311, cost_usd=0.5882155000000002)
