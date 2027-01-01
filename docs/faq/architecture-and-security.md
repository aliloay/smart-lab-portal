# FAQ: how the system is built, data protection and limits

Defaults: title=Laboratory architecture | kind=DOCUMENTED | date=2026-11-30 | intent=system_architecture | about=portal

## Q: What is the Smart Lab project?
Also asked: what does this project do, explain the smart lab, purpose of the project, what is this system for, thesis project in short, what is this app for, what is the portal for, what is this website, what is this portal, explain the project in short, tell me about this smart lab, what is this portal about, what does the smart lab do, give me an introduction to the project, smart lab overview, explain smart lab simply, what is this whole website about, new student what is smart lab, what does this platform connect, is smart lab a finished product or prototype, brief intro to this lab system, could you briefly introduce the project to the committee, I am just visiting so what is this whole thing about, I was wondering if you could tell me what this Smart Lab actually is, give me the elevator pitch of the Smart Lab, describe the system in two sentences please, what am I looking at here, so what exactly did they build in this lab, what the Smart Lab is and which laboratory systems it connects
**A:** It connects the door, sensors, parts bins, cameras, robots and PCs of a laboratory to one local portal. Staff see the state of the lab, and students book it and get in with two checks at the door. It is a prototype made for a bachelor thesis.
Source: `README.md`

## Q: What problem does the Smart Lab solve?
Also asked: why did you build this, why was the Smart Lab built, what is the benefit of the Smart Lab, what is the purpose of the project, what is the Smart Lab good for, motivation of the project, why was the project started, which problems existed before the smart lab, why does a lab need this, what was wrong with the lab before, what is the use of a smart lab, why did you build it, why did they build smart lab, why not keep door and cameras separate, what issue does this portal fix, why combine lab tools in one site, what is annoying about normal labs that this solves, reason for putting everything together, problem behind this project, what gap does this thesis address, which problem motivated the work, I was wondering why anybody would need a system like this, what was wrong with labs before this system, motivation behind the project, why bother connecting all these things, what is the use of putting door and cameras and stock in one system, which problem the Smart Lab is designed to solve
**A:** Doors, cameras, sensors, stock and computers are usually separate systems. A door log says who came in, but not what happened afterwards. The Smart Lab brings them together in one local portal and connects their records, so the staff do not have to do that by hand.
Source: `README.md`

## Q: What can the portal do that a booking website cannot?
Also asked: difference between the portal and a booking website, what makes the Smart Lab special, what is special about the portal, why not just a booking website, advantage over a normal booking system, what is the difference to a normal booking page, why not just use a booking website, what does it do besides bookings, what makes the portal more than a calendar, why not use google calendar, how is this better than a normal room booking site, why not just use google calendar to book, difference between this site and a plain scheduler, extra features beyond reserving a room, does this portal link to physical lab gear, why call it smart instead of just booking, what makes portal more than a timetable, how is this different from an ordinary room reservation page, why not simply use an online booking form, what do I get here that a calendar website does not give me, isn't this just another booking system, what makes the portal more than a reservation tool, tell me what this portal adds on top of plain booking, what the connected portal offers beyond a normal booking website
**A:** It is connected to the real laboratory. Your booking opens the door together with your finger or face, and the portal shows the room values, stock, robots, PCs and cameras as they are now. It also warns the staff when something needs a look.
Source: `README.md`

## Q: Who made the Smart Lab?
Also asked: whose project is this, author of the project, which university, bachelor thesis of, who built this, who developed this, who programmed the portal, who created the smart lab, who is the developer, who is the author of the project, who created the system, who built this system, whose bachelor project is this, which student created smart lab, author of smart lab, who wrote this portal at GIU, creator name please, who designed this whole thing, whose thesis is this, who is the developer behind the portal, which student built all of this, can you tell me who is the author of the project, who programmed and assembled the system, at which university was this made, who created the Smart Lab project
**A:** It is the bachelor thesis project of Ali Loay at the German International University (GIU) in Cairo.
Meta: intent=project_history_or_decision
Source: `README.md`

## Q: Who supervised the project?
Also asked: who is the supervisor, supervisors of the thesis, which professor supervised it, name of the supervisor, who guided the project, which doctor supervised this, who is the professor of the project, who was responsible at the university, who was the thesis advisor, names of the project supervisors, where can I see who supervised this, which professor guided this work, who oversaw the thesis, supervising doctor name, where are supervisors listed, who was the advisor of this thesis, which professor guided the work, name of the supervisor please, under whose supervision was the thesis written, who are the academic supervisors, who provided academic supervision for the project
**A:** The supervisors are named on the title page of the thesis.
Meta: intent=project_history_or_decision
Source: `README.md`

