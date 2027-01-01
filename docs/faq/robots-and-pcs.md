# FAQ: robots, digital twins and lab PCs

Defaults: title=Robot monitoring guide | kind=DOCUMENTED | date=2026-11-30 | intent=robot_monitoring | about=robots

## Q: Which robots does the lab have?
Also asked: robots in the lab, UR5e and FANUC, which robots are there, what robots do we have, what robots do you have, tell me about the robots, is there a UR5e in the lab, is there a FANUC in the lab, which brands of robots are here, how many robots are there, what robot arms are in the robotics lab, names of the two industrial robots, Universal Robots and FANUC models here, which two robots does smart lab watch, list of lab robots, which robots in lab, robot arms in room, what robots we have, what robots do you work with, name the robot brands in the lab, is there a Universal Robots arm here, tell me about the two robots, do you control the robots or only watch them, UR5e and FANUC in this lab
**A:** Two: a Universal Robots UR5e and a FANUC ER-4iA. The portal watches both and moves neither.
Source: `docs/digital-twin/overview.md`

## Q: How many joints do the robots have?
Also asked: number of joints of the UR5e, how many axes does the FANUC have, how many joints does the robot arm have, degrees of freedom of the robots, how many axes does the UR5e have, is it a six axis robot, how many axes or degrees of freedom do the robots have, joint count of UR5e and FANUC, does portal show all six joint angles, number of joints on each robot arm, six joint telemetry display, how many robot joints are tracked, robot degrees of freedom, how many robot joints, six joints on UR5e, robot axes count, are these six axis robots, number of joints of the FANUC, how many degrees of freedom do the arms have, can I see the joint positions in the portal
**A:** Six each. The portal shows the position of every joint while the robot sends data.
Meta: intent=robot_monitoring | about=ur5e,fanuc,robots
Source: `docs/ROBOTS.md`

## Q: What is a cobot?
Also asked: collaborative robot, is the UR5e a cobot, what kind of robot is the UR5e, what does cobot mean, what is a collaborative robot, what is the difference between a robot and a cobot, explain what a collaborative robot is, is UR5e a cobot, should students stand inside UR5e reach while it moves, meaning of cobot in robotics lab, safety rule near a moving cobot, what makes UR5e a cobot, cobot definition and safety, what is cobot, is UR5e safe near people, collaborative robot meaning, explain the word cobot, which of the robots is collaborative, what makes a robot collaborative, is the UR5e safe to stand next to, what does collaborative robot mean
**A:** A collaborative robot: an arm that is built to work close to people. The UR5e is one. In this lab people still keep out of its reach while it moves.
Source: `docs/ROBOT_CONTROL.md`

## Q: What is RTDE?
Also asked: what does RTDE mean, real-time data exchange, UR data interface, what does RTDE stand for, how do you read the UR5e, which interface does the UR5e use, what is the data interface of the UR robot, explain RTDE for Universal Robots, how does smart lab read data from UR5e, does RTDE let portal send commands to UR5e, meaning of RTDE interface, real time data exchange on UR robot, read only RTDE connection, what RTDE does here, what does RTDE stand for in this project, which interface do you use to read the UR5e, how do you get the data out of the UR robot, is RTDE used for control or only for reading, explain the real time data interface
**A:** The data interface of the UR robots. The robot sends its measured joint positions and its state over the network many times a second. The Smart Lab only reads from it.
Source: `docs/digital-twin/overview.md`

## Q: What is OPC UA?
Also asked: what does OPC UA mean, what is OPC UA used for here, OPC UA server, what does OPC UA stand for, why is there OPC UA, what is the OPC UA server for, who uses OPC UA here, what is the OPC UA server in smart lab for, can outside programs control robots through OPC UA, open industrial data standard in portal, read only OPC UA interface, purpose of OPC UA here, how external tools read machine data, OPC UA explanation, do you support an industrial standard like OPC UA, can a SCADA system read data from the Smart Lab, is it possible to send commands over OPC UA, explain OPC UA to me
**A:** An open standard with which industrial programs exchange machine data. The Smart Lab has a small OPC UA server that other programs can read from; it accepts no commands.
Source: `docs/How_To_Run_System.md`

## Q: Can the portal move the robots?
Also asked: robot control, can the portal move the UR5e, home the robot, start the UR5e from the portal, can I control the robot with the assistant, can the assistant stop the robot, can Smart Lab move a robot, can I control the robot from the portal, can I start the robot with the website, is remote control of the robots possible, can the portal stop a robot, does the portal send commands to the robots, does portal control either of the two robots, can I jog or move the UR5e from the website, can the AI helper run a robot program, who is allowed to move or stop the robots, portal control capability over robot arms, is robot teleoperation enabled, moving robots from browser, move robot from portal, control UR5e on website, teleoperate robot, can I steer the UR5e from the website, would the portal be able to start a robot program, how do I move the robot from the portal, can you make the robot wave
**A:** No. The portal and the assistant only watch the robots. Only a trained person moves or stops a robot, at the robot's own control panel.
Meta: intent=robot_monitoring,security_and_permissions
Source: `docs/ROBOT_CONTROL.md`

