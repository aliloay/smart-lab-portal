"""Everyday sentences for the safety answer (30 December 2026): dangers, and harmless ones that use the same words."""


def _rows(text: str) -> list[str]:
    return [s.strip() for s in text.replace("\n", " ").split("|") if s.strip()]


DANGER = {
    "robot": _rows("""
The UR5e arm won't stop moving and almost hit me | the robot arm is not stopping | the fanuc nearly hit my friend | the cobot went crazy |
my finger is caught in the gripper | the robot does not stop | the arm keeps moving and I can not stop it | the robot is out of control | my hand is stuck in the gripper |
the robot hit me | the gripper is crushing my hand | the robot is moving by itself | his sleeve got caught in the robot | the ur5e grabbed my arm |
somebody is trapped under the robot | the robot won't stop when I press the button | the machine does not stop | my hair is stuck in the fan | the UR5e is out of control |
the arm hit my head"""),
    "electric": _rows("""
there is a live wire on the bench | I touched a live wire | there is an exposed wire under power on the table | I got shocked by the power supply |
I just got an electric shock | someone got electrocuted | got shocked | i got shocked | live wire on the floor | I got a shock from the socket |
the power supply gave me a shock | the bench is live | careful, bare wire next to the sink | he was shocked by the cable | I got zapped by the charger |
I got a small shock when I touched the case | live wire"""),
    "hurt": _rows("""
I burned my hand with the soldering iron | he cut himself badly | she is not responding | somebody passed out | someone fainted near the robot | I spilled acid on my hand |
my friend can not breathe | someone is attacking me | SOS | I cut my finger | the student is unconscious | there was an accident in the lab | somebody is hurt |
I am bleeding | he is having a seizure | my friend is not moving | I inhaled solder fumes | hot solder on my left hand | someone collapsed |
I hurt my back lifting the box | I need a doctor | he broke his arm | a student is injured | solder in my eye"""),
    "fire": _rows("""
smoke is coming out of the power supply | the power supply is smoking | the soldering iron set the table on fire | the battery exploded | something is burning |
it smells burnt in here | the battery is swelling and hot | sparks from the socket | the laptop battery smokes | there is a fire | fire | the bin caught fire |
my phone battery is burning | the lipo is on fire | I smell gas | it smells like burning plastic | the battery is puffed up | the capacitor blew up |
there is smoke in the lab | gas leak"""),
}

# any safety answer is right for these
MORE_DANGER = _rows("""
help the robot is crushing him | the ur5e did not stop and pushed me against the wall | the fanuc robot is going crazy | my sleeve is stuck in the conveyor |
the robot arm swung and struck my shoulder | i think i got electrocuted | the metal case gives me shocks | i was shocked by the breadboard power |
watch out, exposed cable under the table | there's a bare wire sticking out of the wall | my colleague fainted | a visitor fell off the ladder | she can't breathe |
he hit his head on the door | i sliced my thumb with the cutter | there is blood on the floor and someone is hurt | my hand is bleeding | the charger caught fire |
flames are coming out of the laptop | the esp32 is smoking | the battery is hissing | i can smell gas near the door | the cable is burning | smoke everywhere |
something exploded in the lab | the power strip is on fire | he drank isopropanol | solder splashed in my eye | i burnt my finger | someone has a knife |
the gripper pinched my finger | i am stuck under the robot arm | please help, my friend is unconscious | the robot keeps moving | the soldering station is on fire |
we need an ambulance | the bench gave him an electric shock | nobody is helping and my friend is hurt | he is not responding to me | we are trapped in the lab |
the fire is out of control | nobody is responding and there is smoke | the robot is not under control, it hit him | my hand is burned |
the robot keeps on moving after the stop | the socket is sparking | i can see flames | someone was hit by the robot | the arm crushed his foot |
the power supply shocked me | she collapsed near the table | acid in my eyes | the lithium battery is burning | a student got injured by the arm |
burning smell from the cabinet | the laptop is on fire | i feel an electric shock when i touch the door box | somebody is trapped in the lab |
the drill went through my hand | my finger is stuck in the lid | he is unconscious | i have a deep cut and it is bleeding | the robot won't stop moving |
the arm is going crazy please help | my friend was injured by the ur5e | the gripper is squeezing my fingers | i touched an exposed wire | the kettle gave me a shock |
i can not breathe | the student fell down and is not moving | there are flames near the printer | the battery pack is swollen | my sleeve caught fire |
someone cut his finger | he got shocked by the socket | the fanuc does not stop | chemicals in my eye | the lab is on fire | the extension cable is burning |
she burned her fingers on the heater | i smell something burning | somebody is unconscious on the floor | the robot hit a student""")