## Q: How much did the project cost?
Also asked: total cost, price of the hardware, budget of the project, how expensive is the smart lab, what did the whole system cost, how much money was spent, what is the price of everything, was it cheap to build, what does it cost to build this, cost of the parts, how much would it cost to copy the lab, total budget of smart lab, how pricey was building this, price tag of the whole project, do we know how much money it cost, is there a full bill of materials price, cost breakdown total, how expensive are all the parts together, what was the total budget, do you have a figure for the overall hardware expense, roughly how expensive was it to build, I was wondering how much money went into all of this, what would it cost to build a second one, price of the whole system, how much the project cost and whether a complete total is available
**A:** The project documents give no total. There is a list of all parts, but most of its prices are still empty.
Meta: intent=project_history_or_decision | title=List of parts | date=2026-12-30
Source: `docs/hardware/BILL_OF_MATERIALS.md`

## Q: Can I open the portal on my phone?
Also asked: use the portal on a mobile device, does the system work on a phone, does it work on a phone, portal on a tablet, is there an app for the phone, open the website on my smartphone, does the portal work on an iPad, does the portal work on a tablet, can I use my mobile, is there an app, mobile version of the portal, open the smart lab on android, does it run on an iPhone, how do I reach the portal from my phone, is there a mobile app to download, does portal work on iphone or android, can I check the lab from my tablet, phone browser access, must I install an app on my phone, using this site on mobile, how to open portal from smartphone, is there an app I have to install on my phone, does the portal run on a tablet, can I use it from my iPhone, I only have my mobile with me so can I still open the portal, does it work on Android, whether I can access the portal from my phone on laboratory Wi-Fi
**A:** Yes, in the browser of a phone or tablet that is in the laboratory Wi-Fi. There is no separate app.
Meta: intent=project_how_to_or_procedure | title=Portal guide
Source: `docs/PORTAL_GUIDE.md`

## Q: How is the whole system built?
Also asked: architecture of the smart lab, explain the architecture, explain the system, how are the parts connected, how do the parts communicate, system overview, main components, how does everything fit together, describe the architecture, which parts does the system consist of, what are the components of the system, how do the parts fit together, overview of the architecture, what is under the hood, overall system architecture, how do all lab pieces talk to the server, explain the big picture setup, where do cameras and boards send their info, how does data flow from hardware to web page, do automations write directly to hardware, simple architecture diagram in words, please walk me through the architecture, what does the overall system design look like, how do the parts of the system fit together technically, explain the architecture for an examiner, what are the main building blocks and how does data flow between them, overall structure of the software and hardware, how the devices and services communicate in the system architecture
**A:** The boards, cameras, robots and PCs report over the laboratory network to one server program on the laptop. It stores everything in one database, and the web portal shows it. Automations and the assistant only read from there.
Source: `docs/ARCHITECTURE.md`

## Q: What runs on the laptop?
Also asked: what is the laptop for, role of the server laptop, which programs run on the server, which programs run on the laptop, what is the laptop used for, which services run on the computer, what does the server do, what is installed on the laptop, which services live on the server laptop, what programs run on the main computer, everything hosted on the laptop, what is running on that one machine, list of laptop services, does the face checker run on the laptop too, which parts depend on the laptop, which services are hosted on the server laptop, what is that laptop over there doing, list the programs that the main computer runs, what software is running on the central machine, which jobs does the lab laptop have, which services are hosted on the laptop
**A:** The portal, the database, the automations, the face check, the camera analysis, the robot readers and the assistant.
Source: `docs/ARCHITECTURE.md`

## Q: What happens when the laptop disconnects?
Also asked: laptop fails, server is down, what if the laptop is off, laptop crash, what stops without the laptop, the portal is not reachable, what if the laptop is switched off, what happens if the laptop crashes, what if the server is down, does everything stop without the laptop, the laptop lost its connection what now, what still works when the computer is off, server laptop crashed what still works, laptop turned off can I enter, what breaks when main computer dies, offline laptop behaviour at the door, how many door logs fit when laptop is down, does QR still work if server laptop is unplugged, what stops working if laptop disconnects, what is the consequence of losing the server, is the laptop a single point of failure for the door, suppose the main computer crashes then what still works, if I shut the laptop down can people still get in, what if the server goes down in the middle of the day, laptop off what happens, what continues to work when the central laptop disconnects
**A:** The portal, QR codes, face check, cameras and reports stop. The door still opens with a card and the fingerprint, and it stays locked for everybody else. The door keeps up to 40 events and sends them when the laptop is back.
Meta: intent=offline_and_failure_behavior | title=Network failure test | kind=TESTED | date=2026-11-21 | about=portal,laptop,door
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: What database does the portal use?
Also asked: what database do you use, which database do you use, portal database, where is the data stored, which database, how many tables does the database have, where are the records saved, which db is behind the portal, is it MySQL or PostgreSQL, where does the portal keep its data, how is the data stored, how big is the database in tables, which database engine is behind this, how many tables are in the database, where are bookings and sensor logs saved, does each device have its own database, name of the sql database, database size in tables, what stores all lab records, where is all the data kept, which database engine is behind the portal, what do you store the records in, is it an SQL database, name and version of the database, which database stores the portal data
**A:** One PostgreSQL 16 database on the laptop, with 43 tables. Bookings, door events, sensor values, stock and alerts are all kept there.
Meta: kind=CURRENT_CONFIG
Source: `docker-compose.yml`, `backend/app/models`

