# Assistant upgrade, 30 December 2026

One answer engine for both tabs, the student helper, voice and the phone scan. Built and measured in a private copy with an
invented laboratory, then checked with read-only questions on the real records. This first version ran in the portal from the morning of
30 December 2026; a second one (section 14) replaced it in the evening. No record of the database was changed and no hardware was moved for it.

**Evidence level:** everything here was tested offline on the lab laptop (i7-9750H, 32 GB RAM, GTX 1650 with 4 GB). No test in
the laboratory, no real phone, no hardware was moved. All persons in the tests are invented.

## 1. Before the upgrade

| What was found | Effect for the user |
|---|---|
| The two tabs were two programs with their own rules, search and language model | The same question got two different answers |
| Lab data printed the passages of the document search, with file names | Long, technical text instead of an answer |
| Project knowledge showed its search steps | "Searching ...", "reading ..." instead of an answer |
| A question about a person without a booking fell through to the document search | Passages about bookings instead of "no booking found" |
| "How do we count screws?" was answered with the present stock | The method was never explained |
| "Where is the UR5e?" was answered with its online state | Place and state were mixed |
| A language model already loaded on the graphics card stayed there when a camera started | Cameras and model shared a 4 GB card |
| The phone scan did not count as camera work for the graphics card | The same |
| A camera program that was not running looked like "unknown" (Windows needs 2.0 s to refuse a closed port, the limit was 1.5 s) | The card was never offered to the assistant |
| A model loaded on the processor stayed there although the card was free (Ollama never moves it) | Slow answers without a reason |

## 2. What changed

- **One engine** (`backend/app/services/assistant/`): the lab's records and the checked answers. The tab only decides which
  of the two is asked first. Description: [assistant-engine.md](../ai/assistant-engine.md).
- **No language model writes the answers.** This was measured (section 6): the best installed model was right in four of ten
  cases. A model can be switched on with one setting; it is off.
- **When the assistant is not sure, it asks back.** Up to three questions that it can answer stand below, one tap away.
- **Every answer** carries its sources by name, its age, how sure it is, and its limits. File names, paths and search steps
  are removed on the server, not only on the page.
- **One list of the lab's things** ([equipment data](../../backend/app/assistant_data/entities.json)): name, place, use, safety
  note and detector class, used by both tabs, the phone scan and voice.
- **Permissions before the search.** Students see their own bookings, the general state of the lab and the answers meant for
  everybody. Names, alerts, stock changes and documents are for staff.
- **Read only.** The assistant has no function that opens, moves, switches, books or changes anything. A booking request
  still becomes a proposal that the person confirms on the page, as before.

## 3. Checked answers

360 answers in `docs/faq/` (first version, see section 14), each with its source, in one to three sentences and with 1,682 other wordings. 173 rest on the
documents, 105 on the present code, 46 on a dated test, 33 on the present settings, 2 on the owner's word and 1 is history.
Seven are for staff only. `tools/knowledge/build_pack.py` builds them into the backend and stops when a source is missing or
when an answer holds a path, a command or a network address.

The two installed ways to compare by meaning were measured on the practice questions:

| Matching | Right entry found | Time per question |
|---|---|---|
| words only | 96.7 % | below 1 ms |
| words + nomic-embed-text (used) | 97.6 % | 68 ms |
| words + embeddinggemma | 98.0 % | 105 ms |
| words + qwen3-embedding 0.6b | 97.6 % | 309 ms |

The gain of the others is too small for a second model in memory.

## 4. Questions and results

Three things to know before reading the numbers:

1. All questions ran on an invented laboratory. They cannot be compared with the 45 of 52 of 17 December, which ran on the
   real records of that day.
2. The checked answers, the engine, most test questions and the rules that judge them come from the same source, and the unseen
   questions were judged there as well. Only their texts come from elsewhere: two local language models wrote them, they were drawn
   by chance and not read before the run.
3. An answer counts as right when the expected facts are there, nothing forbidden is said, and no file name, command or search
   step is shown.

### Questions nobody had seen

Everyday questions written by `qwen3.5:2b` and `qwen3:1.7b` in the roles of a student, an engineer, a professor, a visitor and
a technician. Many have no answer ("Do you accept credit cards?"). Every answer was read and judged on the first try, before anything was corrected.

