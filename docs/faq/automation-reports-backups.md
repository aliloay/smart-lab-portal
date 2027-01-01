# FAQ: automation, reports and backups

Defaults: title=Automation overview | kind=CURRENT_CONFIG | date=2026-11-30 | intent=AI_assistant_and_automation | about=automation

## Q: Which n8n workflows exist?
Also asked: automations, list of workflows, what is automated in the lab, list the automations, what automations are there, name the workflows, which jobs run automatically, show me all n8n flows, list the n8n automation workflows, breakdown of the 27 n8n flows, how many n8n workflows are for lab vs knowledge base, is there an error catching workflow in n8n, overview of all n8n flows, what kinds of workflows run in n8n, summary of existing n8n automations, list the automations you built, which workflows are running in n8n, what kinds of n8n workflows do you have, which automatic jobs does the lab have, could you name the workflows for me, give me an overview of the n8n flows, which automated workflows are included in n8n
**A:** 27: 23 for the laboratory (for example reminders, offline devices, low stock, sensors and reports), 3 for the knowledge base and one that catches errors of the others.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: What is n8n used for?
Also asked: how does the n8n automation help, how do the automations help, what does n8n do, what does the automation do, why do you use n8n, purpose of n8n, what is n8n, what does n8n do here, why did you use n8n, what is the automation tool for, which tasks does n8n take over, what role does n8n play in smart lab, why is n8n part of the system, purpose of the automation tool n8n, can n8n control doors or robots, what jobs does n8n handle automatically, explain n8n simply for a student, what role does n8n play in the system, why do you need n8n, what does the automation tool do for the lab, I heard the word n8n so what is that for, which tasks are automated, what role n8n has in the Smart Lab
**A:** n8n runs the lab's automations: it reminds people of their bookings, reports offline devices and low stock, and prepares the daily and weekly reports. It cannot open the door or move a robot.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: How many n8n workflows are there?
Also asked: number of n8n workflows, how many workflows does the lab have, how many automations, number of automations, how many jobs run automatically, number of automations in n8n, how many flows do you have, count of the workflows, total number of n8n workflows, count of automation flows in n8n, how many automated workflows exist, number of n8n scripts running, how many flows are in n8n, exact count of n8n automations, count of workflows, number of workflows in n8n, how many automations did you build, how many automatic flows run in the background, is it really 27 workflows, count of the n8n flows, how many workflow automations are documented
**A:** 27. They read, warn and report; none of them opens the door or moves a robot.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: Which automations send messages?
Also asked: which workflows send notifications, automatic reminders, what do I get messages about, which workflow sends a notification, what do the automatic messages tell, about what am I notified automatically, which warnings are sent automatically, which n8n flows send notifications to users, what automated reminders exist, which warnings are created by automations, where do messages from n8n show up, automated alerts for overdue loans and maintenance, list of notification workflows, types of messages automations send, which workflows send a notification, what do the automations inform us about, about what will I be notified automatically, which events trigger a message, what kind of messages come from n8n, which automated processes send notifications
**A:** Most of them: booking reminders, refused door attempts, devices that go offline, low stock, sensor warnings, overdue loans and overdue maintenance. The messages appear in the portal.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: Who gets the warnings of the lab?
Also asked: who gets a message, who is told when something is wrong, who receives the alerts, who is informed about an alarm, the lab is too hot who gets a message, does somebody get a warning, who is told when a device goes offline, do I get a message when the door refuses me, who is informed when something is wrong, who receives the warnings, who gets a message in an emergency, do the students get the lab warnings, whom does the system warn, who receives lab safety and device warnings, difference between staff warnings and student messages, do students see offline device alerts, which notifications do students get, who is notified about gas or refused doors, audience for lab warnings, who sees new issue reports, who is informed when something goes wrong in the lab, do students receive the sensor warnings, who receives a message when a device drops out, which people get the lab's warnings, does anybody get told when gas is detected, which staff members receive laboratory warnings
**A:** The staff and administrators see them in the portal: offline devices, gas, flame and temperature warnings, refused door attempts, low stock and new problem reports. Students get messages about their own bookings, door attempts and reports.
Meta: kind=CURRENT_CODE | intent=environment_alert_status,AI_assistant_and_automation
Source: `backend/app/services/notifications.py`

