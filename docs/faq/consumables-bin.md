# FAQ: the consumables bin (counting small parts by weight)

Defaults: title=Consumables-bin counting method | kind=CURRENT_CODE | date=2026-12-29 | intent=inventory_count_method | about=consumables_bin

## Q: How do we count screws?
Also asked: how does the bin know how many screws there are, how is the number of screws worked out, screw counting, how do we count screws really, how does the bin know the number of screws, explain the counting of screws, how are screws counted by weight, what is the method for counting screws, who counts the screws, formula for counting screws in the bin, how does scale figure out screw quantity, how are screws calculated from grams, way the portal counts screws, screw counting method, how count scres, screws weight counting, how portal counts screws, screws estimate formula, explain how the number of screws is determined, how can a scale know how many screws there are, the screw counter how does it work, is every screw counted or do you weigh them, what formula gives the screw count, where does the number of screws come from, how the system estimates the number of screws from their weight
**A:** By weight. The scale weighs the container, the weight of the empty container is subtracted, and the rest is divided by the weight of one screw. Screws have their own saved calibration, separate from the resistors.
More: Pieces = (weight now − empty container) ÷ weight of one piece, rounded to a whole number. It is an estimate, not a piece-by-piece count.
Source: `backend/app/services/inventory.py`

## Q: How do we count resistors?
Also asked: resistor counting, how does the scale count resistors, how is the number of resistors calculated, how does the bin know the number of resistors, are resistors counted by weight too, explain the counting of resistors, can it count something as light as a resistor, how are resistors counted in the consumables box, way the scale estimates resistor quantity, subtracting container weight for resistors, calculating number of resistors from grams, how does smart bin know how many resistors remain, resistor counting formula, counting resistors by mass, how count resistors, resistors weight counting, resistor quantity formula, count resistors by grams, explain how the number of resistors is determined, how can you count such tiny resistors, is there a formula for the resistor count, resistor counting method, where does the number of resistors come from, how resistor quantities are estimated by the consumables scale
**A:** By weight. The scale weighs the container, the weight of the empty container is subtracted, and the rest is divided by the weight of one resistor.
Source: `backend/app/services/inventory.py`

## Q: How does the consumables bin count stock?
Also asked: how does the consumables bin work, how is stock calculated, how does the bin calculate the number of parts, explain the consumable bin, counting method, how are parts counted, how does it count, how does the scale know how many there are, how does the bin know how many parts are left, how does the parts bin work, how does the scale know the number of pieces, principle of the counting, explain counting by weight, what is the idea of the consumables bin, how does the parts scale estimate quantity, explain weight based stock counting, when does the consumables number update, formula from total weight to piece count, how consumables bin tracks remaining items, weight minus container divided by piece mass, consumables counting principle, how parts bin counts, consumables weight count, bin estimates stock, how scale counts parts, what is the principle behind the consumables bin, how does the small parts bin know what is left, how do you measure the stock without counting by hand, explain the stock measurement, how is the stock number calculated, working principle of the parts bin, how the consumables bin converts a weight reading into a stock estimate
**A:** It weighs the parts. Weight now minus the empty container, divided by the weight of one piece, gives the number of pieces. It is an estimate that is updated whenever the weight settles.
Source: `backend/app/services/inventory.py`

## Q: Does the bin count each part individually?
Also asked: does the sensor count every piece, are parts counted one by one, is there a camera that counts parts, does it count piece by piece, is every screw counted one by one, does a sensor see each part, is it a real count or a calculation, is there an optical counter for each screw, does the bin detect every single piece separately, piece by piece counting vs total weight, does scale count items one by one, why is bin quantity an estimate, individual piece sensor in bin, how bin measures total rather than single pieces, count one by one, does bin count each screw, single piece counter, individual screw sensor, does it look at every single piece, is there a sensor that counts the parts one by one, are the pieces counted or just weighed, does the consumables bin have a camera that counts, is the count a real count, whether the bin detects every individual component separately
**A:** No. It only measures the total weight and calculates the number of pieces from it.
Source: `backend/app/services/inventory.py`

