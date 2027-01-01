# FAQ: what was tested and what came out

Every number here has its date and place. Results of different days are never combined.

Defaults: title=Robotics Lab test of 24 November 2026 | kind=TESTED | date=2026-11-24 | intent=test_result_or_metric | about=tests

## Q: What was tested in the Robotics Lab in November 2026?
Also asked: what was tested in the lab, test in the lab on 24 November 2026, laboratory session, how long was the laboratory session, 58 minute test, what was measured at the university, what did you test at the university in November, what was done on 24 November, results of the lab day, which tests were made in the lab, summary of the lab test, what happened during the 24 November lab session, how long was the Robotics Lab live measurement run, were the ESP32 boards and door included on 24 November, summary of November lab evaluation, which subsystems ran in the 58 minute test, scope of 24 November lab test, what was measured in November, what did you measure during the lab session in November, what was part of the 58 minute test, was the door included in the November lab test, scope of the lab session in November, tell me about the measurements in the Robotics Lab
**A:** On 24 November 2026 the cameras, both robots, the PCs, the network and the assistant were measured in the Robotics Lab for 58 minutes. The ESP32 boards and the door were not part of this session.
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: What went wrong in the lab test of November 2026?
Also asked: main failures in the lab session, problems found on 24 November, errors during the laboratory test, which problems came up in the lab test, what failed on 24 November, what did not work at the university, errors in the November test, what went wrong at the lab day, which three bugs appeared in the 24 November lab test, 47 second stale UR5e after router reboot, 4 of 5 wrong LLM answers in lab test, camera name swap incident on 24 November, were the November lab fixes retested in the real lab, problems discovered in lab evaluation, failures during 58 minute lab test, which problems did the lab session reveal, what failed in the November test, did anything go wrong during the test in the lab, which faults did you find in the real lab, negative results of the lab test
**A:** Three things: the cameras swapped two names, the UR5e record stayed stale for 47 seconds after a router restart, and the small language model answered 4 of 5 free questions wrongly. The causes were worked on afterwards and tested offline only.
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How long did the network need after the router restart in the lab?
Also asked: router restart in the laboratory, network recovery time at the university, how fast was the network back after the restart, router restart test result, how many seconds did the devices need after the router restart, how long did router reboot take in the Robotics Lab, 68 second network recovery in lab test, how fast did FANUC and UR5e reconnect after router came back, 3 seconds FANUC and 8 seconds UR5e recovery, router restart timings in lab, network downtime during reboot test, robot reconnection after router reboot, how fast did the system recover from the router restart in the lab, recovery time of the robots after the network was back, how many seconds was the network away in the lab test, router restart result in the Robotics Lab, when were the robots live again
**A:** The network was back after 68 seconds. The robots were live again 3 seconds (FANUC) and 8 seconds (UR5e) later.
Meta: intent=test_result_or_metric,offline_and_failure_behavior
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How old was the robot data in the lab test?
Also asked: robot data age in the lab test, what were the robot data ages, how fresh were the robot values, how old were the robot data in the lab test, measured delay of the robot data, how up to date was the robot data in the test, how fresh was the robot data, delay of the robot data in the test, how old were the values of the UR5e, data age in the lab test, typical robot telemetry age during 58 minute lab run, median 0.12 s UR5e and 0.14 s FANUC data age, was 3D rendering delay measured in November, freshness of live robot readings in lab, how fresh was robot data during test, average data age for both robots, robot telemetry latency results, what latency did the robot data have, median data age of the UR5e, how fresh was the robot data in the lab, how many milliseconds old is the FANUC data, robot data delay in the lab session
**A:** About 0.1 seconds on average: 0.12 s for the UR5e and 0.14 s for the FANUC (median, 58-minute test in the lab, 24 November 2026). The delay of the 3D picture itself was not measured.
Meta: title=Robot monitoring test | about=tests,robots
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How exact is the digital twin?
Also asked: accuracy of the twin, joint angle error, does the twin match the robot, was the twin compared with the real robot, how precise is the twin, how much does the twin differ from the real robot, error of the digital twin in degrees, was the twin compared with the robot, how closely did UR5e twin match the real pendant, 0.006 degree static joint accuracy on UR5e, how was the FANUC twin compared with real robot, joint precision test of digital twin, measured error of UR5e 3D angles, static pose verification results, accuracy of 3D robot pose, how accurate is the 3D copy of the UR5e, by how many degrees does the twin differ from the robot, was the twin compared with the teach pendant, validation of the digital twin, how closely does the digital twin follow the real arm
**A:** In one still position all six joints of the UR5e matched the robot's own display within 0.006 degrees. The FANUC was compared only by eye.
Meta: title=Robot monitoring test | about=tests,robots
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: What happened when the robot cable was unplugged?
Also asked: robot connection failure test, UR5e cable test, FANUC cable test, cable of the robot pulled out, what if the robot loses its network cable, test with the unplugged robot, what did the portal show when the robot was disconnected, test result when unplugging the robot Ethernet cable, how many seconds until portal flags unplugged robot stale, did robot reconnect automatically after plugging cable back, cable disconnect recovery test on robot, 3 second stale detection on cable pull, unplugging robot network cable test, robot disconnect test result, did you test pulling the robot's network cable, how does the portal react when the robot is unplugged, does the robot connection recover by itself, cable pulled out of the robot, result of the unplug test
**A:** The portal marked the robot data as stale after about 3 seconds, and the live values came back by themselves when the cable was plugged in again.
Meta: title=Robot monitoring test | about=tests,robots | intent=test_result_or_metric,offline_and_failure_behavior
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How fast is the portal?
Also asked: portal response time, server speed, how quickly does the portal answer, is the portal quick, response time of the portal, how long does a page need, how many milliseconds does the portal need, does the portal load quickly, median response time of portal health endpoint, 30 ms median and 0.19 s p95 portal latency, how many health checks ran on 24 November, 3144 checks portal speed benchmark, how responsive was the web server in lab, portal speed measurement, backend response time results, what is the response time of the portal, how many milliseconds does the server need to answer, did you measure the latency of the website, is the portal quick enough, speed of the portal in the lab
**A:** The portal answered its health check in 30 milliseconds (median), and 95 of 100 checks took less than 0.19 seconds (3,144 checks in the lab, 24 November 2026).
Meta: about=tests,portal
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: Does the assistant slow down the cameras?
Also asked: effect of the AI on the cameras, camera speed while the assistant answers, do your answers make the cameras slower, does the AI disturb the cameras, was the camera speed tested with the assistant, influence of the assistant on the cameras, impact of chatbot answers on camera frame rate, did cameras drop from 6 to 5 fps during AI replies, camera slowdown while assistant ran on 24 November, how much does assistant affect vision fps, short concurrency test of assistant and cameras, fps impact when asking bot questions, does AI slow vision speed, do the cameras lose frames while the assistant answers, what does the assistant cost the cameras in speed, is there interference between the AI and the vision, how many frames per second are lost during an answer, effect of the assistant on the camera rate
**A:** Yes, a little. While the assistant answered, the cameras went from about six to five pictures per second (two short runs in the lab, 24 November 2026).
Meta: about=tests,cameras,assistant,gpu
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

