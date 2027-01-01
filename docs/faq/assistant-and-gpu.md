# FAQ: the assistant, its models and the graphics card

Defaults: title=Assistant guide | kind=CURRENT_CONFIG | date=2026-12-29 | intent=AI_assistant_and_automation | about=assistant

## Q: Where does the assistant get its knowledge?
Also asked: knowledge sources, what does the assistant read, how does the assistant know the answers, where do the answers come from, where do your answers come from, what are your sources, how do you know that, which documents do you read, who wrote the answers, on what are your answers based, how does the helper bot know stuff, sources behind the assistant replies, where do live numbers in chat come from, does the chatbot search the web, what feeds the assistant, how are answers generated locally, assistant knowledge sources, what are the sources of your answers, where do you take your information from, how do you know all these things, on what basis does the assistant answer, I was wondering where your answers actually come from, where the assistant obtains its information and explanations
**A:** Current values come straight from the portal's records. Explanations come from checked answers and documents of this project. Everything stays on the laptop.
Meta: kind=DOCUMENTED
Source: `docs/ai/knowledge-and-context.md`

## Q: Where is AI used in the project?
Also asked: how is AI used in this project, what does the AI do here, which parts use artificial intelligence, AI features, use of machine learning, where do you use machine learning, is there machine learning in the project, where is a neural network used, list the AI features, which parts of the lab actually use AI, list all machine learning features, where does artificial intelligence run, does the lab use AI for speech and vision, summary of AI modules, is AI running in the cloud or locally, all AI components in smart lab, which parts of the system use artificial intelligence, where exactly is machine learning applied, is there any AI in here, what is the AI doing in this lab, list the AI components, does the project use neural networks, which parts of the project use artificial intelligence
**A:** The room cameras find people, the door compares your face, the phone scan recognises objects, spoken questions become text, and a small language model writes summaries. All of it runs on the project's own laptop.
Meta: intent=system_architecture,AI_assistant_and_automation | title=Overview of the AI parts | date=2026-12-30
Source: `docs/computer-vision/vision-system.md`, `docs/ai/assistant-overview.md`, `docs/ai/model-configuration.md`, `backend/data/models/detectors.json`

## Q: Which AI model answers in the portal?
Also asked: model in use, which LLM, what language model is the assistant, name of the AI model, are you a chatbot from the internet, which LLM is behind you, are you a language model, what model are you, are you based on a large language model, who writes your answers, does an LLM write the chat replies, what is Qwen2.5 1.5B used for here, does a language model answer my normal questions, which model writes weekly summaries, how are normal chatbot answers picked, is an LLM generating every reply, model behind portal assistant, which language model is behind you, what LLM do you run on, is there a big language model writing these answers, name of the model you use, which model are you based on, which model is used for summaries and whether it writes checked answers, are you a well-known chatbot, are you one of the big chatbots, are you just another chatbot with a new name, do you use a chatbot from a big company, is this one of the famous AI chatbots, are you based on a famous language model, who developed the language model, are you smarter than other chatbots
**A:** No language model writes the answers: they come directly from the lab's records or from checked answers. A small model on the laptop (Qwen2.5 1.5B) only writes the summaries of open issues and of the week.
Meta: kind=DOCUMENTED | date=2026-12-30
Source: `docs/ai/model-configuration.md`

## Q: What is the assistant for?
Also asked: tell me something about yourself, purpose of the assistant, role of the assistant in the lab, what does the assistant do, is the assistant available, can the assistant help me, how does the assistant answer questions, what can I ask you, how can you help me, what are you good for, what do you do, which topics do you know, give me examples of questions, what should I ask, what kind of questions can I ask the bot, how can the assistant help a student, things I can ask the lab helper, can the assistant edit my stock, purpose of the chat helper, what is this chatbot good for, assistant capabilities, hello what do you do, I have never used you before so what can you do for me, what is your job here, what kinds of laboratory questions the assistant can answer
**A:** Ask it about the lab: which devices are online, how many screws are left, who has a booking, or how something works. It answers from the portal's records and from checked answers. It changes nothing by itself.
Meta: title=Assistant guide | kind=DOCUMENTED
Source: `docs/ai/assistant-engine.md`

