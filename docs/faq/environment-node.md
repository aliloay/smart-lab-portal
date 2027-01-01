# FAQ: the environment node (temperature, humidity, gas, flame, motion)

Defaults: title=Environment node guide | kind=DOCUMENTED | date=2026-11-30 | intent=environment_current_reading,system_architecture | about=environment_node

## Q: What does the environment node measure?
Also asked: which sensors are in the environment node, what can the room sensors measure, sensors in the lab, what does the environment node do, how does the environment node work, what is in the environment box, what does the climate box do, what can the environment node detect, purpose of the environment node, five readings from the environment sensor box, does the environment box turn on AC or alarms, what room conditions does env node monitor, capabilities of the environment node, list of sensors inside environment box, does env node control any actuator, what environment box tracks, which values come from the environment node, what is this sensor box measuring, what does the room sensor detect, list the sensors of the environment node, what is monitored in the room air
**A:** Temperature, humidity, smoke or gas, flame and motion. It only watches the room; it switches nothing.
Source: `docs/hardware/environment-node.md`

## Q: How is the temperature measured?
Also asked: how is the humidity measured, which sensor measures temperature, temperature sensor type, DHT22, which sensor measures the temperature, where does the temperature value come from, how do you get the humidity, what is a DHT22, how is the room climate measured, which sensor reads room temperature and humidity, what is DHT22 used for in the lab, how room temperature is measured, temperature and humidity sensor model, how DHT22 sends readings to portal, sensor inside environment box for climate, temperature measurement hardware, which sensor gives the temperature, what thermometer do you use, is it a DHT11 or a DHT22, how do you measure the humidity, sensor for temperature and humidity
**A:** A DHT22 sensor in the environment node measures temperature and humidity every few seconds and sends the values to the portal.
Source: `docs/hardware/environment-node.md`

## Q: How often does the environment node send values?
Also asked: measuring interval, update rate of the sensors, how often is the temperature updated, how fresh are the sensor values, every how many seconds do you measure, measuring interval of the environment node, how fast do new values appear, reporting interval of environment node, how many seconds between normal room readings, do flame and gas alerts wait 10 seconds to send, how quickly danger signals arrive from env box, update frequency of temperature and humidity, immediate sending for fire or smoke, environment node send rate, what is the sampling interval of the room sensors, how often are temperature values refreshed, every how many seconds do I get a new room value, is a gas alarm sent immediately, update rate of the environment node
**A:** Every 10 seconds. A change such as a flame or gas is sent at once.
Meta: kind=CURRENT_CODE
Source: `firmware/SmartLab_Environment_Node/env_config.h`

## Q: How does the smoke and gas sensor work?
Also asked: what is smoke detection, how is smoke detected, how does the gas sensor work, how does the MQ-2 work, how does the lab detect smoke, which sensor detects smoke, what is the MQ-2, which gases can the sensor detect, how does it notice gas, explain the gas sensor, is it a smoke detector, which sensor detects smoke and combustible gas, how does MQ2 learn clean air baseline, can MQ2 identify whether it is methane or smoke, working principle of smoke sensor, auto baseline on MQ2, smoke and gas detection method, which gas sensor is built in, what does the MQ-2 react to, how do you detect gas leaks, can the sensor tell methane from smoke, principle of the MQ-2, how is smoke detected in the room
**A:** An MQ-2 sensor in the environment node reacts to smoke and to gases that can burn. After switching on, the node learns the normal level of the air and warns when the sensor reads clearly more. It cannot tell which gas it is.
Meta: intent=system_architecture,environment_alert_status | about=environment_node,smoke
Source: `docs/hardware/environment-node.md`

## Q: How does the flame sensor work?
Also asked: what is flame detection, how is a flame detected, how is fire detected in the lab, how does the lab detect fire, which sensor detects fire, does the flame sensor see fire or heat, what is the flame sensor, how does the flame detector spot fire, five infrared channels on flame sensor, why are there five little sensors looking different ways, how flame board notices infrared light, working principle of flame sensor, multi direction IR flame detection, how fire sensor reacts, what principle does the flame detection use, how can a sensor see fire, why does the flame module have five eyes, which wavelength does the flame sensor react to, does the flame sensor use infrared, how is a fire recognised by the box
**A:** Five small light sensors in the environment node look for the infrared light of a flame, each in another direction. When one of them sees it, the node reports a flame at once.
Meta: intent=system_architecture,environment_alert_status | about=environment_node,flame
Source: `docs/hardware/environment-node.md`

