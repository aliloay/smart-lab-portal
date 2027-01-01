# FAQ: bookings, a laboratory visit, borrowing and reporting

Defaults: title=Booking rules | kind=CURRENT_CODE | date=2026-11-30 | intent=booking_and_access_workflow | about=booking

## Q: How do I book a lab?
Also asked: schedule a lab session, how do I get a time slot, make a booking, reserve a laboratory, how to reserve a lab, book a time slot, make a reservation, reserve a lab for a session, how do students book the lab, how do I make a booking, I want to book a lab, where do I book, reserve the lab, how can I reserve a room, steps for a booking, how does booking work, steps to reserve the robotics lab, how do students make a room booking, choosing lab date and time on Book a lab, booking a lab slot for first time, how to reserve a room in portal, making a new booking, book the lab, reserve robotics room, how i make a bookng, new lab reservation, book room step by step, how can I reserve the lab, I want to come tomorrow so how do I book, what are the steps for a reservation, where do I make a booking, please show me how to get a slot, book the room for my project, making a reservation
**A:** Open "Book a lab", choose the lab, the day and the time, and confirm. If the lab is free, the booking counts at once and you get a QR code for the door.
Meta: intent=project_how_to_or_procedure,booking_and_access_workflow
Source: `backend/app/api/routes/bookings.py`

## Q: How do I get a QR code for the door?
Also asked: I need a QR code to get in, where do I find my QR code, where is my booking QR code, get a code for the door, show my QR code, where is my QR code, I need the QR code for the door, show my booking QR, how do I open my QR code, I cannot find my QR code, when do I get my QR code, where do I find my door QR code after booking, two ways to get a QR code for the entrance, booking QR under My bookings vs personal QR on Profile, getting an entry QR code, how students obtain door QR, where is my QR pass, getting QR for entrance, where is my QR, get door QR code, find my booking QR, how i get QR pass, how do I obtain the code for the entrance, I booked but where is the QR code, QR code download, the code to open the door where is it, I was wondering where I find the code that I show at the entrance, how I can obtain a QR credential for the entrance
**A:** Book a lab: the QR code is then in the portal under "My bookings" and works during your booking. For other times you can create a personal door QR on your Profile page. Your finger or face is still needed.
Meta: intent=project_how_to_or_procedure,booking_and_access_workflow | kind=CURRENT_CODE
Source: `backend/app/services/access.py`, `backend/app/api/routes/bookings.py`

## Q: How do I start using the lab?
Also asked: first steps for a new student, how do I get started with the lab, I am new here what do I do first, how do students get access to the lab, getting started, first steps in the lab, what does a new student have to do, what do I need before my first visit, introduction for new users, new student checklist to start using the lab, three setup steps before my first lab visit, signing up waiting for approval and enrolling biometrics, how a beginner gets access to robotics lab, onboarding steps for students, first time setup from signup to door entry, new student setup, beginner lab access steps, I am new here so what do I do first, what does a first-time user have to do, how do I become a user of the lab, how do I get started, getting access for the first time
**A:** Do this once: 1. create an account with "Sign up" on the login page, 2. wait until an administrator approves it, 3. let the lab staff register your finger or face for the door. After that you book a lab, show the QR code at the door and confirm with your finger or face.
Meta: kind=DOCUMENTED
Source: `docs/PORTAL_GUIDE.md`

## Q: Can I use my booking QR outside my booking time?
Also asked: when does my booking QR code start to work, can I use the QR code before my booking starts, QR code expired, QR code too early, how long is the booking QR valid, how early can I enter before my booking, can I come earlier than my booking, can I stay longer than my booking, can I enter ten minutes earlier, does my code work before the booking starts, can I use the code after my booking, is my QR code valid the whole day, can I come early, can I enter early with my booking QR code, does booking QR work after my slot ends, valid time window of a booking QR, trying to scan QR before booking starts, using booking code outside reserved hours, early or late entry with booking QR, booking QR time restriction, use QR before booking, QR code early entry, expired booking QR, QR after slot ends, my booking is at 2 so can I enter at 1:30 with the code, does the booking code work earlier than my slot, can I use the QR code after my booking ended, is the QR code valid all day, come in ten minutes early with my QR code
**A:** No. It works from the start until the end of your booking, not earlier and not later.
Source: `backend/app/services/access.py`

## Q: Why does my QR code not work at the door?
Also asked: the QR code doesn't work, the door does not accept my QR code, booking QR code refused, QR code not accepted, my booking code is rejected, the door does not open for a student with a valid booking, the door says my QR code is not valid, my QR code is refused, the camera at the door does not read my QR code, QR code does not scan at the door, why is my booking code not accepted, door camera will not read my booking QR, screen brightness and holding phone steady for QR, cancelled or expired booking QR refused, what to try when booking QR is rejected, my QR code doesnt work at door, troubleshooting failed QR scan, my QR does not work, QR not scanning, door camera ignores QR, QR code rejected, the door camera does not read my code, QR code refused, my QR code is not accepted, the code on my phone does not scan, the door says the QR code is not valid, why is the QR code rejected
**A:** The code of a booking works only from the start to the end of that booking, and no longer after a cancellation. Hold the phone still in front of the door camera with a bright screen. If it is still refused, use your card or ask the staff; they see the reason in the portal.
Source: `backend/app/services/access.py`

## Q: What if I come late to my booking?
Also asked: I am late for my booking, arrive after the start of the booking, is my booking lost when I am late, does the booking end if I do not come, is my booking cancelled when I am late, can I still come half an hour later, I missed my booking, I am running late will my booking be cancelled, entering the lab halfway through my slot, does arriving late extend my end time, late arrival policy for lab bookings, no auto cancel when arriving late, can I still get in if I come late, late for reserved slot, late for my booking, came late to lab, booking cancelled if late, still enter if late, I am running late so is my booking lost, I will be 20 minutes late for my slot, is my reservation cancelled if I don't show up on time, what happens when I arrive late, does my slot get longer when I come late
**A:** You can still enter until your booking ends. The end stays the same, and the booking is not cancelled automatically.
Source: `backend/app/services/access.py`

## Q: How do I cancel a booking?
Also asked: how do I cancel my booking, delete a booking, I do not need my booking any more, cancel a reservation, I cannot come how do I cancel, delete my booking, remove a reservation, where can I cancel, cancel my reservation, how do I delete or cancel my reservation, Cancel button on My bookings page, until when can I cancel an active booking, stopping a booking I no longer need, cancelling a lab slot, removing my reservation, cancel my booking, delete lab reservation, stop my booked slot, how cancel bookng, I can't make it so how do I give my slot back, how do I delete my reservation, where is the cancel button, until when can I cancel, cancel my slot, I want to get rid of my booking
**A:** Open My bookings and press Cancel next to the booking. This works until its end time. The QR code of the booking stops working at once.
Source: `frontend/src/pages/MyBookings.tsx`

## Q: Can I extend or change my booking?
Also asked: can I extend it, extend my booking, make my booking longer, my booking is over can I stay in the lab, stay longer than my booking, change the time of my booking, move my booking to another time, reschedule a booking, I need more time in the lab, move my booking to another day, edit a booking, can I add an hour, can I edit the time of an existing booking, how to stay longer if my slot is ending, rescheduling a lab reservation, changing start or end time of a booking, extending my current lab session, editing a confirmed booking, modifying reservation time, change booking time, extend my lab slot, edit my reservation, make booking longer, I need one more hour so what do I do, can I move my booking to another day, how do I change the time of my reservation, is it possible to make my slot longer, shift my reservation
**A:** A booking cannot be changed. Book the following time as well if the lab is still free, or cancel the booking and make a new one.
Source: `backend/app/api/routes/bookings.py`

## Q: What happens if a booking is cancelled?
Also asked: cancelled booking QR code, does the QR code still work after cancelling, does a cancelled booking still open the door, is my QR code still valid after cancelling, can I undo a cancellation, what happens to the QR code when I cancel, what happens to the slot and QR when I cancel, does someone else get the room right after I cancel, effect of cancelling a booking on its QR code, consequence of booking cancellation, cancelled booking QR behaviour, immediate effect of cancel, cancelled booking QR, what happens after cancel, does QR die on cancel, slot free after cancel, what is the effect of a cancellation, does the code still work after cancelling, can somebody else book the time that I cancelled, is the slot free again after a cancellation, after cancelling a booking
**A:** Its QR code stops working at once, and the time is free for others.
Source: `backend/app/services/access.py`

