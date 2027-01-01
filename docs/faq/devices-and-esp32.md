# FAQ: the ESP32 boards and the laboratory network

Defaults: title=Device overview | kind=DOCUMENTED | date=2026-11-30 | intent=system_architecture | about=esp32_boards

## Q: Which ESP32 boards does the lab have?
Also asked: list of ESP32 nodes, how many ESP32 boards belong to the project, what boards are there, which microcontrollers are used, how many microcontrollers are there, number of microcontrollers, list the ESP32 boards, which boards are in use, how many nodes are there, what are the four nodes, which controllers does the lab have, names of the boards, how many ESP32 microcontrollers are in smart lab, list all five ESP32 nodes, what are the five hardware boards, names of all ESP32 devices, every microcontroller node in the project, five boards of smart lab, complete ESP32 list, how many microcontrollers are in use, name all the ESP32 nodes, how many boards did you install, which embedded boards are part of the system, list of the hardware nodes, what are the five boards for, which ESP32 development boards are used in the laboratory nodes
**A:** Five: the door controller, the door camera, the environment node, the consumables bin and the reusable bin.
Source: `docs/ARCHITECTURE.md`

## Q: What is an ESP32?
Also asked: ESP32 explained, what does ESP32 mean, what kind of board is it, what kind of board is an ESP32, what is a microcontroller, what is the small board in the boxes, explain ESP32, explain what an ESP32 board is, what is this tiny wifi microcontroller, simple explanation of ESP32 for non engineers, what does each microcontroller board do, beginner definition of ESP32, role of ESP32 hardware, explain ESP32 to somebody without a technical background, what are these small green boards, what kind of chip is an ESP32, ESP32 in one sentence, what does an ESP do in the lab, what an ESP32 board is used for
**A:** A small, low-cost computer board with Wi-Fi. In the lab each one reads its sensors, controls one device and reports to the portal.
Source: `docs/ARCHITECTURE.md`

## Q: Why ESP32 and not Arduino?
Also asked: why did you choose the ESP32, why did you choose ESP32 and not Arduino, Arduino or ESP32, why ESP32 boards, why not use an Arduino Uno, why not a Raspberry Pi, what is better about the ESP32, reason for the ESP32, ESP32 or Arduino, why pick ESP32 instead of Arduino Uno, built in wifi advantage of ESP32, did the thesis write an Arduino comparison, reason for choosing ESP32 over Arduino, cheap wifi microcontroller choice, Arduino vs ESP32 in this project, why not Arduino boards, why was the ESP32 chosen as the microcontroller, what is the advantage of the ESP32 over an Arduino Uno, why no Raspberry Pi or Arduino for the nodes, defend your choice of microcontroller, is an Arduino not enough for this, why ESP32 boards were selected instead of Arduino boards
**A:** The boards send their data over Wi-Fi, and an ESP32 has Wi-Fi built in at a low price. A written comparison with Arduino boards does not exist in the project.
Meta: intent=project_history_or_decision,system_architecture | about=esp32_boards
Source: `docs/ARCHITECTURE.md`

## Q: Why does each box have its own ESP32?
Also asked: why does the consumables bin have its own ESP32, why does every node have its own board, why not one big controller for everything, why several ESP32 boards, why not one ESP32 for all, why are there several boards and not one, why is there not one board for everything, why separate controllers, what is the advantage of one board per box, why use five separate ESP32 boards instead of one big board, benefit of modular per box microcontrollers, if one ESP32 dies do the other boxes keep working, reason each station has its own board, fault isolation across nodes, why not wire every sensor to one ESP32, modular board design reason, why do you not use one central board for everything, what is the advantage of separate nodes, wouldn't a single controller be cheaper, why is the electronics split over several boxes, reason for the distributed design of the nodes, why each hardware enclosure has a separate ESP32 controller
**A:** So that each box works on its own. If one is switched off or fails, the others and the portal keep running, and each box can be changed separately.
Meta: intent=project_history_or_decision,system_architecture | about=esp32_boards
Source: `docs/defense/DEFENSE_BRIEF.md`, `README.md`