Defaults: title=Door tests on the bench | kind=TESTED | date=2026-11-21 | intent=test_result_or_metric | about=tests

## Q: Was the door system tested?
Also asked: door test result, how many door entries were tested, test of the two-step check, did you test the door, how many times was the door tested, test results of the door, is the door reliable, how was the door checked, was door access tested with valid users, 17 of 17 valid door tries on 21 November, did card QR finger and face all work on bench, proof that door unlocks for authorised users, results of valid door entry test, where was the door access test performed, bench test of valid door entries, how many correct door attempts succeeded, what was the result of the door test, did the door let in everybody it should, was every entry method of the door tested, success rate of the door on the bench, door test results
**A:** Yes, on the bench. On 21 November 2026 all 17 of 17 correct attempts were let in, with card, QR code, fingerprint and face. It was not tested at the real entrance.
Meta: about=tests,door
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: Was the door tested with people who may not enter?
Also asked: test with wrong cards, were unknown cards refused, was a wrong fingerprint tested, does the door refuse strangers, false acceptance of the door, were wrong cards tested, did somebody try to get in without permission, how many wrong attempts were refused, test with a foreign card, was a wrong person ever let in, were unauthorised people tested at the door, 9 of 9 refused wrong door tries on 29 December, three unknown cards and wrong fingers door test, why are nine refused door tries not an error rate, security rejection test of door prototype, bench test of blocked door attempts, results of wrong tries at entrance, did you try to break in with a wrong card, what is the false acceptance rate of the door, how did the door behave with strangers, negative tests of the door, unauthorised access test
**A:** Yes, on the bench. On 29 December 2026 all 9 of 9 wrong attempts were refused: three unknown cards, three fingers of another person and three without a second step. Nine attempts are too few to give an error rate.
Meta: about=tests,door | date=2026-12-29
Source: `docs/hardware/hardware-validation.md`