## Q: Can the bin measure the value of a part?
Also asked: does the bin measure resistance, does the bin measure the capacitance, can the bins measure the voltage of a part, did the bin measure the capacitance or count the capacitors, does the scale know the resistance of a resistor, what does the consumables bin measure, can the bin tell a 10k resistor from a 1k resistor, does the bin know the resistance, does the scale know which value the resistor has, can it sort resistors, can the scale tell a 10k resistor from a 1k resistor, does bin test electrical resistance or capacitance, can smart bin measure voltage or current, how does bin know part values like 100 nF, electrical testing inside parts box, does bin check component specs, measuring ohm value in bin, measure resistor ohms, test 10k resistor in bin, does bin check resistance, check part value, does the bin check the resistance of the resistors, could the bin sort resistors by their value, can it tell a 1k from a 10k resistor, does the box measure ohms, can the bin check if a capacitor is still good, whether the scale measures an electrical property or only mass
**A:** The bins only measure weight, not resistance, capacitance, voltage or current. A value such as 10 kΩ or 100 nF is only the name that staff gave the item.
Meta: kind=DOCUMENTED
Source: `docs/hardware/NODE_LCD_AND_UNIT_MAPPING.md`

## Q: What is a load cell?
Also asked: load cell meaning, how does a load cell work, what is under the scale, what is the sensor under the platform, how does the scale measure weight, what is a weighing cell, which sensor weighs the parts, explain what a load cell is simply, how does the metal weight sensor in the bin work, what bends inside the scale to measure grams, weight transducer used in both bins, meaning of load cell hardware, how bins sense mass, what is the scale sensor called, how does the weighing sensor work, what do you call the metal bar in the scale, explain a load cell to a visitor, what is inside the scale, principle of the weight sensor, what a load cell measures
**A:** A piece of metal that bends a tiny bit under weight, with sensors that turn this into an electrical signal. The two bins use one as their scale.
Meta: title=Consumables-bin hardware guide | kind=DOCUMENTED
Source: `docs/hardware/consumables-node.md`

## Q: What does the HX711 do?
Also asked: how does the HX711 work, load cell amplifier, HX711 module, how is the weight measured, what is the HX711, why do you need an HX711, which chip reads the load cell, what is the amplifier of the scale, purpose of the HX711 chip in the bin, what converts the load cell signal for ESP32, amplifier board between scale and microcontroller, role of HX711 module, how ESP32 reads tiny load cell voltage, digital converter for the bin scale, what HX711 does, what is this little HX711 board for, why does the load cell need an amplifier, which chip reads the scale, how does the weight signal get into the ESP32, role of the HX711, purpose of the amplifier board, what the HX711 amplifier does for the scale
**A:** It amplifies the very small signal of the load cell and turns it into a digital number. The ESP32 board averages these numbers and calculates the weight.
Meta: title=Consumables-bin hardware guide | kind=DOCUMENTED
Source: `docs/hardware/consumables-node.md`

## Q: What does tare mean?
Also asked: tare weight, empty container weight, what is the tare, what is tare, what does zeroing mean, why is the empty weight subtracted, meaning of tare weight, what is the empty mass, what is tare weight on the scale, why subtract the empty box weight, meaning of tare in consumables bin, ignoring the plastic container mass, tare explanation for new student, how scale excludes container weight, empty tray subtraction, what do you mean by tare, explain the word tare, why is the empty glass weighed, what is the tare weight, how is the weight of the container taken away, meaning of tare, what the tare value represents during scale calibration
**A:** Tare is the weight of the empty container. It is subtracted so that only the parts are counted.
Meta: intent=inventory_count_method,inventory_calibration
Source: `backend/app/services/inventory.py`

## Q: Why do we need a unit mass?
Also asked: what is the unit mass for, weight of one piece, why does the bin need the weight of one part, why must the bin know the weight of one piece, what is a unit mass, what is the weight per piece for, how does the bin get the weight of one screw, what is unit mass in the consumables bin, why must we store weight of a single piece, converting grams to piece count, meaning of one piece weight, why scale needs unit mass, turning grams into item quantity, role of unit weight, why does the system want to know the weight of one piece, what is the unit weight used for, what does unit mass mean, why must I weigh a few pieces first, reason for the piece weight, what turns grams into pieces, why a separate average mass is needed for each item type
**A:** The scale only knows grams. The unit mass, the weight of one piece, turns the grams into a number of pieces.
Meta: intent=inventory_calibration,inventory_count_method
Source: `backend/app/services/inventory.py`