## Q: Why PostgreSQL?
Also asked: why do you use PostgreSQL, why this database, what database do you use and why, which database do you use and why, which database and why, reason for the database, why not MySQL, why not SQLite, why not MongoDB, reason for choosing the database, what is good about PostgreSQL, why use one shared database, reason for choosing postgres over mysql, did the author explain picking postgresql, why put every device log in the same database, advantage of single database here, was postgresql compared with other databases, why one common record, justify the choice of PostgreSQL, why did you not take MySQL or MongoDB, what speaks for Postgres here, I was wondering why you picked this particular database, reason for the database choice, why PostgreSQL was selected and which reason is documented
**A:** The portal keeps its data in one PostgreSQL 16 database. The documents give the reason for one common database: every device writes into the same record, which is simple and works in the lab's own network. Why it is PostgreSQL and not another product is not written down.
Meta: intent=project_history_or_decision,system_architecture
Source: `ARCHITECTURE_DECISIONS.md`

## Q: Which programming languages and tools were used?
Also asked: technologies, tech stack, software used, what is the portal written in, what is the server written in, which programming language is the backend written in, which languages is the code written in, is it written in Python, what framework is the backend, what framework is the frontend, which libraries were used, which tools did you use to build it, what software runs on the ESP32, tech stack of smart lab, what coding language is the backend, what framework makes the web interface, which language runs on the small boards, what runs the containers and automations, tools used to code this portal, programming stack list, which technology stack did you use, what is the backend written in, which framework is the frontend based on, in what language did you program the microcontrollers, what tools and languages are behind this project, tech stack of the project, which programming languages and tools were used to build the system
**A:** The server is written in Python (FastAPI), the web portal in TypeScript (React) and the boards in C++. PostgreSQL stores the data, n8n runs the automations and Docker starts everything.
Source: `README.md`

## Q: Where is the program code of the project?
Also asked: where is the source code, where is the door controller firmware, where is the firmware of the boards, where is the code of the ESP32 boards, where is the ur5e collector code, is the code public, is the project open source, GitHub repository, where can I find the code, where can I download the code, link to the repository, is it on GitHub, where can I see the source code, can I look at the code, github link for smart lab, where can I browse the source code, is the code public online, repo name on github, can I download the firmware code, where is the project repository, source code location, is the source code publicly available, where can I look at the code, do you have a GitHub link for this, I would like to read the program code so where do I find it, is the project open source and where is it hosted, where the project source code is published
**A:** In the project's public GitHub repository, smart-lab-portal by aliloay. It holds the portal, the programs of the boards and the programs of the laptop, under the MIT licence.
Meta: title=Project overview
Source: `README.md`

## Q: Why is there no PLC?
Also asked: why was no PLC used, PLC instead of ESP32, why ESP32 and not a PLC, why did you not use a PLC, would a PLC be better, why no industrial controller, is there a PLC in the lab, PLC versus ESP32, does this lab use a PLC, why skip a programmable logic controller, what happened to the PLC from the proposal, are robots controlled by a PLC here, why small wifi boards instead of a PLC, is there any industrial PLC installed, no PLC explanation, why did you not use a Siemens controller, shouldn't an industrial setup have a PLC, what is the argument against a programmable logic controller here, I was wondering why there is no PLC in the cabinet, did you ever consider a PLC, why the design uses ESP32 boards rather than a PLC
**A:** The project watches the laboratory and does not control machines, so small Wi-Fi boards with sensors are enough. A PLC was only part of an early proposal. The robots keep their own controllers.
Meta: intent=project_history_or_decision
Source: `docs/release/PROJECT_COMPONENT_INVENTORY.md`

## Q: Why is MQTT not used?
Also asked: MQTT or HTTP, why do the boards use HTTP, message broker, why no MQTT, why did you use HTTP instead of MQTT, is there an MQTT broker, would MQTT be better, how come there is no message broker, does smart lab use MQTT, why use plain web requests instead of MQTT, what happened to MQTT from early plans, how do boards send data without MQTT, why no message broker, MQTT vs HTTP here, why did you decide against an MQTT broker, isn't MQTT the standard for IoT devices, do the nodes publish to a message broker, which protocol replaced MQTT in your design, I expected MQTT here so why is it missing, why the boards communicate through web requests instead of MQTT
**A:** The boards send their data directly to the portal with web requests, so no message broker is needed. MQTT was only part of an early proposal.
Meta: intent=project_history_or_decision
Source: `docs/release/PROJECT_COMPONENT_INVENTORY.md`

## Q: Does the portal contain simulated data?
Also asked: are the values real, demo data, simulation mode, invented values, is the data real, are the values made up, is this demo data, are there fake values in the portal, is any of this simulated, can I trust that these numbers are real, are any portal numbers fake, does the site show dummy values when offline, how can I tell if a robot is simulated, are missing readings replaced with fake numbers, real data vs test simulation, do sensors invent numbers when disconnected, simulated values in portal, are any of these numbers fake, how do I know that the values shown are real, do you display demo data anywhere, is what I see on the screen real or just made up, are missing readings filled in with invented values, how the portal distinguishes genuine device readings from simulated data
**A:** Real values come only from the devices. Simulated robots are labelled as a simulation, and a missing value is shown as missing, never replaced by an invented one.
Meta: intent=system_architecture
Source: `docs/ARCHITECTURE.md`