## Q: Can an automation open the door or move a robot?
Also asked: can n8n unlock the door, does n8n control devices, is the automation allowed to switch things, can a workflow control a robot, could an automation start the UR5e, is a workflow allowed to open the lab, can n8n unlock the lab door automatically, could an automation move the UR5e robot, are n8n workflows allowed to control physical gear, read only limit of automations, safety boundary of n8n flows, can workflow trigger door relay, do automations act on hardware, could a workflow unlock the door, is n8n able to steer the robot, can the automation do anything physical, is it possible that an automatic job opens the door by mistake, do the workflows control hardware, whether an automation is allowed to operate the door or a robot
**A:** No. The automations only read data, send messages and write reports.
Meta: intent=AI_assistant_and_automation,security_and_permissions | kind=DOCUMENTED
Source: `docs/automation/n8n-overview.md`

## Q: What happens if n8n stops?
Also asked: automation is off, n8n not running, what if the automation fails, what if the automation server is down, what stops working without n8n, is n8n needed for the door, does the portal work without n8n, consequences of an n8n failure, n8n crashed does the lab door still work, what breaks if automation service goes down, if n8n stops do sensors still record, effect of stopping n8n container, does portal survive without n8n, what stops working when n8n is offline, consequence of n8n outage, what breaks when n8n is down, the automation server crashed so what now, can the lab run without n8n, is the door affected if the automations fail, consequence of an n8n failure, what the portal does if the n8n service stops
**A:** The portal, the door and the sensors keep working. Only the reminders, regular checks and reports stop until it runs again.
Meta: intent=AI_assistant_and_automation,offline_and_failure_behavior | kind=DOCUMENTED
Source: `docs/automation/n8n-overview.md`

## Q: When do the scheduled workflows run?
Also asked: n8n schedule, when does the daily report run, at what time are the automatic reports made, at what time does the daily report run, when is the weekly report made, how often do the automations run, schedule of the workflows, when do the automatic checks happen, what time does daily report run, schedule of weekly and robot summary workflows, how often do reminder and sensor checks run, cron schedule of automated reports, when is Monday weekly report generated, timing of scheduled n8n jobs, daily 20:00 and 07:00 schedules, at what time is the daily report created, when do the timed automations start, what is the schedule of the workflows, how frequently do the automatic checks run, at which hour does the weekly report run, when scheduled automation workflows are triggered
**A:** The daily report runs at 20:00, the weekly report on Monday at 07:00 and the robot summary daily at 07:00. Checks for reminders, offline devices and sensors repeat every few minutes.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: Where do notifications appear?
Also asked: how am I notified, email notifications, where do I see alerts, do I get an e-mail, where do I see my messages, where is the bell, do you send e-mails, will I get a push message, where can I read the notifications, does the lab write me an email, where do I read my notifications, does smart lab send email alerts, bell icon at top of portal, how will I know I got a message, are warnings emailed to students, where to check alerts in browser, no email notification explanation, where do I find my notifications, do I get an email when something happens, where can I read the messages of the system, will the portal send me an SMS or an e-mail, where is the bell with the messages, notifications by email, where laboratory notifications are displayed
**A:** In the portal, at the bell at the top and in the list of alerts. No e-mail is sent.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: What is an alert?
Also asked: what does an alert mean, what do the alerts mean, meaning of the alerts, what does critical mean, what does warning mean, what are the levels of an alert, difference between a warning and a critical alert, when does an alert close, what does open alert mean, explain the alerts, what kinds of alerts are there, what does the alert list show, what is a critical alert, explain what an alert means in the portal, what alert severity levels exist, examples of system alerts, how long does an alert remain open, info warning critical alert meaning, what triggers an automatic alert, definition of lab alert, what counts as an alert, explain the term alert, what do the levels warning and critical stand for, when does the system raise an alert, what is meant by an open alert, meaning of an alert, what an alert represents in the portal
**A:** A message that something in the lab needs a look, for example a device went offline, the gas or flame sensor reacted, or a stock is low. It has a level (information, warning or critical) and stays open until the cause is gone or a member of staff closes it.
Meta: intent=AI_assistant_and_automation,environment_alert_status | kind=CURRENT_CODE | about=alerts
Source: `backend/app/services/environment.py`, `backend/app/services/devices.py`, `backend/app/services/inventory.py`