## Q: What does a flame warning mean?
Also asked: meaning of the flame alert, flame sensor, which sensor produces the flame warning, flame detected what now, why is there a flame alarm, why does the flame sensor go off without a fire, flame alarm because of a flashlight, torch or phone light triggers the flame sensor, sunlight on the flame sensor, false flame alarm, can sunlight trigger the flame sensor, there is a flame alert what does it mean, is a flame warning always a fire, why did the flame sensor go off, could a flame warning be a false alarm, the portal reports a flame, why did a flame alert go off when there is no fire, can bright sunlight or lamps trigger flame warning, what should I do when flame alert appears, false flame trigger from room lighting, is flame alert a real certified fire alarm, interpreting flame sensor warning, flame warning action steps, false fire alarm sunlight, lamp triggered flame alert, flame warning no fire, the portal says flame detected but I see nothing, could sunlight cause a flame alarm, is a flame warning always a real fire, why is there a flame warning in an empty room, meaning of the flame message
**A:** The environment node's flame sensor saw infrared light like that of a flame. Sunlight or a lamp can cause it too, so check the room at once. It is not a certified fire alarm: in a real fire follow the building's procedure.
Meta: intent=environment_alert_status | about=environment_node,flame
Source: `docs/hardware/environment-node.md`

## Q: What should I do if there is a fire?
Also asked: what do I do in case of fire, in case of fire, what do I do in a fire, how do I react to a fire, where do I go when there is a fire, fire emergency, instructions for a fire, what if I see smoke, what if I smell gas, it is burning, fire in the lab, there is smoke in the lab what should I do, emergency in the lab, fire procedure, what do I do when something burns, how do I behave in a fire, fire in the lab what do I do, whom do I call in a fire, where do I go in a fire, emergency steps for a fire, emergency steps if real fire breaks out in lab, should I check the portal first during a fire, building fire procedure vs smart lab sensor, who can activate portal evacuation alarm, what to do if something catches fire, real fire safety instructions, fire evacuation rule, real fire in lab, what do if fire, fire safety steps, there is a fire so what do we do, what is the right behaviour during a fire, I see flames so what now, fire in the lab what should I do, how do I act if something burns in here, fire procedure for the lab
**A:** Leave the lab at once, warn the others and follow the building's fire procedure. Do not wait for the portal: the sensor box is not a certified fire alarm. An administrator can also start the evacuation alarm on the Emergency page.
Meta: intent=project_how_to_or_procedure,environment_alert_status | about=environment_node,flame
Source: `docs/hardware/environment-node.md`, `frontend/src/pages/Emergency.tsx`

## Q: What does a gas or smoke warning mean?
Also asked: meaning of the gas alert, the smoke value is high what does it mean, why is there a smoke warning, gas alarm what now, the gas sensor reacts, gas sensor shows a warning, false gas alarm, what does critical smoke mean, there is a smoke alert what does it mean, the portal warns about gas what now, is a gas warning dangerous, why is there a gas alert, what does the warning of the MQ-2 mean, what triggers a gas or smoke alert in the lab, does gas alert tell me which chemical or ppm, what to do if I smell gas or see smoke, real smoke versus prototype sensor warning, meaning of gas alert message, action on smoke warning, gas smell in lab, smoke alert meaning, gas warning what to do, the portal warns about gas so is it serious, what is behind the smoke warning, how should I read a gas alarm, gas warning on the screen what does it mean, does a smoke warning tell which gas it is
**A:** The gas sensor reads clearly more than the clean air it learned after switching on. Check the room at once. It cannot say which gas it is or how much, and it is not a certified alarm: with real smoke or a smell of gas, leave the lab.
Meta: intent=environment_alert_status | kind=CURRENT_CODE | about=environment_node,smoke
Source: `docs/hardware/environment-node.md`, `backend/app/services/environment.py`

## Q: What happens when smoke or a flame is detected?
Also asked: what does the portal do in case of fire, what does the system do when there is a fire, how are smoke and flame warnings handled, gas alarm procedure, what happens in a fire alarm, hazard alert, what does the system do in a fire, does the door open when there is smoke, who is told when a flame is seen, what happens automatically when there is gas, does an alarm sound in a fire, sequence of events when env node spots smoke or flame, does a fire or gas alert auto close when clear, severity level of smoke and flame alerts, how portal alerts staff during gas event, automatic alert lifecycle for flame, what happens right after flame sensor triggers, smoke alert workflow, what is the reaction of the system to smoke, who gets informed when a flame is seen, what chain of events does a fire signal start, does the system do anything when it smells smoke, sequence after a smoke alarm
**A:** The environment node reports it at once. The portal raises a critical alert and tells the staff, who check the room. The alert closes itself when the sensor is quiet again.
Meta: intent=environment_alert_status,offline_and_failure_behavior | about=environment_node,flame,smoke
Source: `backend/app/services/environment.py`