## Q: What can the assistant not do?
Also asked: limits of the assistant, may the assistant change something, can the assistant open the door, is the assistant read-only, can the assistant switch devices, what are you not allowed to do, what are your limits, can you control the lab, which things can you not answer, can you switch things on, what is forbidden for the assistant, can the chatbot unlock the door for me, can the bot move the robot arm, does the assistant modify bookings on its own, limits of what the AI can do, things the helper refuses to touch, can the bot change hardware state, what are you not able to do, which things are beyond your abilities, are there actions you are not allowed to perform, can you control the devices yourself, what should I not expect from you, which actions the assistant is not permitted to perform
**A:** It only reads and explains. It cannot open the door, move a robot, switch a device, or change bookings and stock by itself.
Meta: intent=AI_assistant_and_automation,security_and_permissions | kind=DOCUMENTED
Source: `docs/ai/security-and-limitations.md`

## Q: Can the assistant show passwords or keys?
Also asked: Wi-Fi password, API key, secret values, card numbers, can you tell me the admin password, do you know the wifi password, can you give me the API key, would you tell me a secret, can you show the card number of somebody, will the bot give me wifi or admin passwords, can I ask the assistant for device keys, does the chatbot know RFID card numbers, asking the AI for secrets, is sensitive data hidden from the assistant, can the bot leak credentials, will it reveal passwords, would you ever reveal a credential, do you know any secret keys, is it possible that you leak a password, can people get card numbers out of you, could you accidentally tell somebody the admin password, whether the assistant can reveal passwords keys or access credentials
**A:** No. Passwords, keys and card numbers are not in its knowledge, and it refuses such questions.
Meta: intent=security_and_permissions | kind=DOCUMENTED
Source: `docs/ai/security-and-limitations.md`

## Q: Does the assistant send my questions to the internet?
Also asked: is a cloud AI used, is an online chatbot used, are my questions private, local AI, do you send data to an AI company, is my chat sent to a company, do my questions leave the lab, does the assistant need the cloud, who else gets my questions, is my chat history sent to an AI company or the cloud, privacy of questions asked to the bot, does voice or text leave the laptop, external API calls from the assistant, are my chatbot prompts kept local, does the assistant need cloud AI, does an AI company see what I type here, is my question processed in the cloud, where are my questions processed, are my chats sent to an outside company, does what I ask here stay inside the lab, whether questions are transmitted to an external service, do you use an online AI service, do you use the interface of an AI company, is my data shared with an AI company, can an AI company read my chat, do my questions go to an online chatbot, does a chatbot company get my questions, is an AI service on the internet used
**A:** Your questions stay on the laptop. The language models, the search and the speech run there, and nothing is sent to an outside service.
Meta: intent=AI_assistant_and_automation,security_and_permissions | kind=DOCUMENTED
Source: `docs/deployment/local-network-and-offline.md`

## Q: Was the language model trained on the laboratory's data?
Also asked: fine-tuning, did you train the language model, is the language model trained with lab data, did you fine-tune a model, was the AI trained with our data, do you learn from our records, has the assistant been trained here, do you learn from my questions, did you fine tune an LLM on lab records, was the AI model trained on our database, do you retrain the model when stock changes, how does the model see new values without training, custom trained language model, pre trained vs fine tuned LLM, retraining needed for new data, did you fine-tune the language model, was the LLM trained with lab records, do you learn from our data, how was the assistant trained, is retraining necessary when a value changes, fine-tuning of the assistant, whether the language model needs retraining when laboratory data changes
**A:** No. The models are used as they are. They get the current records and documents together with the question, so a changed value never needs a new training.
Meta: kind=DOCUMENTED
Source: `docs/ai/knowledge-and-context.md`

## Q: Can models be trained while the cameras run?
Also asked: is model training allowed while the cameras run, training next to the cameras, does training use the graphics card, where are the detectors trained, can I train a model during the day, is training possible while the cameras are on, when can a model be trained, does training disturb the cameras, can I train YOLO while security cameras run, where do you train new vision models, does training take away the GPU from cameras, why use google colab for training, training models during lab hours, can training and live cameras share the laptop, GPU conflict with model training, can I run a training job while the lab is running, where do you train the detector, is it ok to train a network on the lab laptop during operation, does training compete with the cameras, where does model training happen, whether model training can take place while camera inference is running
**A:** No. Training needs the whole computer, so it runs on Google Colab or only while the Smart Lab is stopped. The cameras always keep the graphics card.
Meta: kind=CURRENT_CODE | about=gpu,cameras
Source: `tools/vision_train/overnight_r2.py`