## Q: Which ESP32 pins does the door use?
Also asked: pins of the door controller, which pin is the relay on, pin of the lock relay, GPIO of the door, wiring of the door controller, where is the wiring of the boards, wiring guide, which pins are used, pinout of the door controller, to which pin is the relay connected, where is the card reader connected, GPIO numbers of the door, wiring of the door board, which pin is the fingerprint sensor on, GPIO pin map for the door controller, which pins drive the door lock relay and contact switch, ESP32 pins for RFID reader and fingerprint module, where is the full wiring pinout listed, which GPIO pins connect lock and readers, hardware pin connections for door ESP32, wiring pins of master board, to which GPIO is the relay connected, where is the fingerprint sensor wired to, on which pin is the magnetic door contact, which pins are taken on the master ESP32, which GPIO connections are assigned to the door controller
**A:** The lock relay is on pin 26 and the door contact on pin 27. The card reader uses 18 and 19, the fingerprint sensor 16 and 17. The wiring guide in the project's documents lists all pins of all boards.
Meta: title=Wiring guide | kind=DOCUMENTED | date=2026-11-30 | intent=system_architecture | about=door_controller,door,esp32_boards | role=staff
Source: `docs/hardware/wiring-and-pinouts.md`

## Q: What does the master ESP32 do?
Also asked: door controller function, MASTER_LAB01 role, what is the door controller, what does the door controller do, what is the master, job of the main ESP32, what is the master node responsible for, why is it called master, job of the Master ESP32 board, what does the door controller board handle, which board is the only one that unlocks the door, role of master controller at the entrance, does master ESP32 check card and fingerprint locally, what master board shows on screen, duties of door controller, what is the job of the door controller, what does the master board control, which board is in charge of the lock, explain the function of the master ESP32, role of the master node, what responsibilities belong to the master ESP32
**A:** It runs the door. It reads the card and the fingerprint, asks the laptop about QR codes and faces, shows the steps on its screen, and it is the only device that unlocks the door.
Meta: about=esp32_boards,door_controller | title=Door controller guide
Source: `docs/hardware/master-node.md`

## Q: What does the ESP32-CAM do?
Also asked: door camera, CAM_LAB01, entry camera, camera at the door, what is the small camera at the door for, what does the door camera do, is the ESP32-CAM a security camera, why is there an ESP32-CAM, which camera reads the QR code, job of the ESP32 CAM module at the door, can the door camera unlock the door by itself, what does the little entrance camera do, QR scanning and face capture board, role of ESP32 CAM, what the door camera board does, what is the little camera next to the door for, is the door camera able to unlock, function of the ESP32-CAM, who reads the QR code at the door, what the ESP32-CAM contributes to the access system
**A:** It is the small camera at the door. It reads QR codes and sends a picture for the face check. It cannot open the door itself.
Meta: about=esp32_boards,door_camera | title=Door controller guide
Source: `docs/ARCHITECTURE.md`

## Q: Which ESP32 handles environment monitoring?
Also asked: which board measures temperature, gas sensor node, which device measures the room, which board measures the temperature, which box has the gas sensor, where are the smoke and flame sensors connected, name of the board for the climate, which board monitors room temperature and gas, what does the environment ESP32 control, does the environment board switch any fans or alarms, five things the environment ESP32 reports, role of environment sensor box, monitor only environment board, which board measures the climate in the room, what node watches for smoke and flames, where are the temperature and gas sensors connected, which box is responsible for the air in the room, the board for the room sensors, which controller gathers the environmental sensor readings
**A:** The environment node. It reports temperature, humidity, smoke or gas, flame and motion, and it controls nothing.
Meta: about=esp32_boards,environment_node | title=Environment node guide
Source: `docs/hardware/environment-node.md`