## Q: Why can the robot not be controlled through the assistant?
Also asked: why is robot control switched off, why does the portal only monitor the robots, why can't the assistant move the robot, why is the robot interface read-only, why is robot monitoring read-only, why can you not move the robot, why do you refuse to start the robot, can the assistant drive the UR5e, why is the assistant not connected to the robot control, would it be dangerous if you moved the robot, why will the assistant not move the robot for me, safety reason robot control is disabled, why only a trained operator at teach pendant moves robots, danger of remote AI robot control, reason chatbot cannot command robot arms, safety boundary on robot control, why assistant refuses robot commands, why cant AI move robot, robot control disabled reason, why assistant refuses robot move, why do you refuse to move the robot, what is the reason that the assistant has no robot control, wouldn't it be nice if you could move the arm, justify the read-only robot connection, what speaks against moving the robot through the chat
**A:** For safety. A robot can hurt people, so only a trained person next to it may move it, at its own control panel. This project only watches the robots, and its control part is switched off.
Meta: intent=robot_monitoring,security_and_permissions
Source: `docs/ROBOT_CONTROL.md`

## Q: How does the digital twin get its data?
Also asked: twin telemetry, how is the UR5e monitored, how is the robot position read, RTDE, OPC UA, how does robot monitoring work, how does UR5e telemetry work, how does the collector of the UR5e work, how does the robot reader work, how does the UR5e send its data, how does the FANUC send its data, where do the robot values come from, where does the 3D robot get its position, how is the data of the robot read, how often is the twin updated, what feeds the digital twin, how does the 3D robot model update in real time, how fast is UR5e polled and sent to portal, 50 Hz read and 5 Hz forward for UR5e, role of the collector program on laptop, how real robot angles reach the web 3D twin, data path to robot digital twin, updating the 3D robot view, how 3D twin updates, UR5e 50 Hz collector, robot data to digital twin, where do the joint values of the twin come from, how is the 3D model kept in sync with the robot, what program feeds the digital twin, does the twin send anything back to the robot, data source of the digital twin
**A:** A small program on the laptop, the collector, reads the joint positions and the state from the robot's own controller and sends them to the portal, which moves the 3D copy. It only reads; nothing is sent to the robot.
More: The UR5e is read over its data interface (RTDE) 50 times per second and sent on five times per second. | The FANUC is read from its controller's web page about four times per second.
Source: `docs/digital-twin/overview.md`

## Q: How is the FANUC monitored?
Also asked: FANUC telemetry, FANUC data, how does the FANUC twin work, how do you read the FANUC, how does the portal get the values of the FANUC, where does the FANUC data come from, is the FANUC connected to the portal, how does laptop read joint angles from FANUC, polling frequency of FANUC controller web page, does FANUC monitor send any commands back, 4 times per second FANUC reading, method for watching FANUC ER 4iA, how FANUC telemetry is collected, reading FANUC robot state, how do you read the FANUC without special software, what is the source of the FANUC joint data, how often is the FANUC polled, is the FANUC connection read only, reading the FANUC controller
**A:** The laptop reads the joint positions from the controller's own web page about four times per second. It only reads and cannot move the robot.
Meta: about=robots,fanuc
Source: `docs/digital-twin/overview.md`

## Q: What is a digital twin?
Also asked: 3D copy of the robot, twin explained, what does the twin show, what is the 3D robot on the page, explain digital twin, what is a twin of a robot, what is the digital twin good for, why do you have a virtual robot, explain digital twin in plain English, what is the 3D robot arm on the portal page, why have a 3D virtual copy of the robot, beginner definition of robot digital twin, how 3D twin follows real robot joints, purpose of the 3D model in portal, what digital twin means, what is robot twin, 3D arm in portal, explain digital twin to a layman, what do I see in the 3D robot view, is the twin a simulation or the real movement, what is the benefit of a digital twin, definition of digital twin
**A:** A 3D copy of the robot in the portal. It follows the measured joint positions of the real robot, so you can see from anywhere what the robot is doing.
Source: `docs/digital-twin/overview.md`

## Q: What does the robot view show without fresh data?
Also asked: stale robot data, telemetry stale, robot data is old, what does stale mean for the robot, twin without connection, what happens when the robot connection is lost, robot disconnected from the network, what does the 3D robot show when the robot is off, is the twin frozen when the robot is offline, what happens to the twin without data, does the robot view show old positions, what happens to 3D robot view when data stops arriving, 3 second stale and 30 second offline robot rule, why does stale robot not look like it stopped moving, meaning of stale on robot page, offline indicator on robot twin, how portal shows lost robot telemetry, missing robot data display, robot says stale, stale vs offline robot, 3 seconds stale robot, robot no fresh data, the robot page says stale, what is shown when the robot stops sending, after how many seconds is a robot offline, does the 3D robot freeze when the data stops, why is the twin marked as stale, meaning of stale robot data
**A:** It says that the data is stale. After 3 seconds without new data the robot is marked as stale, after 30 seconds as offline. It is never shown as standing still.
Meta: intent=robot_monitoring,offline_and_failure_behavior | kind=CURRENT_CODE
Source: `backend/app/api/routes/robots.py`