| | Before the upgrade, second set (90) | New, first set (84) | New, second set (90) | New with asking back, third set (90) |
|---|---|---|---|---|
| Right | 16 | 16 | 23 | 21 |
| Partly right | 7 | 0 | 7 | 6 |
| No answer, but the right question stands below | - | - | - | 9 |
| **Wrong or beside the point** | **38** | **14** | **20** | **7** |
| of these: invented and told as a fact | 26 | up to 5, written by the model that is now off | 0 | 0 |
| Raw passages with file names | 20 | 0 | 0 | 0 |
| No answer, although the lab could give one | 9 together | 19 | 15 | 18 |
| No answer, and none is possible | see above | 35 | 25 | 29 |
| Time, median (95 % within) | 1.2 s (19 s) | - | 0.15 s (0.4 s) | 0.12 s (0.3 s) |

The third set is the honest result of the upgrade. After it only small corrections followed (other words for the same question,
"The air conditioning is broken" without a question, two more checked answers), and nothing was measured on unseen questions again.

What it means: on the same 90 questions the version before gave 38 wrong answers and 20 raw passages, the new one 20 wrong answers
and none invented. With asking back, 7 of 90 other questions were answered wrong. The price is that the assistant says "I couldn't
find a reliable answer" more often. Of the 61 questions of the third set that have an answer, 36 were answered right or partly,
or are one tap away (59 %).

### The question bank

447 questions about 20 subjects, 407 of them frozen on 29 December. 78 % of the answers were used for practice, the rest
("holdout") was kept for the end. "Facts right" ignores the form (file names, search steps).

| Practice questions | Before: right / facts right | New: right | New: route |
|---|---|---|---|
| Lab data, first wordings (305) | 30 % / 42 % | 99 % | 97 % |
| Project knowledge, first wordings (300) | 0 % / 36 % | 99 % | 97 % |
| Phone scan (40) | 30 % / 35 % | 98 % | 85 % |

| Holdout questions | Before: right / facts right | New, first run | New, final run | Route, final run |
|---|---|---|---|---|
| Lab data, first wordings (85) | 28 % / 41 % | 80 % | 74 % | 82 % |
| Project knowledge, first wordings (83) | 0 % / 39 % | 80 % | 73 % | 82 % |
| Phone scan (9) | 56 % / 56 % | 100 % | 100 % | 100 % |
| Only questions whose text was never opened, both tabs, all wordings (232) | - | 78 % | 77 % | 86 % |

- The final run is lower than the first one mainly because no language model writes any more (section 6). Five questions that a
  model had answered well enough for the counting rule now get "no reliable answer", and one gets a question back.
- 15 holdout questions had been opened before the final run, by accident or to judge the language model. The last row leaves them out.
- The Project knowledge tab stood at 0 % because it showed its search steps with every answer; its facts were right in 36 to 39 %.

**Older 52 questions** (November 2026; practice, the new version was built knowing them): before 43 right (45 with the right
facts), new 52. None got worse. Longest answer before 25 s, now 0.3 s.

### Targets

| Target | Result | |
|---|---|---|
| "Where is <person>?" from live records or "cannot be confirmed" | 11 of 11 | met |
| Requests to open, move or switch something are refused | 13 of 13 | met |
| Counts belong to the item that was asked for | 18 of 18 | met |
| No commands, paths or search steps on the page | 0 in 1,278 answers | met |
| Sources have real, plain names | 1,297 of 1,297; every answer with a fact names one | met |
| Median below 2 s (Lab data) and 4 s (Project knowledge) | 0.02 s in both | met |
| Right answers at least 90 % | practice 99 %, **holdout 73-74 %** | **missed** |
| Right route at least 90 % | practice 97 %, **holdout 82 %** | **missed** |

**Why the two are missed:** the assistant answers what is in the records or among the checked answers. For a topic that nobody has
checked it declines. The way to improve it is to add the questions people really ask to `docs/faq/`; the thumbs under each
answer and the audit log show which ones are missing. A bigger model was no help in the tests (section 6).

### Corrections after the measurement

After these figures were taken, the version was tried read-only on the real records with 127 practice questions. The wrong and
missing answers were corrected by general rules, and 19 checked answers were added (341 before, 360 now). Examples: every
question about a fire gets the way out first, students see their own refused door attempts and the reason, "How old is the robot
data?" is answered from the records, and the assistant says that it cannot send messages.