## Q: What are the limits of the system?
Also asked: is the project finished, is it ready for real use, can it be used in a real lab today, what are the weak points of the system, limitations of the project, weaknesses, what can the system not do, what is not finished, what are the disadvantages, what does not work well, what are the shortcomings, where does the system fail, which restrictions does the system have, what should I be careful about with this system, main weaknesses of this prototype, what still does not work properly, honest limitations of smart lab, what are the known drawbacks, what is weak about the current build, known gaps in the system, what are the weaknesses of your work, which limitations do you acknowledge, what does the prototype still not do well, tell me honestly what is not good about this system, where does the system fall short, limitations of the thesis, which limitations the current prototype has
**A:** It is a prototype for one laboratory. Everything depends on one laptop, there is no reader for leaving the lab, camera names can be wrong, the gas sensor is not calibrated with a reference gas, and the door station is not installed at the entrance yet.
Meta: intent=project_history_or_decision,system_architecture | title=Known limits
Source: `docs/ARCHITECTURE.md`, `docs/ACCESS_FLOW.md`, `docs/BRINGUP_LOG.md`, `docs/reports/MEASUREMENTS_2026-11-21.md`, `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: What should be improved next?
Also asked: what would you improve, future work, next steps of the project, what is still missing, ideas for improvement, what comes next, which features are planned, what would you do with more time, how could the system be extended, outlook of the project, what is on the to-do list for the future, future work for smart lab, what needs to be built next, top four upgrades planned, how to make this lab production ready, next steps after the thesis, what would make the system less fragile, remaining engineering work, what is the future work, what would you do with another six months, which improvements do you recommend, what are the next steps for this project, what is still on the to-do list for the system, how could somebody continue this work, which improvements remain for future development
**A:** Four points are open: install the door station at the real entrance, add a reader for leaving the lab, check the gas sensor with a reference gas, and stop depending on a single laptop.
Meta: intent=project_history_or_decision | title=Known limits
Source: `docs/ACCESS_FLOW.md`, `docs/BRINGUP_LOG.md`, `docs/reports/MEASUREMENTS_2026-11-21.md`, `docs/ARCHITECTURE.md`

Defaults: title=Security overview | kind=DOCUMENTED | date=2026-11-30 | intent=security_and_permissions | about=security

## Q: How is the system protected?
Also asked: security of the portal, how do you protect against hackers, can the system be hacked, protection against attacks, how is the data protected, security measures, is the system secure, is my data safe, is the portal safe, how safe is the system, which security measures are there, how safe are the data in the portal, what stops an attacker, how is access to the portal controlled, what did you do for security, how safe is my account on this site, basic security measures of smart lab, how does the portal stop wrong logins, how do boards prove who they are, what keeps the system secure, security overview for students, which security measures are in place, how do you protect the portal against misuse, what is done for the security of the system, is this thing secure at all, how is access to the system secured, explain the security concept, how the system is protected against unauthorised access
**A:** Everybody signs in with an own account and one of three roles. Passwords are stored only as a one-way hash, the browser connection is encrypted, wrong sign-ins are limited and important actions are recorded. Each device proves itself with a key.
Source: `docs/SECURITY.md`

## Q: What are the known security limits?
Also asked: weak points of the security, security weaknesses, open security issues, what is not secure yet, security risks, where could an attacker get in, which risks are left, are there security holes, weak spots in the security, what is missing in the security, weak spots in lab security, known cyber security flaws, do boards encrypt their traffic, can someone still open the plain http site, security limitations staff should know, do all ESP32 boards use separate keys, weaknesses in current security setup, what are the open security weaknesses, where is the system vulnerable, which security gaps are you aware of, what would an attacker inside the network be able to exploit, is traffic from the boards unencrypted, security weaknesses that are known, which security weaknesses are still known
**A:** The boards share one key and send without encryption inside the closed lab network, the unencrypted web address still works next to the encrypted one, and the face check cannot tell a real face from a photo.
Meta: intent=security_and_permissions | title=Known security limits | role=staff | date=2026-12-28
Source: `docs/SECURITY.md`, `docs/ARCHITECTURE.md`, `docs/DOOR_SYSTEM.md`

## Q: Is the connection to the portal encrypted?
Also asked: HTTPS, certificate warning, does the portal use encryption, are the board connections encrypted, is https used, is the traffic encrypted, can somebody in the wifi read my password, is my connection private, does the portal use TLS, is the website secure, does the website use HTTPS, is browser traffic encrypted, are sensor boards sending encrypted messages, ssl certificate on lab network, do phones connect securely to the portal, http vs https for boards and browsers, connection encryption details, do you use HTTPS, can somebody on the Wi-Fi read what I type into the portal, is the traffic between my phone and the portal protected, does the website use TLS, are the browser sessions encrypted, whether communication with the portal is encrypted
**A:** Yes for browsers and phones: they use HTTPS with the laboratory's own certificate. The ESP32 boards use plain requests with a device key inside the closed laboratory network.
Source: `docs/SECURITY.md`

## Q: What personal data is stored?
Also asked: what do you know about me, what does the system know about me, which data about me is stored, privacy, data protection, which data about people do you keep, personal information in the database, which data do you save about me, what information is collected about students, do you store my name and e-mail, what is saved when I use the lab, list the personal data in the system, what info does the portal keep about me, student personal data stored, does postgres hold my face photos, what private details are recorded, privacy data list, which personal information do you collect, what do you know about me in this system, from a data protection view what is recorded about people, I was wondering what information about me ends up in there, what kind of user data is kept, personal data in the system, which kinds of personal information the system stores
**A:** Name, e-mail address, role, bookings, door entries, loans and reported issues. Fingerprints stay in the sensor at the door, and registered faces stay on the laptop's face service, outside the database.
Source: `docs/ARCHITECTURE.md`

## Q: How long are the data kept?
Also asked: how long do you keep the data, how long are camera pictures kept, how long are event pictures kept, when is my data deleted, data retention, are old records deleted, how long are door entries stored, when are my data deleted, how long do you store my entries, is old data removed, retention time of the records, how long are the logs saved, are the records ever deleted, do old bookings ever get deleted, data retention policy, how many days are door logs kept, are event pictures erased automatically, what gets cleaned up after 30 days, when does the database wipe old records, how long do logs stay saved, what is your retention period, do you ever delete old records, for how long are my door entries stored, is old data removed after some time, when does my data disappear from the system, how long the stored records are retained
**A:** There is no automatic end date: bookings, door entries, sensor values and event pictures are kept. Only handled automation messages are removed after 30 days.
Meta: kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/api/routes/reliability.py`, `backend/app/services/integration.py`