## Q: How do the boards talk to the portal?
Also asked: how do the ESP32 boards send data, which protocol do the devices use, communication between board and server, how does the data get from the box to the portal, do the boards use wifi, which protocol do the nodes use, how do the nodes send their values, is it HTTP or MQTT between node and portal, how do ESP32 boards send data to server, communication protocol from boards to portal, how often do boards send a sign of life, do boards use wifi and device keys, board to backend HTTP reporting, network communication of ESP32 nodes, how microcontrollers contact portal, which communication protocol do the nodes use, how does a node send its data to the server, is it HTTP or something else between the boards and the server, how do the devices authenticate themselves, data path from the ESP32 to the portal, how do the boards communicate, how sensor boards send their measurements to the portal
**A:** Over the laboratory's own Wi-Fi with normal web requests. Each board proves itself with a device key and sends a sign of life every 30 seconds.
Source: `docs/ARCHITECTURE.md`

## Q: What is a heartbeat?
Also asked: sign of life of a device, heartbeat meaning, what does a missing heartbeat mean, stale heartbeat, normal heartbeat of the devices, what does heartbeat mean, how often does a node say that it is alive, what is the sign of life of a device, how does the portal know that a board is running, explain device heartbeat in smart lab, 30 second ping and 90 second offline limit, what is a sign of life from a board, how portal knows a microcontroller is alive, heartbeat interval and timeout, meaning of heartbeat for IoT boards, device alive signal, what does heartbeat mean in this system, how do you know that a device is still alive, how frequently does a board report that it is alive, explain the sign of life of a device, after how many missed heartbeats is a board offline, what a device heartbeat tells the portal
**A:** A short sign of life that every board sends every 30 seconds. If none arrives for 90 seconds, the device is shown as offline.
Meta: title=Device status rules | kind=CURRENT_CONFIG | intent=device_current_status,system_architecture
Source: `backend/app/core/config.py`

## Q: Do the boards talk to each other?
Also asked: direct connection between the nodes, communication between the ESP32 boards, do the nodes exchange data directly, can one board talk to another, is there communication between the boards, does the door know what the bin does, do the ESP32 boxes communicate directly with each other, which two boards talk directly over wifi, peer to peer communication between nodes, does consumables bin talk to door controller, exception where door controller queries door camera, direct board to board links, do nodes message one another, is there communication between the ESP32 boards, does the bin talk to the door, do the nodes form a mesh, do the ESP32s exchange data directly, peer to peer between the boards
**A:** Almost never: each board reports to the portal by itself. Only the door controller asks the door camera directly for the QR code and the result of the face check.
Source: `docs/ARCHITECTURE.md`

## Q: How does the door camera talk to the door controller?
Also asked: how does the ESP32-CAM talk to the master, how does the esp32 camera talk to the door controller, how does the door controller get the QR code, connection between the door camera and the door controller, how does the picture get from the door camera to the door, how is the QR code sent to the door controller, connection between ESP32-CAM and master, does the door camera use wifi, how does Master ESP32 fetch QR and face results from door camera, polling between door controller and ESP32 CAM, can door camera send an unlock command to door controller, wifi link between door camera and controller, how entrance camera passes QR to master board, communication inside door station, door cam to controller flow, how does the QR code get from the camera to the door board, what is the link between the ESP32-CAM and the master, how does the master board know which face was seen, is the door camera wired to the controller, connection of the door camera with the door controller
**A:** Over the lab's own Wi-Fi. The door controller asks the camera several times a second for the latest QR code and the result of the face check. The camera itself cannot open the door.
Meta: about=esp32_boards,door_camera,door_controller | title=Door controller guide | kind=DOCUMENTED
Source: `docs/DOOR_SYSTEM.md`