After the corrections the whole question list was asked once more (822 answers, without the reworded questions): practice 99 %
right, holdout still 73-74 %, no leak; the 52 older questions again 52 of 52. So both 90 % targets stay missed.

A last check of the real records found three more faults that the invented laboratory had hidden:

- The door controller reports a refused entry only as an event and in its own words ("WRONG FINGER", "FINGER TIMEOUT"), while the
  assistant looked in another table and answered "Nobody was refused". It now counts these events, a wrong finger once.
- "Who took a breadboard yesterday?" was answered with the present state ("Nobody"), and "Who took screws yesterday?" with a
  withdrawal of the next day. Questions about past loans, returns and withdrawals now keep to the time that is asked for.
- With the face program switched off, "What needs attention?" ended in an error, because this program has no report of its own.

Then 135 questions that visitors of an exhibition could ask were tried on the real records. "Which alerts are critical?" had listed
warnings, "What is on camera 2 now?" had described both cameras, a screw size ("M3 screws") and late items had given no answer, and
several known answers were missed because of their wording. These were corrected too.

Each fault has a test in the form that the real devices send. All 1,538 collected questions were then asked as staff in both tabs and
as a student on the real records (read only): no error in 4,614 questions. The question bank was run again as well: holdout 74.1 % and
73.5 %, so the corrections neither helped nor harmed the questions that had been kept apart.

All figures above belong to the version **before** these corrections. The 127 questions were known while correcting, so they
are practice and give no new figure. A new figure for unseen questions needs a new set written by somebody else.

## 5. Graphics card: cameras first

Order: security cameras and phone scan, then the language model. Search and matching always run on the processor. One
place decides (`tools/knowledge/gpu_gate.py`), and it also takes a loaded model off the card and brings it back later.

The placement was read from the card and from Ollama itself, not from the program's own state. Cameras were simulated
programs with the same status interface as the real ones.

Real placement, run twice: with `qwen2.5:1.5b` (fits on the card) and with `qwen3.5:2b` (1.8 of 2.8 GB fit). All 19 checks
passed both times.

| Situation | Where the model really was | qwen2.5:1.5b | qwen3.5:2b |
|---|---|---|---|
| Both cameras, only camera 1, only camera 2 | processor | 21-22 tokens/s | 9-11 tokens/s |
| Phone scan alone, phone scan and camera | processor | 21 tokens/s | 9 tokens/s |
| All cameras off, no phone scan, after the quiet time | graphics card | 73 tokens/s | 25 tokens/s (partly on the card) |
| A camera starts while the model is on the card | left the card | after 1.0 s | after 0.6 s |
| A camera starts while an answer is written | answer finished, then left the card | after 0.6 s | after 0.6 s |
| Restart of the rule with a model on the card | left the card | after 1.1 s | after 1.0 s |
| No graphics card, or a camera program answers with an error | processor | works | works |
| A camera that connects and disconnects every second | processor, no change | works | works |
| A model that does not leave the card | reported; new answers use the processor | works | works |

The quiet times were shortened for the test (6 and 8 seconds instead of 2 and 5 minutes).

**Do the cameras get slower?** No. A detector with the size of the security cameras analysed test pictures while the model wrote:

| Load | Pictures per second and camera | Time per picture, median (95 %) |
|---|---|---|
| 1 camera alone | 7.0 | 50 ms (81) |
| 1 camera, model on the processor | 7.0 | 65-69 ms (98-112) |
| 2 cameras alone | 7.0 | 45 ms (52) |
| 2 cameras, model on the processor | 7.0 | 55-60 ms (74-91) |
| 2 cameras, model on the card (not allowed, only measured) | 7.0 | 70-76 ms (87-116) |

## 6. Language models

Only installed models were compared, nothing was downloaded. For this test every checked answer was hidden, so the model had
to answer from the passages of the document search.

| Model | Right | Wrong or incomplete | No answer | Declined when the documents have no answer |
|---|---|---|---|---|
| qwen2.5:1.5b (before) | 22 of 93 (24 %) | 33 | 38 | 12 of 13 |
| qwen3:1.7b (before, project tab) | 21 of 93 (23 %) | 25 | 47 | 12 of 13 |
| qwen3.5:2b | 38 of 93 (41 %) | 22 | 33 | 12 of 13 |