## Q: What happens if the unit mass has not been configured?
Also asked: bin without calibration, uncalibrated bin, no unit weight set, count without calibration, the bin shows no number of pieces why, why does it say not calibrated, what happens without a calibration, can it count an item that was never calibrated, what if no unit mass is saved for an item, bin without single piece weight configured, does scale guess pieces if unit mass is missing, grams only mode in consumables bin, behaviour before unit weight is set, unconfigured unit mass result, stock booking without unit mass, there is only a weight and no number of pieces, why does the item show grams instead of pieces, the piece weight is missing so what now, does an item without a calibration still work, item was never calibrated so what is shown, what the bin displays before an item unit mass has been configured
**A:** Then no number of pieces is shown, only the weight, and changes are booked in grams. Nothing is guessed.
Meta: intent=inventory_calibration,inventory_count_method
Source: `backend/app/services/inventory.py`

## Q: How accurate is the piece count?
Also asked: can the count be wrong, how reliable is the stock estimate, how reliable is the estimate, how exact is the number of parts, precision of the scale, can the piece count be wrong, how sure is the number of pieces, how exact is the scale, how far can the count be off, can I trust the number of screws, error of the piece count, is the count always right, precision of the consumables bin, can I trust the bin piece count to be exact, why does resistor count jump by one when bumped, scale stability 0.025 g noise, was the consumables scale checked against a lab balance, accuracy limits of counting light parts, how precise is the weight estimate, reliability of consumables piece count, is screw count exact, resistor count off by 1, how accurate is bin count, how reliable is the number of parts, can the count be wrong by a few pieces, what is the error of the piece count, how precise is the weighing, can I trust the number of resistors on the display, accuracy of the consumables scale, how the accuracy of the estimated piece count is assessed
**A:** It is an estimate. In the bench test all five stock changes were booked with the right number of pieces. The pieces differ a little in weight, though, and with very light parts such as resistors a small knock can shift the number by one. The ± behind the number shows this uncertainty.
More: The scale itself is steady: a still bin varied by about 0.025 g, one eighth of a resistor. It has not been compared with a reference scale.
Meta: title=Consumables-bin tests | kind=TESTED | date=2026-11-21 | intent=inventory_count_method,test_result_or_metric
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: What does the plus-minus next to the count mean?
Also asked: uncertainty band, what does ± mean, error of the count, why is there a plus minus sign, what does ± mean at the stock, why does it say plus minus two, what is the uncertainty of the count, meaning of the number after the plus-minus sign, what is the plus minus number beside stock count, why does it say plus or minus 1 piece, uncertainty symbol next to screw count, meaning of error margin on consumables card, what causes the plus minus range, reading the plus minus estimate, stock uncertainty indicator, what is the plus minus sign behind the stock number, why is there a tolerance next to the count, what does plus minus one mean on the bin, what does the uncertainty of the count tell me, the ± behind the pieces, what the plus-minus range beside an estimated count represents
**A:** It shows how much the scale's measured noise could change the number: at least one piece.
Meta: intent=inventory_calibration,inventory_count_method
Source: `backend/app/services/inventory.py`

## Q: What is the difference between a refill and a withdrawal?
Also asked: refill or withdrawal, how does the bin know that parts were taken, stock going up or down, what is a refill, what is a withdrawal, how does the bin know that parts were added, adding parts or taking parts, does it notice when I refill, refill versus withdrawal in consumables log, how does bin tell adding parts from taking parts, weight increase vs weight drop meaning, what gets recorded when parts are added or removed, difference between restocking and taking out, how stock movements are labelled, refill and withdrawal explained, when is a change a refill and when a withdrawal, how does the bin tell adding from taking, what is booked when I put new parts in, what does withdrawal mean in the stock list, refill versus withdrawal, how a stock refill differs from a stock withdrawal
**A:** A refill is a rise of the weight because parts were added. A withdrawal is a drop because parts were taken. Both are booked with the time and the number of pieces.
Source: `backend/app/services/inventory.py`

