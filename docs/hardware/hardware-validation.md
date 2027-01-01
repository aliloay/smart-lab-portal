# Hardware validation status

Only recorded tests count. Source: [BRINGUP_LOG.md](../BRINGUP_LOG.md), node READMEs, [DOOR_MASTER_WIRING.md](DOOR_MASTER_WIRING.md).

| Node / part | Test | Result | Date |
|---|---|---|---|
| Master: NFC, QR, fingerprint, TFT, LEDs, buzzer | Bench behaviour | PASS | 5 Oct 2026 |
| Master: relay on NO (fail-secure) | Reset / flash / power loss leaves the door locked | PASS | 5 Oct 2026 |
| Master: relay boot glitch | No unlock on reset or replug, lock closed with the ESP32 unpowered | PASS (owner) | 8 Nov 2026 |
| Environment: DHT22 | Readings, breath test, failure and recovery | PASS | 5 Oct 2026 |
| Environment: PIR 1 / PIR 2 | Detection, independent zones | PASS; range and angle not measured | 5 Oct 2026 |
| Environment: flame board | Detection, clearing, channel mapping | PASS; distance not measured | 5 Oct 2026 |
| Environment: MQ-2 | Bench test with thresholds | Bench tested | 5 Oct 2026 |
| Consumables: load cell | Noise of a still bin over 936 one-minute windows; five changes of stock after the last calibration | Median standard deviation 0.025 g; all five changes booked exactly. Accuracy against a reference and drift over months **not measured** | Nov 2026 |
| Reusables: NFC + lid flow | Bench run | Partial | 9 Oct 2026 |
| Reusables: wrong takes and scans without an item | Two of each on the home bench | All four reported | 29 Dec 2026 |
| Reusables: lid pulled by a cord | Two openings with the final firmware `reuse-mod-0.10.8` | One movement each, no fault; supply 5.04 V, 4.85 V while the motor moves | 29 and 30 Dec 2026 |
| Reusables: lid pulled by a fishing line | Openings with `reuse-mod-0.13.4`, 24 degrees in 0.9 s | Even movement, judged by eye; every motor step sent | 30 Dec 2026 |
| Reusables: changes of weight | One item requested and four taken; two changes by hand without a request (68.9 g and 47.1 g) | Four reported; each change by hand explained by two items, and the items returned afterwards weighed the same together | 30 Dec 2026 |
| Reusables: scale without readings | A wire of the scale came loose during work in the bin | Fault reported and takes marked as not weighed, no false weight; normal again after the wire was fixed | 30 Dec 2026 |
| Consumables: restart with 60 pieces on the scale (`bin-0.9.1`) | One restart | Count unchanged. The stop of about two minutes was not repeated | 30 Dec 2026 |
| Consumables: pieces taken and put back | Three rounds: 60, 51, 60; 60, 49, 54, 58, 59, 60; 60, 56, 58, 60 pieces | Every step booked | 29 Dec 2026 |
| Master: attempts without two matching factors | Nine on the home bench: three unknown cards, three fingers of another account, three without a second factor in time | 9 of 9 refused, no door opening after them (no rate of false acceptance) | 29 Dec 2026 |
| Master: emergency orders from the portal | Unlock, lockdown, back to normal within 19 s | All obeyed, seen by the owner; delay not measured, no card tried during the lockdown | 29 Dec 2026 |
| Four nodes without internet | 30 minutes at home, 181 samples | Every node online in every sample ([result](../OFFLINE_TEST_2026-10-27.md)) | 29 Dec 2026 |
| Router and four nodes: connection over three hours at home | About 10,790 pings to each | Router, door, environment node and reusable bin: none lost. Consumables bin (0.7): 315 lost (2.9 %), at most 12 in a row; it recovered by itself, cause not found | 30 Dec 2026 |
| Router and four nodes: the same check with `bin-0.8` on the consumables bin, 30 minutes | 1,799 pings to each | None lost, longest answer of the bin 110 ms. With 0.7 every half hour had lost at least 26. A second check at the same time (03:57 to 04:07, 600 pings to each) lost 14 to this bin and none to the others | 30 Dec 2026 |
| Consumables: board stopped for about two minutes with 60 pieces on the scale | One case | The scale read 0.37 g less afterwards and one piece was booked as taken; the stock was set again by hand | 30 Dec 2026 |
| Power distribution | Continuity, fuses, branch voltages, bucks under load | **Not measured** (tables empty) | - |
| Door ESP32-CAM + face server | Enrolment and identify | Earlier lab runs; quality gate in place | Oct 2026 |

Open items for the next lab session: fill BRINGUP_LOG Phase 1 and Phase 3, record the NPN stage parts, measure lock current, time the emergency orders and present a card during a lockdown.