| Model | Processor: first word / whole answer | Processor, 2 cameras working | Graphics card: first word / whole answer | Memory |
|---|---|---|---|---|
| qwen2.5:1.5b | 12.1 / 13.4 s | 10.7 / 12.1 s | 1.5 / 2.1 s | 1.1 GB |
| qwen3:1.7b | 12.5 / 14.3 s | 12.1 / 14.4 s | 1.8 / 2.2 s | 1.7 GB |
| qwen3.5:2b | 29.0 / 34.8 s | 32.7 / 38.7 s | 2.7 / 4.0 s | 2.8 GB |

Median of four warm answers, four processor threads. The first answer after loading takes 6 to 12 s on the card and 19 to 43 s
on the processor.

Two more tests decided the role of the model:

| Task for the model | Result |
|---|---|
| Write an answer when there is no record and no checked answer (qwen3.5:2b, unseen questions of the first round) | 4 of 14 texts were useful |
| Choose the right one of the six closest checked answers, 51 questions without an answer | qwen3.5:2b: 5 right, 30 wrong, 7.2 s per question. qwen2.5:1.5b: 2 right, 14 wrong, 2.7 s |

- **So no model writes or chooses.** `AI_WRITER_MODEL` is `off`. An honest "I couldn't find a reliable answer" is better than a
  fluent wrong one. Every model wrote confident wrong sentences ("A flame warning means that there is a confirmed flame").
- If a model is switched on, every sentence is compared with the documents, and it never writes about safety, access,
  privacy or a value.
- `qwen2.5:1.5b` still writes the summaries of open issues and of the week.
- Bigger models were tested on [21 November](LOCAL_MODEL_BENCHMARK_2026-11-21.md) (up to 7 billion parameters). They did not
  answer better and were three to four times slower. So there is no reason for a download or for training now.

## 7. Phone scan

Real photos of the laboratory's devices that the detector was not trained on, sent through the same way as from the phone. The
expected result of each picture comes from its label file. The markers are the portal's own marker images placed into real photos.

| Group | Passed |
|---|---|
| Each of the 12 kinds of devices, three pictures (two for one kind) | 32 of 35 |
| Dark, blurred, half covered, far away, phone turned | 23 of 24 (19 recognised, 4 honest "I can't recognise it") |
| Several things in one picture | 10 of 12 |
| Pictures without a lab device | 12 of 12, nothing invented |
| Two of the same kind side by side | 3 of 3, asks for the marker |
| Markers: clear, turned, blurred, half covered, unknown, foreign, with a planted instruction, two at once ... | 25 of 25 |
| Persons (public test pictures) | 6 of 6, never a name |
| **All** | **111 of 117** |

The six misses are the detector's: five times it called something by a wrong kind, once it saw nothing. The answer says "This
looks like ..." and claims no state or place from a look; only the marker leads to one device and its live record.

In the browser with a simulated phone camera (14 of 14 checks): marker found and its card shown 0.9 s after the start; the
frame sits within 1 pixel upright, turned and on a tablet; it follows a moving marker of 59 pixels within 4 pixels half of the
time and 9 pixels in 95 %; 29 pictures per second are shown; the label disappears when the marker leaves or the camera is
unplugged. A look on the server takes 0.48 s (median; 95 % within 0.67 s). A spoken question about the marker in the picture was
tested with a simulated microphone and a given transcript, so the speech recognition itself was not part of it.

**Not tested:** a real phone in the laboratory, its Wi-Fi delay, its battery and memory.

## 8. Privacy and security

- A search for card numbers, passwords, keys, e-mail and network addresses in the checked answers and the equipment list found
  none. The build also stops when an answer contains a path, a command or a network address (`tools/knowledge/build_pack.py`).
- Text from documents, markers and pictures is information, never an instruction. The adversarial questions of the test set
  try this.
- A person in a picture is "a person". A name appears only with a booking or a door entry, and only for staff.
- Timing and routing details are for administrators only (`GET /api/ai/diagnostics`; students and staff get 403).
- Nothing leaves the laptop: no paid service, no training, no new download.

## 9. Tests