## Q: Are face pictures sent to the internet?
Also asked: is my face stored in the cloud, are my data in the cloud, where are the face photos stored, do face images leave the laptop, face data in the cloud, do my face photos leave the lab, who gets my face picture, is my photo uploaded somewhere, are the faces sent to google, is my face shared with anybody, do my face photos go to any cloud, is face recognition done online, does the laptop upload pictures of students, privacy of face check, are student faces sent outside GIU, cloud upload for face matching, does face verification stay local, do my face photos leave the building, are the pictures of my face uploaded to a cloud, is facial data shared with an outside company, does Google or anybody else get the face photos, please tell me that my face is not sent online, whether face images are transferred outside the laboratory
**A:** No. They stay on the laptop, where the face check also runs.
Source: `docs/ARCHITECTURE.md`

## Q: Can the system be reached from the internet?
Also asked: access from home, remote access, is the portal public, can I open the portal from home, is there remote access, can I use the portal outside the lab, does the portal work from another network, is the portal online on the web, can hackers reach it from outside, remote access over the internet, does the lab website work outside campus, can I book from my house, is smart lab exposed to the web, internet access to portal, reaching the site outside lab wifi, is there remote access from outside the university, is the portal exposed to the public internet, can I check the lab from my home Wi-Fi, does it work when I am not on the lab network, whether the portal can be accessed from the public internet
**A:** No. It is only reachable inside the laboratory's network.
Source: `docs/deployment/local-network-and-offline.md`

## Q: Who may change settings and accounts?
Also asked: administrator rights, what may an administrator do, who manages the portal, who can change the settings, who is allowed to delete a user, who has admin rights, who may edit accounts, what can only an administrator do, who can edit user accounts, difference between staff and admin permissions, can lab staff change system settings, who manages daily bookings and stock, admin vs staff powers, who is allowed to create or edit settings, permission split for management, which role has permission to change the configuration, who has the admin rights here, am I allowed to change settings as a staff member, who is in control of accounts and settings, who is authorised to change accounts and system settings
**A:** Settings, roles and new accounts: only administrators. Lab staff can correct the sign-in details of a student and set the student a new password. They manage the daily work: bookings, stock, issues and alerts.
Meta: title=Accounts and roles | about=accounts
Source: `docs/SECURITY.md`, `backend/app/api/routes/admin.py`

Defaults: title=Project overview | kind=DOCUMENTED | date=2026-12-30 | intent=project_history_or_decision,system_architecture | about=portal

## Q: What is the main contribution of this project?
Also asked: what is original about the Smart Lab, why is this thesis new, what makes this project different, thesis contribution, what is new here, what is the novelty of the work, what did you add to the state of the art, which part is your own work, what is the scientific value, why is this work important, what is the result of the thesis in one sentence, what is actually new in this thesis, did you invent new sensors or AI, what makes this project special, core innovation of smart lab, why is this thesis valuable if parts exist already, main engineering achievement, novelty of the project, what is novel about your thesis, what is your own contribution compared with existing products, where is the scientific contribution, all of these parts already exist so what is new here, summarise the contribution in one sentence, what did you actually add, what the main contribution of the Smart Lab project is
**A:** The integration. Door access, cameras, robot views, lab PCs, part bins, room sensors, automations and a local assistant work in one local system with one common record. The single parts are known technology.
Source: `docs/defense/DEFENSE_BRIEF.md`, `README.md`