## Q: Can I book a PC or a robot?
Also asked: can I book PC-02 tomorrow, reserve a computer, can I reserve a single PC, book the UR5e, can I reserve the robot, book a device, book one seat, borrow a robot arm, can I use a robot without a booking, can I reserve a computer, reserve a robot, can I book a PC for tomorrow, how do I reserve a workplace, reserve equipment with my booking, can I reserve a lab computer in advance, how to reserve the UR5e or FANUC robot with my booking, booking reusable bin items in Equipment step, can I book a robot without booking the lab, PC reservation availability, reserving equipment along with room, booking robots vs PCs, book a lab PC, reserve UR5e robot, book computer or robot, reserve equipment with room, can I reserve the UR5e, can I reserve a particular computer, how do I reserve a robot for my project, is it possible to book equipment with the lab, reserve a breadboard with my booking, booking of single devices
**A:** A robot, yes, but only together with a booking of the laboratory: choose it in the step "Equipment", and it is reserved for you. The same works for items of the reusable bin. A PC cannot be reserved.
Meta: kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/services/booking_equipment.py`

## Q: How long can a booking be?
Also asked: longest booking, maximum booking time, can I book a lab for ten hours, booking limit, what is the longest booking, can I book the whole day, maximum length of a booking, how many hours can I book, is a booking of 10 hours possible, maximum duration of one lab booking, how many hours can a single reservation last, 8 hour booking cap, longest slot I am allowed to book, time limit on one booking, max length of a room booking, booking hour limit, max booking hours, longest booking allowed, 8 hours max slot, how long can i book, maximum length of a reservation, can I book the lab for the whole day, is there a time limit for one booking, can I reserve ten hours in a row, longest possible booking
**A:** Eight hours at most.
Source: `backend/app/core/config.py`

## Q: How long can I stay in the lab?
Also asked: what happens when my booking ends, do I have to leave at the end of my booking, may I stay longer than my booking, when must I leave the lab, when do I have to leave, may I stay after my booking ends, what if I stay too long, does somebody throw me out after the booking, when must I leave the lab at the end of my slot, what happens to my visit record when booking ends, staying longer by booking the next free slot, maximum stay duration in lab, leaving time for reserved session, how long can I remain inside, when must i leave, booking ended stay inside, how long stay in room, slot finished leave lab, until when may I stay, do I have to leave when my booking is over, can I stay longer than my slot, what if my time is up but I am not finished, am I thrown out at the end of the booking, length of my stay
**A:** You can stay until the end of your booking. After that its QR code no longer opens the door and the portal closes your visit. If the lab is still free, book the next time as well.
Meta: kind=CURRENT_CODE
Source: `backend/app/services/sessions.py`, `backend/app/services/access.py`

## Q: How far ahead can I book?
Also asked: can I book for tomorrow, can I book for next week, book a lab in advance, can I book for today, can I book for next month, how early can I book, how many days ahead can I reserve, can I book next semester already, how many days in advance can I reserve the lab, can I book a slot for next month or next semester, can I book a time in the past, advance booking horizon, earliest and latest I can schedule a lab, booking rules for future dates, booking ahead limit, book next week, book in advance, book past time, how early can I reserve, is it possible to book for today, how many weeks in advance may I reserve, booking in advance
**A:** For today or any later day, as long as the lab is free at that time. A time in the past cannot be booked, and one booking lasts at most 8 hours.
Meta: kind=CURRENT_CODE
Source: `backend/app/services/booking.py`

## Q: Do bookings need an approval?
Also asked: is my booking confirmed automatically, who approves a booking, pending booking, is my booking accepted at once, who approves my booking, how long does the approval take, why is my booking pending, must somebody confirm my booking, do staff have to approve every room booking, is a lab booking confirmed instantly, instant confirmation when room is free, auto confirm of free lab slots, does a teacher approve my reservation, booking approval requirement, need approval to book, instant booking confirm, staff approve booking, is booking automatic, does somebody have to approve my reservation, is my booking confirmed immediately, do I have to wait for a confirmation, who approves the bookings, approval of reservations
**A:** No approval is needed: if the lab is free, the booking is confirmed at once.
Source: `backend/app/core/config.py`

## Q: Does a booking mean that the person is in the lab?
Also asked: if someone has booked are they in the lab, somebody has booked so are they inside, booking and presence, booked but not there, I have a booking am I counted as present, does booked mean present, is somebody with a booking automatically inside, booking versus presence, if someone has a booking are they definitely inside, difference between reserved slot and actual door entry, does a reservation prove attendance, how to tell if booked student actually showed up, booking versus presence in lab, does booking count as being inside, booked vs entered difference, booked means inside, booking proves attendance, reservation vs inside, did booked student arrive, somebody has booked so are they in the lab, is a booking the same as attendance, does a reservation prove that somebody was here, booked but maybe not present, can I conclude from a booking that the person came
**A:** No. A booking only reserves the lab. That somebody came in is shown only by a door entry.
Meta: intent=booking_and_access_workflow,person_booking_status | kind=DOCUMENTED
Source: `docs/ACCESS_FLOW.md`

## Q: Can I enter without a booking?
Also asked: enter the lab without booking, is a booking needed for the door, card without a booking, can I come without booking, may I just walk in, do I always need a booking, what if I have no booking, can I enter spontaneously, do I always need a reservation to enter the lab, entering with card or personal QR without booking, when does a lab require a booking for entry, is booking mandatory for card holders, entering unbooked room, entry without a booking, enter without booking, walk in no booking, need booking to enter, card without reservation, I have no reservation so can I still go in, is a booking mandatory, can I just walk in with my card, spontaneous visit to the lab, may I use the lab without reserving it, entry with no booking
**A:** With a registered card or your personal door QR, yes, unless the staff require a booking for the lab. A booking QR works only during the booking. The fingerprint or face is always needed.
Meta: intent=booking_and_access_workflow,door_authentication | about=booking,door | kind=DOCUMENTED
Source: `docs/ACCESS_FLOW.md`

## Q: Can two people book the same lab at the same time?
Also asked: double booking, overlapping bookings, booking conflict, can two groups use the lab at the same time, is the lab blocked when I book it, the slot is taken can I still book, can bookings overlap, what if somebody else has booked the same time, can two students book the lab for the same hour, double booking prevention in portal, what happens if I try to book an already taken slot, overlapping reservations allowed or blocked, exclusive lab booking rule, conflict check when booking, simultaneous bookings by two users, two students same slot, double booking allowed, overlap lab booking, book already taken time, what about double bookings, can I book when somebody else already has the slot, how do you avoid conflicts between reservations, the slot is taken so can I book it too, overlapping reservations
**A:** No. The second booking is refused while the lab is already booked for that time.
Source: `backend/app/api/routes/bookings.py`

## Q: Can two people enter with one booking?
Also asked: several people with one booking, does everybody need an own booking, can my friend use my QR code, share a booking with somebody, can we use one QR code for the whole group, does each of us need a booking, we are three people with one booking, can I let my group in with my booking, can my whole team enter using my single booking QR, why my booking QR only opens door for me, how teammates should open the door during a group session, sharing one booking QR with lab partners, entering together on one reservation, group entry with one booking, two students one booking QR, one booking two students, share booking with team, group booking entry, two people one QR, we are a group of three with one booking so how do we get in, can my partner use my QR code, does everyone in the team need an own code, group visit with a single booking, one booking for two students
**A:** The QR code of a booking opens the door only for the person who booked, because the finger or face must match. Others open the door with their own card or code. Somebody who just walks in with you is not recorded.
Meta: intent=booking_and_access_workflow,door_authentication | about=booking,door | kind=DOCUMENTED
Source: `docs/ACCESS_FLOW.md`

## Q: Will I be reminded of my booking?
Also asked: booking reminder, notification before my booking, do I get a message before my booking, will the portal remind me, when does the reminder come, reminder for my reservation, do I get a reminder before my lab slot starts, 15 minute booking reminder notification, where does booking reminder appear, automatic alert before reserved time, how soon before booking am I reminded, portal reminder for upcoming slot, booking start reminder, booking reminder alert, 15 min before booking, will portal remind me, notification before slot, do I get a reminder before my slot, when is the reminder sent, will the portal tell me that my booking is about to start, I tend to forget things so do you remind me, do you send me a note before my slot begins, whether I will receive a reminder about my reservation
**A:** Yes, you get a message in the portal 15 minutes before it starts.
Meta: intent=AI_assistant_and_automation,booking_and_access_workflow | title=Automation overview | kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

Defaults: title=Laboratory visit, step by step | kind=DOCUMENTED | date=2026-11-30 | intent=booking_and_access_workflow | about=visit

## Q: What happens during a complete lab visit?
Also asked: walk me through a visit, visit from booking to exit, what happens from booking until the student leaves, a visit from start to end, student visit explained, describe a visit to the lab, what happens from booking to leaving, how does a normal visit go, what are the steps of a visit, walk me through a full student visit from start to end, lifecycle of a lab visit from booking to closing, how portal tracks a visit across door bins PCs and robots, was this full visit chain ever tested in one run, step by step student experience in lab, complete visit workflow, end to end visit description, describe a visit from start to end, what does a typical session in the lab look like, explain the whole process from reservation to leaving, tell me the story of one student visiting the lab, workflow of a visit
**A:** You book a lab and get a QR code. At the door you show the QR code or a card, then your finger or face. Inside, the PCs, bins, robots and sensors report to the portal. The visit is closed in the records when the booking ends.
More: This is how a visit is designed. The parts were tested separately, never as one complete visit in a single run.
Source: `docs/ACCESS_FLOW.md`

## Q: What happens after the student scans the booking QR code?
Also asked: QR check at the door, what does the portal check in the QR code, after showing the QR code, what comes after the QR scan, I scanned my QR code what next, which checks run after the QR code, what does the door do with my QR code, what does server check right after I show my booking QR, three checks performed on a scanned booking QR, what door asks for after QR passes validation, sequence after scanning QR at entrance, backend validation of booking QR, after scanning booking QR, what is checked when I show the QR code, I scanned my code so what comes next, what does the door do with the booking code, next step after the QR code, verification of a booking code
**A:** The portal checks that the code is valid, belongs to this lab and that the booking is running now. Then the door asks for the fingerprint or face of the same person.
Meta: about=visit,door
Source: `docs/ACCESS_FLOW.md`

## Q: How does the portal know who is inside?
Also asked: how is the presence list made, how does the system count the people inside, who counts as inside, where does the list of people inside come from, how do you know who is in the lab, how is presence recorded, how is it decided that somebody is inside, is presence measured with the cameras, how does the system track who is currently inside, door records versus camera count for occupancy, when does a student stop counting as inside, primary source of inside lab list, role of cameras in headcount, how inside list is maintained, determining who is in lab, how do you determine who is present, how is the list of people inside made, do the cameras decide who is in the room, where does the presence information come from, what makes you think that somebody is inside
**A:** From the door records: a person who entered and whose visit has not ended counts as inside. The cameras only help to check the number of people.
Meta: intent=booking_and_access_workflow,person_last_recorded_presence | about=visit,door
Source: `docs/computer-vision/tracking-and-presence.md`

## Q: How do the door, cameras, PCs, bins and robots work together?
Also asked: how are all parts of the lab connected, how do the subsystems work together, one system for everything, how are the parts of the lab connected, what is the connection between door and cameras, how do all devices work as one system, example of how the systems work together, how do all lab subsystems link their data together, linking events by lab person and time in one database, do cameras or bins directly trigger door or robots, data integration without cross control, connecting door PCs robots and bins, how everything connects in smart lab, subsystem integration architecture, how are the subsystems integrated, how do the separate parts cooperate, what links a door event to a stock change, does one subsystem control another, explain the integration to the committee, interaction between the subsystems
**A:** Each part reports to the same portal and database, and the portal links the events by lab, person and time. The parts do not control each other: only the door controller opens the door, and the robots are only watched.
Meta: title=Laboratory architecture | intent=system_architecture | about=
Source: `docs/ARCHITECTURE.md`

## Q: How are stock changes linked to a person?
Also asked: how does the system know who took something, inventory change and person, somebody took parts how is that recorded, how do you know who took the screws, how is a withdrawal assigned to a person, is my name saved when I take parts, who is blamed for missing parts, how is stock connected to a person, how does portal guess who took screws or resistors, single person inside rule for attributing stock changes, why stock attribution is only a hint not proof, linking consumables withdrawal to a student, when a name gets attached to a stock change, identifying who used the parts bin, attributing stock to a user, how do you know who took the parts, can a withdrawal be assigned to a student, how is a person connected to a stock change, is the name at a stock change certain, who gets blamed for missing screws
**A:** Only when exactly one person is inside the lab by the door records. Otherwise the change is booked without a name. It is a hint, not a proof.
Meta: intent=booking_and_access_workflow,inventory_count_method | about=visit,consumables_bin | title=Consumables-bin counting method | kind=CURRENT_CODE
Source: `backend/app/services/inventory.py`

## Q: What happens if two people are inside when parts are taken?
Also asked: several people in the lab when stock changes, more than one person at the bin, two of us are inside and one takes parts, who is recorded when several people are in the lab, what if more than one person is inside when stock changes, two students are in the lab and screws are taken who gets blamed, anonymous stock withdrawal when multiple people are inside, why portal leaves name blank with two visitors, stock attribution with several people present, does bin know which of two students took parts, multiple people inside consumables rule, shared room stock logging, there were two of us inside when the screws were taken so who is recorded, to whom are parts booked when several people are in the lab, two students in the room and stock goes down, why is there no name at this stock change, several people inside during a withdrawal
**A:** The change is booked without a name, because the system cannot know who of them took the parts.
Meta: intent=booking_and_access_workflow,inventory_count_method | about=visit,consumables_bin | title=Consumables-bin counting method | kind=CURRENT_CODE
Source: `backend/app/services/inventory.py`

## Q: What is recorded in the audit trail?
Also asked: audit log, which actions are logged, history of actions, is every action logged, what is the audit log, can I see who changed something, which actions are recorded, who did what in the portal, is there a history of changes, what events get saved in the audit log, does audit trail ever save passwords or device keys, who and when recorded for staff actions and door tries, list of things tracked in audit history, security audit logging contents, what goes into the audit trail, audit log details, is there a log of all actions, can you trace who changed something, what does the audit log contain, are the actions of the staff logged too, traceability of actions, history of who did what
**A:** Sign-ins, door attempts, bookings, stock changes and every action of the staff, each with the person and the time. Passwords and keys are never written there.
Meta: intent=security_and_permissions | about= | title=Security overview
Source: `docs/SECURITY.md`

Defaults: title=Reusable bin guide | kind=DOCUMENTED | date=2026-11-30 | intent=project_how_to_or_procedure | about=reusable_bin

## Q: How do I borrow an item?
Also asked: how to borrow a breadboard, take an item from the reusable bin, check out equipment, lend me an ESP32, how do I lend a breadboard, I want to borrow a multimeter, where can I borrow things, how do I take something from the reusable bin, how does borrowing work, how do I get a tool, how do I check out a breadboard or tool, steps to borrow from the reusable bin, selecting item in portal to open reusable lid, how scale verifies the item I took, student borrowing instructions, taking equipment from reusable box, borrowing an item workflow, borrow a breadboard, take tool from bin, how borrow item, check out reusable item, i want a breadboard, I would like to take a breadboard home so how does that work, how does lending work here, what do I do to get a multimeter from the bin, how do I check out an item, steps for borrowing something, take a tool from the reusable bin, where do I borrow an item
**A:** Ask Eng. Hemaly, the lab engineer, or Dr. Khaled first. Then choose the item in the portal: the lid of the reusable bin opens, you take the item, and the scale confirms which one was taken.
Source: `docs/hardware/reusables-node.md`

## Q: Whom do I ask before I borrow something?
Also asked: do I have to ask before I borrow something, do I need permission to borrow an item, who gives permission to borrow an item, may I borrow something without asking, whom do I ask if I want to borrow a tool, who decides whether I may borrow something, is borrowing allowed for everybody, can I simply take a tool, who must agree before I take a breadboard home, whom should I ask for a multimeter, who do I ask about borrowed items, who is responsible for the borrowed items, must somebody allow it before I borrow a tool, asking for permission to borrow, whose permission is required for borrowing equipment
**A:** Ask Eng. Hemaly, the lab engineer, or Dr. Khaled first.
Meta: title=Rules of the lab | kind=OWNER_REPORTED | date=2026-12-31 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `docs/LAB_RULES.md`

## Q: What if I lose a borrowed item?
Also asked: I lost a borrowed item, what happens if I lose a borrowed item, I can't find the item that I borrowed, the tool I borrowed is gone, what do I do when a borrowed item is lost, somebody stole the item I borrowed, do I have to pay for a lost item, must I replace a lost item, whom do I tell when I lose a borrowed tool, lost a borrowed tool, borrowed item is missing, lost borrowed equipment, what must be done when a borrowed item cannot be found
**A:** Please ask Eng. Hemaly, the lab engineer, or Dr. Khaled.
Meta: title=Rules of the lab | kind=OWNER_REPORTED | date=2026-12-31 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `docs/LAB_RULES.md`

## Q: How do I return an item?
Also asked: give a borrowed item back, return to the reusable bin, bring back an item, how do I give something back, where do I put a borrowed item, bring something back, how do I return borrowed items, return a borrowed breadboard, where do I put returned items, I want to return a breadboard, where do I return the tool, how do I bring back an item, return a borrowed thing, what do I do with the item when I am finished, how do I give back a borrowed tool, scanning NFC tag to return item to reusable bin, steps to put equipment back in borrowing box, returning a breadboard to reusable bin, how bin confirms my return, giving back borrowed gear, item return procedure, return breadboard, give back borrowed tool, how return to bin, put item back in box, return NFC item, I want to give the breadboard back, how do I bring something back, where do I return the borrowed tool, give back an item, returning borrowed equipment
**A:** Hold the item's tag to the reusable bin. The lid opens, you put the item in, and the scale confirms the return.
Source: `docs/hardware/reusables-node.md`

## Q: What if I take the wrong item from the reusable bin?
Also asked: I took the wrong item, wrong thing taken from the bin, I took another breadboard than I chose, I took something else than I selected, I have the wrong tool, what if I grab the wrong thing, I picked the wrong breadboard, how do I swap a wrong item, I accidentally grabbed the wrong item from the reusable box, what happens if I take a battery instead of breadboard, how scale detects wrong item taken, fixing a wrong borrow by scanning its tag to return, wrong equipment taken from bin, scale notices wrong item borrowed, mistakenly took different item, took wrong item, grabbed wrong tool, accidentally took battery, wrong thing from bin, took different item, I grabbed the wrong thing out of the bin, I chose a breadboard but took an ESP32, what happens if the item in my hand is not the one I selected, by mistake I took another item, wrong item taken from the borrowing box
**A:** The scale notices it. The item that fits the weight is recorded as borrowed by you, and you and the staff get a message. Hold its tag to the bin to give it back, then choose the right item again.
Meta: kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/api/routes/reusable.py`