## Q: What happens when the load cell is noisy?
Also asked: unstable weight, vibration at the scale, weight jumps, noisy readings, somebody touches the scale, the weight jumps around, what if the scale is unsteady, why does the number of pieces flicker, what does vibration do to the scale, the reading of the scale is not stable, how does scale ignore vibrations and bumps, why does a quick knock not book fake withdrawals, two consecutive matching readings rule, averaging noisy load cell values, filtering out scale jitter, preventing false counts from table vibration, noisy sensor handling in bin, how do you filter the noise of the scale, what if somebody bumps into the table with the bin, does shaking the table change the stock, how do you handle an unstable weight signal, do vibrations lead to wrong bookings, noise handling of the scale, what the system does when the load-cell signal is unstable
**A:** The board averages its readings and sends only stable ones. A change is booked only when two readings in a row agree on a whole number of pieces, so a short disturbance changes nothing.
Source: `backend/app/services/inventory.py`

## Q: How does the system avoid treating an offline scale as zero stock?
Also asked: scale offline and stock, does an offline sensor mean zero, stock when the bin is not reporting, does the stock go to zero when the scale is off, what does the portal show when the bin is offline, is an offline bin shown as empty, scale switched off and the stock, offline consumables bin does it show zero stock, why is last stock still visible when scale disconnects, how portal avoids false empty alert when bin is off, stale stock display during bin outage, what happens to part count if scale loses wifi, offline scale zero bug prevention, disconnected bin stock behaviour, the scale lost its connection so is the stock zero now, how do you prevent a dead scale from showing an empty stock, what number do you show when the scale is offline, scale is off but the stock is still displayed, stock value during a failure of the scale, how the portal avoids showing zero stock when a scale is offline
**A:** An offline scale is never counted as zero. The last known number stays and is marked as old until the scale reports again.
Meta: intent=offline_and_failure_behavior,inventory_count_method
Source: `backend/app/services/inventory.py`

## Q: Can the same scale be used for screws and resistors?
Also asked: several items on one scale, can I put screws on the resistor scale, one scale for different parts, can one scale count different parts, do I need a second scale for resistors, can I put screws and resistors on the same bin, how many kinds of parts can the bin count, can I weigh both screws and resistors on one bin, switching containers on the same consumables scale, do I have to recalibrate when swapping screws to resistors, using one scale for multiple part types, changing active item on consumables scale, one scale two items, reusing scale across part kinds, screws and resistors one scale, same scale two parts, reuse scale different items, can one bin be used for several kinds of parts, may I put resistors on the scale where the screws were, do screws and resistors share one scale, is one scale enough for all items, using the scale for a different part, whether one scale can be calibrated for both screws and resistors
**A:** Yes, one kind at a time. Each kind has its own saved calibration, so choose the right item in the portal when you change the container.
Meta: intent=inventory_calibration,inventory_count_method
Source: `backend/app/services/inventory.py`

## Q: What do I do when I change the item on the scale?
Also asked: change from screws to resistors, switch the item, what if I change to resistors, select another item, I put other parts on the scale what now, how do I switch from screws to resistors, how do I tell the bin that there is another item, change the part on the scale, new container on the scale, steps to swap the box on the consumables scale, switching from screws container to resistors container, how to change which part is being weighed, do I need fresh calibration after swapping item, procedure when placing a different part tray, changing the selected consumable in portal, swapping part containers on bin, change container on scale, switch screws to resistors, swap active part in portal, changing bin item, I put the screws on instead of the resistors so what do I have to do, how do I switch the bin from resistors to screws, do I have to calibrate again after swapping the glass, the container was changed so what now, changing over to another part, what to change in the portal when the item on the scale is replaced
**A:** Select the new item on the Consumables page and put its container on the scale. The saved calibration of that item is then used, so you do not have to calibrate again.
Meta: intent=inventory_calibration,project_how_to_or_procedure
Source: `backend/app/services/inventory.py`

## Q: Does the bin know which item is inside?
Also asked: can the bin tell two different screws apart, can the scale tell different parts apart, can the bin recognise the parts, does the scale see what is in the container, does the scale recognise what is in it, how does the bin know if there are screws or resistors, can the bin detect the wrong item, does it notice when I put in something else, does the scale automatically detect which part I put on it, can bin recognise screws versus resistors by itself, who tells the portal what container is on the scale, automatic item recognition on consumables scale, does consumables box read RFID tags, must staff pick the active consumable manually, item selection on consumables bin, does bin know whats inside, auto detect screws, bin recognise part type, manual item pick, does the bin recognise what I put in, will the scale notice that these are screws and not resistors, how does the box know the kind of part, can the consumables bin identify the item by itself, who tells the bin what is inside, how the consumables bin determines which item is being weighed
**A:** No. The scale only measures weight. Somebody selects the item in the portal.
Source: `backend/app/services/inventory.py`