## Q: What do the boards measure?
Also asked: what do the nodes measure, which sensors are connected to the boards, what can the sensors measure, which values does the lab measure, what do the ESP32 boards measure, what does it measure, which measurements does the lab take, what is measured by the ESP32 boards, list of the sensors, which sensor is in which box, what kind of values do the nodes send, summary of everything the hardware boards sense, what physical values do all ESP32 boxes measure, list of measurements across door bins and room box, sensors across all microcontroller nodes, what each ESP32 reads from the real world, overview of board sensor inputs, physical quantities measured by boards, which quantities are measured by the hardware, what kind of sensors are there in total, which board measures what, what can be sensed in this lab, list the sensors of all the boards, overview of the sensors
**A:** The environment node measures temperature and humidity and notices smoke or gas, flames and motion. The two bins measure weight. The door controller reads cards and fingers and sees whether the door is open.
Meta: about=esp32_boards
Source: `docs/hardware/NODE_LCD_AND_UNIT_MAPPING.md`

## Q: Why do the boards need a device key?
Also asked: why do we need device keys, what is the device key for, how does the portal know that a board is genuine, can a foreign device send data to the portal, what is a device key, how do you stop a false device, can somebody send fake sensor values, how are the boards authenticated, purpose of the device key on every ESP32, what stops a random laptop sending fake sensor data, how portal rejects unknown devices, device authentication key reason, why boards include a secret key in requests, protecting device endpoints, device key security role, what is the device key good for, how do you stop somebody from sending fake sensor data, could a foreign board send data to the portal, how does the portal know that a message is from a real board, purpose of the key on the boards
**A:** So that only the lab's own boards can send data. The portal refuses a message without the right key.
Meta: intent=security_and_permissions,system_architecture
Source: `docs/ARCHITECTURE.md`