## Q: How is an alert closed?
Also asked: how do I turn off the alarm, clear an alert, resolve an alert, remove a warning, stop the alarm message, how do I close an alert, how can I make a warning disappear, who can resolve an alert, does an alert go away by itself, how do I mark an alert as done, how do staff clear an open alert, do alerts close automatically when fixed, Resolve button in alerts page, closing a resolved warning, when does an offline alert disappear by itself, how to mark an alert finished, clearing lab alerts, how do I get rid of an alert, how can I mark an alert as resolved, where do I click to close a warning, do alerts disappear by themselves, I have dealt with the alert so how do I close it, how staff acknowledge and close an alert
**A:** The staff open the list of alerts and press Resolve. Many alerts also close by themselves when the cause is gone, for example when a device is online again.
Meta: kind=CURRENT_CODE | about=alerts
Source: `backend/app/api/routes/incidents.py`, `backend/app/services/devices.py`

## Q: What is the difference between an alert and an issue?
Also asked: alert or issue, is an alert the same as a ticket, alert versus maintenance ticket, issue versus alert, are alerts and tickets the same thing, when is it an alert and when an issue, what is an issue, alert vs issue what is the difference, how is a reported problem different from a system alert, when do you get a ticket number, automatic alert compared to user issue, system warning versus student fault report, difference between alerts and maintenance tickets, distinguishing alerts from issues, alert versus issue, when is it an issue and when is it an alert, I mix up alerts and issues so what is what, how does a fault report differ from a system warning, should I open an issue or is that already an alert, how an alert differs from a reported maintenance issue
**A:** An alert comes from the system by itself, for example when a device goes offline. An issue is a problem that a person reports; it gets a ticket number and the staff work on it.
Meta: kind=CURRENT_CODE | about=alerts,maintenance
Source: `backend/app/api/routes/incidents.py`, `docs/MAINTENANCE.md`

## Q: Who gets the alerts?
Also asked: who is notified, do students see alerts, who sees the alerts, do I get alerts as a student, are the alerts sent to everybody, to whom are alerts sent, can students view all lab alerts, who is allowed to see system alerts, do students only get their own messages, who gets notified about open alerts, visibility of alerts by role, are lab warnings hidden from students, who sees the alert list, do students see the alerts, which roles receive alerts, is a student informed about lab alerts, to whom are the alerts shown, alerts are visible to whom, which users receive alerts from the laboratory
**A:** The lab staff and the administrators. Students get only messages about their own bookings, loans and reports.
Meta: intent=AI_assistant_and_automation,security_and_permissions | kind=CURRENT_CODE
Source: `backend/app/services/notifications.py`

Defaults: title=Reports guide | kind=DOCUMENTED | date=2026-11-30 | intent=project_how_to_or_procedure,AI_assistant_and_automation | about=reports

## Q: How do I get the daily report?
Also asked: daily lab report, where is the report for today, where is the report of today, how do I see what happened today, is there a report for each day, open the daily report, when does the daily report appear, how to view todays lab summary, getting the daily summary report, what time is daily report created automatically, can I ask Lab data for todays summary, where to find daily lab report, pulling todays activity summary, daily report location, where can I see the summary of the day, how can I read what happened today in a report, where is the daily report, I would like the day's report please, when is the daily report ready, how staff can obtain the daily report
**A:** Ask in Lab data for "today's summary", or open Reports. The automatic daily report is made at 20:00.
Source: `docs/automation/workflow-inventory.md`

## Q: How do I get the weekly report?
Also asked: report for this week as PDF, how do I export a report, save a report as PDF, download a report, where is the weekly report, print the weekly report, I need a report about this week, how do I get the report of the week as a PDF, who makes the weekly report, how to download weekly PDF report, saving weekly summary as PDF, when does automatic weekly report generate, where is the Weekly report PDF button, exporting this weeks lab report, weekly pdf report steps, getting Monday weekly report, where do I download the weekly report, is there a PDF for the week, I need last week's report for my professor so where is it, how do I save the weekly report, weekly report as a PDF file, how staff can obtain the weekly report
**A:** Open Reports and press "Weekly report (PDF)"; the browser then saves the page as a PDF. It is also made automatically every Monday at 07:00.
Meta: date=2026-12-30
Source: `frontend/src/pages/Reports.tsx`, `docs/automation/workflow-inventory.md`

