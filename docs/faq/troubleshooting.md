# FAQ: troubleshooting

Defaults: title=Troubleshooting guide | kind=DOCUMENTED | date=2026-11-30 | intent=project_how_to_or_procedure,maintenance_current_issue | about=troubleshooting

## Q: A device is offline, what should I do?
Also asked: how do I fix an offline device, a board is offline, device not reporting, bring a node back online, one board does not respond what do I do, a node is offline how do I fix it, how do I get a device online again, device disconnected what now, the bin is offline what can I do, help with an offline device, one of the lab boxes shows offline what do I do, four steps to fix an offline node, how long to wait after restarting an offline board, when should I report an issue for an offline device, board went offline troubleshooting, fixing disconnected sensor or bin, steps when a device disconnects, device offline what now, box shows offline, node disconnected help, one of the devices went offline so what can I do, the sensor box does not connect, how do I get a device back online, a board is not reachable so what now, steps when a device is offline, fix an offline device
**A:** 1. Check its power and its display. 2. Check that the laboratory Wi-Fi works. 3. Switch the device off for ten seconds and on again. 4. If it is still offline after two minutes, report an issue.
Source: `docs/SMART_LAB_TROUBLESHOOTING.md`

## Q: How do I restart a device?
Also asked: how do I reset a board, reset the fingerprint scanner, restart the sensor box, reboot an ESP32, how do I reset a sensor, restart the door station, a device hangs, how do I reboot a node, restart the environment node, how do I reset an ESP32, where do I press to restart a board, turn a device off and on again, how to reboot a frozen ESP32 box, unplugging a device for 10 seconds to restart it, does a board reconnect by itself after power cycle, when to open a fault ticket after rebooting a device, power cycling lab hardware, restarting a bin or sensor node, device restart procedure, restart frozen device, unplug for 10 seconds, reboot ESP32 box, power cycle node, how do I reboot one of the boxes, can I just pull the plug and put it back, the box hangs so how do I reset it, power cycle a device, turning a device off and on
**A:** Switch its power off for ten seconds and on again. It connects by itself afterwards. If the portal still shows it as offline after two minutes, report an issue.
Meta: intent=project_how_to_or_procedure | about=maintenance
Source: `docs/SMART_LAB_TROUBLESHOOTING.md`

## Q: The door does not open, what should I do?
Also asked: door stays locked, I cannot get in, access denied, why does the door refuse me, the door stays locked, the door will not unlock, I stand in front of the door and it does not open, access denied what can I do, door will not let me in help, entrance stays locked when I try to enter, checklist when smart door refuses me, why is the door not unlocking for me, door rejected my entry what should I check, cant open the robotics lab door, troubleshooting locked door, door not opening, door doesnt open for me, stuck outside lab door, door refused me, it does not unlock, I am standing at the door and it stays shut, the door won't let me in, I scanned and nothing opens, the entrance is not opening for me, why can't I get in although I booked, locked out of the lab, door refuses me
**A:** Read the message on the door screen. Check that your booking is running now and use your own card or QR code and your own finger. If it still refuses, ask the lab staff; they see the reason in the portal.
Meta: about=troubleshooting,door
Source: `docs/ACCESS_FLOW.md`

## Q: Why is my card not accepted at the door?
Also asked: my card does not work, my card does not work what should I do, my card does not work what now, card refused, card is not working, the door rejects my card, my RFID card is refused, the card is not accepted, the door refuses my card, card not recognised, the reader does not read my card, why is my RFID card rejected, the door says unknown card, badge reader is not accepting my RFID card, why does door refuse my card, holding card still on reader and checking door message, what if card is inactive or booking is required, using QR while my card fails, my card doesnt work at door, card rejected at entrance, card not working, door ignores my card, card rejected help, bad RFID card, the reader rejects my card, my card worked yesterday but not today, I hold my card on the reader and nothing happens, RFID card refused
**A:** The card must be registered for your account and still be active, and a lab can also ask for a booking at that time. Hold it still on the reader and read the message on the screen. A QR code works instead; the staff see the reason in the portal.
Meta: about=troubleshooting,door
Source: `docs/ACCESS_FLOW.md`