## Q: What if I take more items than I asked for?
Also asked: what happens if I take two breadboards and only asked for one, I took two items but selected one, two items taken, what happens when somebody takes more than one item, I took one item too many, what happens when somebody takes something without asking, I took two things instead of one, what if I take more than one item, is it a problem to take several items, can I borrow two things at once, I took too much from the reusable bin, I took two things when I only asked for one, how scale catches taking more weight than requested, returning an accidentally taken extra tool, took too many items from box, multiple items taken on one request, extra item taken alert, took two items, grabbed extra breadboard, took more than one, borrowed two by mistake, I asked for one breadboard and took two, what if I take a second item without telling the portal, does the bin notice when I take too much, I took more than I selected, extra item removed from the reusable bin
**A:** The scale notices that more weight left the bin. The items that fit the weight are recorded as borrowed by you, and you and the staff get a message. If it was a mistake, bring the extra item back with its tag.
Source: `backend/app/api/routes/reusable.py`

## Q: Can the reusable bin tell two breadboards apart?
Also asked: two items of the same kind, does the bin know which breadboard it is, can the bin distinguish items with the same weight, how does it tell similar items apart, two items look the same how does the bin know, can the bin tell identical items apart, how are equal breadboards distinguished, are two identical tools mixed up, how does bin handle two identical breadboards, why weight cannot distinguish two ESP32 boards, role of NFC sticker when returning identical items, identical weight items in reusable bin, telling same weight tools apart on take vs return, two breadboards same weight limit, distinguishing identical reusable items, two same breadboards, identical ESP32 in bin, tell breadboards apart, same weight items, how do you distinguish two identical items, both breadboards look the same so how do you know which one I have, can the bin tell which of the two boards is gone, identical items in the reusable bin, two of the same item
**A:** Not by weight, because items of one kind weigh the same. When you bring one back, its own tag says which one it is; when you take one, the bin only checks that the weight fits.
Meta: intent=project_how_to_or_procedure | about=reusable_bin
Source: `docs/hardware/reusables-node.md`