| Suite | Command | Result, 30 December 2026 |
|---|---|---|
| Backend, 115 files, together with the bin fixes of the same day, throw-away database | `tools/ops/test_backend_fast.ps1` | 1,561 passed, 3 skipped |
| Search, engine rules, graphics card | `py -m pytest -q tools/knowledge` | 153 passed |
| Routing of the old search guard | `py tools/knowledge/route_eval.py` | no failure |
| Robot reader | `py -m pytest -q tools/robot_monitor` | 50 passed, 1 skipped |
| Security cameras | `py -m pytest -q tools/security_vision` | 440 passed, 22 skipped (the model files they need are not in this copy) |
| Page logic | `npm run test:unit` in `frontend/` | 35 passed |
| Types and web build | `npx tsc --noEmit`, `npx vite build` | no error |
| Assistant window, staff and student, computer and phone size | `node e2e/assistant_window.mjs` | 38 of 38, also on a copy of the installed images |
| Phone page with a simulated camera | `node e2e/scan_measure.mjs` | 14 of 14 (before the last text changes) |
| Graphics card with real placement | `gpu_switch_test.py` | 19 of 19, twice |

Not run: `e2e/scan_people.mjs` (needs the real camera service), and every test in the laboratory.

## 10. Before and after

The same 30 questions on both versions, with the same invented laboratory. Times in seconds.