## Q: Why does the door say RFID offline?
Also asked: RFID frozen, card reader not working, PN532 not responding, cards are not read at the door, the display says RFID offline, the card reader does not work, what does RFID offline mean, the reader at the door is dead, door screen says RFID offline what does that mean, card scanner stopped working at entrance, how do I enter while RFID reader is offline, fixing RFID offline error on door station, door wont read any card RFID offline, card module froze how staff reset it, meaning of RFID offline on door, screen says RFID offline, RFID offline door, card reader dead at door, door cant scan any card, the door screen says that the RFID is offline, the card reader is dead, the card reader does not react at all, RFID offline message, how do I fix the card reader at the door
**A:** The card reader has stopped answering. Use your QR code meanwhile, and ask the staff to switch the door station off for ten seconds and on again.
Meta: about=troubleshooting,door
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: Why do the cameras show no picture?
Also asked: camera offline, I can not see the cameras, the camera view is empty, no camera image, black camera picture, camera has no picture, the camera picture is frozen what now, the camera picture does not move, the camera is black, the video does not load, I cannot see the cameras, the camera picture is frozen, camera not available, live camera feed is blank or missing picture, camera service online but no image why, checking camera power and lab network when video disappears, why are room cameras showing no frame, troubleshooting blank security camera, no picture from camera 1 or 2, fixing missing camera feed, camera black screen, cameras show no image, no video from camera, camera feed blank, camra not showing picture, the camera page is black, no image from the camera, camera feed is missing, the live view of the camera does not load, why can't I see the camera, camera shows nothing
**A:** The camera program runs but cannot reach the camera. Check that the camera has power and that the laptop is in the laboratory network.
Meta: about=troubleshooting,cameras
Source: `docs/computer-vision/limitations-and-validation.md`

## Q: The count in the bin is wrong, what should I do?
Also asked: wrong stock number, correct the piece count, bin shows the wrong number, the scale is not counting, the scale does not work properly, the scale is malfunctioning, the bin does not count, why is the number of screws one or two off, the number of parts is not right, the bin counts wrong, the stock does not match, the portal shows too many screws, the portal shows too few parts, the count jumps, screw count in portal does not match real bin, bin quantity looks wrong how do I fix it, checking selected item and touching container on scale, using Set as stock and Zero scale to fix wrong count, troubleshooting inaccurate consumables number, scale showing wrong piece count, correcting bad bin quantity, why count jumps, wrong screw count, bin number is wrong, portal shows wrong resistors, fix bad stock count, scale count doesnt match, the bin says 40 screws but there are 60, the number of resistors is not right, the stock in the portal does not match the real one, how do I fix a wrong count, bin counts too few, false number on the bin display
**A:** Check that the right item is selected and nothing touches the container. Then count the pieces and enter the number with "Set as stock". If the empty scale does not show zero, take the container off and press "Zero scale".
Meta: about=troubleshooting,consumables_bin
Source: `frontend/src/pages/Inventory.tsx`

## Q: Why does the lid motor of the reusable bin tremble?
Also asked: servo jitter, reusable bin motor shakes, lid motor vibrates, bin restarts when the lid moves, the lid motor shakes, the servo jitters, the motor of the lid makes noise, why does the lid tremble, the lid moves in small steps, reusable bin lid is shaking or stuttering, why did the borrowing box lid motor jitter, cord pull fix for reusable bin lid on 30 December, what to do if reusable bin servo still trembles, lid motor trembling explanation, shaky servo on reusable box, reusable lid vibration fix, the lid shakes when it opens, the servo of the reusable bin jitters, why does the motor of the bin vibrate, is it normal that the lid jerks, lid motor makes a rattling movement, trembling lid
**A:** Usually the motor does not get enough power, or the lid moves too heavily. Since 30 December 2026 it pulls the lid with a cord in one slow movement, so it should not tremble any more. If it does, tell the staff.
Meta: about=troubleshooting,reusable_bin | title=Reusable bin guide | date=2026-12-30
Source: `firmware/SmartLab_Reusable_Bin_Modular/README.md`, `docs/hardware/reusables-node.md`