## Q: What happens if I scan an item but do not put it into the bin?
Also asked: scan the tag without returning the item, return without the item, I scanned the tag but kept the item, can I cheat the reusable bin, what if I do not put the item back after scanning, scanned but not returned, the bin says that nothing was put in, I scanned the tag to return an item but forgot to drop it in, what if I scan return tag and put nothing inside, does scale catch a fake return, item stays borrowed if no weight added, scanning tag without placing item in bin, empty return attempt behaviour, scanned tag but did not return, scanned but forgot to put in, did not put item back, fake return bin, scanned tag empty return, what if I only pretend to return something, does scanning alone count as a return, the tag was scanned but the item is not in the box, returned on paper but not in the bin, I held the tag to the reader and walked away with the item so what happens
**A:** The scale notices that nothing was put in. The item stays booked to you and the staff are told.
Meta: intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`, `docs/hardware/hardware-validation.md`

## Q: What is an NFC tag?
Also asked: what is NFC, what does NFC mean, NFC sticker, the tag on an item, what are the tags for, what is the sticker on the tools, how does the tag work, is there a battery in the tag, what is the chip on the item, explain what the little NFC sticker on each tool is, does an NFC tag need a battery, how the reusable bin reads NFC stickers, meaning of NFC tag on lab gear, purpose of wireless sticker on breadboards, passive NFC chip explanation, what NFC tag does, what is NFC sticker, blue tag on breadboard, NFC chip no battery, what are these round stickers on the tools, explain NFC in simple words, does the tag need a battery, what is the sticker on the breadboard for, NFC tag meaning
**A:** A small sticker with a chip. A reader reads it without a cable when you hold it close, and the tag needs no battery. Every item of the reusable bin has one, so the bin knows which item comes back.
Meta: intent=system_architecture | title=Reusable bin guide | kind=DOCUMENTED | about=reusable_bin
Source: `docs/hardware/reusables-node.md`

## Q: How does the reusable bin know which item was taken?
Also asked: how does the reusable bin know which item I took, how does the bin recognise an item, how are borrowed items identified, how does the bin notice what I took, how is the taken item recognised, does the bin use weight or the tag, how does it know which tool is missing, how does borrowing box verify what I took out and put back, weight comparison on take versus NFC tag on return, mechanism inside reusable bin for tracking loans, how box knows which item left, combining portal request scale and NFC tag, reusable bin tracking method, how reusable bin identifies items, how bin knows what i took, reusable scale and tag, bin tracks my loan, weight vs NFC tag, how does the borrowing box find out what I took, by what means is a borrowed item identified, does the bin use weight or a tag to recognise an item, how is the taken item verified, item identification in the reusable bin, how the reusable bin identifies the item that was taken
**A:** You choose the item in the portal first. When the lid closes, the scale compares the missing weight with the known weight of that item. For a return, the item's own tag tells the bin which one it is.
Source: `backend/app/api/routes/reusable.py`

## Q: What happens if I do not return an item?
Also asked: overdue item, late return, item not returned, consequences of not returning borrowed items, what if I keep a borrowed item, I am late with returning, what if I forget to return something, is there a punishment for a late return, what does overdue mean, I still have a borrowed item, what happens if I keep a borrowed tool past the deadline, 24 hour overdue rule for reusable items, do staff get alerted on late returns, overdue loan consequence, forgetting to return a breadboard, penalty or alert for unreturned item, late return handling, forgot to return item, overdue borrowed tool, keep item past 24 hours, late return penalty, what if I keep the item for too long, do I get into trouble if I forget to return something, what happens after the 24 hours, late return of an item, I forgot to bring the breadboard back, what happens f i do not return an item
**A:** After 24 hours it is listed as overdue and the staff are told.
Meta: kind=DOCUMENTED
Source: `docs/automation/workflow-inventory.md`

## Q: What does the reusable bin do?
Also asked: NFC bin, borrow and return box, reusable dock, how does the reusable bin work, explain the reusable bin, what is the reusable bin for, what is the box with the lid, what is kept in the reusable bin, how does the borrowing box work, explain what the reusable bin is for, purpose of the borrowing box in smart lab, how lid scale and NFC tags work in reusable bin, difference of reusable box for tools like breadboards, beginner intro to reusable bin, what borrowing box does, reusable bin overview, what is reusable bin, borrowing box purpose, smart box for breadboards, explain borrowing bin, what is the box with the lid for, what can I do at the reusable bin, how does the borrowing station work, explain the lending box to a visitor, purpose of the reusable bin, what the reusable bin does
**A:** It is a box for things people borrow, such as breadboards. Each item has an NFC tag that names it. The lid opens for a loan or a return, and the scale confirms what was taken or put back.
Meta: intent=system_architecture,project_how_to_or_procedure
Source: `docs/hardware/reusables-node.md`

## Q: Does the lid of the reusable bin open by itself?
Also asked: does the bin lid open by itself, when does the lid of the bin open, who opens the lid of the bin, can the bin open its lid alone, what opens the lid, does the lid open automatically, how is the lid opened, do I have to open the lid by hand, does the bin close by itself, when does the lid open, why did the reusable bin lid pop open automatically, when does the lid motor activate, does lid open without portal request or NFC scan, how the borrowing box lid opens, trigger for automatic bin lid, opening reusable box lid, when bin lid opens, lid opened by itself, automatic reusable lid, why bin lid opens, when lid lifts up, does the lid open on its own when I come close, is there a motor in the lid, automatic lid of the borrowing bin, do I have to lift the lid of the borrowing bin by hand, whether the reusable-bin lid opens automatically
**A:** A small motor pulls it open with a cord, but only after you chose an item in the portal or held an item's tag to the bin.
Meta: intent=project_how_to_or_procedure | about=reusable_bin
Source: `docs/hardware/reusables-node.md`

## Q: Which motor opens the lid of the reusable bin?
Also asked: what servo is used in the reusable bin, servo type of the bin, which servo opens the lid, how does the lid of the bin move, what pulls the lid open, what kind of motor is in the bin, which servo moves the lid, how strong is the lid motor, what opens the cover, name of the servo, what kind of motor lifts the reusable bin lid, MG996R servo motor with cord pull, how many seconds does lid take to open slowly, change from pushing to cord pull on 29 December, hardware actuator for reusable lid, 5V servo motor on borrowing box, reusable lid motor spec, reusable lid motor, servo pulls lid cord, MG996R cord lid, how lid moves, which servo is in the reusable bin, is it an SG90 or a stronger motor, what drives the lid, how long does the lid take to open, servo model of the lid, type of the lid motor, which motor operates the reusable-bin lid
**A:** An MG996R servo motor. It pulls the lid open with a cord, in one slow movement of about two seconds, and has a 5-volt supply.
More: Before, the lid was pushed; since 29 December 2026 a cord pulls it.
Meta: intent=system_architecture,project_history_or_decision | about=reusable_bin | date=2026-12-30
Source: `docs/hardware/reusables-node.md`, `docs/hardware/BILL_OF_MATERIALS.md`

## Q: How do I calibrate the scale of the reusable bin?
Also asked: calibrate the reusable bin, calibrate the load cell of the reusable bin, the reusable bin weighs wrong, set the scale of the reusable bin, how do I set the scale of the reusable bin, the reusable bin shows a wrong weight, zero the reusable bin, tare the reusable bin, when must the reusable bin be calibrated, how do staff calibrate the reusable bin scale, calibrating reusable box over USB cable, what happens if reusable bin scale is uncalibrated, zeroing and known weight setup for borrowing bin, steps to calibrate reusable load cell, does reusable bin work without weight check, reusable bin calibration guide, how do I calibrate the reusable bin, does the borrowing bin have to be calibrated, can I calibrate the reusable bin in the portal, what if the reusable bin was never calibrated, known weight for the reusable bin, how I can calibrate the reusable-bin scale
**A:** The lab staff do it with a USB cable: set the scale to zero while the bin is empty, then put a known weight in and enter it. The bin keeps the value. Without it the bin still works, but the weight check is missing.
Meta: intent=project_how_to_or_procedure,inventory_calibration | about=reusable_bin
Source: `firmware/SmartLab_Reusable_Bin/README.md`

## Q: What is the difference between the consumables bin and the reusable bin?
Also asked: difference between the two bins, which bin is for what, why are there two bins, consumables or reusables, consumables or reusables what is the difference, which bin is for screws and which for tools, which bin do I use for what, are the two bins the same, consumables box vs reusable box explained, which bin is for screws and which is for breadboards, difference between parts scale and borrowing bin, comparing the two smart bins, what goes in consumables versus reusables, two bins difference, distinguishing both smart bins, two smart bins difference, consumables vs reusable, which bin for screws, why are there two different bins, consumables versus reusables, in which bin do I find the breadboards and in which the screws, what is the reusable bin compared with the parts bin, two kinds of bins explained, how the consumables bin differs from the reusable-equipment bin
**A:** The consumables bin holds small parts that are used up, such as resistors or screws, and estimates by weight how many are left. The reusable bin lends things that come back, such as breadboards, and records who has them.
Meta: about=consumables_bin,reusable_bin
Source: `docs/hardware/reusables-node.md`, `docs/hardware/consumables-node.md`

Defaults: title=Maintenance guide | kind=DOCUMENTED | date=2026-11-30 | intent=project_how_to_or_procedure,maintenance_current_issue | about=maintenance

## Q: How do I report a fault?
Also asked: request a repair, ask for maintenance, request maintenance for a device, tell the staff that a device needs repair, report broken equipment, report a robot fault, something is broken what do I do, how does a student report a problem, damaged device, how do I report a broken PC, I found a broken device, printer broken where do I report, where do I report a problem, something does not work where do I report it, I want to report a problem, how do I open a ticket, where can I complain about a broken device, the projector is broken whom do I tell, create a maintenance request, how do I submit a broken equipment report, steps to file a problem ticket in portal, can I attach photos when reporting a fault, where is Report an issue page, telling staff something is broken, creating a maintenance ticket, reporting a lab problem, report broken gear, file a fault ticket, Report an issue steps, something is broken, something is broken and I want to tell somebody, I found a defect so where do I write it down, report a broken device, can I attach a photo to a fault report, how I can report a fault
**A:** Open "Report an issue", choose the lab, describe the problem and add photos if you can. You get a ticket number and the staff are told.
Source: `docs/MAINTENANCE.md`

## Q: Who can help me?
Also asked: who is responsible for the lab, who runs the lab, who do I ask for help, who should I contact, contact person in the lab, I need help in the lab, whom can I ask, I need help, who is there for questions, is there a contact person, who can I talk to about a problem, whom do I ask when something is wrong, how do I reach the lab team, who do I contact for broken gear vs account help, difference between asking staff and asking admin, who helps students in the robotics lab, where to go for password or access issues, getting support for lab problems, who handles equipment faults vs login, lab help contacts, who can help student, contact staff or admin, need help in lab, I need help from a human, whom do I contact when I have a problem, can I talk to a real person, I am lost so who can I ask, contact for support, who can provide assistance in the laboratory
**A:** The lab staff. For broken equipment use "Report an issue": you get a ticket number and the staff are told. For your account or your access ask an administrator.
Meta: about=maintenance,portal
Source: `docs/PORTAL_GUIDE.md`

## Q: What happens after an issue is reported?
Also asked: how is an issue closed, who closes a ticket, issue workflow, ticket status, what do staff do with my report, what do the staff do with my report, how do I follow my ticket, is somebody working on my report, how do I know that it is repaired, what does the status of a ticket mean, what happens after I file a fault report, how can I track my submitted issue ticket, staff workflow for assigning and closing reports, lifecycle of a maintenance ticket, tracking status of my reported problem, what staff do with an issue ticket, after submitting an issue, track my issue report, what happens after reporting, follow my ticket, I reported a fault so what happens now, who takes care of my report, how can I see the status of my ticket, what is done with a problem report, progress of my report, what happens after a maintenance issue is submitted
**A:** It gets a ticket number and the staff are told. They assign it, work on it and close it with a note; you can follow the status in the portal.
Source: `docs/MAINTENANCE.md`

## Q: How quickly should an issue be solved?
Also asked: time limit for issues, how quickly should a critical issue be solved, when is an issue overdue, repair deadline, how long does a repair take, when will my problem be fixed, in how many days is an issue solved, what does overdue mean for an issue, how fast are critical faults repaired, expected response times for issue priorities, 24h critical 72h high 7d medium 14d low SLA, when does an open maintenance ticket become overdue, target fix times by severity, how fast staff should solve reported issues, overdue deadlines for issue tickets, issue resolution times, how fast issue fixed, SLA for broken gear, issue overdue times, within what time must a critical fault be fixed, what is the deadline for a medium issue, response times for problem reports, when is a ticket overdue, how quickly a reported issue is expected to be resolved
**A:** Critical within 24 hours, high within 72 hours, medium within 7 days and low within 14 days. After that it is marked as overdue.
Meta: kind=DOCUMENTED
Source: `docs/MAINTENANCE.md`

Defaults: title=Booking rules | kind=CURRENT_CODE | date=2026-12-30 | intent=booking_and_access_workflow | about=booking

## Q: Why was my booking rejected?
Also asked: my booking was declined, booking request refused, why did they reject my booking, my booking was not approved, why did I not get the lab, my request was not accepted, the staff said no to my booking, who declined my booking, can I see the reason for the rejection, my reservation says rejected why, where can I read the reason my booking was declined, who can reject a student booking, what to do after staff decline a booking, booking declined explanation, why did staff refuse my lab slot, rejected booking reason, booking rejected why, staff declined my booking, why reservation refused, rejected slot reason, my reservation was declined, why did they say no to my booking, who rejected my booking and why, booking refused by the staff, where do I see the reason for the rejection, why my reservation was rejected
**A:** The lab staff declined it. If they gave a reason, it is in your message in the portal. Choose another time or ask the staff.
Source: `backend/app/services/booking.py`

## Q: Can I book the lab at the weekend or in the evening?
Also asked: book on Friday, book at night, booking outside the opening hours, is the lab bookable on holidays, can I come on Saturday, is booking possible on Friday, can I book after 22:00, can I work in the lab at night, can I book on a public holiday, book early in the morning, is the lab free at the weekend, can I reserve the lab on Saturday or late at night, Exact time option for bookings before 8:00 or after 22:00, does portal check if university building is unlocked at night, booking outside normal hours, evening and weekend booking rules, how to pick times outside 8 to 22, after hours lab booking, weekend lab booking, book lab at night, late evening booking, Exact time booking, can I come on Friday evening, is a booking on a Saturday possible, is it allowed to reserve a slot at 23:00, booking outside the normal hours, lab on a holiday, whether I can reserve the lab during evenings or weekends
**A:** The portal accepts any free time in the future, up to 8 hours. For a time before 8:00 or after 22:00 choose "Exact time". The portal does not check whether the building is open then, so ask the lab team first.
Source: `backend/app/services/booking.py`, `backend/app/core/config.py`, `frontend/src/pages/Book.tsx`

## Q: Can staff book for somebody else?
Also asked: book a lab for a student, make a booking for another person, booking on behalf of someone, make a reservation in the name of a student, I am staff and want to book for a student, book in the name of another person, can the staff reserve the lab for a group, make a booking for a visitor, can a teacher reserve the lab on behalf of a student, whose finger or face opens a staff created booking, booking for another user as staff, creating a reservation for someone else, who gets the QR code when staff book for a student, proxy booking by staff, staff booking for others, can I make a reservation for one of my students, I am staff and want to book in the name of someone else, booking for a colleague, who can use the QR code if I book for another person, reserve the lab on behalf of a student, whether a staff member can make a reservation for another person
**A:** Yes, staff can choose the person when they make a booking. The QR code then belongs to that person and works only with that person's finger or face.
Meta: role=staff
Source: `backend/app/api/routes/bookings.py`, `backend/app/services/booking.py`, `frontend/src/pages/Book.tsx`, `docs/DOOR_SYSTEM.md`

Defaults: title=Reusable bin guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin

## Q: How long may I keep a borrowed item?
Also asked: how long can I keep an arduino, when does it have to come back, loan time, until when can I keep the breadboard, return deadline, how many days can I borrow a breadboard, how long can I borrow something, how long is a loan, when is a loan overdue, can I keep a tool over the weekend, by when do I have to return the item, is there a time limit for borrowed things, maximum loan time, maximum borrowing time for reusable tools, how many hours can I keep a breadboard, 24 hour loan period on reusable bin, deadline to return borrowed equipment, when does a borrowed item count as overdue, borrowing duration limit, loan time limit, how long keep breadboard, 24 hour borrow limit, loan duration limit, return deadline hours, when do I have to bring the borrowed item back, for how many hours can I borrow a tool, is it possible to keep the breadboard over the weekend, loan period, what is the return deadline, due time of a loan, how long I am allowed to keep a borrowed item, can I borrow something over the weekend
**A:** 24 hours. After that it is listed as overdue and the staff are told.
Source: `backend/app/services/robotics_watch.py`

## Q: What if the lid closes before I took the item?
Also asked: the lid closed too early, the lid closed before I finished, I did not get the item out in time, the lid closed and I have nothing, the lid went down before I could grab it, the lid closed before I was done, I was too slow and the lid shut, nothing was taken but the lid is closed, can I open the lid again, the bin shut too fast, reusable lid shut before I grabbed the tool what now, bin closed too fast before I took item, am I charged with a loan if lid closed empty, reopening lid when nothing was taken, missed grabbing item before lid closed, did scale book item when I took nothing, lid closed too early, lid closed too fast, missed taking item, lid shut before i grabbed, bin closed empty, the lid shut before I could take anything, I was too slow and the bin closed, the bin closed again so am I charged with the item, how do I open the lid a second time, what happens if the lid closes before I remove the item
**A:** Then nothing is recorded as borrowed, because the scale sees that no weight left the bin. Choose the item in the portal again and the lid opens once more.
Source: `backend/app/api/routes/reusable.py`

## Q: What if the tag of an item is lost or damaged?
Also asked: I lost the tag of a borrowed item, the NFC tag fell off, the bin does not read the tag, how do I return an item without its tag, the sticker of an item came off, the tag is broken, the item has no sticker any more, the bin cannot read my item, the chip of the tool is damaged, return without a tag, NFC sticker fell off my borrowed breadboard, how to return an item with a broken or missing tag, can staff check in a tool without NFC scan, damaged NFC tag return steps, lost sticker on reusable equipment, what to do when NFC tag stops working, missing tag return procedure, lost NFC sticker, broken tag on item, tag fell off breadboard, return without sticker, the sticker came off the item so how do I return it, the NFC tag is broken, the tag cannot be read anymore, the item has no tag so what do I do, tag fell off, what to do if an equipment tag is lost or damaged
**A:** Bring the item to the lab staff. They can record the return in the portal without the tag and give the item a new one.
Source: `frontend/src/pages/Inventory.tsx`, `backend/app/api/routes/reusable.py`

## Q: How do I give an item a new tag?
Also asked: register an NFC tag, new sticker for an item, unknown tag at the bin, assign a tag to an item, enrol a new NFC tag, add a new tag at the reusable bin, how do I add a new item to the reusable bin, how do I replace a tag, attach a tag to a tool, how do I register a new tool, connect a sticker with an item, scan a new tag, steps for staff to assign or replace an NFC tag, Assign tag and Change tag buttons in Reusables, SCAN TAG FOR prompt on reusable bin display, how reusable bin learns weight of a brand new item, pairing new NFC sticker to equipment, registering a replacement tag, teaching bin a new item tag and weight, new NFC tag steps, Assign tag button, SCAN TAG FOR screen, pair new tag to tool, how do I stick a new tag on an item, how can I replace the tag of a breadboard, assign an NFC tag to an item, we bought a new tool so how do I register its tag, change the tag of an item, tag registration for staff, how I can assign a replacement tag to an item
**A:** Open Equipment & devices, then Reusables. Press "Assign tag" or "Change tag" at the item, then "Scan at the bin", and hold the new tag to the bin when its display says "SCAN TAG FOR".
More: A new item has no stored weight yet: scan its tag at the bin once and put it in, then the bin learns the weight.
Meta: role=staff
Source: `frontend/src/pages/Inventory.tsx`, `backend/app/api/routes/reusable.py`, `firmware/SmartLab_Reusable_Bin_Modular/src/TransactionManager.cpp`

## Q: What if I took an item without the portal?
Also asked: item missing but nobody borrowed it, the bin weighs less than the records say, I forgot to register a loan, I took an ESP32 without logging it, I took something without telling the portal, I borrowed an item without booking it out, how do I fix a loan I did not register, something is missing in the reusable bin, I grabbed a tool and did not use the portal, I took a tool from the bin without requesting it in portal, returning an unrequested item with its tag, what portal shows when an item was taken without booking, unauthorised take from reusable box, fixing weight mismatch after taking without portal, took item without clicking borrow, borrowing without portal fix, took without portal, forgot to click borrow, grabbed tool no portal, return unbooked item, I took something out without telling the portal, what if an item was removed without being booked, the item is gone but nobody borrowed it, the lid was open so I just took it, I have an item that is not booked to me, unregistered removal from the reusable bin, what happens if I remove an item without using the portal
**A:** Hold the item's tag to the bin and put it back; the return is recorded. Until then the weight does not fit the records, and the staff see which item is probably missing.
Source: `backend/app/api/routes/reusable.py`, `frontend/src/pages/Inventory.tsx`

Defaults: title=Maintenance guide | kind=DOCUMENTED | date=2026-12-30 | intent=project_how_to_or_procedure,maintenance_current_issue | about=maintenance

## Q: I broke something, what should I do?
Also asked: I broke a sensor, I damaged a part, something fell down and broke, I dropped an item, I broke a borrowed item, something broke while I used it, I destroyed something by accident, do I have to pay for something I broke, I broke a tool, the device broke in my hands, who do I tell when I break something, I accidentally damaged lab equipment what now, safety steps if broken device is hot smells burnt or sparks, reporting broken hardware with a photo, should I keep testing a damaged tool, what a student must do after breaking something, damaged equipment emergency and report, broke a device procedure, i broke lab equipment, damaged a tool help, device smells burnt or sparks, I damaged a device by accident, something fell down and is broken now, I think I killed the board, will you tell anyone that I broke it and what must I do, the device I used does not work anymore because of me, accidental damage, what I should do if I damage laboratory equipment
**A:** Tell the lab staff and open "Report an issue", with a photo if you can. Do not go on using the thing until the staff have looked at it. If it is hot, smells burnt or gives sparks, do not touch it and move away.
Source: `docs/MAINTENANCE.md`, `backend/app/services/assistant/engine.py`

## Q: Who sees the problem that I report?
Also asked: who sees my report, who reads the issue, can other students see my report, is my report private, is my fault report visible to others, is my report anonymous, can everybody read my report, who gets my message about the fault, can I see the reports of others, do other people see that I reported it, can other students read the issue reports I filed, who is allowed to view my fault tickets, where to check my own submitted problems, privacy of student issue reports, My reports page visibility, who sees my bug report, issue report privacy, My reports privacy, can classmates read my issue, is my fault report visible to other students, can others read what I reported, who reads my report, are the problem reports public, where do I find the reports I made, privacy of a fault report, which staff members can see a maintenance report
**A:** You and the lab staff. Other students see only their own reports. You can follow yours under "My reports".
Meta: kind=CURRENT_CODE | intent=security_and_permissions,maintenance_current_issue
Source: `backend/app/api/routes/issues.py`, `frontend/src/pages/issues/IssueList.tsx`

## Q: What does "NOTHING TAKEN" on the reusable bin mean?
Also asked: reusable bin says nothing taken, borrowing box display shows nothing taken, why did bin say nothing taken after lid closed, screen on reusable box shows nothing taken, bin says nothing taken did it charge me, meaning of nothing taken on smart bin
**A:** The lid opened for your request and closed again, but the scale measured no weight leaving the bin. Nothing was recorded as borrowed by you. Choose the item in the portal again if you still want to take it.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What does "NOT PUT BACK" on the reusable bin mean?
Also asked: reusable bin says not put back, borrowing box shows not put back scan it again, why did smart bin say not put back, screen says not put back after return scan, meaning of not put back on reusable display, bin refused return not put back
**A:** You scanned an item's tag to return it, but the scale saw that the item did not go into the bin. Your loan stays open and staff are notified. Scan the tag again, place the item inside, and let the lid close.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What does "CHECK THE BIN" on the reusable bin mean?
Also asked: reusable bin says check the bin, borrowing box shows check the bin staff, why did smart bin display check the bin, meaning of check the bin on screen, bin says check the bin after scan, weight mismatch check the bin message
**A:** The weight changed in a way that does not match the item whose tag was scanned, so the portal booked nothing and alerted staff to look inside the bin. If you were returning an item, it stays booked to you until you scan it again and put only that item inside.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What do "OTHER ITEM TAKEN" and "TOOK 2, ASKED 1" on the reusable bin mean?
Also asked: reusable bin says other item taken, bin display shows took 2 asked 1, why does borrowing box say wrong after take, meaning of other item taken on bin screen, smart bin says took more than asked, display says wrong on reusable bin
**A:** The scale detected that what left the bin did not match what you requested in the portal, either a different item or a different number of items. The portal records the item or items that fit the missing weight under your name and notifies both you and the staff. Return any unwanted item by scanning its tag at the bin.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What do "UNKNOWN TAG" and "TAKE VIA PORTAL" on the reusable bin mean?
Also asked: reusable bin says unknown tag, bin screen shows take via portal, why does borrowing box say take via portal, smart bin says unknown tag when i scan, meaning of not available on reusable bin screen, bin says wrong item scan tag
**A:** "UNKNOWN TAG" means the NFC sticker is not registered to any item in the portal. "TAKE VIA PORTAL" means that you cannot borrow by scanning a tag: choose the item in the portal, so the system knows who takes it.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What do "ALREADY IN" and "ADDING TO BIN" on the reusable bin mean?
Also asked: reusable bin says already in, borrowing box displays adding to bin, bin screen says added to bin, why did smart bin say already in when i scanned, meaning of adding to bin on reusable display, smart bin says not put in
**A:** "ALREADY IN" means the scanned item is already marked as available inside the bin and no new item weight was added. "ADDING TO BIN" appears when a newly tagged item is placed into the bin for the first time so the scale can learn its weight; if nothing is placed inside, the screen says "NOT PUT IN".
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What do "REQUEST EXPIRED" and "NOT WEIGHED" on the reusable bin mean?
Also asked: reusable bin says request expired, bin display shows not weighed, why did borrowing box say not weighed, meaning of request expired on reusable screen, scale did not settle reusable bin alert, borrowing box shows enjoy or check
**A:** "REQUEST EXPIRED" means your portal borrow request timed out before the lid cycle finished, so nothing was booked and you need to request it again. "NOT WEIGHED" means the scale could not settle in time after closing, so the requested item was booked and staff received a warning to check the bin's contents.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=offline_and_failure_behavior | about=reusable_bin
Source: `backend/app/api/routes/reusable.py`

## Q: What do "LID OPEN Please close" and "NOT RECORDED" on the reusable bin mean?
Also asked: reusable bin says lid open please close, borrowing box shows not recorded call staff, bin screen says no connection try again, why does reusable bin say zeroing scale do not touch, meaning of not recorded on reusable box, smart bin says sending result
**A:** "LID OPEN" with "Please close" means the lid did not reach the closed position after the motor released it; close it gently by hand. "NOT RECORDED" with "Call staff" means the bin could not get confirmation from the portal even after retrying, so staff must check the loan record.
Meta: title=Reusable bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=offline_and_failure_behavior | about=reusable_bin
Source: `firmware/SmartLab_Reusable_Bin_Modular/src/TransactionManager.cpp`

## Q: What does the "Test QR now" button on the booking page do?
Also asked: what is test QR now button, how does test QR now work, quick 30 minute booking button, testing the door with test QR now, where is test QR now in booking wizard, immediate QR booking button
**A:** On the Time step of "Book a laboratory", "Test QR now" creates a 30-minute booking starting right away and opens its QR code page immediately. It lets you test the door at any hour, including outside the normal 8:00 to 22:00 hour grid.
Meta: title=Booking guide | kind=CURRENT_CODE | date=2026-12-30 | intent=booking_and_access_workflow | about=booking
Source: `frontend/src/pages/Book.tsx`

## Q: What do the status banners on the booking QR page mean?
Also asked: booking QR page says expiring soon, why is my QR code faded or dimmed, booking QR says not active yet, access granted banner on QR code page, can I re enter with my booking QR after entering, how far from camera should I hold booking QR
**A:** The banner above the code shows whether it is "Not active yet", "Valid", "Expiring soon" (under 10 minutes left), "Access granted", "Expired", "Cancelled" or "Booking rejected". Outside your window the code is dimmed and will be refused. After you enter, the same code still works for re-entry until the booking ends; hold the bright phone screen 15 to 25 cm from the camera.
Meta: title=Booking QR guide | kind=CURRENT_CODE | date=2026-12-30 | intent=booking_and_access_workflow | about=booking
Source: `frontend/src/pages/BookingQr.tsx`

## Q: How many photos can I attach to a problem report and how large can they be?
Also asked: maximum photo size for report an issue, how many pictures per maintenance ticket, photo upload limit on issue form, does portal resize uploaded issue photos, are photo GPS metadata kept on issue reports, maximum photos per upload
**A:** You can attach up to 12 photos per issue (up to 6 per upload request), with a maximum file size of 12 MB per image. Larger photos are scaled down to 2560 pixels on the longest side and their metadata is stripped before storage.
Meta: title=Maintenance guide | kind=CURRENT_CONFIG | date=2026-12-30 | intent=maintenance_current_issue | about=maintenance
Source: `backend/app/core/config.py`, `frontend/src/pages/Settings.tsx`

## Q: What are internal notes on a maintenance issue?
Also asked: can students read internal notes on issues, how do staff add private comments on a ticket, internal note checkbox on issue page, private technician comments on maintenance ticket, before and after maintenance photos, difference between regular comment and internal note
**A:** When lab staff comment on a maintenance ticket, ticking "Internal note" marks the comment so only staff and administrators can read it, never the student reporter. Staff can also upload photos labelled "Before maintenance" or "After maintenance" alongside the reporter's photos.
Meta: title=Maintenance guide | kind=CURRENT_CODE | date=2026-12-30 | intent=maintenance_current_issue | about=maintenance | role=staff
Source: `frontend/src/pages/issues/IssueDetail.tsx`

## Q: Can staff take a broken piece of equipment out of service from an issue page?
Also asked: take out of service button on issue detail, mark broken equipment in maintenance from ticket, return equipment to service after repair, how to change asset status on maintenance page, close issue vs mark resolved button, reopen a closed maintenance ticket
**A:** Yes. When an issue is linked to an equipment item, the Manage panel includes a "Take out of service" button to switch it to maintenance status and "Return to service" once fixed. Staff resolve a ticket with resolution notes of at least 5 characters, and can then close or reopen it.
Meta: title=Maintenance guide | kind=CURRENT_CODE | date=2026-12-30 | intent=maintenance_current_issue | about=maintenance | role=staff
Source: `frontend/src/pages/issues/IssueDetail.tsx`

## Q: Which tags are on the items of the reusable bin?
Also asked: type of the NFC stickers, what NFC tags do you use, are the tags NTAG213, which stickers do I buy for new items, tag type for the tools, specification of the item tags
**A:** NFC stickers of the type NTAG213.
Meta: title=Parts list | kind=DOCUMENTED | date=2026-12-30 | intent=system_architecture | about=reusable_bin
Source: `docs/hardware/BILL_OF_MATERIALS.md`

## Q: Does the reusable bin notice a wrong item for sure?
Also asked: when does the weight check of the reusable bin fail, could the reusable bin overlook a swapped item, could a stone of the same weight fool the bin, limits of the weight check, what can the borrowing bin not notice, is the item check of the bin perfect
**A:** Not in every case. The check compares weights, so another object of the same weight is not noticed. Two of two wrong takes were reported in the test of 29 December 2026.
Meta: title=Known limits of the reusable bin | kind=DOCUMENTED | date=2026-12-30 | intent=inventory_count_method | about=reusable_bin | role=staff
Source: `KNOWN_ISSUES.md`, `docs/hardware/reusables-node.md`

## Q: Can several people use the reusable bin at the same time?
Also asked: two students want to borrow something at once, is the borrowing bin made for many users, what if we both choose an item, multi-user test of the reusable bin, several users at the bin, does the bin handle two people together
**A:** That was not tested. Please take turns: choose the item, take it and let the lid close before the next person starts.
Meta: title=Open points of the reusable bin | kind=DOCUMENTED | date=2026-12-30 | intent=test_result_or_metric | about=reusable_bin
Source: `docs/hardware/reusables-node.md`

## Q: Does anybody check whether the lab is ready before my booking?
Also asked: will I be warned when the door is broken before my slot, what happens if the lab has a fault before my booking, is the lab checked before a session, readiness check before a booking, do I get told if the lab is not usable, warning before my reservation
**A:** Yes. In the hour before a booking the system checks the lab, for example whether the door controller is online. If something is wrong, you and the staff get a message. The booking stays valid.
Meta: title=Check before a booking | kind=CURRENT_CODE | date=2026-12-30 | intent=booking_and_access_workflow | about=booking
Source: `docs/automation/workflow-inventory.md`, `backend/app/services/automation.py`

## Q: What happens if I book and do not come?
Also asked: what if I miss my booking, is there a penalty for not showing up, I did not use my slot, no-show, am I punished when I forget my reservation, message about a missed booking, what happens if I do not show up
**A:** You get a message that no entry was recorded and that cancelling frees the lab for others. The system has no penalty for it.
Meta: title=After a booking | kind=CURRENT_CODE | date=2026-12-30 | intent=booking_and_access_workflow | about=booking
Source: `backend/app/services/automation.py`

## Q: Do I get a message after my visit?
Also asked: is there a summary after my session, what message comes at the end of my booking, does the portal write to me after the slot, follow-up after a booking, message when my session is over, do you confirm my visit afterwards
**A:** Yes, a short one in the portal: when you entered, how often, and whether an exit was recorded.
Meta: title=After a booking | kind=CURRENT_CODE | date=2026-12-30 | intent=booking_and_access_workflow | about=booking
Source: `backend/app/services/automation.py`, `docs/automation/workflow-inventory.md`