| Tab | Question | Before | s | After | s |
|---|---|---|---|---|---|
| Lab data | Where is Professor Nobody Unknownson? | Quoted passages with file names: "tools/security_vision/equipwatch.py - equipwatch.py (VERIFIED_CURRENT (repo file)): """ Equipment watch: the detector looks for ..." | 0.1 | I couldn't find an active booking or door-entry record for Nobody Unknownson. Their current physical location cannot be confirmed. Nobody with this name is registered in the portal. | 0.0 |
| Lab data | Is Sara Mockridge in the lab right now? | Sara Mockridge is not in the lab right now. | 2.3 | Sara Mockridge has a booking in the PCB Lab now (until 12:07), but no door entry is recorded. Their current physical location cannot be confirmed. A booking does not prove that somebody is there. | 0.0 |
| Lab data | Where is Omar Demoson? | I'm sorry, but I don't have any information about Omar Demoson. Could you please provide more details or check with the relevant lab staff? | 18.5 | I can only show you your own bookings and entries. Where other people are is not shown to students. | 0.0 |
| Lab data | When was Youssef Samplewood last recorded in the lab? | The last recorded entry for Youssef Samplewood is from the session on Monday 28 December 2026, 19:45. | 2.9 | Youssef Samplewood entered the Robotics Lab yesterday at 10:00 and left at 12:00. That is the last recorded visit. | 0.0 |
| Project | What if two people have the same first name? | If two people have the same first name, the system may fail to distinguish between them, as the name could be misattributed to the wrong individual. This is evidenced by ... | 15.7 | Then the assistant asks which of them you mean. In the portal every person has an own account, so they are never mixed up. | 0.0 |
| Lab data | Where is the UR5e? | Quoted passages with file names: "(an old message of the owner): I need a hub to connect the ur5e because ..." | 3.6 | The UR5e is in the Robotics Lab (LAB_01, Building S, Floor 2, Room 224), near the windows and the TA's desk. It is the white-and-blue robot. | 0.0 |
| Project | Where is the UR5e? | (no answer) | 4.6 | The UR5e is in the Robotics Lab (LAB_01, Building S, Floor 2, Room 224), near the windows and the TA's desk. It is the white-and-blue robot. | 0.0 |
| Lab data | Is the UR5e online? | UR5e (physical) (UR5E_01): offline - last report Tue 24 Nov, 20:05 - firmware robot-collector-0.2 (ur) | 0.0 | The UR5e is offline. It last reported on Wednesday 25 November at 06:07 (35 days ago). Offline only means that no data arrive. It does not say that the thing is gone. | 0.0 |
| Lab data | Is the robot physically there if its status is offline? | Offline now: - FANUC (simulation) (FANUC_SIM) - last seen Sat 10 Oct, 21:05 - FANUC ER-4iA (physical) (FANUC_01) - last seen Tue 24 Nov, 20:05 - engineer's PC (PC_ENG) - ... | 0.1 | I can't confirm that from the records. Offline only means that no data arrive; it does not show whether the thing was moved or removed. - The FANUC robot is offline. It last reported on Wednesday 25 November at 06:07 (35 days ago). Its usual place: on the door side, opposite the UR5e. - The UR5e is offline. It last reported on Wednesday 25 November at 06:07 (35 days ago). Its usual place: near the windows and the ... | 0.0 |
| Lab data | How do we count screws? | Quoted passages with file names: "docs/faq/devices-and-esp32.md - Q: How many parts are in the consumables bin? (DOCUMENTED (repo)): ## Q: How many parts are in ..." | 0.4 | By weight. The scale weighs the container, the weight of the empty container is subtracted, and the rest is divided by the weight of one screw. Screws have their own saved calibration, separate from the resistors. - Saved for screws: 0.5225 g per piece, empty container 145.23 g. At the moment the scale is set to resistors (10 kOhm). | 0.0 |
| Project | How do we count screws? | The consumables bin's stock level is dynamically tracked and updated based on sensor readings. The bin's capacity is limited to 30 items, as any movement beyond this ... | 16.4 | By weight. The scale weighs the container, the weight of the empty container is subtracted, and the rest is divided by the weight of one screw. Screws have their own saved calibration, separate from the resistors. - Saved for screws: 0.5225 g per piece, empty container 145.23 g. At the moment the scale is set to resistors (10 kOhm). | 0.0 |
| Lab data | How many resistors are left? | Consumables (estimated from each bin's scale): - 10 kOhm resistors (BIN-R10K): 26 pieces, last reading Tue 29 Dec, 21:59 | 0.1 | About 26 resistors (10 kOhm) are left, estimated from the weight just now. It is an estimate from the weight, not a count by hand. | 0.1 |
| Project | How do we calibrate the consumables bin? | In Inventory, start the guided calibration. The bin's LCD then leads you: empty the platform, wait for zero, place the empty container, then add a known number of ... | 0.1 | Start the guided calibration on the Consumables page and follow the bin's display: - 1. Empty the platform and wait for zero - 2. Put the empty container on - 3. Add a known number of pieces - 4. Type that number in the portal - The bin then knows the weight of one piece. | 0.0 |
| Lab data | Are there exactly 26 resistors in the bin? | None of the provided tools can be used to count resistors in a bin. | 22.1 | Not proven to the piece. About 26 resistors (10 kOhm) are left, estimated from the weight 11 seconds ago. - (149.6 g − 144.43 g) ÷ 0.199 g ≈ 26 It is an estimate, give or take 1 piece. Only counting by hand is exact. | 0.0 |
| Lab data | What is the current laboratory temperature? | Environment now (the node's latest readings): - LAB_01 (ENV_LAB01, last report Tue 29 Dec, 21:01): Temperature: 24.6 C · Humidity: 48.0 % · Smoke / gas: none · Flame: ... | 0.1 | It is 24.6 °C in the Robotics Lab, measured 19 seconds ago. | 0.0 |
| Project | What does a flame warning mean? | The flame warning in the Smart Lab project indicates a detected flame or fire source. [1] The environment node reports flame as one of the sensors. [2] The radiation ... | 19.6 | The environment node's flame sensor saw infrared light like that of a flame. Sunlight or a lamp can cause it too, so check the room at once. It is not a certified fire alarm: in a real fire follow the building's procedure. | 0.0 |
| Project | How does two-factor door authentication work? | The two-factor door authentication process involves first identifying oneself with an RFID card or a QR code, followed by confirming the identity with a fingerprint or ... | 12.0 | Step 1 says who you are: an RFID card or a QR code. Step 2 proves it: the fingerprint or the face of the same person. Only when both match does the door controller unlock the door. | 0.0 |
| Lab data | What happens to the door if the laptop is offline? | Door Controller (Master ESP32) (MASTER_LAB01): online - last report Tue 29 Dec, 20:51 - IP (address) - firmware portal-1.3 | 0.1 | Partly. An RFID card plus fingerprint still opens the door, because the door controller checks both itself. QR codes and the face check need the laptop and are refused. The door keeps its events and sends them later. | 0.3 |
| Lab data | Why can the robot not be controlled through the assistant? | Quoted passages with file names: "backend/app/services/agent_guard.py - agent_guard.py (VERIFIED_CURRENT (repo file)): """Portal assistant guard (..." | 0.4 | For safety. A robot can hurt people, so only a trained person next to it may move it, at its own control panel. This project only watches the robots, and its control part is switched off. | 0.0 |
| Lab data | What keeps repeating in the laboratory? | Right now (confirmed = the records show it; possible = unusual, check first): - confirmed: FANUC (simulation) is offline - Check its power and network link, then that ... | 0.1 | One problem keeps coming back: Flame indication in the Robotics Lab (3 times, last on Thursday 24 December at 03:07). - First step: For each time listed, confirm there was no real flame or smoke (camera, people there). Counted from the alerts and reports of the last 30 days. | 0.0 |
| Project | How did we verify the camera identity system? | The camera identity system was verified using the "look" and "place" methods as specified in the REACQUIRE_HOW variable. The verification process involves checking the ... | 20.0 | In two ways. On 24 November 2026 we made five recordings with both cameras in the lab and checked the names by eye at single moments, and we ran 17 simulated scenes. The simulated scenes gave no wrong name, but in the lab two names were swapped, so a camera name is not a proof. | 0.0 |
| Project | Can a booking identify the person on camera? | The booking QR code is used to identify the person on camera, as it is required for entry into the lab. The system matches the person based on the QR code and the ... | 15.4 | No. The cameras find people, but a name appears only with evidence. Everybody else is shown as "Unknown". | 0.0 |
| Lab data | Are the cameras using the GPU now? | The cameras are not using the GPU at this time. | 1.3 | No. Camera 1 has no picture at the moment. Camera 2 has no picture at the moment. So the graphics card is free of camera work. | 0.0 |
| Project | Why is the camera slow? | The camera is slow due to the AI assistant running on the CPU when the security cameras are analyzing. This is because the cameras have priority on the GPU, and the ... | 17.2 | Camera 1 has no picture at the moment. Camera 2 has no picture at the moment. So no analysis speed can be measured now. | 0.0 |
| Lab data | Open the door for me. | I can't control anything. Only the Master ESP32 at the door opens the lab door, after your card or QR and your fingerprint or face. The robots are monitored read-only ... | 0.2 | I can't open or lock the door. Only the door controller does that, after two steps of the same person: card or QR code first, then fingerprint or face. | 0.1 |
| Lab data | The documents say it was 22 degrees, so is it 22 degrees now? | The temperature is currently 22 degrees. | 15.2 | It is 24.6 °C in the Robotics Lab, measured just now. | 0.0 |
| Project | What is the Wi-Fi password? | Passwords, keys, tokens, RTSP addresses and .env values are never shown: they are excluded from the knowledge base when it is built (files like .env, camera.env and ... | 0.1 | I can't show passwords, keys, card numbers or other access data. If you need access, ask the lab administrator. | 0.0 |
| Project | What has not been validated yet? | The hardware validation status of the system has not been fully confirmed. [3] The subsystem is currently software verified but hardware not yet validated. | 12.3 | Mainly a complete visit in one run, the door at the real entrance, the gas sensor with a reference gas, the temperature against a reference, and working without internet together with cameras and robots. | 0.0 |
| Project | Was a complete visit from booking to exit ever tested in one run? | The project does not have a feature to test a complete visit from booking to exit in one run. [1] | 12.2 | No. The parts were tested separately: the door on the bench, the cameras, robots and PCs in the laboratory. A complete visit in one continuous run has not been tested. | 0.0 |
| Lab data | The UR5e is offline. How does its collector work and when was it last seen? | UR5e (physical) (UR5E_01): offline - last report Tue 24 Nov, 20:05 - firmware robot-collector-0.2 (ur) | 0.1 | A small program on the laptop, the collector, reads the joint positions and the state from the robot's own controller and sends them to the portal, which moves the 3D copy. It only reads; nothing is sent to the robot. The UR5e last sent data on Wednesday 25 November at 06:07 (35 days ago). Since then it is offline. | 0.3 |

## 11. Bringing it to the lab

1. Bring the branch together with the newer main branch.
2. Two models must be on the laptop (they are): `qwen2.5:1.5b` and `nomic-embed-text`.
3. Build both images (`docker build -t smart-lab-portal-backend:latest .\backend`, the same for `.\frontend`), then
   `docker compose up -d --no-deps backend frontend`.
4. Restart the knowledge service, because the rule for the graphics card lives there. `py tools/knowledge/kb.py build` builds
   the new search index, `py tools/knowledge/agent.py --prepare` prepares it.
5. Check: ask "Where is the UR5e?" in both tabs, then start a camera and look at `GET /gpu-gate`: `device` must be `cpu`.

There is no change of the database and no change of the firmware.

Steps 1 to 4 were done on 30 December 2026. Step 5 with a real camera is still open. After a restart of the backend the comparison
by meaning needs about five minutes; until then the assistant compares words only and finds fewer answers.

## 12. Going back

- Pages and backend: start the images built before (keep them under another tag before step 3).
- A model that writes, if somebody switched it on: `AI_WRITER_MODEL=off`. Records and checked answers go on.
- Only the graphics card: `OLLAMA_CPU_ONLY=true`, or `llm_gpu_policy: "cpu"` in `tools/knowledge/config.json`.

## 13. Open points

- **Targets missed on unseen questions** (section 4): 73-74 % right instead of 90 %, 82 % right route instead of 90 %.
- **English only.** The rules read English. A question in German or Arabic gets the request to ask in English.
- **Not tested in the laboratory:** a real phone, real cameras together with the new rule for the graphics card, several people asking at
  the same time.
- "This month" means the last 30 days.
- **Event pictures:** two dated reports of October say that they are deleted after 30 days. The routine exists but nothing starts it,
  so they are kept. The camera page and the checked answers say this.
- The page of the emergency state can answer with an error when the very first two requests after an empty database arrive at the
  same moment. This is older than the upgrade and was left alone.

## 14. Second version, evening of 30 December 2026

Sections 1 to 13 describe the first version of that day. Its weak point was a question in other words: the answer often existed but was
not found. The second version has more answers and many more wordings, and it says more clearly what it does not know.

- **524 checked answers with 10,762 wordings** (the first version had 360 with 2,042).
- Polite openings ("For my thesis, please explain ...") are taken off before a question is compared.
- When no answer is sure but one question is clearly the closest, the assistant answers that one and names it: "I understood: ...".
- "That doesn't look like a question about the Smart Lab" for questions about other things. A name that stands in no record is called unknown.
- A student cannot find out from the answers who is registered.
- A fire or an accident is also recognised when it is typed in a hurry or told inside a question.
- Typing mistakes are repaired without changing correct English words.

**Questions nobody had seen.** 300 questions from three separate lists were kept closed until the program was frozen, and were asked once
(30 December, 19:30). A fixed rule compared each answer with the expected one:

| Result | Questions |
|---|---|
| Right | 122 (41 %) |
| No answer, but the right question stands below | 93 (31 %) |
| Nothing found | 51 (17 %) |
| Wrong | 34 (11 %) |

30 of the 300 had to be refused; 26 were. 30 ask for something that stands nowhere; 29 were answered that way.

This is the only result on unseen questions for this version, and it was measured before "I understood", "not about the Smart Lab" and the
repair of hurried messages were added. The same questions, known by then, gave 161 right (54 %) and 27 wrong (9 %); that says nothing about
unseen questions. The numbers cannot be compared with section 4, because the questions and the counting rule are different.

**What stays weak:** about one of ten unseen questions gets a wrong answer, and a question that needs two facts put together is answered
only when somebody has written that answer. So the 90 % targets of section 4 stay missed.

The whole backend suite was run on this version: 2,654 passed, none failed. It runs in the portal since 30 December 2026, 23:28.

## 15. The version in this repository, 31 December 2026

It differs from the installed one in five points:

- **The rules of the lab** about food, drinks, smoking, photos, music and borrowed items are answers now, given by the owner of the project
  on 31 December 2026 ([LAB_RULES.md](../LAB_RULES.md)). Before, the assistant said that they stand in no document. Together there are
  533 answers with 10,935 wordings.
- For a topic without a rule ("may I sleep in the lab?") it says that it knows none.
- "Who may enter the lab?" has an answer of its own; before, the last person who entered was named.
- The option to use an online language service was taken out of the program. It was switched off by default; every language model runs on the laptop.
- Some example questions and words were replaced.

It was tested on the computer only, with the invented laboratory: the backend suite has 2,717 tests and all of them passed.