## Q: Why does the display of the reusable bin fade when the lid opens?
Also asked: LCD gets darker when the lid opens, display dims while the motor moves, reusable bin screen fades, reusable bin display flickers, why does the LCD fade when the bin opens, why does the LCD blink when the lid moves, the bin display goes dark when the lid opens, the display gets darker when the lid moves, why does the screen of the bin flicker, the LCD dims, bin display fades, screen on reusable bin dims while lid opens, is fading LCD during lid movement a bug, voltage drop from 5.04 to 4.85 volts on reusable bin, why backlight gets slightly dimmer when servo moves, display dimming on reusable box normal or broken, LCD flicker during bin lid lift, 5V shared supply dim screen, bin screen gets dim, LCD fades when lid opens, dim display reusable bin, the LCD goes dim when the bin opens, why does the screen of the bin get darker, display flickers while the lid moves, is the fading display a defect, brightness drop on the reusable bin
**A:** The motor and the display share one 5-volt supply, and the voltage drops a little while the motor pulls the lid (from 5.04 to 4.85 volts). The text stays readable, so it is not a fault.
Meta: about=troubleshooting,reusable_bin | title=Reusable bin guide | date=2026-12-30
Source: `docs/hardware/reusables-node.md`

## Q: The display of a device is empty, what should I do?
Also asked: LCD blank, display shows nothing, LCD without text, the screen of the door is black what do I do, the screen of the bin stays black, the display is black, nothing on the LCD, the screen of the bin shows nothing, the door screen is dark, I see only empty boxes on the display, the display has no text, bin display is blank or has no letters, contrast screw on the back of bin LCD, does the door colour screen have a contrast screw, what to do if device screen stays completely empty, fixing blank LCD on consumables or reusable bin, screen shows nothing troubleshooting, empty display hardware check, screen is blank, empty LCD on bin, no letters on display, contrast screw on bin, there is no text on the display of the box, the LCD is blank, the bin screen shows only light but no letters, how do I adjust the contrast, the door screen stays dark, empty screen on a device
**A:** At the two bins, turn the small contrast screw on the back of the display first. The door's colour display has no such screw. If it stays empty, tell the staff: they check the power and the wiring.
Meta: about=troubleshooting
Source: `firmware/SmartLab_Reusable_Bin_Modular/README.md`

## Q: The portal page does not open, what should I do?
Also asked: the portal does not load, the website does not load, the portal is down, I cannot reach the portal, the page of the lab does not open on my phone, the site is not reachable, I cannot open the portal, the page is not reachable, the browser says that the site cannot be reached, portal does not start, website will not load in my browser, cant reach smart lab portal page, checking lab wifi and 1 minute startup wait for portal, why is portal unreachable right now, what staff do with the launch file if portal stays down, portal page failed to load, cannot open website troubleshooting, portal wont open, website not loading, cant open lab site, page doesnt load, the website of the lab does not load, the browser says the portal cannot be reached, I can't open the page of the lab, portal is down, page not loading on my laptop, what do I do if the portal is not reachable
**A:** Check that your device is in the laboratory's network and that the laptop is on. After a start the portal needs up to a minute. If it still does not open, tell the staff: they start the missing programs with the launch file.
Meta: about=troubleshooting,portal
Source: `docs/SMART_LAB_TROUBLESHOOTING.md`

## Q: The assistant does not answer, what should I do?
Also asked: the assistant does not respond, the AI gives no answer, the chat is stuck, the assistant is not working, no reply from the assistant, you do not answer, the chat hangs, the assistant is not reacting, the assistant is loading forever, the chat window does not work, chatbot gave no reply what should I try, assistant is stuck or not responding, retrying with a short sentence or reloading page, helper bot silent troubleshooting, nothing happens when I press Ask, assistant froze what to do, fixing unresponsive chatbot, assistant not replying, chatbot stuck, bot ignores my question, helper doesnt answer, you did not answer my question, the assistant is stuck, the chat does not react, I asked something and nothing came, no answer from the assistant, the AI bubble does not respond
**A:** Ask again in one short sentence. If nothing comes back at all, reload the page or tell the staff.
Meta: about=troubleshooting,assistant | kind=CURRENT_CODE | intent=AI_assistant_and_automation,project_how_to_or_procedure
Source: `backend/app/services/assistant/service.py`