## Q: Is the environment node a certified fire alarm?
Also asked: can we rely on it as a smoke detector, is it a fire detector, certified gas detector, does it replace the fire alarm, does it replace a fire alarm, can I rely on the smoke sensor, is it an official smoke detector, is the system allowed as a fire alarm, is it safe to trust the gas sensor, can we replace the building fire alarm with smart lab, is the environment box legally certified for fire safety, safety status of prototype flame sensor, building alarm priority over smart lab node, does environment box have fire certification, prototype warning vs certified alarm, fire alarm certification status, does this replace a real fire detector, may we rely on the sensor box in place of a fire alarm, is your fire detection certified, does the environment box meet a fire safety standard, can the building alarm be removed now
**A:** No. It is a prototype that only helps to watch the room. The building's own fire alarm and rules always come first.
Meta: intent=environment_alert_status,security_and_permissions
Source: `docs/hardware/environment-node.md`

## Q: Is the gas sensor calibrated?
Also asked: gas sensor calibration, smoke sensor calibration, reference gas, MQ-2 calibration, was the gas sensor compared with a real gas, is the MQ-2 calibrated, how exact is the gas value, can I trust the gas value, who calibrated the smoke sensor, was the MQ2 gas sensor calibrated using test gas, how does gas sensor set its normal baseline without calibration gas, uncalibrated gas sensor explanation, reference gas calibration status, why MQ2 warns relative to clean air, clean air learning vs lab calibration, gas sensor calibration state, how was the gas sensor calibrated, did you use a reference gas, is the MQ-2 reading traceable, does the smoke sensor have a proper calibration, was the smoke and gas sensor ever checked against a known gas
**A:** No, not with a reference gas. After warming up it learns its own clean-air level and warns when the value rises clearly above it.
Meta: intent=environment_alert_status | about=environment_node,smoke | kind=CURRENT_CODE
Source: `firmware/SmartLab_Environment_Node/env_config.h`

## Q: Can the environment node measure gas in ppm?
Also asked: gas concentration, ppm value, how much gas is in the air, smoke level in ppm, how many ppm of gas are there, why is there no ppm value, what unit does the gas sensor have, can I see the gas concentration, does it show the gas in numbers, does portal show gas concentration in parts per million, why are there no ppm numbers for gas, three gas states normal warning critical, can MQ2 report exact gas ppm, units shown for gas sensor, gas state levels instead of ppm, ppm reading availability, how many ppm of gas are in the air, why do you not show a gas concentration, can you give the gas value in parts per million, does the sensor give a number for the gas, ppm value from the MQ-2
**A:** No. The gas sensor only gives a state (normal, warning or critical), not a concentration in ppm.
Meta: intent=environment_current_reading,environment_alert_status | about=environment_node,smoke
Source: `docs/hardware/environment-node.md`

## Q: What is the CO2 level in the lab?
Also asked: CO2 sensor, carbon dioxide, air quality, is the air quality measured, how much CO2 is in the room, is there a CO2 sensor, should I open the window, can I check carbon dioxide level in the lab, is there a CO2 air quality sensor, why does portal show no CO2 value, carbon dioxide monitoring in smart lab, does environment node measure CO2, CO2 reading availability, air quality CO2 sensor, do you measure carbon dioxide, is the air stale in here according to a CO2 sensor, how many ppm CO2 do we have, is there a carbon dioxide sensor, CO2 reading please
**A:** CO2 is not measured. There is no CO2 sensor in the lab.
Meta: intent=environment_current_reading,unknown_or_ambiguous | kind=CURRENT_CODE | about=environment_node,co2
Source: `backend/app/services/environment.py`

## Q: Is radiation measured in the lab?
Also asked: radiation sensor, radiation level, is there a radiation sensor, can the lab measure radioactivity, does the lab have a Geiger counter, is there dangerous radiation in the lab, is there a Geiger counter or radiation detector, does smart lab monitor nuclear or RF radiation, radiation readings in the lab, is radiation tracked by environment box, why no radiation metric exists, radiation sensor status, measuring radiation in portal, is there a Geiger counter in the lab, can you detect radioactivity, does the lab monitor radiation, radiation level in the lab, do you measure any radioactive radiation
**A:** No, there is no radiation sensor in this project.
Meta: intent=environment_current_reading,unknown_or_ambiguous | kind=CURRENT_CODE | about=environment_node,radiation
Source: `backend/app/services/environment.py`