## Q: How do I get the monthly report?
Also asked: report for this month as PDF, where is the monthly report, I need a report about this month, print the report of the month, how to print monthly PDF report, how many days are in the monthly report, where is Monthly report PDF button, downloading 30 day summary, exporting monthly lab overview, monthly report period and button, getting last 30 days PDF, where do I find the report for the month, I need a PDF of the last thirty days, how can I print the monthly report, is there a monthly overview, monthly report download, how staff can obtain the monthly report
**A:** Open Reports and press "Monthly report (PDF)". It covers the last 30 days, and the browser saves it as a PDF.
Meta: date=2026-12-30
Source: `frontend/src/pages/Reports.tsx`, `docs/PORTAL_GUIDE.md`

Defaults: title=Backup guide | kind=CURRENT_CONFIG | date=2026-11-30 | intent=AI_assistant_and_automation,offline_and_failure_behavior | about=backup

## Q: When does the database back up?
Also asked: backup schedule, how often is the database saved, are there backups, how is the database backed up, how are the data backed up, how often is a backup made, at what time is the backup, are there automatic backups, is the database saved every night, when was the backup planned, how often is database backed up, database backup schedule, what happens if a backup fails, are backups verified automatically, six hour backup cycle, retry time after failed backup, automatic postgres backup frequency, how frequently is the database backed up, is there an automatic backup, what is your backup interval, are the backups verified, do you make backups at all, what happens when a backup fails, when the database backup process runs
**A:** Every six hours. Each backup is checked before it is kept, and a failed one is repeated after five minutes.
Source: `docker-compose.yml`

## Q: Where are the backups kept?
Also asked: where are the backups, where are the backups stored, backup folder, on which disk are the backups, where do you store the backups, are the backups on another computer, how many backups are kept, where can I find a backup, how long are backups kept, where are database backup files stored, are old backups ever deleted, what happens to backups older than 14 days, backup archive folder on server, storage location of postgres dumps, retention of old backup files, where do backup files go, in which place do you store the backup files, are old backups deleted, what happens to backups after two weeks, do you keep the backups on the same laptop, location of the database backups, where database backups are stored
**A:** As files on the server laptop. Backups older than two weeks are moved to an archive folder; none is deleted.
Meta: role=staff
Source: `docker-compose.yml`

## Q: Has a backup restore been tested?
Also asked: restore drill, can we restore the database, was the backup tested, does the backup really work, did you ever restore a backup, was the restore tried, how do you know that the backups are good, did anyone ever test restoring a backup, was database recovery verified, result of the 21 November backup restore test, did restore test touch the live database, proof that backups actually restore, backup restoration test outcome, tested db recovery, did you ever try to restore a backup, how do you know that the backups really work, was disaster recovery tested, has anybody proven that a backup can be loaded again, result of the restore test, whether restoring a database backup has been tested
**A:** Yes. On 21 November 2026 the newest backup was restored into a separate database without errors. The live database was not touched.
Meta: kind=TESTED | date=2026-11-21 | title=Backup restore test | intent=test_result_or_metric
Source: `docs/reports/restore_drill_20261121_200629.json`
## Q: How do I restore a backup?
Also asked: load a backup, get the data back from a backup, recover the database, restore the database, how do I get lost data back, the database is broken how do I recover it, bring back an old backup, recover the data after a crash, who can restore the database, steps to restore a database backup, who is allowed to restore postgres backup, should I make a fresh backup before restoring, does restoring overwrite current portal data, how admins recover from backup, where to find the restore command, restoring old database dump, the database is damaged so how do I bring it back, what are the steps to load an old backup, how can I roll the database back to yesterday, recovery procedure for the database, I need to restore the data so how does that work, how an authorised staff member restores a backup
**A:** That is a job for the administrator: first make a new backup, then load the wanted file with PostgreSQL's restore program. It replaces the present data. The command stands in the database guide.
Meta: intent=project_how_to_or_procedure | role=staff | title=Database guide | kind=DOCUMENTED
Source: `docs/DATABASE.md`

Defaults: title=Reports guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reports

## Q: How do I export data to Excel?
Also asked: export to CSV, download a CSV, export the door entries, Excel report, export bookings to a spreadsheet, save the data as a file, how do I get the data out of the portal, can I download the bookings, give me a table of the door entries, how do I save data as CSV, export the sensor values, download data for Excel, how to download data as spreadsheet, exporting bookings and door logs to CSV, where can admins export Excel sheets, difference between Lab usage CSV and admin Reports export, downloading sensor and stock data to Excel, csv and xlsx export options, saving portal tables to excel, can I get the door events as a spreadsheet, how do I download the data as CSV, I need the measurements in Excel for my thesis, where is the export button, export the booking data, is there a way to save the sensor values to a file, how portal information can be exported to Excel
**A:** Open Reports. In the tab Lab usage, the download symbol saves bookings, sessions, door events and weekly trends as CSV. In the tab Reports, which only administrators see, door events, room values, robots, cameras, PCs, stock and alerts can be saved as Excel or CSV.
Meta: role=staff
Source: `frontend/src/pages/ReportsHub.tsx`, `frontend/src/pages/Operations.tsx`, `frontend/src/components/ReportsCenter.tsx`, `backend/app/services/reports_center.py`