## Q: Why does the browser show a certificate warning?
Also asked: connection not private, security warning in the browser, HTTPS warning, the browser says not secure, why is there a warning about the certificate, is it safe to go on when the browser warns me, your connection is not private message, red lock in the address bar, browser says connection is not private or unsafe, why do I get a certificate error on portal, getting rid of HTTPS warning using Phone setup, local self signed certificate warning explained, security warning when opening smart lab website, how to remove browser cert popup, certificate warning reason, unsafe site warning, browser cert error, HTTPS warning popup, my browser says the connection is not private, why does it say not secure, is it dangerous to ignore the certificate warning, security warning when I open the portal, red warning page before the portal, how do I get rid of the certificate message
**A:** The laboratory uses its own certificate, because it works without the internet. Install it once from the Phone setup page and the warning disappears.
Meta: about=troubleshooting,portal | title=Security overview
Source: `docs/SECURITY.md`

## Q: What should be started for the lab to work?
Also asked: how to start everything, launch the services, start the smart lab, switch on the system, how do I start the system, what do I need to start first, how do I turn on the smart lab, which programs have to run, start everything after a reboot, how do I launch the portal, how do staff boot the whole smart lab system, order to start Docker Desktop and Smart Lab launch file, what services the launch file starts automatically, checking the status window on server laptop, morning startup procedure for lab staff, how to start all portal services, launching smart lab on laptop, what do I launch in the morning, how do I start the whole system, in which order do I start the programs, where do I double click to start everything, start the lab software, procedure for starting the server
**A:** Start Docker Desktop first and then the Smart Lab launch file with a double click. It starts the portal, cameras, face check, robot readers and the assistant, and the status window shows what is running.
Meta: about=troubleshooting,portal | title=Start guide | role=staff
Source: `docs/How_To_Run_System.md`

## Q: How do I check the whole system quickly?
Also asked: health check, system doctor, check all services, how do I see if everything works, where do I see the state of all devices, check if all devices are fine, where do I find the health page, fastest way to see if anything in lab is broken, opening Health Center with Ctrl K, quick system health check for staff, how to get an instant overview of offline parts, shortcut to check entire lab status, fast whole lab check, is there one page that shows the health of everything, how can I see at a glance whether all works, where is the Health Center, fast check of all devices, how do I do a morning check of the system, system check in one step
**A:** Open the search (Ctrl+K) and choose Health Center, or ask in Lab data "What needs attention?". Both show what is offline or needs work.
Meta: about=troubleshooting,portal | title=Start guide
Source: `docs/How_To_Run_System.md`

## Q: Why does the consumables bin lose its connection?
Also asked: consumables bin goes offline for a moment, bin loses the network, scale disconnects, packet loss of the bin, the consumables bin goes offline sometimes, why is the parts bin disconnected, connection problems of the consumables bin, the bin loses the wifi, why does consumables bin keep dropping wifi packets, packet loss comparison firmware 0.7 vs 0.8 on parts bin, 2.9 percent packet loss on consumables scale, do the other three ESP32 boards lose packets too, consumables bin unstable wifi connection, known network loss on bin node, why parts scale disconnects sometimes, the consumables bin keeps dropping its Wi-Fi, why is the parts bin offline from time to time, packet loss of the consumables bin, is the Wi-Fi of the bin unstable, did you find the reason for the lost connection of the bin
**A:** The cause is not known. With program 0.7 the bin lost 2.9 % of its network packets in three hours. With program 0.8 one check lost none in 30 minutes and another lost 14 of 600. The bin connects again by itself.
More: 2.9 % of 10,791 test packets with program 0.7; none of 1,799 and 14 of 600 with program 0.8. The other three boards lost none.
Meta: title=Known issues | kind=TESTED | date=2026-12-30 | intent=maintenance_current_issue | about=consumables_bin
Source: `KNOWN_ISSUES.md`