## Q: Do all devices use the same clock?
Also asked: are the timestamps of the devices synchronised, clock difference, which time is stored, is the time the same everywhere, where do the devices get the time, what if the clock of a board is wrong, which clock counts for the records, are the time stamps right, do the boards and PCs need synced clocks, how does portal handle the 71 second clock drift on lab PCs, which clock sets all record timestamps, why device time differences do not break logs, server side timestamping explained, time synchronization across nodes, clock source for smart lab records, are the clocks of the devices synchronised, which time stamp is used for the events, what if a PC has the wrong time, time synchronisation between the devices, does the board or the laptop decide the time of an event
**A:** They do not need to: the portal writes down the time when a report arrives, so all times come from the laptop's clock. The clocks of some lab PCs differ by about 71 seconds, which does not matter for this reason.
Meta: title=Robotics Lab test of 24 November 2026 | kind=TESTED | date=2026-11-24
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: What firmware versions run on the boards?
Also asked: firmware version, where do I see the firmware version, is the firmware up to date, where can staff check each boards firmware version, checking firmware numbers on Devices page, list of board software versions, are the boards up to date, firmware release of the bins
**A:** Each board reports the version of its program by itself. Staff see it on the Devices page, and staff can also ask me for it.
Meta: intent=device_current_status,system_architecture | kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/services/assistant/live.py`, `backend/app/models/tables.py`

## Q: When does a device count as offline?
Also asked: offline timeout, how long until offline, stale device, how does the portal decide that a device is offline, what does offline mean, how often should the devices report, how often do devices report, when is something shown as offline, after how many seconds is a device offline, why is a device marked offline, how quickly do you notice that a device is gone, how many seconds before a silent device turns offline, timeout to mark a board offline, what happens after 90 seconds with no heartbeat, are old values hidden when device goes offline, offline threshold for smart lab devices, heartbeat gap that triggers offline alert, when does offline alert fire, when do you call a device offline, after how long without contact is a board offline, what is the timeout for a device, how fast do you notice that a device is gone, offline rule for devices
**A:** After 90 seconds without a report. The devices report at least every 30 seconds. Staff get an alert, and the last known values are marked as old.
Meta: intent=offline_and_failure_behavior,device_current_status | kind=CURRENT_CONFIG | title=Device status rules
Source: `backend/app/core/config.py`

## Q: Why is a device shown as partly working?
Also asked: DEGRADED device, orange device, what does degraded mean, camera partly working, why is a device yellow, partly working device what does it mean, the board is online but a sensor is missing, what does it mean when one part of a device fails, what does degraded or partly working mean on a device, difference between offline and partly working, example of a camera service without video frames, why a device says partly working instead of online, meaning of partial device health, running software with broken hardware status, partly working status explained, what does partly working mean, the device says partly working, why does the camera service run but is not fully ok, meaning of degraded status, a device is online but gives no data
**A:** Its program is running, but the hardware behind it delivers nothing, for example a camera service without a picture.
Meta: intent=device_current_status,offline_and_failure_behavior | kind=CURRENT_CODE | title=Device status rules
Source: `backend/app/services/devices.py`

## Q: What happens if a node stops sending data?
Also asked: board stops reporting, a node goes offline, what if one of the boards fails, node failure, what if a board stops working, the node sends no values any more what happens, what does the portal do when a board is silent, are old values still shown when a board is off, what happens if a sensor box suddenly goes silent, does one broken board crash the other boards, visibility of last reading when node stops reporting, alert after 90 seconds of silence from one board, impact of single node dropping out, behaviour when one ESP32 disconnects, one silent node consequence, what is the behaviour when a node fails, one of the boards dies so what do we notice, does one broken node take the rest down, what is displayed for a node that went silent, node failure and its effect
**A:** After 90 seconds it is shown as offline and the staff get an alert. Its last value stays visible but is marked as old, and the other devices keep working.
Meta: intent=offline_and_failure_behavior | kind=CURRENT_CODE | title=Device status rules
Source: `backend/app/services/devices.py`

## Q: What happens when the Wi-Fi router restarts?
Also asked: router power cut, do the nodes reconnect, network outage, do the boards come back after a network failure, how long do the boards need after a router restart, do the boards reconnect after a router restart, how long does it take after the router was restarted, router was off what happens to the devices, do I have to restart the nodes after the router, do ESP32 boards reconnect after wifi router reboot, how long did all five boards take to return on 21 November, 5.4 second Wi-Fi recovery test, do I have to unplug boards after router restarts, automatic wifi reconnection of ESP32 nodes, router reboot behaviour for microcontrollers, reconnecting boards after router reset, do the boards come back after the router was restarted, how long do the nodes need to reconnect, what if somebody unplugs the router for a minute, do I have to restart the boards after a Wi-Fi failure, recovery after a router reboot
**A:** All boards reconnect by themselves. In the test on 21 November 2026 all five were reporting again within 5.4 seconds after the network was ready.
Meta: intent=offline_and_failure_behavior,test_result_or_metric | kind=TESTED | date=2026-11-21 | title=Network failure test
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

Defaults: title=Laboratory network guide | kind=DOCUMENTED | date=2026-11-30 | intent=system_architecture | about=network

## Q: What does the network switch do?
Also asked: Ethernet switch in the lab, why is there a switch, network switch purpose, what is the switch for, why is there a network switch, what is connected to the switch, which devices use a cable, role of the Ethernet network switch in the lab, which devices plug into the switch by cable, why is there a switch next to the router, wired connections for robots and laptop, purpose of the lab network switch, what connects through the switch, network switch function, what is that box with all the network cables, why is there a switch in the network, role of the network switch, is the switch needed for the robots, function of the switch in the network
**A:** It connects the devices that have a network cable, such as the robots, with the router and the laptop.
Source: `docs/architecture/master-system-architecture.md`

## Q: What does the router do?
Also asked: Wi-Fi router in the lab, router purpose, laboratory Wi-Fi, why do you have your own router, what is the router for, is the lab network separate from the university network, does the router need the internet, role of the Wi-Fi router in the lab, does the lab router need internet service, which devices use wifi versus cable on router, how the isolated lab network is created, purpose of the laboratory router, what the router connects, local router job, what is the router for if there is no internet, why does the lab have its own router, which device creates the lab Wi-Fi, function of the router, what hangs on the router
**A:** It makes the laboratory's own network. The boards and cameras use its Wi-Fi, and the laptop and the robots are connected by cable. It does not need the internet.
Source: `docs/deployment/local-network-and-offline.md`

## Q: Does the system need the internet?
Also asked: does the lab work without internet, offline operation, local system, is a cloud used, the internet is gone is the portal still working, internet outage, can the lab run offline, does it work when the internet is down, is an internet connection necessary, what needs the internet, will everything stop without internet, can smart lab run completely offline without internet, when is internet actually required, do cameras door and assistant work without internet, offline operation on local lab wifi, internet dependency for installation and updates only, does portal break if campus internet drops, working without internet access, can the lab run completely offline, is an internet connection required, what if the university internet is down, does it still work with no internet, for what do you need the internet at all, offline operation of the system
**A:** It works without the internet: the door, sensors, cameras, portal and assistants use the laboratory's own network. The internet is needed only for the first installation and for updates.
Meta: intent=offline_and_failure_behavior,system_architecture | about=network,portal
Source: `docs/deployment/local-network-and-offline.md`

## Q: What happens if the laboratory network fails?
Also asked: Wi-Fi fails in the lab, no network connection, network down, the Wi-Fi is down can I still get in, the lab wifi is down what happens, what if the switch fails, what still works without the network, network cable pulled out what now, consequences of a network failure, what still works if the lab router dies completely, wifi outage impact on door access, do boards reconnect automatically when lab network returns, offline card plus fingerprint during network outage, portal status during local wifi failure, what happens when laboratory network goes down, lab wifi failure behaviour, the Wi-Fi is dead so can I still get in, what happens when the local network goes down, does a network failure lock people out, effect of a network outage, no network in the lab so what still works
**A:** The door still opens with card and fingerprint. The boards cannot report, so the portal shows them as offline; they reconnect by themselves when the network is back.
Meta: intent=offline_and_failure_behavior | about=network,door
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: What happens in a power cut?
Also asked: what happens if the power goes out, blackout in the lab, electricity fails, power failure, what happens without electricity, the power went out what now, what happens to the door when there is no electricity, do the devices start again after a power cut, is there a battery backup, what if the electricity is off, are data lost in a power cut, what happens to door lock when electricity goes out, does door stay locked or unlock during power outage, is real room exit blocked by prototype door during power cut, fail secure power cut behaviour, boards restarting after blackout, power outage effect on smart lab, the electricity goes off so what happens to the system, does the door unlock when the power is gone, do the devices restart on their own after a blackout, how does the system behave during a blackout, behaviour at a power failure, am I locked in when the power fails
**A:** The door stays locked without power and is ready again about three seconds after the power returns. The boards also start by themselves; until they report, the portal shows them as offline.
More: The door station is a prototype on the bench and not installed at the real entrance, so the way out of the room does not depend on it.
Meta: intent=offline_and_failure_behavior | title=Door tests on the bench | kind=TESTED | date=2026-11-21
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: How are the boards powered?
Also asked: what power supply do you use, where does the electricity for the nodes come from, how do you get 5 volts from 12 volts, which voltage do the boards run on, power supply of the sensor boxes, do the nodes run on batteries
**A:** From one 12-volt supply with 10 amperes. Each box has its own fused branch and a small converter that makes 5 volts out of it.
Meta: title=Power distribution | kind=DOCUMENTED | date=2026-12-30 | intent=system_architecture | about=esp32_boards
Source: `docs/hardware/power-distribution.md`

## Q: How were the boxes of the devices made?
Also asked: who made the housings, are the enclosures 3D printed, which software did you use to design the boxes, what are the cases made with, how did you build the enclosures, did you buy the cases or print them
**A:** They were designed in SolidWorks and 3D-printed. There are four: for the door controller, the environment node and the two bins.
Meta: title=Printed enclosures | kind=DOCUMENTED | date=2026-12-30 | intent=system_architecture | about=esp32_boards
Source: `docs/release/PROJECT_COMPONENT_INVENTORY.md`, `docs/hardware/BILL_OF_MATERIALS.md`