## Q: Can the weight of one item be used for another item?
Also asked: same unit mass for all parts, use the resistor weight for screws, share the unit mass between items, do all screws weigh the same for the bin, can I use the calibration of M3 screws for M4 screws, is one calibration enough for all parts, can I copy the weight from another item, do screws share calibration with resistors, can I reuse screw unit weight for resistors, sharing one calibration across different parts, why each consumable needs its own unit mass, using another items weight setting, does one piece weight work for every part, separate calibrations per part type, why unit mass cannot be copied, copy screw weight to resistors, same unit mass two items, share calibration between parts, are the calibration values shared between parts, can I use the screw calibration for the resistors, does a resistor weigh the same as a screw for the system, reuse the piece weight of another item, whether one component mass can be reused to estimate a different component
**A:** No. Every kind of part has its own weight, so each one needs its own calibration.
Meta: intent=inventory_calibration
Source: `backend/app/services/inventory.py`

## Q: How much weight can the scale carry?
Also asked: maximum load, maximum weight of the scale, load cell capacity, how heavy may the container be, what is the maximum weight, is 2 kg too much for the scale, can the scale be overloaded, what happens with too much weight on the scale, maximum load of the consumables scale, heaviest weight allowed on the bin, does the 1 kg limit include the plastic box, weight capacity of the scale, how many grams can I put on the bin, overload limit of consumables scale, max weight on platform, max weight on bin, 1 kg scale limit, how heavy can bin hold, scale overload grams, what is the maximum load of the bin, can I put two kilos on the scale, is the scale overloaded at some point, capacity of the scale, weight limit of the consumables bin, what maximum load is specified for the consumables scale
**A:** Up to 1 kg in total, container included.
Meta: title=Consumables-bin hardware guide | kind=DOCUMENTED
Source: `docs/hardware/consumables-node.md`

## Q: How do I use the consumables bin?
Also asked: how do I refill the bin, how do I put parts back, add new parts to the bin, take parts from the bin, how to take screws or resistors, using the parts bin, how do I use the parts bin, what do I have to do at the consumables bin, instructions for the consumables bin, how do I add a new item to the bin, how do I work with the scale, what do I do when I need some screws, instructions to take parts from consumables bin, how long to wait after taking screws, do I leave the tray on the platform, student guide to using parts bin, how to add or grab parts properly, waiting 2 or 3 seconds for bin display, normal use of consumables scale, how take screws, using consumables box, leave tray on scale, wait for count settle, I want to take a few screws so what do I do, how do I take parts correctly, instructions for the consumables bin please, do I have to press anything when I take parts, how long do I wait after taking a part, using the parts bin as a new student, how a student should use the consumables bin
**A:** Just take or add parts and leave the container on the scale. Wait two or three seconds until the number on its display settles.
Meta: intent=project_how_to_or_procedure | title=Consumables-bin hardware guide | kind=DOCUMENTED
Source: `docs/hardware/consumables-node.md`

## Q: How do I record a physical stock count?
Also asked: enter a manual count, counted by hand, correct the stock, where do I type the counted number, I counted the parts by hand where do I enter it, how do I correct the number of pieces, how do I set the stock, how do I tell the portal the real number, the number in the portal is not the real number, how to enter a manual stock check, difference between Physical count Record and Set as stock, does recording physical count overwrite portal stock, saving a hand count for comparison, how to fix portal stock number manually, manual inventory audit button, Record vs Set as stock, manual stock count, Physical count vs Set as stock, fix stock by hand, record hand count, I counted the parts by hand so where do I enter it, how do I correct the stock number, where is the field for the physical count, how can I set the stock manually, does my own count change the stock, enter a manual stock take, how staff record a manual stock count for comparison
**A:** Open Equipment & devices, then Consumables, and open the item. Type your number under "Physical count" and press "Record". It is kept next to the estimate for comparison and does not change the stock. To change the stock, type the number on the item's card and press "Set as stock".
Meta: intent=project_how_to_or_procedure,inventory_calibration
Source: `frontend/src/pages/Inventory.tsx`, `backend/app/api/routes/inventory.py`