## Q: Does the document search use the graphics card?
Also asked: does the search use the GPU, do embeddings run on the GPU, where does the search run, search index and GPU, does the search need the GPU, where does the comparison model run, is the document search done on the processor, does text search use the graphics card, where does document lookup run, will searching docs slow down camera GPU, CPU or GPU for knowledge search, does embedding search take VRAM, graphics card usage of doc search, hardware used for document search, does the search in the documents need the GPU, is the retrieval done on the processor, does looking up documents slow the cameras down, which hardware runs the document search, does your text search occupy the graphics card, whether document retrieval uses the GPU or the CPU
**A:** No. The search in the documents always runs on the processor, so it never takes the graphics card away from the cameras.
Meta: kind=CURRENT_CODE | about=gpu,assistant
Source: `tools/knowledge/kb.py`

## Q: Can I talk to the assistant?
Also asked: voice assistant, speech, does the assistant speak, voice questions, can you hear me, can you speak, do you have a voice, can I use my voice, does voice control work, can I ask with the microphone, does the assistant support voice input, will the bot read the answer out loud, does my voice recording leave the room, voice chat feature, talking to the portal helper, speech support in assistant, do you understand spoken language, is there voice input, my hands are full so can I simply talk to you, do you answer out loud, voice control for the assistant, whether I can speak to the assistant and hear its response
**A:** Yes. Your speech is turned into text on the laptop and the answer is read aloud. No recording leaves the laptop.
Meta: kind=DOCUMENTED
Source: `docs/ai/assistant-overview.md`

## Q: How is a spoken question understood?
Also asked: how is the voice command understood, how does the speech recognition work, which speech model is used, how does the voice assistant work, how does the assistant understand my voice, speech to text, how do you turn my voice into text, what happens with my recording, is my voice recorded, which program listens to me, where is my speech processed, how does voice to text work locally, which speech recognition engine is used, are voice recordings saved on disk, does voice have extra permissions, how spoken questions get processed, whisper speech pipeline, what turns my voice into text, which speech recognition do you use, how does the voice function work inside, is it Whisper that listens to me, what happens with my recording after I speak, does a voice command have more rights than typing, how the system converts spoken questions into text
**A:** A speech program on the laptop (Whisper) turns it into text, and the text is answered like a typed question, with the same rights. The voice can't open the door or move a robot, and the recording is not kept.
Meta: kind=DOCUMENTED
Source: `tools/voice/README.md`

## Q: Can the assistant see me?
Also asked: does the assistant watch me, does the assistant look through the cameras, can the assistant see the lab, does the AI see the camera pictures, do you have a camera, are you watching me, can you look at me, do you see what I do, can you see the room, does the chatbot watch me through the camera, can the assistant look at live video frames, when does the assistant see a picture, does the bot read camera counts or raw video, camera access of the assistant, can the AI see my face in chat, vision access of helper bot, are you watching me right now, do you have access to the camera images, can you look through the cameras, what do you see of me, I feel observed so can you actually see who is asking, whether the assistant can view CCTV images during an ordinary chat
**A:** No. It reads the records of the portal, for example how many people a camera counts, but not the camera pictures. Only in the phone scan it uses the picture from your own phone.
Meta: intent=camera_and_identity_limitations,security_and_permissions | kind=DOCUMENTED
Source: `docs/ai/assistant-overview.md`

## Q: What is the difference between Lab data and Project knowledge?
Also asked: two tabs of the assistant, which tab should I use, lab data or project knowledge, what is the Lab data tab, what is the Project knowledge tab, when do I use Project knowledge, why are there two tabs, where do I ask about the project, when should I pick Lab data vs Project knowledge, difference between the two assistant tabs, does it matter which chat tab I use, Lab data tab meaning, Project knowledge tab meaning, can either tab answer both kinds of questions, switching between the two chat modes, which tab should I use for my question, what are the two tabs for, do I ask in Lab data or in Project knowledge, why are there two different modes in the assistant, Lab data versus Project knowledge, how the Lab Data and Project Knowledge modes differ and share information
**A:** Lab data looks at the current records first, Project knowledge at the explanations first. Both can use the other source, so you can ask in either tab.
Meta: kind=DOCUMENTED
Source: `docs/ai/assistant-overview.md`