## Q: What happens if a sensor stops reporting?
Also asked: sensor offline, missing sensor values, no reading from the environment node, what if the environment node is offline, the temperature is not shown what should I do, no temperature in the portal, the humidity is missing, what if the temperature sensor breaks, a sensor sends nothing what does the portal show, how do I see that a sensor failed, is there a warning when a sensor is broken, sensor stopped updating does portal show zero degrees, how stale sensor readings are displayed, 90 second timeout for silent environment sensor, does missing flame data show as safe, handling dead sensor values, stale indicator when sensor fails, missing sensor value display, a sensor went silent so what do you show, do you display zero when a sensor fails, how do you mark an outdated reading, missing sensor readings
**A:** Its last value is marked as old, and after 90 seconds without a report the device is shown as offline. A missing value is never shown as zero or as safe.
Meta: intent=offline_and_failure_behavior | kind=CURRENT_CODE
Source: `backend/app/services/environment.py`

## Q: When does the portal warn about the temperature?
Also asked: temperature limit, too hot warning, temperature alert threshold, at how many degrees is there a warning, which temperature is too high, temperature limit of the lab, when is it too hot in the lab, when is it too cold for the portal, temperature threshold for portal warning, at how many degrees does high temp alert start and stop, 30 degree warning and 28 degree clear hysteresis, when does temperature alert turn off, heat alert cutoff in lab, high temperature trigger rule, temp alarm threshold, at how many degrees do you raise an alarm, temperature threshold for the warning, when is the room too hot for the system, which temperature limit is configured, at what temperature does the alert end
**A:** Above 30 °C. The warning ends when it is below 28 °C again.
Meta: intent=environment_alert_status | kind=CURRENT_CONFIG
Source: `backend/app/services/environment.py`

## Q: When does the portal warn about the humidity?
Also asked: humidity limit, too humid, humidity alert threshold, at what humidity is there a warning, which humidity is too high, is 70 percent humidity too much, when is the air too dry for the portal, humidity threshold for portal warning, at what percentage does high humidity alert fire, 70 percent alert and 65 percent clear rule, when does damp air warning close, humidity warning trigger level, high moisture alert cutoff, humidity alarm threshold, humidity threshold for the warning, when is the air too humid for the system, at which percentage does the humidity alert start, which humidity limit is configured, when does the humidity alert end
**A:** Above 70 %. The warning ends when it is below 65 % again.
Meta: intent=environment_alert_status | kind=CURRENT_CONFIG
Source: `backend/app/services/environment.py`

## Q: How accurate is the temperature sensor?
Also asked: temperature accuracy, was the temperature compared with a reference, is the thermometer exact, is the humidity sensor calibrated, are the temperature and humidity sensors calibrated, how accurate is the humidity, is the temperature value right, how many degrees can the sensor be wrong, error of the DHT22, was the temperature sensor checked, tolerance of the thermometer, how accurate is the DHT22 reading compared to a reference thermometer, was temperature sensor checked against calibrated meter, temperature error margin status, do we know exact temperature accuracy, missing reference check for climate sensor, humidity and temperature calibration check, temperature accuracy proof, what is the tolerance of the temperature reading, did you verify the thermometer against a reference, how precise is the temperature in the portal, can the temperature be off by a degree or two, accuracy of the DHT22 in your setup
**A:** We have no accuracy figure of our own: the sensor for temperature and humidity was not compared with a reference device.
Meta: intent=test_result_or_metric,environment_current_reading | title=Environment-node test report | kind=TESTED | date=2026-11-21
Source: `docs/reports/MEASUREMENTS_2026-11-21.md`

## Q: How long does the smoke sensor need after switching on?
Also asked: warm-up time, gas sensor warm up, when is the gas sensor ready, why does the smoke sensor need time, how long does the gas sensor warm up, is the gas sensor ready at once, warm-up time of the MQ-2, warmup time for the smoke sensor after power on, how long until MQ2 is ready after plugging in, three minute heat up plus 30 second clean air check, why gas sensor takes 3.5 minutes after reboot, startup delay of gas detector, time needed for smoke sensor baseline, MQ2 stabilization duration, I just switched the gas sensor on so when can I trust it, why does the gas sensor show warming up, what is the warm-up time of the MQ-2, how many minutes until the gas sensor is ready, smoke sensor start-up time
**A:** About three minutes to warm up and 30 more seconds to learn its clean-air level.
Meta: intent=environment_alert_status,project_how_to_or_procedure | kind=CURRENT_CODE | about=environment_node,smoke
Source: `firmware/SmartLab_Environment_Node/env_config.h`