## Q: How do I zero the scale?
Also asked: set the scale to zero, zero scale button, the empty scale does not show zero, reset the scale, how do I reset the scale to zero, where is the zero button, set the scale to 0, make the scale show zero, when do I have to zero the scale, how do I rezero the consumables scale, steps for Zero scale container off button, does the empty bin ever auto zero itself, when does automatic 5 second zeroing happen, tare reset when platform is empty, zeroing without booking a stock transaction, resetting empty scale drift, zero the scale, tare empty scale, auto zero 5 seconds, how do I set the scale to zero, can the scale zero itself, what must I do before pressing zero, how do I tare the empty platform, reset the scale to zero, how to tare or zero the weighing platform
**A:** Take the container off the platform, wait a few seconds and press "Zero scale (container off)" on the item's card. It works only when the scale is empty, still and not far from zero. Nothing is booked; the next weight with the container is the new starting point.
More: A small error of the empty scale is also corrected by itself: after about five steady seconds with nothing on the platform the bin sets its own zero.
Meta: intent=project_how_to_or_procedure,inventory_calibration
Source: `frontend/src/pages/Inventory.tsx`, `backend/app/services/inventory.py`

## Q: What happens when a part runs low?
Also asked: when should I refill the bin, when do I have to add new parts, low stock, reorder level, what happens when stock is low, when must parts be ordered, what if there are only a few screws left, does the portal tell us when to order, who is told when parts run out, what does low stock mean, is there a warning before the bin is empty, low stock warning in consumables bin, when do staff get notified a part is almost gone, what is reorder level, does low stock alert clear after refilling, notification when screws run out, how reorder threshold works, automatic refill alert, screws running low, low stock alert, reorder threshold bin, refill warning, do I get told when the screws are nearly gone, is there a warning for low stock, who is informed when parts are running out, what is the reorder level for, stock below the limit, what warning appears when a stored component quantity becomes low
**A:** When the number falls to the item's reorder level, the staff get a message in the portal. The message closes itself after a refill.
Meta: intent=inventory_current_estimate,AI_assistant_and_automation
Source: `backend/app/services/inventory.py`

Defaults: title=Consumables-bin calibration | kind=CURRENT_CODE | date=2026-12-29 | intent=inventory_calibration | about=consumables_bin

## Q: How do I calibrate the consumables bin?
Also asked: how do we calibrate the consumables bin, calibration steps, guided calibration, how to set up a new item on the scale, calibrate the scale, what does the calibration procedure say, how do I teach the bin a new part, how is the scale calibrated, what do I need for the calibration, how do I start the calibration, how many pieces do I need for the calibration, calibration of the consumables scale step by step, step by step consumables scale calibration, four steps of guided calibration on Consumables page, how to teach the bin a new part weight, calibrating container tare and piece mass, guided wizard for consumables calibration, setting up unit weight for new screws, how to calibrate parts scale, calibrate parts scale, guided calibration steps, teach bin new screw weight, setup consumables scale, walk me through the calibration of the scale, what are the calibration steps, I have to calibrate the bin so how do I begin, guided calibration for the consumables, how does the bin learn the weight of one screw, how to calibrate the consumables weighing system
**A:** Start the guided calibration on the Consumables page and follow the bin's display: 1. empty the platform and wait for zero, 2. put the empty container on, 3. add a known number of pieces, 4. type that number in the portal. The bin then knows the weight of one piece.
Source: `backend/app/services/bin_calibration.py`

## Q: How often must the bin be calibrated?
Also asked: when do I have to calibrate again, new calibration needed, recalibrate the scale, how long is a calibration valid, do I have to calibrate every day, is a new calibration needed after moving the bin, when is a recalibration needed, does the calibration get lost, how often do I need to recalibrate the scale, do I calibrate every morning, when is a new calibration actually required, keeping saved calibration per item, calibration frequency for consumables bin, when must staff recalibrate, recalibration rules, how often recalibrate, recalibrate every day, when calibrate bin again, is the calibration needed every day, does the calibration expire, is a new calibration necessary after a refill, calibration interval of the scale, how frequently does the staff have to calibrate the scale, when the consumables bin should be calibrated again
**A:** Only for a new kind of part or a different container, or when the count is clearly wrong. A saved calibration is kept for every item.
Source: `backend/app/services/bin_calibration.py`