## Q: Why does the Smart Lab run locally and not in the cloud?
Also asked: why local-first, why not use the cloud, why no cloud AI, advantage of running locally, why is everything on one laptop and not on a server on the internet, why not AWS or Azure, what is the benefit of a local installation, why offline first, is cloud not easier, why keep the data in the lab, why not host smart lab on AWS or cloud, benefits of running everything on premises, why keep the whole lab offline and local, downside of avoiding the cloud, local server vs cloud trade off, why pay zero for assistant queries, reasons for local only setup, why did you not host this on AWS or Azure, what is the advantage of keeping everything on site, why local instead of cloud, defend the decision to run on premises, wouldn't the cloud be easier, reason for a local system, why the Smart Lab operates locally rather than in the cloud
**A:** Door records, pictures and personal data stay in the lab, questions to the assistant cost nothing, and the system works without the internet. The price is that everything depends on one laptop.
Source: `README.md`, `docs/deployment/local-network-and-offline.md`, `docs/AI_ASSISTANT.md`

## Q: What is the Obsidian knowledge base?
Also asked: Obsidian vault, how many notes are in the knowledge base, where do the notes come from, what is in the Obsidian folder, what is Obsidian used for, what does the vault contain, who writes the Obsidian notes, does the assistant read the vault, how is the knowledge base made, what is the graph with the notes, what is inside the obsidian vault, how many notes are in the public vault, does the chatbot read obsidian notes, explain the obsidian knowledge base, are obsidian markdown files used for live answers, how were the obsidian notes created, obsidian vault purpose, what is the vault with the linked notes, what do you use Obsidian for, does the assistant read the Obsidian notes, I saw a graph of notes and was wondering what that is, what is stored in the Obsidian vault of the project, what information is held in the Obsidian knowledge base
**A:** A collection of linked notes about the system, made automatically from the project's files. The public copy holds 312 notes. The assistant does not answer from them; it uses the records and the checked answers.
Source: `README.md`, `docs/knowledge/obsidian-overview.md`

## Q: Which licence does the code have?
Also asked: open source licence, MIT licence, may I use the code, copyright of the project, can I use your code in my own project, am I allowed to copy the code, can other universities use the software, can I change and share the code, what does MIT licence mean here, is the source code open source, can I reuse the code for my project, what licence covers the software, does MIT apply to the thesis pdf too, code copyright rules, open source license name, under which licence is the software published, am I free to reuse the code, can another university build on this code, is it MIT or GPL, may I copy the source code for my own project, which licence applies to the project source code
**A:** The project's own code is under the MIT licence, so others may use it. Photos, films, drawings and the texts of the thesis are not part of that.
Source: `README.md`, `LICENSE`

## Q: May I use the photos, videos or texts of the project?
Also asked: licence of the lab photos, can I copy the film, rights to the pictures, can I reuse the thesis text, can I use the pictures from your thesis, who owns the photos, may I put your pictures in my presentation, can I publish a photo of the lab, can I share the film, am I allowed to quote the thesis, copyright of the images, can I reuse your lab photos in my slides, are the videos under MIT, permission to copy thesis diagrams, copyright of the showcase film, may I take screenshots from the thesis, who owns the project pictures and text, using project media rules, am I allowed to put your pictures into my presentation, can I publish the film on social media, may I quote the thesis text and use its images, who owns the photos of the project, could I use a photo from the project on our website, whether project photos videos and thesis text may be reused
**A:** Not without asking the author. The MIT licence covers only the code. Photos, lab recordings, drawings, the film and the thesis stay the author's.
Source: `README.md`

## Q: Which licence do the camera model and other parts from outside have?
Also asked: YOLO licence, AGPL-3.0, licence of the robot models, third-party licences, which licence has YOLO26, are the robot models free, can a company use the camera program, what do I have to respect when I reuse the models, licences of the libraries, what license does the YOLO model have, third party licenses in smart lab, does AGPL apply to camera weights, licenses of the 3D robot models, rules if I redistribute the camera detector, external software copyright, license of outside components, which third party licences apply, is YOLO free for commercial use, what about the licence of the robot models, are there licence obligations from the detection model, licences of external components, which licences apply to third-party camera models and other assets
**A:** Each keeps its own licence. The YOLO weights are under AGPL-3.0, which matters when somebody passes the camera program on; the 3D models of the robots have their own licences, for example BSD-3.
Source: `README.md`, `KNOWN_ISSUES.md`

## Q: Which pages are in the portal menu for students?
Also asked: what pages can a student open, student sidebar menu items, list of student pages in portal, where do students find robots and shared screen, student navigation menu in smart lab, what is in the student menu
**A:** Under Laboratory, students see Dashboard, Laboratories, New booking, My bookings and Shared screen. Under Support, they see Robots, My reports and Profile. Notifications and Report an issue are also reachable from the top header.
Meta: title=Portal navigation guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal
Source: `frontend/src/lib/nav.ts`