## Q: What does the assistant do when it does not know the answer?
Also asked: does the assistant invent answers, can I trust the assistant, wrong answers of the AI, why does the assistant say it cannot confirm something, question that is not in the documents, what happens when you have no answer, do you make things up, do you guess, what do you say when you are not sure, why do you say that you found no reliable answer, what happens if the bot has no answer, does the assistant make things up, why did it say it cannot confirm, how does it avoid guessing, behaviour on unknown questions, what if info is missing from docs, does it hallucinate when unsure, do you make things up when you are unsure, what do you say if you have no answer, how do you avoid hallucinations, does the assistant admit that it does not know something, what if my question is not covered, what the assistant should say when its sources cannot confirm an answer
**A:** It says that it cannot confirm it, because it answers only what the records or the documents prove and does not guess.
Meta: kind=DOCUMENTED
Source: `docs/ai/security-and-limitations.md`

## Q: Can the assistant be wrong?
Also asked: are you sure, are you sure about that, do you make mistakes, can I trust your answers, are the answers always right, how reliable are the answers, does the assistant make mistakes, can I trust you, are your answers always right, how sure are you, should I check your answers, what if you tell me something wrong, can the chatbot make mistakes, why might an assistant answer be outdated, how reliable are the bot answers, can the assistant misread my question, trusting assistant replies, errors in chatbot answers, how far can I trust your answers, should I double-check what you tell me, how trustworthy is the information you give, is it possible that you are mistaken, why an answer may be incomplete when a device stops reporting
**A:** Answers can be wrong. It can misunderstand a question, and answers from the records are only as right as the records: if a device is offline or an entry is missing, the answer misses it too.
Meta: kind=DOCUMENTED
Source: `docs/ai/security-and-limitations.md`

## Q: What if two people have the same name?
Also asked: several people with the same first name, two persons with one name, which person does the assistant mean, there are two people called the same, how do you tell two persons with one name apart, what happens with equal names, what happens when two students share a name, two people called the same name in chat, does the portal mix up identical names, how does assistant handle duplicate names, same first name confusion, disambiguating two users with one name, name collision in portal, there are two students called Sara so how do you tell them apart, how do you handle identical names, what happens when a name is ambiguous, can people with the same name be mixed up, two users share a name, what the assistant does when two users have the same name
**A:** Then the assistant asks which of them you mean. In the portal every person has an own account, so they are never mixed up.
Meta: kind=CURRENT_CODE | about=assistant,people
Source: `backend/app/services/assistant/people.py`

## Q: Which model did the benchmark choose and why?
Also asked: why qwen3, language model comparison, why not a bigger language model, why was this language model chosen, why qwen, which language models were compared, why this small model, result of the model benchmark, why did you not use llama, which model was the best in the test, which LLM won the local benchmark, why was Qwen3.5 2B picked over other models, how well did the 7B model perform in testing, why not let the best tested LLM answer chat directly, model comparison results on laptop, how many of 93 benchmark questions did Qwen get right, benchmark winner among local models, how did you select the language model, which LLM won your comparison, what came out of the language model benchmark, on what evidence did you pick the model, was a larger model with seven billion parameters any better, results of the small model comparison, which local model performed best in the documented benchmark and why
**A:** Qwen3.5 2B was the best of the three small models on the laptop: it answered 38 of 93 questions correctly from the documents, the others 22 and 21. That is too few, so no model writes the answers of the assistant.
More: A bigger model with 7 billion parameters was tested on 21 November 2026. It did not answer better and was three to four times slower.
Meta: title=Language model comparison | kind=TESTED | date=2026-12-30 | intent=test_result_or_metric,AI_assistant_and_automation
Source: `docs/benchmarks/ASSISTANT_UPGRADE_2026-12-30.md`

Defaults: title=Graphics card rules | kind=CURRENT_CODE | date=2026-12-29 | intent=AI_assistant_and_automation | about=gpu

## Q: Does the AI run on the GPU?
Also asked: AI on GPU or CPU, does the AI assistant use the GPU, when may the assistant use the graphics card, under which conditions does the model run on the graphics card, which programs use the GPU, who uses the graphics card, does the assistant run on the graphics card, do you use the GPU, is the language model on the GPU or CPU, when does the AI get the graphics card, when is the assistant allowed to use the GPU, two minute idle rule for graphics card, does the language model always run on GPU, when does AI switch from CPU to graphics card, GPU sharing rule for the helper, how long must cameras stop before LLM gets GPU, can assistant use graphics card during quiet hours, does the assistant run on the graphics card or the CPU, when is the AI allowed to use the graphics card, is the language model GPU accelerated, I was wondering if the AI needs the graphics card all the time, under which condition may the LLM take the GPU, when the language model is allowed to use the GPU
**A:** Only when the cameras do not need it. The language model may use the graphics card after all cameras and the phone scan have been idle for two minutes; otherwise it runs on the processor.
Source: `tools/knowledge/gpu_gate.py`