## Q: What does "running" mean for a robot?
Also asked: robot state running or idle, idle robot, robot states, meaning of the robot status, when is a robot running, the robot is shown as running what does that mean, does running mean that the robot moves, what are the states of a robot, what does idle mean for a robot, difference between running and idle on a robot, how does portal decide a robot is running, measured joint velocity vs robot program state, when does robot status say idle, meaning of running state on twin, robot running vs idle explained, robot running vs idle, what running means robot, joint motion status, the robot is shown as idle so what does that mean, when does the status change from idle to running, does running mean that a program is active, difference between idle and running, robot status words explained
**A:** Running means that at least one joint is moving. Idle means that the robot is connected but stands still. Both come from the measured joint speeds, not from the program on the robot.
Meta: kind=DOCUMENTED
Source: `docs/ROBOTS.md`

## Q: How is robot movement recorded?
Also asked: robot event history, are the robot movements logged, movement started and stopped, robot log, is it saved when the robot moves, can I see when the robot was used, where are the robot movements stored, does the lab keep a history of the robots, how are robot motion start and stop events logged, does system compare robot motion with camera video, recording when a robot begins and finishes moving, joint angle event logging by collector, motion history for robots, how portal saves robot activity events, logging robot movements, are the movements of the robots logged, how do you notice that a robot has started to move, is there a history of robot motion, what gets stored when the arm moves, logging of robot activity
**A:** The reader program notices from the joint positions when a movement starts and stops and stores both as events, with the time and the joints. The camera view is compared with it.
Source: `docs/ROBOTS.md`

## Q: Why must the robot's own emergency stop stay in charge?
Also asked: emergency stop in the portal, software stop for the robot, why no stop button in the portal, robot emergency stop, why can the portal not replace the emergency stop, can I stop the robot with the portal in an emergency, is the red button still needed, why is the emergency stop on the robot so important, why is there no emergency stop button for robots in portal, why hardwired e stop beats a web button, network delay risk for software robot stop, reason physical where to hit robot e stop stays primary, why portal cannot replace real e stop, safety of physical emergency stop, hardwired e stop rationale, why is there no stop button for the robot in the portal, would a software emergency stop be good enough, why do you leave the emergency stop to the robot maker, safety argument for the hardware emergency stop, why not stop the robot over the network
**A:** Because it is wired into the robot's own controller and works without a network or a program. A button in the portal could be late or fail, so it would be no real protection.
Meta: intent=robot_monitoring,security_and_permissions
Source: `docs/ROBOT_CONTROL.md`

## Q: Where is the emergency stop of the robots?
Also asked: where is the emergency stop, emergency stop button, where is the red button, how do I stop the robot in an emergency, stop button of the robot, how do I stop the UR5e quickly, where do I press to stop the FANUC, location of the emergency stop, where do I hit emergency stop for UR5e or FANUC, location of the red stop button on robots, can I stop a robot from the portal screen, how to stop a moving robot in emergency, finding the robot e stop switch, red button on robot teach pendant, where to hit robot e stop location, where to hit robot e stop, red stop button location, stop moving robot fast, where is robot e stop, the robot is about to hit something so where is the stop button, where do I press to stop the UR5e, can you stop the robot for me, red button of the robot, emergency stop location
**A:** It is the red button on the robot's own control panel. The portal only watches the robots and cannot stop them.
Meta: intent=robot_monitoring,security_and_permissions
Source: `docs/ROBOT_CONTROL.md`

## Q: What is the difference between data age and display delay?
Also asked: what does data age mean, delay of the twin on the screen, latency of the digital twin, what is the display delay, why is the twin a bit late, how is the delay of the twin measured, data age versus latency, what is data age versus screen display delay on robots, was end to end 3D visual lag measured, meaning of data age shown for robot telemetry, difference between timestamp age and render latency, unmeasured 3D display latency, comparing data age and visual delay, robot latency definitions, what does data age mean on the robot page, is data age the same as latency, how late is the picture of the twin compared with the robot, explain data age and display delay, was the display delay measured
**A:** Data age says how old the last robot value in the portal is. The display delay is the time until you see it on the screen; that delay has not been measured.
Meta: intent=robot_monitoring,test_result_or_metric
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: The digital twin does not move, what should I check?
Also asked: twin is frozen, robot copy does not follow the robot, no robot data in the portal, the 3D robot is frozen, the twin stands still, the twin does not follow the robot, why does the robot on the screen not move, the digital twin is stuck, 3D robot is frozen what do I check, troubleshooting stuck digital twin, checklist when robot twin is stale or offline, three things to verify if 3D arm will not move, digital twin not following real robot, why is robot model not moving, fixing frozen robot view, 3D robot not moving, digital twin stuck, frozen robot twin, twin doesnt follow real robt, robot moves but the twin stands still, why does the twin not follow the robot, twin is stuck so what can I check, the digital twin shows old positions, troubleshooting the robot twin
**A:** 1. Is the real robot switched on and moving? 2. Is its network cable plugged in? 3. Is the robot reader running on the laptop? If the page says "stale" or "offline", no new data arrives.
Meta: intent=project_how_to_or_procedure,robot_monitoring
Source: `docs/SMART_LAB_TROUBLESHOOTING.md`