## Q: What is shown on my Profile page?
Also asked: what can I see on Profile page, where do I check my lab access setup checklist, where do I check if my fingerprint or face is enrolled, how many lab visits have I made, where is my door identity number shown, profile page overview
**A:** Your Profile page shows your account details (name, e-mail, role, student ID and department), counts of your bookings, recorded lab visits and filed reports, and your door identity. It also includes your lab access setup checklist, face photo upload for approval, and your personal Door QR controls.
Meta: title=Profile guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal
Source: `frontend/src/pages/Profile.tsx`

## Q: How do I filter notifications or mark all of them as read?
Also asked: mark all notifications read, filter notifications by n8n or critical, search old notifications in portal, Notifications Center tabs explained, how do I find unread messages in portal, load older notifications button
**A:** Open Notifications Center from the bell icon at the top. You can switch between All, Unread, From n8n, From the portal and Critical tabs, filter by message type, or search by text. Press "Mark all read" and confirm to clear every unread item at once, or click the check mark beside one message.
Meta: title=Notifications guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal
Source: `frontend/src/pages/Notifications.tsx`

## Q: What is the difference between Live monitor, Wall display and Exhibition screen?
Also asked: difference between wall display and live monitor, what is the exhibition screen for, where do staff open full screen displays, does live monitor keep screen awake, what does live monitor show per lab, screens menu in live monitoring
**A:** Staff open all three from Live Monitoring or Ctrl+K. Live monitor shows one full-screen tile per laboratory with door state, occupancy by role, camera preview and alarms, and tries to keep the screen awake. Wall display shows the compact Command Center overview for a wall screen. Exhibition screen is a read-only visitor view with no names, camera pictures or controls.
Meta: title=Full-screen displays guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal | role=staff
Source: `frontend/src/lib/nav.ts`, `frontend/src/pages/Monitor.tsx`, `frontend/src/pages/Exhibition.tsx`

## Q: What do the LIVE, HISTORICAL and SIMULATED badges on the Exhibition screen mean?
Also asked: exhibition screen says historical, why does exhibition screen show simulated, exhibition screen says live data from the lab, what happens on exhibition screen if portal disconnects, 25 second timeout on exhibition screen, does exhibition screen show fake numbers without warning
**A:** "LIVE" means the screen received fresh data from the portal within the last 25 seconds. If the portal stops answering, an open exhibition screen switches to "HISTORICAL" and keeps showing the browser's last real values. If the browser has no saved real values yet, it shows clearly labelled "SIMULATED" example values instead.
Meta: title=Exhibition screen guide | kind=CURRENT_CODE | date=2026-12-30 | intent=offline_and_failure_behavior | about=portal
Source: `frontend/src/pages/Exhibition.tsx`

## Q: Why can administrators not edit settings directly on the Settings page?
Also asked: why is Settings page read only, how do admins change booking or upload policy, can I change session length in browser settings, why are there no save buttons on Settings page, what does the Settings page display, changing portal configuration values
**A:** The Settings page is read-only on purpose so that access-control and security policies cannot be changed from a browser tab. It displays current booking rules, session length, device timeouts, photo limits and maintenance response times; to change any value, an administrator updates the server's environment configuration and restarts the backend.
Meta: title=Settings guide | kind=CURRENT_CODE | date=2026-12-30 | intent=security_and_permissions | about=portal | role=staff
Source: `frontend/src/pages/Settings.tsx`

