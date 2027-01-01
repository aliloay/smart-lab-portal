# FAQ: security cameras and the phone scan

Defaults: title=Camera system guide | kind=DOCUMENTED | date=2026-11-30 | intent=camera_and_identity_limitations | about=cameras

## Q: What do the security cameras do?
Also asked: AI cameras features, SECCAM, camera capabilities, what are the cameras in the lab for, what can the cameras see, what are the cameras for, why are there cameras in the lab, what do the cameras look at, what is the job of the cameras, do we need cameras in the lab, what is the purpose of the two room cameras, can security cameras control anything in the lab, what things do the fixed cameras monitor, do cameras check seats and moved equipment, overview of camera monitoring, what do wall cameras watch, role of ceiling cameras, what cameras watch, purpose of ceiling cameras, do cameras open anything, room camera job, what are the cameras good for, why are there cameras in this room, what is the task of the cameras, are the cameras there to spy on people, can the cameras trigger anything, what do these two cameras watch, what the security cameras monitor
**A:** Two fixed cameras see how many people are in the lab, which seats and PCs are used and whether equipment is moved. They only watch and raise alerts; they open nothing and decide nothing.
Source: `docs/computer-vision/vision-system.md`

## Q: Which detector do the security cameras use?
Also asked: which detector model do the security cameras run, YOLO version, camera AI engine, which AI finds the people in the picture, which AI finds people in the pictures, what software analyses the camera pictures, is it YOLO, what detects the persons on camera, which AI model detects people on the cameras, name of person detector on room cameras, where does YOLO26s run, do camera frames go online for detection, person detection algorithm used, what runs on laptop GPU for cameras, camera AI model, YOLO26s person detector, which detector on cameras, which neural network finds the people, what model runs on the camera images, is it YOLO that you use for the cameras, what is the person detection based on, which version of YOLO detects people, which person detector is used by the security cameras
**A:** A person detector called YOLO26s. It runs on the laptop's own graphics card, so no picture leaves the laboratory.
Meta: intent=camera_and_identity_limitations,system_architecture
Source: `docs/computer-vision/vision-system.md`

## Q: Why was YOLO26s chosen for the cameras?
Also asked: why YOLO26 and not a bigger model, why did you use YOLO, why was this detector chosen for the cameras, which other detectors were tested, why not a bigger detector, why this camera model, comparison of the detectors, why YOLO, why not a larger model for the cameras, how did you choose the detector, why not RT-DETR, why the small YOLO version, reason for the camera model, why pick YOLO26s instead of a bigger model, results of 26 October camera detector comparison, why were bigger YOLO models too slow, trade off behind choosing YOLO26s, how fast were bigger detectors on laptop GPU, reason for using small YOLO26s detector, camera model selection rationale, why did you settle for YOLO26s, did you compare different detectors for the cameras, why not a bigger YOLO model, how was the person detector selected, what was the trade-off in the detector choice, justify the detector for the cameras, why YOLO26s was selected for camera-based person detection
**A:** It was the best balance of accuracy and speed for the laptop's graphics card. In our comparison of 26 October 2026 bigger detectors found a few more half-hidden people, but the best of them took more than twice as long, too slow for two cameras. Other small detectors were about as good.
Meta: title=Camera detector comparison | kind=TESTED | date=2026-10-26 | intent=project_history_or_decision,test_result_or_metric
Source: `docs/CV_BENCHMARK_2026-10-26.md`

## Q: Did you train the camera detector yourselves?
Also asked: how did you train the camera model, how was the camera model trained, were the camera models trained by you, did you train your own model, which models did you train, how was the AR detector trained, how was the phone scan detector trained, which training data was used, training of the detectors, was YOLO trained by you, did you collect training pictures for the cameras, is the person detector a ready-made model, is the camera model your own, was the room camera person detector custom trained, did you train YOLO26s on GIU students, which detector was trained on your own lab photos, pretrained camera model vs custom phone scan model, where was the phone scan model trained, did you build the person detector from scratch, custom training vs ready made YOLO, is the person detector self-trained, did you use a pretrained network for the cameras, which of the detectors was trained by you, have you trained YOLO on your own data, I was wondering if you trained the people detection by yourself, whether the camera detector was trained using project data
**A:** The program that finds people was not trained by us: it is the ready-made YOLO26s. Only the detector of the phone scan learned from our own pictures of the lab's devices, in Google Colab.
Meta: title=Camera and phone scan models | intent=project_history_or_decision,system_architecture | about=cameras,phone_scan
Source: `docs/computer-vision/yolo-models.md`

## Q: How is a person named by the cameras?
Also asked: how do the cameras know who someone is, how does a camera confirm a name, how do the cameras recognise people, where does the name in the camera picture come from, how does the camera know who I am, how do names get into the camera picture, why is my name shown on the camera, how does the camera find a name, where does the name on the video come from, how do cameras assign a name to a person, what evidence is needed for a confirmed camera name, why does somebody show as Unknown on camera, can clothes or sitting at a desk confirm your name, when does camera show a guess with question mark, rules for naming people in camera view, how camera identification works, how camera knows my name, camera says Unknown, name rules on camera, evidence for camera name, how do the cameras know my name, when does a camera put a name on somebody, what evidence is needed before a person gets a name, how does a name end up next to a person in the video, why is that person called Unknown in the picture, naming of people by the cameras, how the camera system associates a detected person with a name
**A:** Only from evidence: a door entry, a clear match with a registered face, or a confirmation by the staff. Without that the person stays "Unknown". Clothes or a seat give only a guess, shown with a question mark.
Source: `docs/computer-vision/vision-system.md`

## Q: Can the cameras recognise everybody?
Also asked: can the camera see faces, do the security cameras recognise faces, do the cameras use face recognition, do the cameras identify every person, does the camera always know who is there, are unknown people named, does the camera know every person, why am I unknown on the camera, why does it say unknown, can the cameras identify strangers, does the camera recognise visitors, will the cameras know who every student is, why does everyone show as Unknown without door entry, can cameras recognise unregistered people, do cameras automatically identify all visitors, recognising everyone on camera, limits of camera recognition, when does camera leave person unnamed, cameras recognise all students, everyone shows Unknown, camera knows everybody, do the cameras know everybody who walks in, will the camera recognise me as a visitor, why does the camera say Unknown about me, can the system identify every person in the room, are strangers recognised by the cameras, whether the cameras can identify every person reliably
**A:** No. The cameras find people, but a name appears only with evidence. Everybody else is shown as "Unknown".
Source: `docs/computer-vision/access-camera-integration.md`