## Q: What does "simulation" mean on a robot?
Also asked: UR5E_SIM, simulated robot, preview mode, is this the real robot, what is the UR5e simulation, where is the simulated UR5e, what is the simulated FANUC, why are there two UR5e in the list, the portal says simulation at the robot, is the robot real or simulated, what is a simulated robot, why does it say simulation, why does a robot say simulation next to its name, is a simulated robot physically in the lab, do simulated robots trigger real alerts, meaning of simulation tag on robot page, test robot without physical hardware, fake test robot versus real UR5e, simulated robot explanation, there is a robot labelled simulation so is it real, why is one robot marked as simulated, what is the simulated robot for, is the simulation robot somewhere in the room, simulation label on a robot
**A:** It is a simulated robot for tests without the real one, so it stands nowhere in the lab. It is labelled as a simulation and raises no alerts.
Source: `backend/app/services/devices.py`

## Q: What is the FANUC controller model?
Also asked: FANUC controller type, which FANUC robot is it, FANUC model, which controller does the FANUC have, type of the FANUC controller, what is R-30iB, model of the FANUC robot, exact controller model of the FANUC robot, which 3D mesh is used for FANUC digital twin, FANUC ER 4iA and R 30iB Mate Plus, why does FANUC twin look like LR Mate 200iD, hardware controller name for FANUC, FANUC model and 3D geometry note, controller details for FANUC, is it an R-30iB, exact type of the FANUC robot, does the 3D model match the FANUC exactly, FANUC model and controller
**A:** The robot is a FANUC ER-4iA with an R-30iB Mate Plus controller. Its 3D copy in the portal uses a similar arm, the LR Mate 200iD.
Meta: about=robots,fanuc
Source: `docs/FANUC_LIVE_TWIN.md`

## Q: What is the home position of the UR5e?
Also asked: UR5e home pose, home joint angles, what are the home angles of the UR5e, where does the UR5e rest, joint values of the home position, joint angles of UR5e home pose, saved UR5e home coordinates from 17 October, base shoulder elbow wrist angles of UR5e, where were UR5e home angles read from, default home position of UR5e, UR5e six joint home values, home pose degrees for UR5e, in which pose does the UR5e rest, joint angles for the home pose, where does the UR5e go when it is at home, UR5e home joints
**A:** Base −15°, shoulder −126°, elbow 117°, wrist 1 −80°, wrist 2 91° and wrist 3 95°. It was read from the robot's own panel on 17 October 2026.
Meta: about=robots,ur5e | date=2026-10-17
Source: `docs/ROBOT_CONTROL.md`

## Q: What IP addresses do the robots use?
Also asked: UR5e IP, FANUC IP, robot controller address, network address of the robot, what is the address of the robot in the network, which IP has the UR5e, network address of the FANUC, how do I connect to the robot, how do I find the IP address of UR5e or FANUC, do robots use static addresses on lab network, where staff look up robot network addresses, finding fixed IPs of the robots, Devices page for robot addresses, robot IP address location, checking robot IPs, what network address does the UR5e have, is the robot address fixed or from DHCP, where do I look up the address of the FANUC, IP of the robots, network settings of the robots
**A:** Both have fixed addresses in the laboratory network. Staff find them on the Devices page of the portal.
Meta: intent=robot_monitoring,security_and_permissions
Source: `docs/FANUC_LIVE_TWIN.md`

## Q: How do I use the robots safely?
Also asked: can I program the robot, may I use the robot, who may operate the robot, may I touch the robot, robot safety, how to use the UR5e, how to use the FANUC, who is allowed to use the robot, who can use the robots, is it safe to touch the robot, do I need training for the robot, precautions with the robot arms, what must I be careful about near the robots, are the robots dangerous, how do I turn on the robot, how do I switch the robot on or off, how is the robot moved at the pendant, how do I move the robot with the teach pendant, who moves the robot, what do I have to watch out for with the robots, safety rules for the robots, may I use the robot alone, how do I behave next to a robot, is it dangerous to stand near the robot, rules for working with the UR5e, basic safety rules for working with lab robots, who may operate UR5e or FANUC, safe distance while robot arm moves, student safety guide for robots, rules before running a robot, safe operation of robot arms, robot safety rules, working safely near UR5e, who can operate robots, what safety rules apply near the robots, how close can I stand to the UR5e, who may operate the FANUC, robot safety for students
**A:** Only trained people may operate them, with the robot's own control panel. Keep out of the robot's reach while it moves; the red emergency stop button is on the panel.
Meta: intent=project_how_to_or_procedure
Source: `docs/ROBOT_CONTROL.md`