## Q: What happens to the count of the scale after a power failure?
Also asked: scale after a power cut, stock wrong after switching the bin off, consumables bin was without power, the count changed after the power was off, does the scale forget the count without power, the bin was unplugged is the stock still right, stock after a power cut, does a power outage mess up the consumables piece count, 0.37 g drift after two minute blackout on scale, why one piece was falsely booked after power cut, fixing piece count after electricity returns, power failure effect on bin quantity, scale off by one after blackout, rechecking stock after power loss, count wrong after power cut, scale off after blackout, power outage bin count, we had a power cut so is the count still right, does the bin forget its number without power, after the power was off one resistor is missing, can the count change when the bin is unplugged, scale count after a blackout
**A:** It can be one piece off. The bin keeps its last weight when the difference after the restart is tiny, so a single piece that was taken without power is not noticed. Count the parts once and press "Set as stock".
More: With an earlier program the scale once read 0.37 g less after about two minutes without power, and one piece was booked as taken.
Meta: title=Known issues | kind=TESTED | date=2026-12-30 | intent=maintenance_current_issue,inventory_calibration | about=consumables_bin
Source: `KNOWN_ISSUES.md`, `firmware/SmartLab_Consumable_Bin/SmartLab_Consumable_Bin.ino`

Defaults: title=Troubleshooting guide | kind=DOCUMENTED | date=2026-12-30 | intent=project_how_to_or_procedure,maintenance_current_issue | about=troubleshooting

## Q: The lid of the reusable bin does not open, what should I check?
Also asked: reusable bin lid not opening, the lid is stuck, the lid will not open, the motor does not open the lid, the reusable bin stays closed, I cannot open the reusable bin, the box does not open, the lid does not move, the bin says that the lid did not open, the cover is blocked, reusable bin lid stays shut when I want an item, why wont the borrowing box open for me, meaning of Lid did not open on reusable display, should I force the stuck bin lid open by hand, checking portal selection or NFC tag to open bin, cord check and restart when lid fails to open, troubleshooting closed reusable lid, bin lid wont open, reusable box stuck closed, lid does not open, borrowing box locked, it says lid did not open, the borrowing box does not open, I tapped the tag and the lid stayed closed, display says lid did not open, can I open the lid by hand, reusable bin will not open
**A:** First choose the item in the portal, or hold a registered tag to the bin to give something back; the lid opens only then. If it still stays closed, look in the portal whether the bin is online and tell the staff. Do not pull the lid open by force.
More: When the display says "Lid did not open", the motor pulled but the lid did not move. The staff check the cord of the lid and then restart the bin.
Meta: about=troubleshooting,reusable_bin
Source: `docs/hardware/reusables-node.md`, `firmware/SmartLab_Reusable_Bin_Modular/src/TransactionManager.cpp`

## Q: How do I open pages that are not in the side menu?
Also asked: where did the Health Center go, where is System Health, where are the sensors, where is the settings page, hidden pages, search bar shortcut, what does Ctrl+K do, a page is missing in the menu, I cannot find a page, how do I search for a page, where is the page for the sensors, where did the pages go, how do I open the Health Center, where are Health Center Sensors Reliability and Settings, using Ctrl K search to reach hidden portal pages, why are some staff pages missing from the left menu, who can open the Settings page via search, finding pages not listed in sidebar, command palette shortcut Ctrl K, reaching unlinked admin pages, where did the Settings page go, I cannot find the sensors page in the menu, how do I reach pages which are hidden, the menu is missing a page, open the Reliability page
**A:** Press Ctrl+K or click the search at the top and type the name of the page. Health Center, Sensors, Reliability and Settings are opened this way; Settings is for administrators only.
Meta: title=Portal guide | role=staff | about=portal | intent=project_how_to_or_procedure
Source: `README.md`, `frontend/src/lib/nav.ts`