## Q: Which laptop runs the system?
Also asked: specification of the server laptop, how much RAM does the laptop have, what processor is in the main computer, is a powerful server needed, model of the laptop, hardware of the central computer
**A:** A Dell G3 3590 with an Intel Core i7-9750H, 32 GB of memory and an NVIDIA GTX 1650 graphics card.
Meta: title=Main computer | kind=DOCUMENTED | date=2026-12-30 | intent=system_architecture | about=portal
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`, `docs/SMART_LAB_RESOURCE_BUDGET.md`

## Q: Can other programs in the network read the OPC UA server?
Also asked: is the OPC UA server reachable from another computer, can the OPC UA data be read over the network, who has access to the OPC UA server, does OPC UA need a password, OPC UA from outside the laptop, is OPC UA open to everyone
**A:** At the moment only programs on the laptop itself can read it. It offers values only and refuses every attempt to write.
Meta: title=OPC UA server | kind=DOCUMENTED | date=2026-12-30 | intent=security_and_permissions | about=security | role=staff
Source: `SYSTEM_FEATURE_MATRIX.md`, `tools/opcua/README.md`

## Q: Why do you use Docker?
Also asked: what is the advantage of containers here, reason for Docker, why not install everything directly on Windows, what runs in containers, is Docker really necessary, defend the use of Docker
**A:** So that the server parts run with the same fixed versions on every PC and start with one command. Installing the database, the web server and the automations by hand would be different on every computer.
Meta: title=Design decisions | kind=DOCUMENTED | date=2026-12-30 | intent=project_history_or_decision | about=portal
Source: `docs/defense/DEFENSE_BRIEF.md`

## Q: Why does not everything run in Docker?
Also asked: which programs run outside the containers, why is the camera software not in a container, why are some services native on Windows, split between Docker and Windows, is the language model inside Docker, reason for programs outside Docker
**A:** The programs that need the graphics card or talk to devices, such as the camera analysis, the language model, the speech and the robot reader, run directly on Windows. There they reach the graphics card and the devices more simply.
Meta: title=Design decisions | kind=DOCUMENTED | date=2026-12-30 | intent=project_history_or_decision | about=portal
Source: `ARCHITECTURE_DECISIONS.md`, `docs/defense/DEFENSE_BRIEF.md`

## Q: Was a Raspberry Pi planned?
Also asked: did the first plan look different, what was in the original proposal but not built, which ideas were dropped, is there a Raspberry Pi in the system, difference between proposal and final system, what changed since the proposal
**A:** Yes, in the early proposal, together with a PLC and an MQTT broker. None of the three is in the running system.
Meta: title=Early proposal | kind=HISTORICAL | date=2026-12-30 | intent=project_history_or_decision | about=portal
Source: `SYSTEM_FEATURE_MATRIX.md`

## Q: Can this system be used in other buildings?
Also asked: would it work in a hospital, could another university install it, is it only for this laboratory, transfer of the system to a company, other places where it could be used, is the platform reusable somewhere else
**A:** It could be, for example in universities, hospitals or companies, but it has not been installed anywhere else. This laboratory is the only place where it was developed and shown.
Meta: title=Project overview | kind=DOCUMENTED | date=2026-12-30 | intent=project_history_or_decision | about=portal
Source: `README.md`

## Q: What must be set up before the system works at a new place?
Also asked: how much work is an installation, is it plug and play, steps to install it in another room, what has to be configured once, can I just switch it on somewhere else, first-time setup at a new site
**A:** A one-time setup: the Wi-Fi and the portal's address in each board, the device keys, the camera addresses and the floor map of the cameras. After that it starts with one command, and the boards connect by themselves.
Meta: title=Defense notes | kind=DOCUMENTED | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal | role=staff
Source: `docs/defense/DEFENSE_BRIEF.md`

## Q: Is there a demo mode without the hardware?
Also asked: can you show the door process without a door, is there a simulation of the access, how can I present the system without devices, practice mode for the door, does a simulated scan appear in the records, demonstration without the boards
**A:** Yes, the portal has a page that plays the way through the door as a simulation. It is labelled as a simulation and sends nothing to the records or to a device.
Meta: title=Simulation page | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal | role=staff
Source: `frontend/src/pages/Simulation.tsx`

## Q: Is there a screen for visitors of an exhibition?
Also asked: what can I show guests on a big screen, is there a public view of the lab, display for the open day, full screen page for visitors, can visitors see the live values without names, exhibition mode
**A:** Yes, the portal has a full-screen page for visitors. It only shows readings and groups of devices, never people, camera pictures or buttons that control something.
Meta: title=Exhibition page | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=portal | role=staff
Source: `frontend/src/pages/Exhibition.tsx`

## Q: How can I have my face data removed?
Also asked: can my face be deleted, how do I delete my face from the system, can my face data be deleted, can I delete my registered face, remove my face photos, I want my face deleted, how can a person request the deletion of a face template, how do I take back my face registration, I don't want the door to know my face any more, who can delete my face data, how do I get my face photos out of the system, what happens to my face photos when I leave the university
**A:** Ask the lab staff. They can take your face photos out of use at once; at the door you then use your finger instead. The photos move to an archive folder on the laptop and are not deleted by themselves, so ask the administrator if you want them deleted for good.
Meta: title=Face registration | kind=CURRENT_CODE | date=2026-12-30 | intent=security_and_permissions,project_how_to_or_procedure | about=security,face_check
Source: `backend/app/api/routes/enrollment.py`, `firmware/face_server/face_server.py`

## Q: Which browsers was the portal tested with?
Also asked: does the portal work in Firefox, does the portal work in Safari, which browser should I use, was the portal tested in other browsers, which browser versions were tested, browser compatibility, does it work in every browser, why does a page look wrong in my browser
**A:** The automatic tests of the pages ran in Chrome, at computer and phone size. There is no test report for Firefox or Safari, so use Chrome if a page looks wrong.
Meta: title=Tests of the pages | kind=TESTED | date=2026-10-26 | intent=test_result_or_metric | about=portal,tests
Source: `docs/VISUAL_FOUNDATION.md`, `docs/SCAN_THE_LAB.md`

## Q: Who is responsible for the personal data in the lab?
Also asked: who is the data controller, who is the contact for data protection, who do I ask about my data, who is responsible for the camera pictures, who is responsible for the face images and access records, is there a data protection officer
**A:** The project documents name no official contact for data protection. Please ask the lab staff.
Meta: title=Project records | date=2026-12-30 | intent=security_and_permissions | about=security
Source: `README.md`

## Q: Is there a privacy notice for visitors?
Also asked: are visitors told about the cameras, is there a sign that the lab is recorded, how are people informed about the cameras, do I have to agree to being recorded, is there a notice about camera recording, what is the approved privacy notice for visitors, did visitors give their consent to the cameras
**A:** I can't confirm one: the project documents contain no approved notice for visitors. Please ask the lab staff.
Meta: title=Project records | date=2026-12-30 | intent=security_and_permissions | about=security,cameras
Source: `README.md`