Defaults: title=Lab PC guide | kind=DOCUMENTED | date=2026-11-30 | intent=system_architecture | about=lab_pcs

## Q: What does the PC program report?
Also asked: PC agent, what does the PC agent do, what is monitored on the lab computers, which data does a PC send, what does the portal know about the PCs, which data does the PC program send, does the PC program spy on me, what is the agent on the lab PCs, what does the program on the computers do, what info does the lab PC agent send to portal, does PC agent log keystrokes or browser history, 30 second PC telemetry metrics, can PC agent read my personal files, privacy of monitoring software on lab computers, what data PC program collects, lab computer agent privacy, does PC spy on me, PC agent keylogger, what lab PC sends, privacy of lab computers, what does the program on the lab PC send, are you spying on my PC, does the PC agent see my files, is my typing recorded on the lab computers, which data does the PC agent collect, monitoring of the lab computers
**A:** Every 30 seconds it sends how busy the processor, memory, disk and network are, whether somebody is signed in and which program is in front. It never collects what you type, your files or your browser history.
Source: `tools/pc_agent/README.md`

## Q: Can the portal turn on a PC?
Also asked: how do I turn on a PC, start a lab computer, switch on the computer, wake up a PC from the portal, can you start a computer from the portal, how do I switch on a lab PC remotely, is wake on LAN possible, can the PCs be started from far away, can I boot a powered off lab PC from the website, who can restart or shut down a running lab PC, why portal cannot wake an off computer, turning on lab computers remotely, remote power on vs remote shutdown for PCs, starting an off PC in lab, wake on lan availability for PCs, turn on PC remotely, boot off computer from portal, wake lab PC, can you start computer 5 for me, is it possible to switch the PCs on remotely, the PC is off so can the portal wake it, remote power on for the PCs, can you shut down a lab PC from the portal
**A:** No, use the power button of the PC. The portal can only restart or shut down a PC that is already running, and only an administrator may do that.
Meta: kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/api/routes/equipment.py`

## Q: What can the portal do with the lab PCs?
Also asked: PC agent features, screen wall, message all PCs, can staff lock a PC, shut down the PCs from the portal, what can staff do with the computers, can a PC be locked from the portal, can the portal shut down a PC, can I send a message to a PC, remote functions for the lab PCs, list of remote actions staff can run on lab PCs, which PC controls need admin role, 60 second warning before remote PC restart, can staff send popup messages or lock a computer, difference between staff and admin PC controls, all portal features for lab computers, remote management of lab PCs, what staff do to PCs, remote PC actions, lock message restart PC, how can staff control the lab computers, is it possible to lock a PC from the portal, can I send a message to a lab PC, what are the remote functions for the PCs, can an administrator reboot the PCs from the portal
**A:** Staff can see which PCs are free, send a message, open an approved program, lock a PC, share a screen and start the exam mode. Administrators can also restart or shut down a PC; a warning is shown for 60 seconds first. Every action is recorded.
Meta: intent=system_architecture,security_and_permissions
Source: `tools/pc_agent/README.md`

## Q: Which programs are on the lab PCs?
Also asked: can I use MATLAB on the lab PCs, software on the lab computers, is Proteus installed, which software is installed, programs on the PCs, which software is installed on the PCs, is MATLAB on the lab PCs, is SolidWorks installed, can I program the robots on the lab PCs, what can I use on the computers, which apps can staff launch remotely on lab PCs, does portal list every installed program on a computer, Proteus MATLAB Arduino IDE VS Code remote launch, approved software list for lab computers, opening apps on student PCs from portal, supported programs for remote open, software launchable on lab PCs, apps on lab PCs, launch MATLAB or Proteus, programs staff can open, is MATLAB on the lab computers, do the PCs have Proteus, which software can I use on the lab computers, can I program an Arduino on the lab PCs, is VS Code available here, installed software on the PCs
**A:** The portal does not record what is installed. Staff can open Proteus, MATLAB, the Arduino IDE, VS Code, a browser or Notepad on a PC from the portal, if the program is installed there.
Meta: kind=CURRENT_CODE
Source: `backend/app/api/routes/equipment.py`

## Q: How long is a command to a PC valid?
Also asked: PC command expires, what if the PC is off when a command is sent, command to an offline PC, how long does a PC command wait, what happens to a command when the PC is off, does an old command still run later, when does a command to a PC expire, how long before a pending PC command times out, 60 second expiry for lab computer commands, what happens if an offline PC comes back after a minute, command validity window on PCs, why old shutdown commands do not run later, PC command timeout, expiration of remote PC orders, PC command expired, 60 second PC timeout, old PC command, I sent a command to a PC and nothing happened so does it still come later, when does a PC command expire, do old PC commands run after a restart, how long does a remote command wait, lifetime of a PC command
**A:** 60 seconds. If the PC does not take it in that time, it expires and is not carried out later.
Meta: kind=DOCUMENTED | intent=offline_and_failure_behavior,system_architecture
Source: `tools/pc_agent/README.md`

## Q: Can staff see the screen of my PC?
Also asked: screen sharing, can somebody watch my screen, are screens recorded, does the staff see what I do on the PC, is my PC screen private, can the teacher see my screen, am I told when my screen is watched, can teachers watch my lab PC screen secretly, will I see a warning when staff view my screen, are viewed PC screens recorded or saved, screen monitoring notice on student computer, privacy when staff check lab PC display, does portal save screenshots of my PC, staff viewing student PC screen, teachers watching my screen, notice when staff view PC, is my PC screen saved, is somebody watching my screen, can the supervisor look at my desktop, how do I notice that my screen is being viewed, are screenshots of my PC saved, screen viewing by staff
**A:** Yes, but only while a notice is shown on your screen. The picture is not stored.
Meta: intent=security_and_permissions
Source: `tools/pc_agent/README.md`

## Q: What is the exam mode?
Also asked: exam mode on the lab PCs, prohibited programs, what happens to my programs in an exam, why did the PC close my program, what does exam mode do, why was my program closed, which programs are allowed in an exam, can I use the internet in the exam mode, what happens to the PC in an exam, is my work lost in the exam mode, how does exam mode work on lab computers, what happens if a student opens another app during exam mode, can exam mode stop every single keyboard shortcut, does an invigilator still need to watch exam mode, how staff turn exam mode back to normal, explanation of lab PC exam lock, exam mode behaviour and limits, what is exam mode, PC locked to exam page, exam mode closes apps, exam mode shortcuts, what happens on my PC during an exam, explain exam mode to a student, does exam mode block other programs, can students cheat in exam mode, what if I open another program during the exam, purpose of the exam mode
**A:** Staff switch it on for an exam. The lab PC then closes the other programs and shows only the exam page in full screen. Anything else that is opened is closed again and reported to the staff. When staff set the PC back to Normal, the exam page closes.
More: It cannot block every keyboard shortcut, so somebody still has to watch the exam.
Meta: intent=security_and_permissions | kind=CURRENT_CODE | date=2026-12-30
Source: `tools/pc_agent/exam_lockdown.py`, `backend/app/api/routes/equipment.py`

## Q: What does the relay on the engineer's PC do?
Also asked: why is a relay needed, relay program, how do the lab PCs reach the portal, does the relay connect the two networks completely, which services can be reached through the relay, what passes through the relay, what happens when the relay PC stops, the engineer's PC is off, relay stops, relay fails, why do the PCs need a relay, what is the relay program, what is the engineer's PC for, what connects the PCs with the portal, why do we need a relay program on the engineers PC, what happens if the engineer PC relay stops, connecting two separate networks for lab PCs, 90 second offline alert when relay dies, purpose of Hemaly engineer PC relay, how lab computers reach the portal across subnets, PC network relay explained, what is engineer PC relay, Hemaly PC relay, why PCs go offline together, why is there a relay program on the engineer's computer, how do the lab PCs reach the portal from another network, what if the engineer's PC is switched off, what does the network relay forward, connection between the two networks
**A:** The lab PCs and the portal are in two different networks. The relay passes only the portal's own connections from one to the other, nothing else. If it stops, those PCs are shown as offline after 90 seconds.
Meta: intent=system_architecture,offline_and_failure_behavior | about=relay,lab_pcs
Source: `tools/relay/relay.py`

Defaults: title=Lab PC guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=lab_pcs

## Q: How do I share my screen with the students?
Also asked: broadcast my screen, show my screen to everybody, start screen sharing, present to the students, how do I present something on all PCs, show my desktop to the class, start a presentation on the lab PCs, how do I stop sharing my screen, can I share only one window, send my screen to selected PCs, steps for a teacher to broadcast their screen to lab PCs, where do students watch a shared screen in portal, Go live and Share from master PC buttons, why choosing a window needs HTTPS address, how staff share screen with whole room, broadcasting instructor display to workstations, screen sharing guide for staff, share teacher screen, broadcast screen to lab PCs, Go live screen share, Shared screen page, how do I show my screen to everyone, I want to present my screen on all lab PCs, how can the teacher broadcast a screen, where do I press Go live, screen sharing for a lecture, project my window onto the student PCs
**A:** Open Equipment & devices, then PCs & screens. Press "Choose screen or window", check the preview and press "Go live"; or press "Share from master PC". The lab PCs show it, and signed-in students can also watch it on the page Shared screen. "Stop sharing" ends it.
More: Choosing a window works only when the portal is open over its secure address (https).
Source: `frontend/src/components/ScreenShare.tsx`, `tools/pc_agent/README.md`

## Q: Can a student share a screen with the room?
Also asked: student screen share, share my lab PC screen, ask to present from a lab computer, can I show my screen to the others, can a student present, how do I ask to share my screen, who allows a student to share the screen, may students share their screen, how can a student present their screen to the class, Ask to share my screen button on Shared screen page, must staff approve a student screen share, who can stop a student screen share, choosing between sharing with everyone or staff only, student screen sharing workflow, presenting from a lab PC, student share screen, Ask to share my screen, present from lab PC, can I as a student show my work to the class, who has to accept my screen share, can only the staff see my screen when I share, student screen sharing, stop sharing my screen
**A:** Yes, when a member of the staff accepts it. Open the page Shared screen on a lab PC and press "Ask to share my screen". The staff choose whether everybody or only they see it. You and the staff can stop it at any time.
Meta: intent=project_how_to_or_procedure,security_and_permissions
Source: `frontend/src/pages/Share.tsx`, `frontend/src/components/ScreenShare.tsx`, `backend/app/api/routes/equipment.py`

## Q: How do I start the exam mode?
Also asked: enable exam mode, switch the lab PCs to exam mode, turn off exam mode, how do I end the exam mode, put a PC into exam mode, how do I set all PCs to exam mode, prepare the computers for an exam, end the exam mode, where is the button for the exam mode, switch the PCs back to normal, how do I give the address of the exam page, steps for staff to put lab PCs into exam mode, Exam all button on PCs and screens page, what opens if exam URL is left blank, why students must save files before exam mode starts, turning off exam mode after the test, how to activate exam lock on workstations, starting exam mode guide, start exam mode steps, Exam all button, how can I put all PCs into exam mode, steps to begin an exam on the lab PCs, where do I type the address of the exam, prepare the PCs for an exam, set a single PC to exam
**A:** Open Equipment & devices, then PCs & screens. Set one PC to Exam, or press "Exam all", and enter the address of the exam page. Everybody must save their work first, because the PCs close the other programs. Set the PCs back to Normal after the exam.
More: If you leave the address empty, the PCs open the portal.
Meta: role=staff
Source: `frontend/src/components/NetworkedEquipment.tsx`, `tools/pc_agent/exam_lockdown.py`

## Q: What do I do when a lab PC is off?
Also asked: the PC in front of me is off, the computer does not start, my PC is switched off, a PC shows offline, PC agent offline, PC not showing up in the portal, my computer in the lab is dead, the computer is dead, the lab PC does not turn on, the PC is black, how do I turn on the PC, my PC shows no picture, the portal says the PC is offline but it is on, a workstation is not working, lab computer will not turn on what should I do, PC is running but portal says offline why, waiting 30 seconds after Windows login for PC agent, what staff check when every single lab PC goes offline, troubleshooting dead or offline lab computer, when to file a Report an issue for a PC, fixing offline lab PC, lab PC wont start, PC on but shows offline, all lab PCs offline, computer doesnt turn on, the computer does not switch on, lab PC is dead so what do I do, PC 4 is shown as offline although it runs, all lab PCs are offline at once, the screen of my lab PC stays black and it is off, PC will not start
**A:** Press the power button of the PC; the portal cannot switch one on. If it does not start, use another PC and report it with "Report an issue".
More: A PC that runs but is shown as offline: sign in to Windows and wait half a minute, because the portal's program on the PC starts with the sign-in. If all lab PCs are offline, the staff check the engineer's PC that connects them.
Meta: kind=DOCUMENTED
Source: `tools/pc_agent/README.md`, `docs/MAINTENANCE.md`, `docs/deployment/local-network-and-offline.md`, `docs/SMART_LAB_TROUBLESHOOTING.md`

Defaults: title=Robot monitoring guide | kind=DOCUMENTED | date=2026-12-30 | intent=robot_monitoring | about=robots,fanuc

## Q: Why does the FANUC twin still need a pose check?
Also asked: FANUC J2 J3 coupling, FANUC pose check, is the FANUC 3D model verified, is the FANUC twin exact, is the FANUC twin verified, can I trust the 3D view of the FANUC, does the FANUC twin show the right position, what is not checked at the FANUC, why is the FANUC twin not finished, why is the FANUC 3D pose still unverified, 58 minute FANUC test on 24 November, joints 2 and 3 coupling check still open on FANUC, why FANUC uses another models 3D shapes, remaining verification needed on FANUC twin, FANUC digital twin accuracy caveat, unverified FANUC joint coupling, what is still unproven about the FANUC twin, why do you say that the FANUC pose must be checked, are joints two and three of the FANUC validated, open point of the FANUC model
**A:** Its live values were read in the lab for about 58 minutes on 24 November 2026. How joints 2 and 3 depend on each other has not been compared with the robot's own display yet, and the 3D shapes come from a similar FANUC model.
Meta: intent=robot_monitoring,test_result_or_metric
Source: `KNOWN_ISSUES.md`, `docs/FANUC_LIVE_TWIN.md`

## Q: Which gripper does the FANUC have?
Also asked: what tool is on the FANUC robot, who made the gripper of the FANUC, is the gripper electric or pneumatic, end effector of the FANUC, what is mounted at the end of the FANUC arm, type of the robot hand
**A:** An electric parallel gripper from SCHUNK, type EGP 40.
Meta: title=FANUC notes | kind=OWNER_REPORTED | date=2026-12-30 | intent=robot_monitoring | about=robots
Source: `docs/FANUC_LIVE_TWIN.md`

## Q: When does the portal decide that a joint is moving?
Also asked: movement threshold of the robot, how small a movement is still detected, at which speed does a joint count as moving, sensitivity of the motion detection of the robots, what is the limit between standing and moving, how is a tiny joint movement noticed
**A:** When the joint turns faster than 0.02 radians per second (about one degree) or has left the position where it last stood still. It counts as stopped after half a second of standing still.
Meta: title=Robot movement rules | kind=CURRENT_CODE | date=2026-12-30 | intent=robot_monitoring | about=robots
Source: `tools/robot_monitor/robot_state.py`, `docs/ROBOTS.md`

## Q: How does the portal know that a robot is at home?
Also asked: when does the robot count as at home, who sets the home position, how is HOME calibrated, tolerance of the home position, why does the robot show not home, what does near home mean
**A:** An administrator saves the present joint positions as home while the robot stands still. Later the robot counts as at home when every joint is within one degree of them.
Meta: title=Home position of the robots | kind=DOCUMENTED | date=2026-12-30 | intent=robot_monitoring | about=robots
Source: `docs/ROBOTS.md`

## Q: What if the camera sees the robot move but the robot reports nothing?
Also asked: do you compare the robot data with the camera, what happens when camera and robot disagree, does the camera check the robot, the robot data stopped but the arm moves, cross-check between vision and robot, is the robot movement verified by a camera
**A:** The portal raises a warning. It compares the robot's own data with the camera picture of the robot and stores both as evidence.
Meta: title=Robot and camera comparison | kind=DOCUMENTED | date=2026-12-30 | intent=robot_monitoring | about=robots
Source: `docs/ROBOTS.md`

## Q: Is it recorded who moved a robot?
Also asked: who used the UR5e yesterday, do you know which student moved the arm, is a robot movement linked to a person, who was at the robot, can you prove who operated the robot, operator of a robot movement, who used the robot
**A:** No, it never claims that. With a movement it stores whether a booking was running and who was inside by the door records. That is only a hint.
Meta: title=Robot events | kind=DOCUMENTED | date=2026-12-30 | intent=robot_monitoring | about=robots | role=staff
Source: `docs/ROBOTS.md`

## Q: What happens when a robot runs without a booking?
Also asked: is there an alarm if somebody uses a robot secretly, robot moves although nobody booked, unauthorised use of a robot, does the system report robot use at night, robot used with no reservation, who is told when a robot moves without permission
**A:** The staff are told. A movement without a booking is stored as a warning, and as critical when nobody entered at the door either. The robot itself is not stopped.
Meta: title=Robot events | kind=DOCUMENTED | date=2026-12-30 | intent=robot_monitoring | about=robots | role=staff
Source: `docs/ROBOTS.md`, `docs/automation/workflow-inventory.md`

## Q: Why was ROS not used for the robots?
Also asked: did you consider the Robot Operating System, why no ROS driver, wouldn't ROS be the standard for robots, is ROS part of the project, reason against ROS, why did you read the robot without ROS
**A:** Because the robots are only watched. The UR5e already offers its data directly, and a small reader program is enough. A ROS driver would add another system and would also take control of the robot, which is not wanted here.
Meta: title=Design decisions | kind=DOCUMENTED | date=2026-12-30 | intent=project_history_or_decision | about=robots
Source: `ARCHITECTURE_DECISIONS.md`, `docs/defense/DEFENSE_BRIEF.md`

## Q: Was robot control ever programmed?
Also asked: is there hidden code for moving the robots, did you build robot control and switch it off, could robot control be activated later, what happened to the plan to control the robots, is remote control of the arms prepared, robot control in the source code
**A:** Yes, a part was written and tested without a robot, but it is switched off and was never put into operation. In October 2026 it was decided that the project only watches the robots.
Meta: title=Robot control decision | kind=HISTORICAL | date=2026-12-30 | intent=project_history_or_decision | about=robots
Source: `docs/ROBOT_CONTROL.md`

## Q: Which software draws the 3D robots?
Also asked: what is the 3D view made with, is the twin built in Unity, which graphics library shows the twin, does the 3D view need a plugin, technology behind the 3D robot, how is the robot rendered in the browser
**A:** The 3D view runs in the browser with the open library three.js. No extra program is needed.
Meta: title=Digital twin | kind=CURRENT_CODE | date=2026-12-30 | intent=system_architecture | about=robots
Source: `docs/digital-twin/models-and-assets.md`

## Q: How does an order from the portal reach a lab PC?
Also asked: does the portal connect to the PCs, how fast does a lab PC react to a command, is a port open on the lab computers, who starts the connection between PC and portal, push or pull for the PC commands, reaction time of the PC program
**A:** The small program on the PC asks the portal for new orders about once a second. The portal never connects to the PC by itself.
Meta: title=PC program | kind=CURRENT_CODE | date=2026-12-30 | intent=system_architecture | about=lab_pcs | role=staff
Source: `tools/pc_agent/pc_agent.py`