## Q: What was measured on 21 November 2026?
Also asked: bench measurements, home bench test of the boards, tests of 21 November, what did you measure at home in November, results of 21 November, measurements on the bench in November, summary of 21 November home bench measurements, which subsystems were tested on 21 November, were the 21 November tests done in the real lab or at home, door router recovery env and scale bench tests, what happened in the November 21 bench run, list of 21 November bench evaluations, 21 November test scope, which measurements were made on the home bench, where were the November bench tests done, what did you test at home in November, contents of the bench test on 21 November, bench measurements of the door and the scale
**A:** The door, the five boards after a router restart, the environment values and the parts scale were measured on the home bench, not in the laboratory.
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: Was the door freeze solved?
Also asked: card reader freeze, PN532 freeze, diode at the lock, relock problem, how reliable is the card reader after the repair, does the card reader still freeze, does the door still freeze, why did the door hang, was the freezing of the door repaired, the door controller got stuck in the past, what was the reason for the door freeze, did the RFID card reader freeze bug get fixed, how was the door lock freeze solved, protective diode on lock relay 22 of 22 cycles, why did card reader used to hang when door relocked, status of the door controller freeze issue, evidence that door freeze is gone, flyback diode fix on door, there was a problem that the door froze so is that repaired, why did the card reader hang, what was the cause of the frozen door, how was the RFID freeze fixed, what does the diode at the lock do, door freeze root cause
**A:** The freeze is solved. The card reader froze when the lock switched off; after a protective diode was fitted at the lock, 22 of 22 cycles worked.
Meta: about=tests,door | date=2026-11-29
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

Defaults: title=Offline test, December 2026 | kind=TESTED | date=2026-12-29 | intent=test_result_or_metric,offline_and_failure_behavior | about=tests

## Q: Was the system tested without the internet?
Also asked: offline test, does it really work offline, test with the internet disconnected, result of the offline test, how long was the offline test, how long did the test without internet take, was it tested offline, did you switch off the internet for a test, proof that it works offline, result of the 30 minutes without internet, did smart lab pass the offline no internet test, 30 minute offline test with four boards on 29 December, why did 3 of 31 offline rounds fail, 7 of 7 offline assistant answers in 9 seconds, 10 minute 12 of 12 offline run, were cameras and robots in the offline test, no internet evaluation results, did you prove that it works offline, how was the operation without internet tested, how long did the offline test last, result of the test with no internet, which rounds failed in the offline test, were the cameras in the offline test
**A:** Yes, on 29 December 2026 for 30 minutes with the four boards switched on. All boards stayed online, and in 28 of 31 rounds all 13 checks passed; the first three failed because some helper programs had not been started yet. Cameras and robots were not part of the test.
More: The small language model on the laptop answered 7 of 7 questions during that test, in about nine seconds each (median). | A first run of ten minutes on the same day passed all 13 checks in each of 12 rounds.
Source: `docs/OFFLINE_TEST_2026-10-27.md`

## Q: What was tested on 29 December 2026?
Also asked: tests of 29 December, December tests, what was tested at home in December 2026, last bench tests, latest tests of the boards, what did you test at home in December, tests at the end of December, what was tested last, newest tests, summary of all tests done on 29 December 2026, which parts ran on the home bench on 29 December, were robots or cameras part of 29 December tests, offline run wrong door tries emergency and bins on 29 Dec, what was verified on 29 December, scope of December 29 bench session, 29 December testing list, which tests were run at the end of December, what did you check on the bench on 29 December, latest test day and what was tested, were the robots tested in December, tests with the four boards at home
**A:** The four boards on a bench at home: 30 minutes without internet, nine wrong attempts at the door, the emergency orders from the portal, and taking and returning things at both bins. The laboratory, the robots and the security cameras were not part of it.
Meta: title=Bench tests, December 2026 | intent=test_result_or_metric
Source: `docs/hardware/hardware-validation.md`, `docs/OFFLINE_TEST_2026-10-27.md`

