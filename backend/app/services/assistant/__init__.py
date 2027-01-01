"""
The Smart Lab assistant: one engine for both tabs, the phone scan and voice (29 Dec 2026).

    engine.answer(...)      the way of a question through the parts below, and the finished answer
      router.py             what is asked, about what, and which sources can answer it (rules, no language model)
      entities.py           one register for "the UR5e", "the white robot", a marker or a recognised object
      live.py, people.py    answers from the records: where, who, how many, online, stock, readings (read only)
      pack.py, matching.py  the checked answers from docs/faq (built by tools/knowledge/build_pack.py)
      evidence.py           the project search and the local language model, only when nothing above can answer
      compose.py            one short answer with its sources, time, certainty and limits; nothing internal gets out

Read only: nothing in this package opens, moves, books or changes anything.
"""