## Q: Why do the cameras come first on the graphics card?
Also asked: why does the assistant not always use the GPU, camera priority, why is the GPU reserved for the cameras, why do cameras have priority, why is the assistant second on the GPU, who gets the GPU first and why, why can the AI not always use the graphics card, why do cameras get priority on graphics card, reason cameras come before the chatbot on GPU, why not give the LLM the 4 GB GPU first, cameras vs assistant GPU priority explained, why can assistant wait longer than cameras, reason for giving VRAM to vision first, camera GPU priority rationale, why do you give the cameras priority on the GPU, what is the reason that vision goes before the language model, why must the assistant wait for the cameras, who gets the graphics card first and why, why camera first, why camera processing has priority over language-model inference
**A:** Because the cameras must react at once and the card has only 4 GB of memory. An answer of the assistant may take a few seconds longer.
Source: `tools/knowledge/gpu_gate.py`

## Q: What happens when a camera starts while the assistant uses the graphics card?
Also asked: camera comes back while the AI is on the GPU, does the AI give the GPU back, switching from AI to camera, what if a camera is switched on while you answer, does the model leave the GPU when a camera starts, camera starts during an answer, who gives up the graphics card, camera turns on while AI is using GPU what happens, does camera kick the language model off VRAM, what happens to LLM when vision starts up, preemption of language model by cameras, will starting a camera interrupt the assistant on GPU, does AI move back to CPU when camera activates, gpu handover to camera, the AI is answering and suddenly a camera starts so what happens, does the assistant give the GPU back when a camera comes on, what is done with the language model once a camera needs the card, is the model thrown off the graphics card when vision starts, camera starts in the middle of an answer, how GPU allocation changes when a camera becomes active
**A:** The language model is removed from the graphics card and goes on with the processor. The cameras get the card first.
Source: `tools/knowledge/gpu_gate.py`

## Q: Is one active camera enough to keep the assistant off the graphics card?
Also asked: only one camera is running, one camera active and the GPU, does one camera block the GPU for the assistant, is a single running camera enough for the rule, what if only one of the two cameras is on, does just one running camera block GPU for AI, if only camera 1 is active does LLM stay on CPU, single active camera GPU rule, does phone scan alone push LLM to CPU, one camera enough to hold graphics card, can assistant share GPU with one camera, single vision stream gpu lock, does a single working camera already block the GPU for the assistant, only one camera is on so may the AI use the graphics card, what if just camera 1 is active and the other one is off, is it enough that one camera is analysing, one camera running and the assistant wants the GPU, whether a single active camera is enough to reserve the GPU for vision
**A:** Yes. As soon as one camera or the phone scan is working, the language model runs on the processor.
Source: `tools/knowledge/gpu_gate.py`

## Q: Does a camera without a picture block the graphics card?
Also asked: does an offline camera block the GPU, camera is off and the GPU, does a disconnected camera keep the assistant on the processor, a camera is on but shows nothing does it still use the GPU, does a broken camera keep the graphics card, black camera picture and the graphics card, camera plugged out does it still block GPU, broken camera with no feed holding GPU, does an idle or dead camera stop AI using VRAM, no video frame camera and GPU priority, when camera gives no image can LLM use graphics card, offline camera blocking GPU check, blank camera feed gpu rule, the camera is unplugged so is the graphics card free then, does a dead camera still keep the GPU reserved, if the camera gives a black picture is the GPU still blocked, a camera without a stream and the graphics card, does a switched off camera count as busy, whether an inactive camera stream prevents the GPU from being used by AI
**A:** No. Only a camera that is really analysing pictures counts. A camera that is off or gives no picture does not keep the graphics card busy.
Source: `tools/knowledge/gpu_gate.py`