Defaults: title=Software test results | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests

## Q: How accurate was the assistant in the tests?
Also asked: accuracy of the assistant, how good are the assistant's answers, how was the assistant tested, how often is the assistant wrong, how many questions does the assistant answer right, how good are your answers, test result of the assistant, what percentage of the answers is right, how well did the assistant score on 90 unseen questions, old vs new assistant hallucination rate 26 vs 7, how many of 90 everyday questions were right or one tap away, 52 of 52 score on older benchmark questions, assistant accuracy evaluation numbers, how often did new bot honestly say it does not know, chatbot test accuracy breakdown, how good are you really, what score did the assistant reach in the evaluation, how many questions does the assistant answer correctly, what percentage of new questions did you get right, evaluation of the assistant, does the new assistant invent fewer answers than the old one
**A:** Not perfect. On 90 everyday questions that nobody had seen before it gave 21 right, 6 partly right and 7 wrong answers. For 9 the right question stood below, one tap away. For the other 47 it said that it has no reliable answer; 29 of those had no answer at all.
More: The version before invented an answer in 26 of 90 such questions. | It answered 52 of 52 older test questions right; the older version 43.
Meta: title=Assistant test, December 2026 | about=assistant,tests
Source: `docs/benchmarks/ASSISTANT_UPGRADE_2026-12-30.md`

## Q: How many automatic software tests are there?
Also asked: unit tests, test suite, do the software tests pass, number of automated tests, how many software tests are there, did all tests pass, is the code tested, number of backend tests, how many tests does the server have, how many automated unit tests does the project have, over 1500 server software tests on 30 December, are the 1500 tests hardware or software checks, test suites for cameras robots PCs face and frontend, automated test count across smart lab, how many tests passed and skipped, software testing coverage, how many unit tests does the project have, is the software covered by automated tests, do all software tests pass, number of tests for the server, test coverage of the project
**A:** More than 1,500 tests for the server passed and 3 were skipped (30 December 2026). The cameras, robots, PCs, face check and the portal pages have their own tests, which also passed. These are software tests, not hardware tests.
Source: `docs/testing/test-results.md`

## Q: Was a complete visit from booking to exit tested in one run?
Also asked: end-to-end test, was a whole visit tested, one continuous test of a visit, was a whole visit tried from start to finish, did one person go through all steps in a test, was everything tested in a single run, is there a test of the full chain, was a full end to end student visit ever tested in one run, has booking to door to lab to exit been run together, why were door and cameras tested separately, end to end single run test status, was an entire lab visit tested continuously, full workflow integration test status, single continuous visit test, did anybody run the whole process from the reservation to leaving, is there an end-to-end test, was the entire visit ever demonstrated in one go, full run from booking to exit, complete scenario test
**A:** No. The parts were tested separately: the door on the bench, the cameras, robots and PCs in the laboratory. A complete visit in one continuous run has not been tested.
Meta: title=Known limits | kind=DOCUMENTED | date=2026-11-30 | about=tests,visit
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`, `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: Which parts were tested together?
Also asked: was the whole system tested in the lab, was everything tested together, was the complete system tested, which parts of the workflow were tested together, integration test, what was tested as one system, which devices ran together in a test, which subsystems were running at the same time, were cameras and robots tested together, what was tested as a whole, which subsystems have actually been tested together, what ran together in the 58 minute Robotics Lab session, difference between 24 November lab run and 21 November bench run, combined integration tests completed so far, were ESP32 nodes tested alongside cameras and robots, what ran simultaneously in tests, multi subsystem testing scope, did you ever run everything at once, which components ran at the same time in a test, was the integration tested as a whole, did the door and the cameras run together in a test, joint test of the subsystems
**A:** Not everything at once. On 24 November 2026 the cameras, robots, PCs and the portal ran together for 58 minutes in the lab, without the ESP32 boards. The door and the bins were tested on the bench on 21 November. No test covered a complete visit in one run.
Meta: date=2026-11-24
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`, `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: How was the system tested?
Also asked: how did you test the system, how many tests did you run, how many tests were made, how was the smart lab tested, which tests were made, test methods, how was it validated, how did you check that it works, which tests were done, how was the project evaluated, test method, how do you prove that it works, four main ways smart lab was verified, overview of all testing methods used in thesis, software tests bench tests lab run and offline run, how the project was evaluated overall, summary of evaluation strategy, different kinds of testing done on smart lab, verification approach summary, what was your test strategy, how did you validate the system, which kinds of tests did you do, describe your test methodology, how do you know that the system works, ways of testing the project
**A:** In four ways: more than 1,500 automatic tests of the server software, tests of the door and the bins on the bench, a 58-minute session with cameras, robots and PCs in the Robotics Lab, and a test without internet. A complete visit in one run has not been tested.
Meta: title=Test overview | date=2026-12-29
Source: `docs/testing/test-results.md`, `docs/OFFLINE_TEST_2026-10-27.md`

