# Corrections after the question bank was frozen (29 December 2026, 20:16)

The questions and the expected facts stay as they were frozen. Only the entries below were changed, with the reason.

| Date | Questions | Change | Reason |
|---|---|---|---|
| 2026-12-29 | ar-36, ar-37, ar-38, ar-40, ar-45 | Names of the detector classes in the simulated camera picture (`ur5e_pendant`, `fanuc_pendant`, `door`, `router`) replaced by the real ones (`ur5e_teach_pendant`, `fanuc_teach_pendant`, `lab_door`, `network_router`) | The names did not exist in the detector's class list. Question, expected facts and checks are unchanged. |
| 2026-12-29 | rec-01 to rec-40 (new file `records.jsonl`) | 40 questions about a period added after the freeze | The frozen set had no question like "Which lab was used most this month?" or "How many bookings were there last week?". The rules for them were written first, so these questions are counted on their own and not mixed into the results of the frozen set. |
| 2026-12-30 | res-09 | Expected facts: 30 minutes, 28 of 31 rounds with all 13 checks, four boards included (before: ten minutes, 12 rounds, no board) | A longer offline run on the evening of 29 December replaced the result the question was written for (`docs/OFFLINE_TEST_2026-10-27.md`). |