Defaults: title=Consumables-bin tests | kind=TESTED | date=2026-11-21 | intent=test_result_or_metric | about=consumables_bin

## Q: How exactly were the parts booked in the test?
Also asked: test of the consumables bin, bin test result, stock changes booked on 21 November, was the bin tested, how good was the bin in the test, were all withdrawals booked right, result of the test with the parts scale, how many of the changes were recognised, what happened in the 21 November consumables bench test, five stock changes tested on the parts scale, bench results minus 3 plus 1 minus 6 pieces, how accurately were test withdrawals recorded, evidence from consumables accuracy test, bench validation of piece booking, results of parts counting test, what changes were made in the bench test of the bin, did the stock test book the right numbers, give me the result of the consumables test, how many bookings were checked in the bin test, exact numbers from the stock test, how stock additions and withdrawals were recorded during the experiment
**A:** All five changes were booked with the right number: −3, +1, +1, +1 and −6 pieces (bench test, 21 November 2026).
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

Defaults: title=Consumables-bin guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure,inventory_count_method | about=consumables_bin

## Q: Do I have to register when I take screws or resistors?
Also asked: how do I take 5 screws, do I have to tell someone when I take parts, may I just take resistors, do I need to register parts, do I need to write down how many screws I took, can I just take a screw, do I have to log the parts I take, how do I get a few resistors, is there a form for taking parts, must I ask before I take parts, do I need to sign or click anything before taking screws, must a student log in before grabbing resistors, can I lift the box take screws and set it back, automatic booking when taking consumables, do you scan a badge for the consumables bin, self tracking when grabbing small parts, taking screws without manual registration, must i log taking screws, register before taking resistors, just grab screws, automatic screw logging, do I have to sign for a resistor, must I log in before I take screws, can I just grab a few resistors, is it necessary to write down what I take, do I need to tell the portal when I take small parts, whether a student must identify themselves before taking consumable parts
**A:** No. Take the parts and leave the container on the scale, or lift the container, take them and put it back. The bin counts the part that is selected in the portal and records the change by itself.
Source: `backend/app/services/inventory.py`

## Q: What happens if parts are taken when nobody is inside the lab?
Also asked: unattended withdrawal, unattended stock change, parts removed with no door entry, stock changed but nobody was in the lab, parts disappeared at night when the lab was empty, parts are missing and nobody was there, who took parts when the lab was empty, what does unattended withdrawal mean, stock went down without anybody inside, is somebody accused when parts are missing, someone took screws while nobody signed in at the door, stock drop with no active lab visit, does portal blame someone when room is empty, unattributed withdrawal alert to staff, what happens to parts taken outside a visit, anonymous stock change warning, withdrawal when lab is empty, parts taken empty room, screws missing nobody inside, unattributed stock drop, somebody took parts and nobody was registered inside, what does the system do when stock disappears with an empty lab, does the bin report theft, parts vanished overnight so what happens, stock change without anybody in the room, what the inventory record does when stock is removed while nobody is recorded inside
**A:** The change is recorded without a person, and the staff get a message to check it. It is a reason to look, not an accusation.
Meta: intent=inventory_count_method,AI_assistant_and_automation
Source: `docs/automation/workflow-inventory.md`, `backend/app/services/inventory.py`

## Q: The scale does not go to zero, what should I do?
Also asked: the scale does not tare, zero scale does not work, the scale is not settled, the empty scale shows a weight, why does the scale not zero, the scale shows a few grams although nothing is on it, the empty scale is not at zero, why is the zero button refused, zeroing does not work, the scale shows minus, there is nothing on the scale but it shows grams, the scale will not reset, Zero scale button refuses to work, why will the consumables scale not zero, 60 g limit on zeroing empty scale, 3 minute fresh reading rule for zero scale, scale readings jumping wildly loose wire, troubleshooting empty bin drift over 60 grams, fixing stuck zero on parts bin, scale wont zero, Zero scale refused, empty scale over 60g, scale jumps loose wire, the empty scale shows 40 grams so what do I do, scale will not tare, the zero button is refused, the display does not show zero with nothing on it, why can't I zero the scale, scale stuck at a number when empty, what to check when the scale reading does not return to zero
**A:** Take the container off, check that nothing touches the platform, and wait until the number stands still. Then press "Zero scale (container off)". It is refused while the number moves, without a reading from the last 3 minutes, or when the empty scale is more than 60 g from zero.
More: If the empty scale jumps by several grams, a wire of the load cell may be loose, or something touches the platform. | After a part of the scale was replaced, the staff set the zero and check the calibration again.
Meta: role=staff | about=troubleshooting,consumables_bin
Source: `firmware/SmartLab_Consumable_Bin/SmartLab_Consumable_Bin.ino`, `backend/app/api/routes/inventory.py`, `backend/app/services/inventory.py`, `frontend/src/pages/Inventory.tsx`