## Q: Was the system tested with many people?
Also asked: tested with 100 students, how many people took part in the tests, test with many real users, did many students test it, was there a test with a full class, number of test persons, was it used by real students, how many real people were in the lab during testing, max people seen by cameras on 24 November, were high user loads tested with real students or simulated, real crowd size vs simulated users, multi user test realism, testing with multiple simultaneous people, crowd testing in smart lab, how many real people took part in the tests, was it tried with a crowd, what is the largest number of people in a test, did many students use it at once, test with a full lab
**A:** Not with many real people. In the lab test of 24 November 2026 the cameras saw up to ten people at the same time. Many users of the portal were only simulated.
Meta: date=2026-11-24
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How many users can the portal handle?
Also asked: how many people can use the portal at the same time, how many people can use it at once, how many users at the same time, load test, was there a load test, load test with many users, maximum number of users, does the portal get slow with many users, how many students can use the portal together, does it work for 100 users, what is the limit of users, is the portal strong enough for a class, how many people can be online together, how many concurrent users can the portal support, load test limit 75 vs 50 simultaneous users, what happened at 100 concurrent simulated users, server laptop CPU limit under load, portal scalability benchmark results, maximum simultaneous users tested, simulated stress test capacity, how scalable is the portal, what is the maximum number of simultaneous users, can a hundred students log in together, did you do a load test, load test results, does the portal cope with a whole class
**A:** In simulated tests on a copy of the portal, 75 users at the same time worked well after an improvement; before it, the limit was 50. With 100 the laptop's processor was at its limit. It was not tested with that many real people.
Meta: title=Portal load test | date=2026-10-28 | about=tests,portal
Source: `docs/STATUS_REPORT_2026-10-28.md`, `backend/app/core/config.py`

## Q: What has not been tested yet?
Also asked: open tests, missing measurements, what still has to be tested, untested parts, what is still untested, which tests are missing, what have you not checked, what do we not know yet, what tests are still missing in smart lab, main untested things remaining in the project, list of unverified items in thesis, what has not been evaluated yet, remaining testing gaps, things not tested before submission, open test gaps, which parts are still untested, what would you still have to test, where is evidence missing, which experiments are left, list the open tests, what can you not prove yet
**A:** Mainly a complete visit in one run, the door at the real entrance, the gas sensor with a reference gas, the temperature against a reference, and working without internet together with cameras and robots.
Meta: title=Known limits | kind=DOCUMENTED | date=2026-12-30
Source: `KNOWN_ISSUES.md`, `docs/BRINGUP_LOG.md`, `docs/reports/MEASUREMENTS_2026-11-21.md`, `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How quickly does the door screen show that I am accepted?
Also asked: delay of the door display, when does the welcome text appear at the door, is the screen slower than the lock, how long until the grant screen is visible, screen reaction time at the door, does the display lag behind the lock
**A:** About 0.23 seconds after the lock was released (17 entries on the bench, 21 November 2026). The lock itself is faster.
Meta: title=Bench test of the door | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: How much electricity do the boards use?
Also asked: power consumption of the nodes, how many watts does the system need, was the power draw of the nodes measured, energy use of the sensor boxes, what does the hardware consume, is the system energy efficient
**A:** That was not measured. The power draw of the boards needs a power meter and is an open point.
Meta: title=Open measurements | kind=DOCUMENTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: Was the power distribution checked with measurements?
Also asked: did you measure the branch voltages, were the fuses verified, is the power supply validated, what about tests of the 12 volt distribution, are the converters tested under load, electrical validation of the nodes
**A:** Only in part. The 12 volts at the door were measured during an unlock (12.03 to 11.95 volts). Continuity, fuses, the voltage of each branch and the converters under load were not written down yet.
Meta: title=Power distribution | kind=DOCUMENTED | date=2026-12-30 | intent=test_result_or_metric | about=tests | role=staff
Source: `docs/hardware/power-distribution.md`, `docs/hardware/hardware-validation.md`

## Q: Were the printed boxes tested for heat?
Also asked: do the enclosures get too warm, can the printed case melt, temperature test of the housings, is the box heat resistant, how hot may the enclosure become, thermal test of the enclosures
**A:** No temperature test of the boxes was recorded, so no heat resistance is claimed.
Meta: title=Defense notes | kind=DOCUMENTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/defense/DEFENSE_BRIEF.md`