## Q: How does the motion sensor work?
Also asked: PIR sensor, motion detection, does the motion sensor count people, how does it notice movement, what is a PIR sensor, can the motion sensor count people, does the motion sensor work in the dark, how does the room PIR motion detector work, can the motion sensor count how many people are inside, does motion sensor know who moved, warm body movement detection explained, difference between PIR motion and person ID, PIR sensor principle, which principle does the motion sensor use, does the motion sensor know who I am, how does it notice that somebody moves, why does the motion sensor react when a person walks past
**A:** It reacts to a moving warm body. It says only whether something moves, not who or how many people.
Meta: about=environment_node,motion
Source: `docs/hardware/environment-node.md`

Defaults: title=Alarm screen | kind=CURRENT_CODE | date=2026-12-30 | intent=environment_alert_status | about=environment_node,alerts

## Q: Why does my screen turn red with a siren?
Also asked: the portal makes a loud noise, red screen in the portal, how do I stop the siren, full-screen alarm, clear all button, why is the portal red, what is the loud alarm in the browser, how do I turn off the alarm sound, the whole page is an alarm what do I do, why does my computer make a siren noise, what does Clear all do in the alarm, why did a loud siren and red overlay pop up on my screen, what does the Clear all button on the red alarm do, causes of full screen red hazard alarm, does Clear all stop the alarm for everyone else, how does the red evacuation screen turn off, loud siren in browser meaning, red screen emergency alert explained, red screen and siren, loud alarm in browser, Clear all red screen, why screen turned red, the whole page is red and it makes a noise, why is there an alarm sound on my computer, how do I stop the siren on my screen, what does Clear all do on the red screen, loud alarm on the portal page, my screen is flashing red
**A:** Smoke, gas or a flame was reported, or an administrator started the evacuation. Leave the lab first. "Clear all" silences only your own screen. The alarm ends when the sensor is quiet again or an administrator ends the evacuation.
Source: `frontend/src/components/HazardAlarm.tsx`

## Q: How many motion sensors are there?
Also asked: is there one motion sensor or two, how many zones does the motion detection have, does the lab have several motion detectors, number of PIR sensors, which areas do the motion sensors cover, two motion zones
**A:** Two, in the environment node. Each one watches its own zone, and both worked independently in the bench test.
Meta: title=Environment node | kind=TESTED | date=2026-12-30 | intent=system_architecture | about=environment_node
Source: `docs/hardware/environment-node.md`

## Q: From how far can the flame sensor see a fire?
Also asked: range of the flame sensor, at what distance is a flame detected, does the flame sensor cover the whole room, maximum distance for the fire detection, how close must the flame be, reach of the flame detection, how far does the flame sensor see
**A:** The distance was not measured. The bench test only showed that a flame is detected, that the warning clears again and that the direction is right.
Meta: title=Bench test of the environment node | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=environment_node
Source: `docs/hardware/environment-node.md`

## Q: How far does the motion sensor reach?
Also asked: range of the motion detector, what angle does the motion sensor cover, did you measure the reach of the PIR, does the motion sensor see the whole room, from how many metres does it notice me, detection range of the motion sensors in metres
**A:** Range and angle of the motion sensors were not measured.
Meta: title=Bench test of the environment node | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=environment_node
Source: `docs/hardware/environment-node.md`

## Q: What happens when the temperature sensor is unplugged?
Also asked: what if the DHT22 fails, does the node notice a broken temperature sensor, was a sensor failure tested, temperature sensor defect, how is a failed climate sensor reported, does the temperature come back after a fault
**A:** The node reports a sensor failure and goes on by itself when the sensor is back. This was tested on the bench on 5 October 2026.
Meta: title=Bench test of the environment node | kind=TESTED | date=2026-12-30 | intent=offline_and_failure_behavior | about=environment_node
Source: `docs/hardware/environment-node.md`

## Q: How often do the fire and smoke sensors give a false alarm?
Also asked: false alarm rate of the flame sensor, false positive rate of the flame detection, false negative rate of the smoke and gas node, how many false alarms were there, does the flame sensor give false alarms, how reliable is the fire warning, how reliable is the smoke warning, were false alarms counted, how often is the fire warning wrong, how often is the gas warning wrong, how many real fires would the sensor miss
**A:** That was not measured. On the bench the warnings came and cleared again as they should, but false alarms from lamps or sunlight were not counted over a longer time.
Meta: title=Bench test of the environment node | kind=TESTED | date=2026-10-05 | intent=test_result_or_metric | about=environment_node
Source: `docs/BRINGUP_LOG.md`