## Q: What does the question mark behind a name in the camera view mean?
Also asked: name with a question mark, guessed name, uncertain name in the camera picture, why is there a question mark after my name, what does a name with ? mean, the camera shows a name and a question mark, is a name with a question mark certain, why is there a question mark next to a name on camera, meaning of name with question mark in video view, is a question mark name confirmed, what causes a guessed camera label, tentative name symbol on camera feed, does question mark mean proven identity, question mark after person name, name with question mark, question mark on camera, guessed camera name, why question mark, there is a question mark after the name on the camera page so why, what does a name with a question mark tell me, Ali with a question mark in the camera view, why is the name on the video uncertain, question mark next to a person's name, what a question mark beside a camera name indicates
**A:** The name is only a guess, for example from the clothes or the seat. It is not confirmed and does not prove who the person is.
Source: `docs/computer-vision/vision-system.md`

## Q: Does a camera name prove that somebody is in the lab?
Also asked: can we trust the camera names, is the camera proof of presence, can the camera be wrong about a person, camera identity as evidence, is a name on the camera a proof, can I rely on the camera name, the camera shows Ali so is Ali here, can a camera name be wrong, is the camera used to check attendance, is a camera label legal proof someone was there, why can a camera get a name wrong, what is the main proof of lab attendance, when do camera names get confused, door log vs camera name reliability, can we trust camera name as proof, why camera name is only a hint, camera name as proof, can camera name be wrong, trust camera label, can I rely on the name that the camera shows, the camera shows Sara so is she really there, is a camera sighting proof of presence, how binding is the name in the camera view, would a camera name count as evidence, whether a camera label alone confirms that a person is inside the laboratory
**A:** A camera name can be wrong, for example when people cross or stand behind each other. It is only a hint, no proof; the door records are the main evidence.
Source: `docs/computer-vision/access-camera-integration.md`