## Q: What does the health score of a lab mean?
Also asked: how is the lab score calculated, why is the score low, what is a good score, what does the number next to the lab mean, why is the lab score red, what is the lab score made of, is 60 a good score, how is the health of a lab calculated, what does the percentage of the lab mean, how is lab health score calculated, what score counts as good health, weights inside the 0 to 100 health score, does a high health score mean the room is safe, explain the five parts of lab health score, meaning of 85 or higher health number, what goes into health score, how is the health score calculated, what does a health score of 85 tell me, is a high health score a safety statement, why is our lab score so low, what goes into the health number, meaning of the lab score, what the laboratory health score represents
**A:** A number from 0 to 100 that shows where to look first. It counts devices that report (30), open alerts (25), room values (20), open problems (15) and danger signals (10); 85 or more is good. It does not say that a lab is safe.
Meta: role=staff | title=Lab health score | about=portal | intent=system_architecture
Source: `backend/app/services/health_score.py`

## Q: What is the difference between Alerts and Incidents on the Warnings page?
Also asked: why does Warnings page have two columns, alerts vs incidents on warnings page, difference between left and right side of warnings, what are incidents in the portal, where did alerts and incidents move, warnings page layout
**A:** The Warnings page shows Alerts on the left and Incidents on the right. Alerts are the automatic warnings raised by the system, which you can resolve with one click. Incidents wrap those alerts into a tracked workflow where staff can assign an owner, add notes, run an investigation, record mitigation and require a written reason to resolve.
Meta: title=Warnings guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=alerts | role=staff
Source: `frontend/src/pages/Warnings.tsx`, `frontend/src/pages/Incidents.tsx`

## Q: What do the buttons Acknowledge, Mitigated, Investigate and Resolve do on an incident?
Also asked: how do staff handle an incident, what does mitigated mean on incidents page, what does investigate button do on an incident, how to reopen a resolved incident, add as AI hypothesis button in incidents, minimum closure reason length for incidents
**A:** "Acknowledge" marks an open incident as seen. "Mitigated" records a workaround (at least 5 characters) while keeping the incident open until the real cause is fixed. "Investigate" pulls likely causes, supporting or contradicting records and related lab events within 10 minutes as hints, not proof. "Resolve" closes the incident with a reason of at least 5 characters, and "Reopen" opens it again if needed.
Meta: title=Incidents guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=alerts | role=staff
Source: `frontend/src/pages/Incidents.tsx`

## Q: When does an incident get marked as needing escalation?
Also asked: what triggers incident escalation, escalate badge on incidents page, how long before critical incident escalates, how many reopens trigger escalation, escalation threshold for warning incidents, repeated occurrences escalation rule
**A:** An incident is flagged for escalation if it stays open and unacknowledged for more than 15 minutes (critical) or 240 minutes (warning), if the same condition occurs 20 or more times, or if it is reopened 3 or more times.
Meta: title=Incidents guide | kind=CURRENT_CONFIG | date=2026-12-30 | intent=project_how_to_or_procedure | about=alerts | role=staff
Source: `backend/app/core/config.py`

## Q: What are the four tabs of the Reports Centre?
Also asked: tabs inside Reports Centre, what is inventory discrepancies tab, what is equipment lifecycle tab in reports, how many rows show in report preview before download, print PDF in Reports Centre, overview of Reports Centre sections
**A:** Reports Centre has four tabs: Data exports (filter by date and export as CSV, Excel or Print/PDF; the preview shows up to 300 rows while the download has all rows), Cross-system timeline, Inventory discrepancies (comparing scale counts with the last manual stock count) and Equipment lifecycle (listing custodians, due dates, open faults and flagged items).
Meta: title=Reports Centre guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reports | role=staff
Source: `frontend/src/components/ReportsCenter.tsx`