## Q: What happens if a camera keeps connecting and disconnecting?
Also asked: unstable camera and the graphics card, camera on and off again and again, what if the camera connection is unstable, camera flapping and the GPU, the camera goes on and off all the time what does the model do, flapping camera disconnecting every minute GPU effect, what if camera keeps dropping and reconnecting, unstable camera connection and AI GPU switch, does flickering camera let LLM onto graphics card, two minute cooldown when camera drops, camera keep reconnecting gpu behaviour, intermittent camera feed and LLM, what does the GPU rule do with an unstable camera, the camera drops out every few seconds so where does the model run, how long must the cameras be quiet before the AI gets the card, a flickering camera connection and the graphics card, camera goes on and off all the time so who gets the GPU, what happens to GPU allocation during repeated camera disconnections
**A:** The language model stays on the processor. The graphics card counts as free only after two minutes without any camera work.
Source: `tools/knowledge/gpu_gate.py`

## Q: What happens if the graphics card is not available?
Also asked: no GPU, graphics card missing, GPU fails, laptop without a graphics card, what if there is no GPU, does the assistant work without a graphics card, what if the graphics driver fails, can it run on the processor only, no GPU on machine does system still work, what if nvidia graphics card fails, can cameras and AI run on CPU only, fallback when graphics card is missing, does smart lab crash without CUDA GPU, behaviour without graphics card, cpu fallback for vision and assistant, would the system still work without a GPU, what if the graphics card breaks, can the whole thing run on a laptop with no NVIDIA card, is a graphics card mandatory, what is the fallback when the GPU driver fails, what happens when the graphics card is unavailable
**A:** Everything runs on the processor. The answers and the camera analysis are then slower, but they still work.
Source: `tools/knowledge/gpu_gate.py`

## Q: Can I ask questions while the cameras are working?
Also asked: does the assistant work during camera operation, assistant while the cameras run, do you still answer when the cameras are on, are you slower when the cameras run, can I use the assistant during a camera recording, can I chat with assistant while cameras are live, does live camera monitoring freeze the chatbot, will simple questions still work during camera use, which assistant parts slow down when cameras run, using assistant during busy camera hours, are checked answers delayed by live cameras, chatbot speed with active cameras, do I have to wait for the cameras before I can ask something, are you still available when the cameras are busy, is it a problem to ask while both cameras run, do answers become slower when the cameras are on, can the assistant and the cameras work at the same time, whether users can still ask questions while camera processing is active
**A:** Yes. Answers from the records and the checked answers still come at once. Only the written summaries of open issues or of the week take longer then.
Source: `tools/knowledge/gpu_gate.py`

## Q: Does the phone scan use the graphics card?
Also asked: AR and the GPU, does scanning with the phone need the graphics card, does AR need the graphics card, where does the detection of the phone scan run, is the GPU used when I scan with the phone, does mobile AR scan take the graphics card, phone scan GPU priority vs language model, why does scanning with phone use VRAM, does scanning objects push LLM onto CPU, GPU usage of phone scan feature, does scan the lab share priority with room cameras, phone camera scan graphics card rule, does scanning with the phone load the graphics card, has the AR scan the same priority as the cameras, who has priority when I scan with my phone, does the phone scan push the language model to the processor, phone scanner and the GPU, whether the phone scan is allowed to use the graphics card
**A:** Yes, for finding people in the picture. It therefore has the same priority as the cameras, and the language model runs on the processor meanwhile.
Meta: about=gpu,phone_scan
Source: `tools/knowledge/gpu_gate.py`

## Q: What happens to the graphics card rule after a restart?
Also asked: assistant after a reboot, GPU rule when the laptop starts again, what does the GPU rule do after a reboot, is the graphics card free right after the start, where does the model start after a restart, after server reboot where does the AI model start, GPU rule right after laptop restarts, does LLM jump straight onto GPU on boot, startup behaviour of graphics card scheduler, initial processor vs GPU state on restart, what happens to GPU priority when system reboots, boot state of AI GPU policy, I restarted the laptop so where does the language model run now, after a reboot does the AI use the GPU immediately, on which processor does the model begin after a restart, what is the state of the GPU rule after booting, fresh start and the graphics card rule, how the GPU priority rule is restored after a restart
**A:** The language model starts on the processor. It may use the graphics card only after the check has seen that no camera needs it.
Source: `tools/knowledge/gpu_gate.py`