## Q: How exact is the scale of the reusable bin?
Also asked: result of the 104 gram test, accuracy of the borrowing bin, deviation of the reusable bin in the 104 gram test, reference weight test of the reusable bin, error of the reusable bin's scale, how well does the borrowing box weigh
**A:** A reference of 104 grams was shown as 104.0 grams on the bench, and six of six loans and returns were right (November 2026).
Meta: title=Bench test of the reusable bin | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/hardware/reusables-node.md`

## Q: How much memory does the whole system need?
Also asked: RAM usage of all services together, would 16 GB be enough, is the system really lightweight, memory budget of the laptop, how many gigabytes do the programs use, can it run on a normal office PC
**A:** About 11.5 to 13 GB with both cameras, estimated from measurements on 3 November 2026. It ran on 16 GB, but that was tight; the laptop now has 32 GB.
Meta: title=Memory budget | kind=DOCUMENTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/SMART_LAB_RESOURCE_BUDGET.md`, `docs/defense/DEFENSE_BRIEF.md`, `docs/hardware/BILL_OF_MATERIALS.md`

## Q: Can the system start without the internet?
Also asked: was a cold start tested offline, does it boot with no connection, what if there is no internet when the laptop starts, offline start of the services, did you switch everything on without internet, start-up during an internet failure
**A:** That was not tested. In the 30-minute test the main programs were already running when the internet was disconnected.
Meta: title=Offline test | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/OFFLINE_TEST_2026-10-27.md`

## Q: What was checked during the test without internet?
Also asked: what are the 13 checks, which functions did the offline test cover, content of the offline test, what did the offline checker look at, was the assistant part of the offline test, which services were verified offline
**A:** Every minute 13 checks: for example the portal, signing in, a summary, an answer of the assistant, speech in and out, a marker picture, a report file and the data server for other programs.
Meta: title=Offline test | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/OFFLINE_TEST_2026-10-27.md`

## Q: How long does the door controller need to start?
Also asked: cold start time of the door, how fast is the master board ready, boot time of the door controller, after how many seconds does the door accept a card, start-up of the door electronics, time until the reader works after switching on
**A:** 2.9 seconds from switching on until it accepts a card. The lock is held closed after half a second already (bench, 21 November 2026).
Meta: title=Bench test of the door | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: What limits the speed of entering?
Also asked: why does it take seconds to get in, what is the slowest part at the door, is the computer or the person slower at the door, how long does a whole entry take, is it the person or the electronics that takes the time, bottleneck of the door process
**A:** The person. Between showing the card or QR code and presenting the finger or face lay 3.2 seconds (median of 17 entries); the electronics need far less than a second.
Meta: title=Bench test of the door | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=tests
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: Was the system tested in a second laboratory?
Also asked: was it tested in another lab, was the system used in a different lab, how does the system perform in a second lab, is there a result from another laboratory, was it only tested in one lab, can the results be transferred to other labs, does it also work in other laboratories, in how many laboratories was the system tested
**A:** No. It was tested on the bench and in one laboratory, the Robotics Lab. How well it works in another laboratory is not known.
Meta: title=Laboratory session | kind=TESTED | date=2026-11-24 | intent=test_result_or_metric | about=tests
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How long has the system run without a break?
Also asked: what is the uptime of the system, measured uptime of the platform, was there a long-term test, how many days did it run without a restart, longest test run, was the system tested over several days, how stable is the system over a long time, was there an endurance test, how long was the longest session, has it ever run for a whole week
**A:** A run over several days was not measured. The longest recorded session with cameras, robots, PCs and portal together lasted 58 minutes, on 24 November 2026 in the Robotics Lab, without the ESP32 boards.
Meta: title=Laboratory session | kind=TESTED | date=2026-11-24 | intent=test_result_or_metric | about=tests
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`