## Q: Does the camera system record video?
Also asked: are we filmed, video recording, is there a recording of the lab cameras, what do the cameras store, camera privacy, is somebody recording me, am I being filmed, am I being recorded, do you record me, are we being watched, can I see the video footage of the cameras, view old camera pictures, is there a video of yesterday, are the cameras recording, can I see an old recording, where are the videos stored, do you save the video, is the lab filmed all day, are security cameras recording video 24 7, who can start a camera video recording, what pictures are saved automatically without recording, do saved event snapshots expire automatically, continuous video recording vs event snapshots, where are recorded clips saved, does camera keep video all the time, cameras recording all day, 24 7 video recording, do cameras save video, event picture saved, is everything filmed all the time, do you keep video footage, are there recordings of yesterday, who can start a recording, is the video saved somewhere, am I being recorded in here, video recording by the cameras, whether the camera system stores continuous video recordings
**A:** Not by itself. An administrator can start a recording, which stays on the laptop. Otherwise only a picture of an event is kept, for example when a person has no door entry. Nothing is deleted automatically.
Meta: intent=security_and_permissions,camera_and_identity_limitations | title=Camera privacy rules | kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/api/routes/security.py`, `tools/security_vision/recorder.py`

## Q: Are the cameras on at night?
Also asked: do the cameras work at night, when are the cameras on, are the cameras always on, do the cameras have a schedule, can the cameras see in the dark, do the cameras see in the dark, are we watched after hours, what do the cameras do when the light is off, night vision of the cameras, do cameras work overnight and in the dark, is there a schedule turning cameras off at night, was night vision or dark detection tested, do cameras keep running after hours, 24 hour camera operation, low light night testing status, camera schedule at night, cameras on at night, dark room cameras, night schedule cameras, do the cameras also run at night, are we monitored after hours, do the cameras switch off in the evening, are the cameras active around the clock, are the cameras running when everyone has gone home, whether the cameras operate during the night
**A:** They have no time plan: they watch whenever their program on the laptop runs, by day or by night. How well they find people in the dark was not tested.
Meta: intent=camera_and_identity_limitations | kind=CURRENT_CODE | date=2026-12-30
Source: `tools/security_vision/security_vision.py`

## Q: Do the cameras record sound?
Also asked: is there a microphone in the cameras, can the cameras hear us, is my voice recorded in the lab, audio of the cameras, can the cameras listen, is there sound in the recordings, do you record conversations, is somebody listening to us in the lab, are there microphones in the lab, do room cameras capture audio or voices, when is microphone sound recorded by cameras, are cameras listening all the time, audio privacy of security cameras, does an admin recording include room sound, is sound saved during normal monitoring, camera audio recording rule, cameras recording voices, do cameras record audio, microphone on cameras, do the cameras have a microphone that listens, can somebody hear what we say in the lab, is our conversation recorded by the cameras, is audio captured with the video, do they listen to us through the cameras, whether the security cameras record audio
**A:** Only while an administrator has started a recording: it contains the sound of the camera too. Otherwise no sound is kept.
Meta: intent=security_and_permissions,camera_and_identity_limitations | title=Camera privacy rules | kind=CURRENT_CODE | date=2026-12-30
Source: `tools/security_vision/recorder.py`

## Q: Who can see the pictures of the security cameras?
Also asked: who has access to the cameras, can students see the cameras, who may watch the live camera view, can visitors look at the camera pictures, who can open the recordings, who can watch the cameras, can students see the camera pictures, who has access to the video, can my professor watch me on camera, is the live picture public, can students watch the live camera stream, who is allowed to view security camera footage, who can open saved camera recordings, camera viewing permissions by role, difference between staff and admin for recordings, can I see camera images with a student login, access rights for camera pictures, can students see cameras, watch live cam as student, who sees camera feed, who has access to the camera footage, can other students watch the camera, am I allowed to look at the camera pictures as a student, who watches the video from the lab, which people may open the recordings, which authorised users can view security-camera images
**A:** Only the lab staff and administrators, after signing in to the portal. Recordings are open to administrators only. Students see no camera pictures.
Meta: intent=security_and_permissions,camera_and_identity_limitations | title=Camera privacy rules | kind=CURRENT_CODE | date=2026-12-30
Source: `backend/app/api/routes/security.py`

## Q: Do the security cameras detect motion?
Also asked: motion detection of the cameras, do the cameras react to movement, camera motion alarm, does a camera notice that something moves, can the camera notice movement, is there a motion alarm from the cameras, do security cameras act as motion sensors, which device detects general room movement, what movements do cameras actually look for, camera detection versus environment motion sensor, do cameras alert on any motion, difference between camera tracking and PIR motion, motion detection by cameras, camera motion detection, cameras vs PIR motion, do cameras detect any motion, is there motion detection in the cameras, does a camera alarm go off when something moves, are the cameras motion triggered, motion detection by camera or by sensor, would the cameras notice movement in an empty room, whether the cameras detect movement in the room
**A:** They look for people and for marked equipment that is moved, not for motion in general. A separate motion sensor in the environment node reports that something moves in the room.
Meta: intent=camera_and_identity_limitations | about=cameras
Source: `docs/computer-vision/vision-system.md`

## Q: Is there an ethics approval for the cameras?
Also asked: ethics committee, was the study approved, ethical approval, approval for recording people, ethics waiver, did the ethics committee approve this, is it allowed to film people here, who allowed the cameras, is there a permission for the cameras, is this legal under data protection, did an ethics board approve the lab cameras, is there university ethics clearance for video monitoring, status of ethics approval or waiver for cameras, do project files have an ethics certificate, IRB approval for security cameras, ethics committee permission for cameras, camera ethics approval status, did an ethics committee approve the cameras, is there an ethical clearance for filming people, was a waiver from the university obtained, what about the ethics of the camera part, ethics approval, whether the camera study received formal ethics approval
**A:** I can't confirm one. The project documents contain no approval and no waiver by a university committee.
Meta: intent=project_history_or_decision,security_and_permissions | title=Project records | date=2026-12-29
Source: `README.md`

## Q: Can a camera open the door?
Also asked: does the security camera let people in, face at the security camera, can the door open because the camera sees me, does the security camera unlock the door, do the room cameras control the door, does the door open when a camera recognises me, can security cameras unlock the lab door, do wall cameras control the door lock, difference between room cameras and door camera, can camera 1 open the door for me, room cameras vs door unlock, camera unlock door, can room cam open lock, security cam vs door cam, can the camera let me in, does the camera unlock the door when it recognises me, is a camera able to open the lab, does the security camera decide who may enter, the door opens by camera or not, whether a camera can command the door to unlock
**A:** No. The two security cameras only watch. The face check at the door uses its own small camera, and only the door controller unlocks the door.
Meta: intent=camera_and_identity_limitations,door_authentication | about=cameras,door
Source: `docs/ARCHITECTURE.md`

## Q: How do the two cameras work together?
Also asked: how do the two cameras hand over a person, one identity across two cameras, cross-camera tracking, two cameras same person, how do the cameras share information, do both cameras know the same person, how is one person followed across the cameras, what if a person walks from one camera to the other, how do camera 1 and camera 2 share names, handing a confirmed name from one camera to another, what happens when two people stand close during handoff, how cameras match the same floor spot, cross camera identity sharing, multi camera coordination explained, passing names between both cameras, how is a person followed from one camera to the other, do the two cameras share information, what happens when I walk from camera 1 to camera 2, how do you match people between the two views, cooperation of the two cameras, how the two security cameras share or compare tracking information
**A:** Both know the floor of the lab. When they see somebody at the same place, a confirmed name is passed from one camera to the other. If two people are too close together, no name is passed on.
Source: `docs/camera-identity/TWO_CAMERAS.md`

## Q: Do the cameras do full-body pose?
Also asked: skeleton, keypoints, limb tracking, body pose, does the camera see my posture, can the cameras see if somebody has fallen, is there a skeleton tracking, can it recognise gestures, can cameras detect body skeleton and joints, does pose estimation guess hidden limbs, what happens when an arm or leg is behind a desk, full body pose feature on cameras, optional pose model behaviour, how hidden joints are displayed, skeleton tracking on cameras, do you detect skeletons or joints, is pose estimation part of the system, what is done with joints that are hidden, body pose in the camera view, whether the vision system estimates full-body pose
**A:** Yes, when the pose model is installed. It marks the joints it can really see; a hidden joint is shown as hidden and not guessed.
Source: `tools/security_vision/pose.py`

## Q: What makes the camera detection worse?
Also asked: camera limits, when do the cameras miss people, camera weaknesses, bad light, when do the cameras make mistakes, why does the camera miss people, what disturbs the cameras, does bad light matter for the cameras, why was a person not detected, what reduces camera detection accuracy, why do cameras miss seated students, effect of window glare and darkness on cameras, things that hurt person detection, occlusions and lighting issues for cameras, why camera misses people, under which conditions does the person detection fail, does sunlight disturb the cameras, why does the camera overlook somebody behind a table, what reduces the detection quality, what disturbs the cameras when they look for people, which conditions reduce camera detection performance
**A:** People behind furniture or behind each other, seated people of whom only the head is visible, strong light from the windows and poor light. The camera must also stay still.
Source: `docs/computer-vision/limitations-and-validation.md`

## Q: How does the camera know where somebody stands?
Also asked: position on the floor, how is the position of a person estimated, can the camera tell exactly where somebody is, floor map of the camera, how exact is the position, how is the position on the floor calculated, how do you get the place from the picture, what is the floor map of the cameras, how does the map know where people are, how was the camera calibrated to the floor, how do cameras estimate floor position, why can person coordinates be metres off, role of feet position in floor mapping, what happens when a table hides someone feet, floor homography explained simply, accuracy of camera location estimate, how camera maps person to room spot, how do you estimate the position of a person in the room, how can a flat picture tell where I am standing, how exact is the position on the floor map, how is the position on the lab map computed, where do the dots on the map come from, how the system estimates a person location in the room
**A:** From the feet: the camera knows the floor of the lab, so the point where the feet touch it gives the position. It is only an estimate. If the feet are hidden, for example behind a table, it can be wrong by metres.
Source: `docs/camera-identity/TWO_CAMERAS.md`

## Q: What is a track ID?
Also asked: number at the person in the camera picture, track number, what does the number next to a person mean, what is tracking, what is the number next to a person on the camera, what does ID 5 mean in the camera picture, why does a person have a number, does the track number stay the same, what does the number next to a person on camera mean, explain track ID in simple words, is track ID my student ID or name, why does a person get a temporary tracking number, meaning of track number on bounding box, does track ID identify who someone is, tracking number explanation, what is the number above the person in the video, what does the track number mean, is the track ID a personal identifier, explain tracking IDs please, does the ID in the picture say who I am, what a tracking identifier means in the camera view
**A:** A temporary number that lets the camera follow the same person from picture to picture. It is not a name and says nothing about who the person is.
Source: `docs/computer-vision/tracking-and-presence.md`

## Q: What happens when a camera loses a person?
Also asked: camera loses a track, person hidden behind something, person leaves the camera picture, does the name come back, what if somebody leaves the picture, what happens when I am hidden behind something, does the camera remember me when I come back, the camera lost me, what happens when somebody walks behind a pillar and disappears, how many seconds until a camera track resets, does camera keep your old name after losing you, track timeout duration on cameras, reappearing after leaving camera view, getting a new track number after 2 seconds, lost person tracking behaviour, why did my name disappear on the camera, the person left the picture and came back so what happens, does the camera remember me when I return, why does the number of a person change, what happens after a track is lost, person out of view, what the tracker does when a person leaves the camera frame
**A:** After about two seconds the track ends. When the person is seen again, the camera starts with a new number, and a name comes back only with new evidence.
Source: `docs/computer-vision/vision-system.md`

## Q: What does the camera do with somebody who has no door entry?
Also asked: person without door entry, somebody followed another person in, tailgating, more people seen than entered, what if somebody is inside without having opened the door, how does the system notice an unregistered person, what does the camera do with a stranger, what happens if cameras spot someone who did not badge in, alert when a person has no door entry, does camera judge whether an unbadged visitor is allowed, unregistered entry snapshot for staff, camera response to person without door log, what does system do on unbadged person, no door entry camera reaction, person no door entry, camera sees unbadged person, walked in without card alert, somebody is in the lab but never used the door so what does the camera do, how does the system react to an unregistered person, does the camera report strangers, what follows when a person without an entry is seen, is an intruder reported, how the system handles a detected person with no recorded door entry
**A:** It raises an alert for the staff with a picture of the event. It does not decide who the person is or whether the visit is allowed.
Source: `docs/computer-vision/tracking-and-presence.md`

## Q: Which cameras are installed?
Also asked: camera model, camera type, camera brand, what kind of cameras are used, how many security cameras are there, what type of cameras do you use, how many cameras are there, which brand are the cameras, model of the security camera, are they IP cameras, what brand and model are the two security cameras, hardware models of the lab cameras, which network cameras cover the room, Mercusys models used in smart lab, specs of installed cameras, names of the two IP cameras, camera hardware list, camera brand model, Mercusys MC210 MC200, which security cameras, which camera brand is installed, how many cameras do you have and what are they, what are the cameras called, type and number of the cameras, are these professional CCTV cameras, camera models please, which camera devices are installed in the laboratory
**A:** Two Mercusys network cameras, an MC210 and an MC200. Together they see the whole room.
Source: `docs/computer-vision/vision-system.md`

## Q: What is the difference between camera 1 and camera 2?
Also asked: camera 1 or camera 2, which camera is which, difference between the two cameras, do both cameras see the same, which camera looks at the robots, where are the two cameras placed, which area does each camera cover, where is camera 1 mounted compared to camera 2, which corner does each camera watch, which camera is MC210 and which is MC200, door corner camera vs window corner camera, placement of the two room cameras, how camera 1 differs from camera 2, positions of cam 1 and cam 2, cam 1 vs cam 2, door corner vs window camera, how does camera 1 differ from camera 2, which camera covers the window side, where does camera 1 look, is camera 2 a different model, which make and corner belongs to each of the two cameras, how the first camera differs from the second camera
**A:** They do the same work from two opposite corners. Camera 1 looks from the corner on the door side, camera 2 from the corner by the windows. Camera 1 is a Mercusys MC210, camera 2 an MC200.
Source: `docs/camera-identity/TWO_CAMERAS.md`

## Q: What is the difference between detection and identification?
Also asked: detection or identity, does finding a person mean knowing the person, is detecting the same as recognising, does detecting a person mean knowing the person, what does identification mean, detection versus recognition, person detection vs person identification explained, difference between seeing a person and knowing their name, what does detection tell you without identification, why does identification need extra proof, detecting vs identifying someone, meaning of detection compared to recognition, two stages of camera vision, is finding a person the same as knowing who it is, detection versus identification, does detecting me mean that you know who I am, explain how recognising a person differs from detecting one, what is the step from a person to a name, how object or person detection differs from identity recognition
**A:** Detection says that there is a person in the picture. Identification says who it is, and that needs evidence such as a door entry or a clear face match.
Source: `docs/computer-vision/tracking-and-presence.md`

Defaults: title=Camera identity test | kind=TESTED | date=2026-11-24 | intent=test_result_or_metric,camera_and_identity_limitations | about=cameras

## Q: How did we verify the camera identity system?
Also asked: how was the camera identity tested, test of the camera names, camera identity test result, was the identity tracking tested, did the cameras mix up people in the lab test, did the cameras swap names, were people confused by the cameras, was the camera identity tested, how were the camera names checked, how do you know that the names are right, which test was done for the camera names, how was camera identity tracking tested, results of 24 November five lab recordings, how many simulated camera scenes were tested, how often did identity swap happen in replay and lab, walk test 529 of 530 samples, testing camera naming reliability, how was the naming by the cameras evaluated, what experiment did you run for the camera identities, did you validate the camera identity in the real lab, how many identity swaps did you observe, what was the outcome of the simulated scenes, evaluation of the camera identities, how the camera identity system was checked during testing
**A:** In two ways. On 24 November 2026 we made five recordings with both cameras in the lab and checked the names by eye at single moments, and we ran 17 simulated scenes. The simulated scenes gave no wrong name, but in the lab two names were swapped, so a camera name is not a proof.
More: In one walk two people kept their names in 529 of 530 samples. | In a replay with 8 simulated swaps, 4 were noticed.
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How reliable are the camera names?
Also asked: identity accuracy of the cameras, how often is a camera name wrong, camera identity limits, how often is the name on the camera wrong, can the cameras mix up people, are the names on the video correct, error rate of the camera names, what happened when people crossed paths on 24 November, was overall camera naming accuracy measured, reliability of automated camera labels, name swap problem in lab test, how dependable are camera names, what is the accuracy of the camera identification, can the cameras mix up two people, have names ever been swapped, how certain is the identity from the cameras, reliability of the names on camera, how reliable the names displayed by the cameras are
**A:** Not reliable enough to prove who somebody is. In the lab test of 24 November 2026 two names were swapped when people met closely. No general accuracy was measured.
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How fast do the cameras analyse the picture?
Also asked: camera analysis rate, frames per second of the cameras, camera speed, camera performance, are the cameras slower with many people, how many pictures per second do the cameras process, is the camera analysis live, what frame rate does the detection have, how quick is the person detection, does it get slower when many people are there, how many frames per second do cameras process, camera fps limit in lab test, what happens to camera speed with 6 or more people, fps drop in crowded room, frame rate of camera analysis, camera detection speed, what frame rate do the cameras reach, how many frames per second are analysed, does the analysis slow down with more people, is the camera analysis real time, fps of the camera analysis, how quickly the cameras analyse incoming frames
**A:** About 6 pictures per second for each camera, which is the set limit (58-minute test in the lab, 24 November 2026). With six or more people in the picture it dropped to 4.6 and 4.1.
Meta: title=Camera speed test
Source: `reports/final-giu-lab-evidence-2026-11-24/RESULTS_FOR_THE_PAPER.md`

## Q: How do the cameras count people?
Also asked: how do you count people, how are people counted, how does the system know how many people are in the picture, how does the people counter work, how does the camera count persons, how does it count the people in the room, how is the number of persons calculated, is a person counted twice with two cameras, why is the number of people wrong, how does camera person counting work, is camera count for whole room or just current frame, why might camera count miss someone sitting behind gear, person count per picture explained, limitations of camera headcount, does camera count hidden people, how cameras estimate how many people, how does people counting work, how do you know the number of people in the picture, does the counter include people behind furniture, is the camera count the total for the room, explain the people counter, how the portal estimates the number of people in the room
**A:** A small detection program looks at every analysed camera picture and counts the people it finds. The number is for the picture, not for the whole room: somebody who is hidden or outside the picture is not counted.
Meta: title=Camera guide | kind=DOCUMENTED | date=2026-11-30 | intent=camera_and_identity_limitations
Source: `docs/computer-vision/tracking-and-presence.md`

## Q: How well do the cameras find people?
Also asked: how accurate is the camera at finding people, how accurate are the cameras at detecting people, how accurate are the cameras, how accurate is the person detection, detection accuracy, recall and precision of the camera, detector recall, how good is the person detector, how many people does the detector miss, person detector accuracy, how many people are missed by the cameras, what is the detection rate, how precise is the detector, how good is the person detection, result of the detector test, how often does the camera overlook somebody, person detection recall and precision results, how many of 218 people did YOLO26s find, why was 92.3 percent higher than the 71 percent test, detection score on 74 held out pictures, loose box versus tight box detection rate, who gets missed most by person detector, camera person finding accuracy, what recall does the person detector have, give me the detection rate on unseen pictures, how many people did the detector miss, precision and recall of the camera model, what percentage of the people is detected, how well the detector finds people in the laboratory images
**A:** On recordings that were not used to choose it, the detector found 155 of 218 people (71 %) with a closely fitting box, and 77 % of its boxes were right. On the 123 pictures that were used to choose it, it had found 92.3 %. People who are partly hidden are missed most often.
More: The test used 74 pictures from both cameras of 17 and 24 November 2026. When a loosely fitting box also counts, it found 89 % of the people.
Meta: title=Person detector test, December 2026 | date=2026-12-29
Source: `docs/benchmarks/person-detection-later-recordings-2026-12-29/README.md`, `docs/CV_BENCHMARK_2026-10-26.md`

Defaults: title=Phone scan guide | kind=DOCUMENTED | date=2026-11-30 | intent=project_how_to_or_procedure | about=phone_scan

## Q: How do I use the phone scan?
Also asked: how do I use the AR scan, how does the AR scan work, how do I use AR, use AR Scan, scan the lab, how do I scan a marker, scan the QR marker of a device, how does AR work here, AR view, point the phone at a device, augmented reality in the lab, how do I scan a device, where do I find the scan, what do I do with the phone in front of a device, how does Scan the lab work, how do I see the values of a device with my phone, explain the AR scan, how do I scan a device with my phone, steps to use Scan the lab page, can I speak a question after scanning a QR marker, phone AR workflow for lab staff, what pops up when I point phone at equipment marker, using mobile camera to inspect lab devices, scan the lab instructions, how phone AR works, use Scan the lab, scan QR sticker phone, point phone at device, how do I scan something with my phone, how do I use augmented reality here, what do I do with these black and white markers, how can I point my phone at a device and get information, how does the scan page work, scan a device with my mobile, how to scan laboratory equipment using the phone
**A:** Open "Scan the lab" on your phone (lab staff only) and point the camera at a device. Its QR marker opens the card with what it is and its live state. Then you can ask a question about it, typed or spoken.
Source: `docs/SCAN_THE_LAB.md`

## Q: Where do I print the markers of the devices?
Also asked: print the QR markers, print the QR codes for the devices, get a marker for a device, make a new marker, where are the QR stickers for the devices, how do I get a new marker, the sticker of a device is gone where do I print one, how large must a marker be, print stickers for the scan, how to print QR stickers for lab equipment, where are printable device markers located, getting QR tags for equipment list, printing markers from Scan the lab, where staff find QR labels to stick on devices, download or print AR markers, location of marker printing page, print QR stickers, where are device markers, print AR labels, where can I get the stickers for the devices, I need a new marker for a device, how do I print the QR markers, who can print the markers, printing device markers, the marker on the robot is gone so where do I get another, where the equipment identification markers can be obtained
**A:** The staff open "Scan the lab", press Markers and then Print. Every device and every item of the equipment list has its own marker there.
Meta: title=Phone scan guide | kind=CURRENT_CODE | intent=project_how_to_or_procedure
Source: `frontend/src/pages/ScanSetup.tsx`

## Q: What does AR mean?
Also asked: augmented reality, what is AR, what is AR Scan, what is "Scan the lab", what is augmented reality, what does AR stand for, what is meant by the scan page, is AR the same as VR, explain what AR is in this portal, what does augmented reality do on my phone, meaning of AR in smart lab, overlaying device info on phone camera, which portal page is the AR view, AR definition for a beginner, what is augmented reality here, meaning of augmented reality, AR page in portal, what is AR short for, what do you mean by augmented reality, explain AR in simple words, what is this AR thing in the portal, meaning of AR, what augmented reality means in the Smart Lab
**A:** Augmented reality: your phone shows information about a device on top of the camera picture. In the portal it is the page "Scan the lab".
Source: `docs/PORTAL_GUIDE.md`

## Q: Which phone do I need for the scan?
Also asked: does the scan work on an iPhone, Android phone, which browser for the phone scan, phone requirements, does the scan work on my phone, does it need an iPhone, is my old phone good enough, which browser do I need for the scan, does the phone scan need an app, does phone scan work on android and iphone, phone requirements for AR scanning, what browser do I need for Scan the lab, can any smartphone run lab AR, does my phone need lab wifi for scanning, supported phones for AR view, which phones work AR, android iphone scan, browser for phone scan, does the scan work with an iPhone, is my old phone good enough for the scan page, do I need a special phone for AR, which browsers work for the scan, phone requirements for the scan, can I scan with Android, which phones are compatible with the equipment scan
**A:** Any phone with a camera and a current browser, for example Chrome or Safari. It must be in the laboratory Wi-Fi and trust the laboratory's certificate; the Phone setup page shows how.
Source: `docs/augmented-reality/device-compatibility.md`

## Q: Which objects can AR Scan recognise?
Also asked: AR classes, what does the phone recognise, which devices can the phone scan find, what can the phone recognise, which devices does the camera of the phone know, does the scan recognise the robots, can the scan recognise a screwdriver, how many objects can AR recognise, list of objects phone scan recognises, how many kinds of equipment can AR detect, can AR spot the robots and part bins, does phone scan recognise the router and switch, what 12 items does the AR detector know, which lab hardware works with AR camera, supported object classes in AR scan, what AR recognises, 12 objects phone scan, does AR see UR5e, what can the phone scan identify, which things does the AR scan know, how many object classes does your detector have, can the scan recognise the robots, does the scanner know the network switch, list of recognisable objects, which equipment categories the AR scan can recognise
**A:** Twelve kinds: the reusable bin, consumables bin, environment node, door controller, network switch, router, UR5e and its panel, FANUC and its panel, lab PCs and the lab door.
Meta: intent=system_architecture,project_how_to_or_procedure | kind=CURRENT_CONFIG
Source: `backend/data/models/detectors.json`

## Q: Which model does AR Scan use?
Also asked: AR detector version, phone AR model, object detector of the phone scan, which AI is in the phone scan, which model recognises the devices, what finds the objects in the phone picture, does the phone scan use YOLO, which YOLO version powers phone AR, does AR object detection run on my phone or laptop, name of the phone scan AI model, how many classes is the AR model trained on, YOLO11s model in scan the lab, where does phone object detection compute, model behind mobile AR, which network recognises the objects in the phone scan, what is the AR detector based on, did you train a YOLO for the AR scan, does the recognition run on my phone, which detector version is used for the scan, which detection model is used by the AR scan
**A:** A YOLO11s detector that was trained on pictures of our own lab (version 8, 12 kinds of objects). It runs on the laptop, not on the phone.
Meta: intent=system_architecture | kind=CURRENT_CONFIG
Source: `backend/data/models/detectors.json`

## Q: Why does AR not tell which PC it sees?
Also asked: AR PC identity, which computer is this, two devices that look the same, why must I scan the marker, why does it only say lab PC, the scan does not show which computer it is, why are all PCs the same for the scan, how do I scan a certain PC, why can AR not distinguish between PC 1 and PC 2, phone scan sees lab PC but not which number, how do I know the exact workstation with phone AR, why do all computers look the same to AR, identifying a specific PC using QR marker, AR cannot tell computers apart, why scan QR sticker on a lab PC, why does the scan only say lab PC, can the AR scan tell PC 3 from PC 4, the phone does not know which computer it is, why are the PCs not distinguished in the scan, scan says lab PC but not the number, why the AR scan cannot identify an individual laboratory PC
**A:** The look shows only that it is a lab PC, not which one, because they all look the same. Scan the QR marker on it to get the exact device.
Source: `docs/SCAN_THE_LAB.md`

## Q: What can I do if the marker is not read?
Also asked: why does the phone scan not find the device, the scan does not work, QR marker does not work, marker too far away, unreadable marker, phone does not recognise the marker, the QR code on the robot does not scan with my phone, the scan does not react, my phone does not read the code, the marker cannot be scanned, the sticker is dirty and the phone does not read it, the scan finds nothing, QR code on the device not recognised, phone will not scan the QR sticker, AR marker is not getting detected, tips when camera cannot read equipment QR, glare stopping phone from scanning marker, what if the paper QR label is torn or faded, marker scan failing on my phone, fixing unread device QR label, phone cant scan marker, AR QR not reading, reflection on QR sticker, damaged sticker, my phone does not read the marker, the scanner ignores the code on the device, the QR sticker is not detected so what can I do, scan does not react to the marker, marker is scratched and will not scan, what to try when the phone cannot read an equipment marker
**A:** Go closer, hold the phone still and avoid reflections; the whole marker must be in the picture. If it is damaged, staff can print a new one on the Markers page.
Source: `docs/SCAN_THE_LAB.md`

## Q: Does the phone scan recognise people?
Also asked: who is this person on the phone, face recognition with the phone, people in the phone view, does my phone recognise faces, can I find out who somebody is with the phone, does AR show names of people, what does the scan show for a person, will phone scan tell me a students name, how does Scan the lab label people in view, when does a person name appear on phone scan, face matching inside mobile AR for staff, does AR identify unknown students, how phone AR handles people in frame, person recognition in phone scan, if I point the phone at a person does it show the name, does the scan page identify people, can I find out who somebody is with the AR scan, what does the phone show for a human, people in the phone scan, whether the phone scan is designed to identify people
**A:** It marks a person only as "person". A name appears for staff only after a clear match with a registered face; otherwise the person stays unnamed.
Meta: intent=camera_and_identity_limitations | kind=CURRENT_CODE | about=phone_scan,cameras
Source: `backend/app/api/routes/scan.py`

## Q: Are the pictures of the phone scan stored?
Also asked: does the phone scan save photos, phone camera privacy, are my scan photos saved, does the phone scan store pictures, where do the pictures of the scan go, is a photo kept when I scan, does Scan the lab save my phone photos, are frames from AR scanning stored on disk, privacy of phone camera snapshots, what happens to each picture after phone scan checks it, does server keep mobile AR images, are phone scan captures deleted immediately, storage of AR camera images, is my phone's picture saved when I scan, what happens to the photos from the scan page, do you store what my phone camera sees, are scan images kept, does the scan upload my photos somewhere, whether images taken during the phone scan are retained
**A:** No. Each picture is checked once and then dropped.
Meta: intent=security_and_permissions | kind=CURRENT_CODE
Source: `backend/app/api/routes/scan.py`

## Q: Is the live data on the phone card still current?
Also asked: old data in the AR card, how do I know that the card is up to date, is the value in the scan live, how old are the values on the scan card, does the scan show the current state, is the information on the phone up to date, how fresh is the info on a phone scan card, can I see if a scanned device stopped reporting, does the AR card warn about outdated values, timestamp on phone scan equipment card, staleness indicator in Scan the lab, how do I know AR live data is not old, freshness of phone AR readout, how fresh are the values on the scan card, can the card on my phone be out of date, is what the AR card shows live, how do I know whether the card is up to date, age of the data on the scan card, whether the live information shown on an AR equipment card is up to date
**A:** Every card shows when the device last reported. If the last report is too old, the card says so instead of showing the value as current.
Meta: intent=device_last_seen,offline_and_failure_behavior | kind=CURRENT_CODE
Source: `backend/app/services/scan.py`

## Q: How good is the object detector of the phone scan?
Also asked: accuracy of the equipment detector, AR detection test, how many objects does the phone find, how exact is the object recognition of the phone, how was the object detector tested, how often does the scan recognise the wrong device, accuracy of AR, accuracy of the phone scan object model, how many single and multi object photos did AR find, test scores for mobile AR detector, why might phone scan test numbers look optimistic, 240 of 240 camera view AR score, were AR training and test photos from the same day, phone scan model benchmark results, how accurate is your own trained detector, what are the test results of the AR model, how many objects did the scan detector find in the test, is there overlap between training and test pictures, accuracy of the phone scan detector, how well the phone scan detector recognises equipment
**A:** On our own test pictures it found 178 of 183 objects in photos with one object, 222 of 238 in photos with several, and 240 of 240 in camera views. Training and test photos come from the same sessions, so the values may be too good.
Meta: title=Equipment detector test | kind=TESTED | date=2026-11-17 | intent=test_result_or_metric
Source: `README.md`

Defaults: title=Phone scan guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure,security_and_permissions | about=phone_scan

## Q: Can students use Scan the lab?
Also asked: is Scan the lab for students, who can use the phone scan, can I use AR as a student, why can I not open Scan the lab, is the scan only for staff, why is the scan page missing for me, am I as a student allowed to scan, do I have access to AR, the scan page is closed for me, am I allowed to open Scan the lab as a student, why can a student not see AR scan, who gets access to Scan the lab and markers, student permission for mobile AR, is phone scan staff only, can students print equipment QR markers, role needed for AR scanning, students use Scan the lab, why student no AR scan, phone scan staff only, I am a student so may I scan the devices, why can't I find the scan page as a student, who is allowed to use the AR scan, is the scan open to everyone, scan page for students, whether students are allowed to use the laboratory scanning feature
**A:** No. Scan the lab and the pages for its markers are for lab staff and administrators only.
Source: `backend/app/api/routes/scan.py`, `frontend/src/App.tsx`

## Q: Why does the phone scan need a certificate?
Also asked: why does Scan the lab need HTTPS, why does the phone camera not open in the browser, secure page on the phone, why is a certificate needed on the phone, why does the browser block the phone camera, why is http not enough for the scan, what is the certificate on the phone for, why do I have to install something on my phone, why must I install a certificate for phone scan, reason mobile browser blocks camera without HTTPS, why does local portal need its own certificate, security certificate requirement for phone mic and camera, why phone scan fails without trusting lab cert, browser camera rule on local network, purpose of installing lab certificate, why do I have to install a certificate before scanning, why does the phone camera only work over https, what is the reason for the certificate on the phone, why won't the browser let the page use my camera without it, certificate needed for the camera, why the phone scan requires a trusted certificate
**A:** A phone lets a web page use its camera and microphone only over a secure connection. The portal runs in the lab's own network, so it uses its own certificate, which is installed on the phone once.
Meta: kind=DOCUMENTED
Source: `docs/SCAN_THE_LAB.md`, `README.md`, `frontend/src/pages/ScanSetup.tsx`, `tools/voice/README.md`

## Q: How do I install the certificate on my phone?
Also asked: certificate on an iPhone, certificate on Android, make the phone accept the certificate, set up my phone for the scan, install the certificate on a Samsung phone, phone setup, how do I set up my phone, where do I download the certificate, trust the lab certificate on iOS, my phone says the page is not safe how do I fix it, steps to prepare a phone for the scan, steps to trust lab certificate on Android or iPhone, where is the Phone setup guide, who can open the Phone setup page, setting up HTTPS cert on my smartphone, guide to install lab CA on mobile, how staff configure a phone for AR, installing portal certificate on phone, how can I put the lab certificate on an iPhone, steps to install the certificate on Android, where is the phone setup page, how do I make my phone trust the lab's website, set up my phone for the portal, how to install the required certificate on a phone
**A:** Connect the phone to the laboratory Wi-Fi, open the portal's Phone setup page and follow its steps for Android or iPhone. Only lab staff can open this page.
Meta: role=staff
Source: `frontend/src/pages/ScanSetup.tsx`, `docs/SCAN_THE_LAB.md`

Defaults: title=Camera system guide | kind=DOCUMENTED | date=2026-12-30 | intent=camera_and_identity_limitations | about=cameras,door

## Q: What happens when a second person walks in behind someone?
Also asked: two people enter on one card, piggybacking, somebody sneaks in behind another person, somebody slips in with me, a friend came in right behind me does the system notice, what if two people come in with one card, somebody came in together with me, does the system see that two persons went through the door, can someone sneak in, is it noticed when somebody uses my entry, tailgating behind someone at the lab door, what happens if two students enter on one swipe, door alert when someone sneaks in behind me, more people on camera than door entries, someone walked in right behind me without scanning, how does lab notice piggybacking at the door, unbadged second person walking in, tailgating at door, two people enter one swipe, someone walked behind me, what if somebody slips in behind me, how do you deal with tailgating, can two people go in on one unlock, does the system notice piggybacking, three people entered but only one scanned, someone followed me through the door, how the tracking system handles a second person entering behind another
**A:** The door records only the person who opened it. If the cameras then see more people than have entered, the staff get the alert "More people seen than entered at the door".
Source: `docs/computer-vision/tracking-and-presence.md`

## Q: What does the alert "Person in the lab with no door entry" mean?
Also asked: someone is on camera but nobody used the door, more people than entries, unknown person alert, no door entry alert, what should I do about the no door entry alert, the portal says somebody is inside without an entry, why does the portal think somebody has no entry, a person was seen but there is no entry, meaning of Person in the lab with no door entry alert, why did staff get no door entry warning, difference between no door entry and more people than entered, 8 second delay for tailgating warning, what should staff do on a no door entry alert, does alert accuse someone of breaking in, explaining unbadged person camera alert, there is an alert about a person without a door entry so what do I do, what does it mean when a camera reports somebody with no entry, how should staff react to a person with no door entry, the alert says person in the lab with no door entry, the camera saw a person who never came through the door so what does that alert tell me, what the alert about a person without a door entry means
**A:** A camera sees somebody while no door entry is open. Look before you act: the person may have been inside before or come in without using the door reader. The system does not decide who it is.
More: "More people seen than entered at the door" is another warning: it comes after 8 seconds when the cameras see more people than the door has let in.
Meta: role=staff | about=cameras,alerts | intent=environment_alert_status,camera_and_identity_limitations
Source: `docs/computer-vision/tracking-and-presence.md`

Defaults: title=Person detector test, December 2026 | kind=TESTED | date=2026-12-29 | intent=test_result_or_metric,camera_and_identity_limitations | about=cameras

## Q: Why were the camera test pictures marked twice?
Also asked: second drawing of the person boxes, stricter boxes in the detector test, 145 of 220, how well did the two box drawings agree, test pictures labelled a second time, why are there two results for the detector test, what is the difference between 71 and 66 percent, why were the boxes drawn again, who drew the boxes, is one of the box drawings wrong, why were the 74 camera test frames annotated twice, second box drawing recall and precision numbers, how many boxes agreed between both annotations, effect of stricter human labelling on YOLO score, 145 of 220 second pass person detection, did two different people draw the boxes, reason for double labelling camera test, why did you label the images two times, what was the point of the second annotation, how consistent are your labels, is there an inter-annotator comparison, what result did the stricter boxes give, second labelling of the test pictures, why some camera test images were annotated more than once
**A:** To see how much the result depends on the drawing of the boxes. With the stricter second drawing the detector found 145 of 220 people (66 %), and 72 % of its boxes were right. Both drawings were made by the same person and agree in 166 boxes.
Source: `docs/benchmarks/person-detection-later-recordings-2026-12-29/README.md`

## Q: What are the three marker styles on the Asset markers page?
Also asked: illustrated vs marker pack vs object shape markers, how big should printed QR markers be, can I download all AR markers as one PDF, filter markers by devices or bins, marker style options in Scan the lab, minimum size for printed QR stickers
**A:** Staff can switch between "Illustrated" (object pictures with the real QR placed inside), "Marker pack" (colour-coded cards with the asset name and key) and "Object shape". You can filter by All, Devices, Consumables bins or Equipment/reusable items, print directly, or use "Download PDF". Printed markers should be stuck on a flat visible face at least 6 cm wide.
Meta: title=Phone scan markers guide | kind=CURRENT_CODE | date=2026-12-30 | intent=project_how_to_or_procedure | about=phone_scan | role=staff
Source: `frontend/src/pages/ScanSetup.tsx`

## Q: Why are two cameras needed?
Also asked: why are there two cameras, wouldn't one camera be enough, what would be lost with only one camera, what is the benefit of a second camera, why did you install two views, is the second camera only a backup, why not a single wide-angle camera
**A:** One camera cannot see the whole room, and people hide behind each other. Two views from opposite corners cover it, and a person seen by both must not be counted twice.
Meta: title=Design decisions | kind=DOCUMENTED | date=2026-12-30 | intent=project_history_or_decision | about=cameras
Source: `ARCHITECTURE_DECISIONS.md`, `docs/defense/DEFENSE_BRIEF.md`

## Q: What happens when one of the two cameras fails?
Also asked: does the other camera keep running, camera 2 is broken so is camera 1 affected, are the cameras independent of each other, one camera lost its power, failure of a single camera, can a dead camera stop the other one
**A:** The other one keeps working, because each camera has its own program. In a simulated test with a dead second camera the first one ran on without an error.
Meta: title=Two cameras | kind=TESTED | date=2026-12-30 | intent=offline_and_failure_behavior | about=cameras
Source: `docs/camera-identity/TWO_CAMERAS.md`

## Q: What happens if somebody moves a camera?
Also asked: the camera was bumped, does a turned camera still work, how is a changed camera view noticed, someone rotated the camera, camera angle changed, must the cameras be set up again after a knock, what happens if someone bumps or moves a camera
**A:** The camera program notices it and corrects small shifts. If it cannot, the staff get the message "Camera view changed" and mark the places in the picture again.
Meta: title=Camera limits | kind=DOCUMENTED | date=2026-12-30 | intent=camera_and_identity_limitations | about=cameras | role=staff
Source: `docs/computer-vision/limitations-and-validation.md`, `backend/app/api/routes/security.py`

## Q: Does the camera picture lag behind?
Also asked: how old is the picture that is analysed, is there a queue of old frames, does the video build up a delay, what do you do when the analysis is too slow, are frames skipped, delay of the camera analysis
**A:** The analysis always takes the newest picture and skips the older ones, so no delay builds up. The time from the camera lens to the laptop was not measured.
Meta: title=Camera timing | kind=DOCUMENTED | date=2026-12-30 | intent=test_result_or_metric | about=cameras
Source: `docs/LATENCY.md`

## Q: Which person detectors were compared?
Also asked: what alternatives to YOLO26s were tested, did you test transformer detectors, list the models of the detector benchmark, was RF-DETR part of the comparison, which YOLO versions did you try, candidates for the person detector
**A:** Models from six families: YOLO26, YOLO11, YOLOv8, YOLOv10, RT-DETR and RF-DETR. All of them were run on the same 123 pictures from our own lab.
Meta: title=Camera benchmark | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=cameras
Source: `docs/CV_BENCHMARK_2026-10-26.md`

## Q: How large was the test set for the person detector?
Also asked: how many pictures were in the detector comparison, how many people were in the test images, size of the benchmark for the cameras, on how much data is the choice of YOLO26s based, number of labelled people, what pictures did you use to compare the detectors
**A:** 123 pictures with 363 people, from our own lab recordings. Most of the people were seated or partly hidden.
Meta: title=Camera benchmark | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=cameras
Source: `docs/CV_BENCHMARK_2026-10-26.md`

## Q: How well does the camera follow people?
Also asked: result of the tracking test, how often does the tracker lose a person, number of ID switches, IDF1 of the tracker, how good is the tracking, evaluation of the person tracking
**A:** In three recorded clips with 14 people (310 seconds) the chosen setting had 12 changes of the track number and an IDF1 of 0.87. That is a test with recordings, not with live cameras.
Meta: title=Tracking benchmark | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=cameras
Source: `docs/CV_BENCHMARK_2026-10-26.md`

## Q: What does the alert "Face does not match the door entry" mean?
Also asked: face and door entry do not fit together, the camera says it is a different person than at the door, face recognised by the camera is not the person from the door, card sharing alert, mismatch between the camera and the door, somebody entered with a foreign card
**A:** The camera clearly recognised another person than the one who was let in at the door. Somebody may have shared a card, so the staff should look.
Meta: title=Presence alerts | kind=DOCUMENTED | date=2026-12-30 | intent=camera_and_identity_limitations | about=cameras | role=staff
Source: `docs/computer-vision/tracking-and-presence.md`

## Q: Was the phone scan measured on a real phone?
Also asked: how fast is the AR scan, how long does it take until the card appears, speed of the marker scan, scan latency on a mobile phone, was augmented reality tested with real phones, time from marker to card
**A:** Its speed was not measured on a real phone. In a test with a simulated phone camera the card appeared about 0.25 seconds after the marker was seen.
Meta: title=Phone scan test | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric | about=phone_scan
Source: `docs/SCAN_THE_LAB.md`, `KNOWN_ISSUES.md`