## Q: What do "SCALE IS EMPTY" and "WEIGHT TOO LOW" on the consumables bin mean?
Also asked: consumables bin says scale is empty, parts scale shows weight too low, why does screw bin display weight too low check, meaning of scale is empty on parts box, consumables LCD says weight too low, bin display replaced count with scale is empty
**A:** "SCALE IS EMPTY" appears when the container is lifted off the platform, so nothing is booked until you put it back. "WEIGHT TOO LOW" means something is on the platform, but it weighs less than the empty container for the selected item, so either the wrong container is on the scale or the zero needs checking.
Meta: title=Consumables bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=inventory_count_method | about=consumables_bin
Source: `backend/app/services/inventory.py`

## Q: What do "OVER 1000 g!" and "NOT CALIBRATED" on the consumables bin mean?
Also asked: consumables bin says over 1000 g, parts scale displays not calibrated, why does screw bin say over 1000 g, consumables LCD says streaming, bin screen shows not calibrated, overload message on consumables display
**A:** "OVER 1000 g!" means the load on the platform exceeds the 1 kg rating of the scale and readings are not reported until weight is removed. "NOT CALIBRATED" means the board has no saved calibration factor yet and needs staff calibration before it can report grams or pieces.
Meta: title=Consumables bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=inventory_calibration | about=consumables_bin
Source: `firmware/SmartLab_Consumable_Bin/SmartLab_Consumable_Bin.ino`

## Q: What do "Weighing..." and "Hold still..." on the consumables bin mean?
Also asked: consumables bin says weighing, parts scale shows hold still, why does screw box say weighing on LCD, hold still message during calibration, consumables screen stuck on weighing, meaning of weighing on consumables display
**A:** "Weighing..." means the weight on the scale is still changing after parts were moved or bumped; do not touch the box until the reading settles. "Hold still..." appears during guided calibration while the scale waits for a steady reading before saving the step.
Meta: title=Consumables bin display messages | kind=CURRENT_CODE | date=2026-12-30 | intent=inventory_count_method | about=consumables_bin
Source: `firmware/SmartLab_Consumable_Bin/SmartLab_Consumable_Bin.ino`

## Q: What does the display of the consumables bin show?
Also asked: what can I read on the small parts bin, meaning of the two lines on the bin display, what stands on the LCD of the scale, does the bin display the weight, information on the consumables display, what is written on the screen of the parts bin
**A:** The first line is the name of the item. The second line is the weight and the estimated number of pieces; while the weight is still moving it says so.
Meta: title=Display of the consumables bin | kind=DOCUMENTED | date=2026-12-30 | intent=inventory_count_method | about=consumables_bin
Source: `docs/hardware/consumables-node.md`

## Q: Which scale parts do the bins use?
Also asked: what is the load cell rated for, which weighing sensor is built in, do both bins have the same scale, type of the load cell, hardware of the scales, what amplifier belongs to the load cell
**A:** Each of the two bins has a load cell for up to 1 kg and an HX711 amplifier.
Meta: title=Parts of the bins | kind=DOCUMENTED | date=2026-12-30 | intent=inventory_count_method | about=consumables_bin
Source: `docs/hardware/BILL_OF_MATERIALS.md`

## Q: What if I use another glass or container on the scale?
Also asked: can I change the glass of the resistors, the original container broke, does a heavier container matter, new container for the same screws, I replaced the jar on the scale, may I swap the glass
**A:** Then the count is wrong until the item is calibrated again, because the saved container weight belongs to one container. Ask the staff to run the guided calibration.
Meta: title=Known limits of the consumables bin | kind=DOCUMENTED | date=2026-12-30 | intent=inventory_calibration | about=consumables_bin
Source: `KNOWN_ISSUES.md`