## Q: Which graphics card does the laptop have?
Also asked: GPU model, how much graphics memory, GTX 1650, laptop hardware, what GPU is in the laptop, which NVIDIA card is used, how strong is the graphics card, how much video memory does the laptop have, what are the specs of the graphics card, what GPU is inside the lab server laptop, graphics card model and VRAM size, specs of the nvidia card on server, GTX model in smart lab laptop, GPU hardware specification, amount of GPU memory available, what GPU is built into the laptop, how much VRAM do you have, name of the graphics card please, is it an RTX card, what hardware does the vision run on, graphics card model and memory, which graphics card is installed in the laptop
**A:** An NVIDIA GeForce GTX 1650 with 4 GB of memory. The cameras and the language models share it.
Meta: kind=DOCUMENTED
Source: `README.md`

## Q: Why is the AI assistant slow?
Also asked: assistant takes long, slow answers, why does the answer take so long, why does it take so long to answer, why are you slow, the answer takes ages, why do I have to wait for an answer, how can the assistant be faster, chatbot taking too long to reply, why did summary take several seconds, assistant feels sluggish today, why is the first reply after a pause slower, slow response from helper bot, reason weekly summary is slow during camera hours, why does AI answer lag sometimes, why does it take so long until you answer, what causes the delay of the first answer, you are a bit slow today aren't you, why is the summary so slow, why do I wait several seconds for the weekly summary, slow answers from the AI, what causes the assistant to respond slowly
**A:** Most answers appear at once. Only the summaries of open issues and of the week are written by a language model, and while the cameras work it runs on the slower processor. The first question after a break can take a few seconds more.
Meta: about=gpu,assistant
Source: `tools/knowledge/gpu_gate.py`

Defaults: title=Assistant guide | kind=CURRENT_CODE | date=2026-12-30 | intent=AI_assistant_and_automation | about=assistant

## Q: Can the assistant make a booking or report a problem for me?
Also asked: can the assistant book a lab, book a room through the assistant, can you make a booking for me, can the assistant cancel my booking, can the assistant file a ticket, can you book something for me, can you cancel my booking, can you create a ticket, can you do things for me, can I book through the chat, will you send my report to the staff, can the helper book a room for me automatically, can assistant file an issue ticket directly, does chatbot ask me to confirm before acting, what actions can assistant prepare for students and staff, can bot cancel someone elses booking, does assistant press confirm by itself, prepare and confirm workflow in chat, can you book the lab for me, could you please file a fault report on my behalf, are you able to cancel my booking, can I ask you to reserve the lab for tomorrow, can you mark an alert as seen, would you make the reservation for me if I ask nicely, whether the assistant can create a booking or submit an issue on my behalf
**A:** It prepares it and you confirm it on the page. It can prepare a booking, cancel your own booking and report a problem; for staff it can also mark an open alert as seen. Nothing changes until you press Confirm.
More: It never changes another person's booking, opens the door, moves a robot or changes the stock.
Source: `backend/app/services/agent_actions.py`

## Q: How do I ask a question by voice?
Also asked: press the mic, Talk button, how do I speak to the assistant, stop speaking, voice button in the portal, how do I use the microphone, talk instead of typing, where is the microphone button, how do I speak with you, how do I start a voice question, how long can I talk, how do I stop the reading aloud, how can I dictate my question, how to speak to the chatbot, where is the microphone button for voice, maximum length of voice recording in chat, how do I stop the bot reading aloud, voice button steps for students, Talk button in staff AI bubble, how to record a spoken question, how do I switch on the voice input, how do I talk to you, what do I press to ask something with my voice, I want to speak instead of type so what do I have to do, how to ask the assistant a question using speech
**A:** Press the microphone next to Ask, say your question, and press it again when you have finished. After 30 seconds the recording ends by itself. The answer is read aloud; "Stop speaking" ends that.
More: Staff can also press "Talk" in the menu of the AI bubble.
Meta: kind=DOCUMENTED | intent=project_how_to_or_procedure,AI_assistant_and_automation
Source: `tools/voice/README.md`, `frontend/src/components/ai.tsx`

## Q: How well does the assistant understand speech?
Also asked: speech recognition test, how accurate is the voice recognition, how well does Whisper understand my voice, word error rate, how fast is the speech recognition, how good is the speech recognition, does it understand an accent, how many words does it get wrong, was the voice tested, how often does it misunderstand me, speech recognition accuracy test results, how accurate is voice input in smart lab, word error rate of whisper test, was voice tested in a noisy room, how fast did voice to text run at home, voice accuracy for other speakers or phones, results of the 20 spoken questions test, what is the word error rate of the speech recognition, how good is the voice recognition, did you test the speech input, was the speech function tested with several speakers, does the voice input understand accents, test result of the speech recognition, how accurately the assistant recognises spoken questions
**A:** In a test with 20 questions read by one person at home, 18 were written down without an error, with 2.6 % wrong words and about 0.7 seconds each. Other speakers, phones and the noise of the laboratory have not been tested.
Meta: title=Voice test, December 2026 | kind=TESTED | intent=test_result_or_metric,AI_assistant_and_automation
Source: `tools/voice/README.md`