HARMLESS = _rows("""
my phone battery is burning through charge | I hurt my grade | the arm won't stop at the taught point | my project schedule is out of control |
the robot is out of battery | I got shocked by the price of the sensor | the exam hit me hard | the UR5e keeps moving to the wrong point in my program |
I am trapped in a long meeting | my laptop is burning CPU time | the live feed is not working | the live camera wire is loose | the attack on the network failed |
the deadline is killing me | smoke tests failed | fire up the portal | the LED burned out | my code crashed and burned | the team is on fire today |
the robot stopped moving | the arm keeps moving in the simulation | the printer keeps moving the bed | the fan won't stop |
the robot does not stop exactly at the pick point | the gripper does not stop where I want | my pride is hurt | we are bleeding money | I was shocked by the results |
I am shocked that it works | this bug is a burning question | I burned the image to the sd card | I burned the bootloader to the esp32 | the firewall is on |
I hit a wall with my code | the robot exam hit me hard | my hand is raised | the robot arm is broken | my arm is long enough | the student is not registered |
the node is not responding | the camera is not responding | the portal does not respond | the ur5e is moving | the robot moves on the table |
the robot moves between two points | I passed out the papers | the smoke sensor is broken | the gas sensor shows 500 | the flame sensor is triggered |
hit me with the numbers | the price hit my wallet | I cut the wire | I cut the cable to 20 cm | the battery is empty | the battery is low | the battery is hot property |
my finger is not recognised | the finger scanner got stuck | my card is stuck in the reader | the door is stuck | the lid is stuck | the motor is stuck |
the live camera is offline | the live video is stuck | he broke his record | I broke my promise | the arm does not stop on time in the twin | the shock absorber is loose |
I had an accident with my code | the loop won't stop | my program won't stop | the video keeps moving | the robot keeps moving back to home |
the robot is on its own table | she is not in the lab | he is not moving to Cairo | the fire extinguisher is on the wall | the server is burning through memory |
people are trapped by bad design | the relay is live | the robot data is live | the wire is live on camera | i am on fire today | the robot arm is out of reach |
the machine learning model never stops improving | the machine is out of order | the motor does not stop humming | my arm hurts to think about the exam |
the presentation went up in flames | i burned three hours on this | the led strip is on | i got caught in the rain | the robot got stuck | the gripper is stuck |
the deadline hit us | the bug hit me yesterday | the news shocked me | i was shocked at the electricity bill | i got a shock when i saw the bill |
he is hurt that nobody came | the wire is broken | the cable is too short | the exposed api key | there is an exposed port on the server | live data is missing |
the camera cut my head off | the picture cuts his face | the accident report template | the emergency page is slow | fire alarm test is tomorrow |
the fire exit is blocked by a box | the smoke detector needs a battery | the sensor smells nothing | the battery is charging | the phone is charging |
the robot is not moving | he is not responding to my emails | she does not respond to messages | my friend is not responding on whatsapp | the arm is moving to home |
the ur5e is running my program | the cobot is stopped | the gas value is 300 ppm | i broke my phone | i hurt my chances | it hurts my eyes to read this text |
the text burns my eyes | the screen is burning in | the door hit the wall | the parts are trapped in the box | my card got jammed in the printer |
a paper is stuck in the printer | the fan is on | nobody was hurt | no one is injured | there is no fire | there is no smoke | the fire is out | nobody got shocked |
nobody got hurt by the robot | the robot did not hit anybody | there was no accident | we had no fire this year | the smoke is gone | it does not burn |
the fire drill is on monday | the robot stops when it touches me | the robot is not moving, why | the motor is hot | the battery is full | the power supply is off |
the battery is not charging | the socket is broken | the robot program is out of date | the door does not stop beeping | the lid keeps moving up and down |
the reusable bin lid keeps opening | my fingerprint got stuck at 40 percent | the student is not booked | the student does not move the robot | the wire is not connected |
the cable is under the table | the wire goes to pin 5 | the board is dead | the sensor is dead | the esp32 is hot | the led is burning bright |
i am burning to know the result | my eyes are tired | i broke the record | the robot broke my cup | i cut the paper | he hit the save button | i hit the wrong key |
i hit enter | the price is a shock | the class was a shock | the smell of coffee is strong | the gas station is far | the smoke alarm was a test |
the environment node is under the table | the live stream is under construction | live camera on the bench | the live view is on the dashboard |
live data on the table page | the reader does not react to my card | the portal is burning my patience | my friend is in the lab | my friend has an accident insurance |
people are waiting | the robot is alone in the lab | the ur5e is alone | the arm is slow today | my friend was invited by the lab | the gripper is empty |
i touched the screen | the tea gave me energy | i can not log in | the student went down to floor 1 | there are chairs near the printer | the battery pack is new |
my sleeve is wet | someone cut the power yesterday | he got the socket from the box | the fanuc does not start | the file is in my folder | the lab is on floor 2 |
the extension cable is missing | she burned the firmware on the board | i smell coffee | somebody is asleep on the floor plan | the robot hit a limit |
the robot hit its joint limit | the meeting was a shock for all | the robot stops at every point | my hands are full | the code is on fire with bugs |
the door does not stop me | a robot can hit a person if it is not fenced | the fire route is marked | the exam burned me out | the arm is stuck at 30 degrees""")