## Q: What does the Cross-system timeline in Reports Centre show?
Also asked: how does cross system timeline work, what does co occurring group mean in reports, which subsystems appear in cross system timeline, time ranges on cross system timeline, does co occurring mean cause and effect, cross system event log in reports
**A:** It lists recorded events from the door, camera, robot, alert, environment, PC and PC-action records together over the last 1, 2, 7 or 30 days, and highlights events that happened close together as co-occurring groups. Co-occurrence shows timing only, not proof that one event caused another.
Meta: title=Reports Centre guide | kind=CURRENT_CODE | date=2026-12-30 | intent=system_architecture | about=reports | role=staff
Source: `frontend/src/components/ReportsCenter.tsx`

## Q: Who makes the decisions, n8n or the portal?
Also asked: does n8n contain the rules, where are the rules of the automations, what is decided inside a workflow, is the logic in n8n or in the server, division of work between n8n and the backend, can a wrong workflow change a rule
**A:** The portal's server. n8n only starts the work on time and passes the messages on; the rules are in the tested program of the server.
Meta: title=Automation design | kind=DOCUMENTED | date=2026-12-30 | intent=system_architecture | about=automation
Source: `docs/automation/n8n-overview.md`, `ARCHITECTURE_DECISIONS.md`

## Q: How does the system find unusual events?
Also asked: what does the anomaly detection do, is artificial intelligence used to find anomalies, which patterns are suspicious, how do you detect strange behaviour, anomaly rules, what is checked every hour
**A:** With fixed rules, not with AI. Every hour it looks for example for many refusals in a short time, repeated mismatches of the same identity, entries at unusual hours and devices that keep going offline.
Meta: title=Rules for unusual events | kind=CURRENT_CODE | date=2026-12-30 | intent=security_and_permissions | about=automation | role=staff
Source: `docs/automation/workflow-inventory.md`, `backend/app/services/automation.py`

## Q: Does the system check its own data for mistakes?
Also asked: how do you find wrong records, is the data quality controlled, are inconsistent entries detected, daily check of the database, who notices errors in the records, data quality check
**A:** Yes, every day at 6:00. It looks for contradictions, for example visits that never ended or entries on cancelled bookings, and tells the administrators. It changes nothing by itself.
Meta: title=Data quality check | kind=DOCUMENTED | date=2026-12-30 | intent=project_how_to_or_procedure | about=automation | role=staff
Source: `docs/automation/workflow-inventory.md`, `backend/app/services/automation.py`

## Q: Are the people inside warned in an emergency?
Also asked: who gets a message when an emergency is started, does the evacuation reach everybody inside, how are visitors warned, what does the system do after the emergency button, emergency message to the people in the lab, is the door checked after an emergency order
**A:** Yes. Everybody who is inside by the door records gets a message in the portal. After 30 seconds the system checks whether the door has carried out the order; if not, the administrators are told.
Meta: title=Emergency workflow | kind=DOCUMENTED | date=2026-12-30 | intent=environment_alert_status | about=alerts
Source: `docs/automation/workflow-inventory.md`

## Q: Are the backups encrypted?
Also asked: are database backups encrypted, is the backup encrypted, is a backup protected with a password, can somebody read a backup file, backup encryption, how are the backup files protected, who can read the backups, how do I switch on the encryption of the backups
**A:** Not at the moment. The automatic backups are normal PostgreSQL files on the server laptop. Encryption is built in and starts as soon as an administrator sets a backup password in the settings file.
Meta: role=staff | title=Backup service | kind=CURRENT_CODE | date=2026-12-30 | intent=security_and_permissions | about=backup
Source: `docker-compose.yml`

## Q: What happens if the server laptop breaks for good?
Also asked: what if the disk of the laptop fails, what if the laptop is stolen, can the system be moved to another laptop, recovery after a complete loss of the laptop, how long does it take to restore the system on a new laptop, what if the hard drive breaks, disaster recovery, restore time after the laptop is lost, is there a copy of the backups on another device
**A:** The portal, cameras and reports then stop until another computer is set up; the door still opens with card and fingerprint. The backups are on the same laptop, so copy the newest one to another device regularly. Setting the system up on another laptop was not tested, and the time for it was not measured.
Meta: role=staff | title=Known limits | kind=DOCUMENTED | date=2026-12-30 | intent=offline_and_failure_behavior | about=backup,laptop
Source: `docker-compose.yml`, `docs/ARCHITECTURE.md`