## Q: Are my questions to the assistant stored?
Also asked: does the assistant save what I ask, who can read my questions, are my chats recorded, privacy of the assistant, does somebody see what I ask, can the admin read what I type, do you remember what I asked, can the staff see my chat, is this conversation saved, who can see my questions, is the chat private, are you logging this, does portal log every question I ask the bot, who can view my assistant chat history, are my prompts saved in the database, can admin see what students asked AI, logging of assistant queries, is chat with helper private or recorded, storage of assistant questions, do you keep a log of what I ask, can the admin see what I asked you, is my chat history saved, who can read the questions that I type here, do you remember what I asked yesterday, whether questions asked to the assistant are saved
**A:** Yes. Each question is written into the portal's record together with your account and the time. It stays on the laptop, where administrators can read it.
Meta: intent=security_and_permissions,AI_assistant_and_automation
Source: `backend/app/services/assistant/service.py`

## Q: Can I ask in Arabic or German?
Also asked: which languages does the assistant understand, do you speak Arabic, can I ask in French, does the assistant speak German, kannst du Deutsch, do you understand German, do you speak other languages, is there an Arabic version, what language should I use, sprichst du Deutsch, can I write to the bot in Arabic, does assistant understand German questions, which language should I type to the helper, asking in another language besides English, arabic support in smart lab chat, why must questions be in English, supported languages for assistant, do you speak German, can I write to you in Arabic, which languages do you support, is English the only language here, may I ask my question in another language, whether questions can be asked in Arabic or German
**A:** Please ask in English. The records and the checked answers are in English, so questions in other languages are not answered reliably.
Source: `backend/app/services/assistant/engine.py`

## Q: What do the thumbs below an answer do?
Also asked: rate the answer, thumbs up, thumbs down, feedback to the assistant, what happens when I press thumbs down, what is the thumb button for, what does thumbs up do, where does my feedback go, how do I rate an answer, does my rating change something, who reads the ratings, what happens when I click thumbs up or down, does thumbs down retrain the chatbot immediately, purpose of rating buttons under bot reply, feedback icons below assistant answer, why rate an assistant answer, does bot learn on its own from bad ratings, meaning of thumbs rating, what is the purpose of the thumbs up button, does my rating make you smarter, how do I tell you that an answer was bad, where does my feedback on an answer go, the little thumbs under the text, what feedback the thumbs below an answer provide
**A:** They store your rating with the question and the answer, so that the project team can find wrong answers. The assistant does not learn from them by itself.
Source: `backend/app/api/routes/ai.py`

## Q: How many questions may I ask the assistant?
Also asked: question limit, too many questions, is there a limit for questions, how often can I ask, is there a daily limit, can I ask you all day, how many questions are allowed in an hour, will you stop answering after many questions, am I asking too much, is there a daily limit on chatbot questions, rate limit for asking the assistant, how many times per hour can I ask the bot, will I get blocked for asking lots of questions, quota on assistant usage, question cap for students, unlimited questions to assistant, is there a limit of questions per day, can I ask you a hundred questions, do I run out of questions at some point, is the number of my questions restricted, how often can I use the assistant, whether there is a limit on the number of questions a user may ask
**A:** As many as you like. The answers come from the records and the checked answers, and these are not limited. Only answers written by a language model would be limited per hour, and that is switched off.
Source: `backend/app/api/routes/ai.py`, `backend/app/core/config.py`, `backend/app/services/assistant/service.py`

## Q: How is the answer read aloud?
Also asked: which program speaks the answers, whose voice do I hear, is the speech output made in the cloud, text to speech of the assistant, what makes the assistant talk, voice of the assistant
**A:** With the speech program Piper on the laptop. Nothing is sent to an outside service.
Meta: title=Voice service | kind=CURRENT_CODE | date=2026-12-30 | intent=system_architecture | about=assistant
Source: `tools/voice/voice_service.py`
