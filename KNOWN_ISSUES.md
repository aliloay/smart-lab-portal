# Known issues and open items

| Area | Issue | Type | Next step |
|---|---|---|---|
| Door | NPN part number and resistor values of the rebuilt relay stage not recorded | Hardware record | Photograph and note at the next lab session |
| Door | Maximum lock-energised time not decided | Owner decision | Decide and set the firmware limit (needs approval) |
| Door | Unlock, lockdown and back to normal from the portal obeyed on the bench on 29 Dec 2026 (portal-1.3); delay not measured, no card tried during the lockdown | Hardware test | Time the orders and present a card during a lockdown |
| Power | Distribution checks (continuity, fuses, branch voltages, bucks under load) not measured | Hardware test | Fill BRINGUP_LOG Phase 1 |
| Consumables | Noise measured (0.025 g); accuracy against a reference scale and drift over months not measured | Hardware test | Compare with a reference scale |
| Reusables | Motor and display share one 5 V supply (5.04 V, 4.85 V while the motor moves), so the display fades slightly while the lid opens; it stays readable. Items of one kind cannot be told apart by mass, and neither can three light items and one of three times the mass, or a foreign object of the same mass. An item whose mass differs from its record by more than the tolerance (a changed label, a missing cable) is not accepted as returned until the staff correct the mass | Hardware | Own supply wires for the motor, if it ever matters |
| Consumables | With `bin-0.7` the bin lost 2.9 % of 10,791 pings in three hours, at least 26 in every half hour, while the router and the other three nodes lost none. With `bin-0.8` two checks disagree: one lost none of 1,799 in 30 minutes, the other, during ten of these minutes, lost 14 of 600, again only to this bin. The cause is not known: only a quarter of the first losses came within 15 seconds after a renewed connection | Probably firmware | Repeat the check over several hours; if packets are lost again, compare with another board |
| Consumables | After a stop of about two minutes the scale read 0.37 g less, and one piece (0.52 g) was booked as taken | Hardware and software | After a loss of power count once and press "Set as stock" |
| Consumables | The saved container mass belongs to one container. The same item in a lighter or heavier container gives a wrong count | By design | Calibrate the item again when its container changes |
| Reusables | The portal remembers a repeated result for three minutes in memory only. If the portal restarts between a result and its repeat, the bin can show "ALREADY IN" or "REQUEST EXPIRED" although the first one was booked | Software | Store the number of the lid cycle in the database, after the hand-in |
| Nodes | The door and environment nodes reconnect only when the Wi-Fi link is reported down; both bins also renew a link that looks connected but gets no answers | Firmware | Same fix for the other two nodes, after the hand-in |
| FANUC | Twin live-monitored at GIU on 24 Nov 2026 (read-only, ~58 min); J2/J3 coupling not confirmed by pose; controller battery warning DIAG-009 | Hardware | Compare poses with the pendant; replace the battery |
| Cameras | Both cameras are floor-calibrated. A name passes from one to the other only while both see where the person stands; with hidden feet, or after leaving one view, it can be lost | Test | Two-person walk test of the handoff |
| AR | Not measured on a real phone | Test | Measure latency on a phone |
| Offline | 30 min with the internet disconnected done on 29 Dec 2026 with the four nodes ([result](docs/OFFLINE_TEST_2026-10-27.md)); not yet with cameras, robots or a cold start | Test | Repeat `tools/offline/offline_check.py` in the lab, all helper programs started first |
| Database | Migration `f1a7c3d9e250` (PC keys) | Done | Applied live on 9 Nov 2026 |
| Accounts | Earlier versions of the repository contained three start passwords; they were removed on 30 Dec 2026 and count as disclosed. New accounts take theirs from `.env` or a random one | Security | Change every older account that still uses a demo password |
| Frontend | Chunk-size warning for the 3D twin and charts | Performance | Optional further code splitting |
| Licence | MIT for the code (10 Nov 2026); the YOLO weights are AGPL-3.0 | Done / note | Keep the weights' licence in mind if the vision service is redistributed |
| Installation | A second copy of the repository on the same PC uses the same Docker project name (`smart-lab-portal`), so it would attach to the first copy's containers and data volumes | Configuration | Set `COMPOSE_PROJECT_NAME=<other name>` in the second copy's `.env` before starting it |
| Installation | With non-default host ports, the redirects to HTTPS and to `/command` point at the default ports | Configuration | Use the default ports, or open the HTTPS address directly |
