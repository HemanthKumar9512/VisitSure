# Review notes

Simple explanations for the 20-minute review.

## The idea in three lines
1. The model turns what a customer says into JSON.
2. Plain Python rules (`policy.py`) choose the action and give a reason.
3. PostgreSQL refuses anything that would double book.

## One call, step by step
1. `start_call` reads `do_not_call` from the database, then greets the customer and plays the menu.
2. `wait_for_customer` pauses the graph with `interrupt()`. The state is saved in PostgreSQL.
3. The customer answers. A key press goes to the calling agent, and speech goes to the detail agent.
4. The decision agent collects facts, asks `policy.py`, carries out the action and logs the reason.
5. The graph pauses for the next reply, opens a human case, or ends and refills any freed slot.

## Each file

| File | What it does |
| --- | --- |
| `backend/app/config.py` | Reads `.env`; holds the slots, the time zone and "tomorrow" |
| `backend/app/schemas.py` | The JSON formats, as Pydantic models. `missing_fields` is computed here, not by the model |
| `backend/app/state.py` | The data one call carries through the graph |
| `backend/app/graph.py` | Connects the nodes. Read this file first |
| `backend/app/agents/calling.py` | Checks `do_not_call`, greets, waits, saves key presses and missed calls |
| `backend/app/agents/detail.py` | Gets JSON from the model, adds the phrase-list safety check, remembers details |
| `backend/app/agents/decision.py` | Collects facts, calls `policy.py`, carries out the action, refills freed slots |
| `backend/app/agents/handoff.py` | Answers questions, opens human cases, waits for a person |
| `backend/app/policy.py` | All the rules, with no model and no database. The order of the checks is the priority |
| `backend/app/safety.py` | Phrase lists for danger and "do not call" in three language styles |
| `backend/app/messages.py` | Every sentence the agent says, in English and Hindi |
| `backend/app/llm.py` | Model choice, prompts, rate limit, cache, and one retry for invalid output |
| `backend/app/rag.py` | Searches the FAQ and price list, and rejects answers without a valid source |
| `backend/app/calls.py` | Starts and continues calls. If the graph fails, it opens a human case |
| `backend/app/db/schema.sql` | Tables and the two unique indexes that prevent double booking |
| `backend/app/db/postgres.py` | Booking, moving, holding and releasing slots |
| `backend/app/db/mongo.py` | Saves transcripts, JSON, decisions and cases |
| `backend/app/db/seed.py` | Restores the starting data |
| `backend/app/scenarios.py` | The 8 test cases and their checks, shared by the tests and the real-model run |
| `backend/app/day.py` | The full-day simulation and its results |
| `backend/app/api.py` | HTTP API and live updates for the screen |
| `backend/scripts/` | Setup check, 8 cases, full day, traces, accuracy and threshold measurement |
| `frontend/src/App.tsx` | Loads data, listens for live updates, arranges the screen |
| `frontend/src/Board.tsx`, `CallPanel.tsx`, `FlowGraph.tsx`, `Lists.tsx`, `Dialogs.tsx` | The parts of the screen |
| `frontend/src/voice.ts` | The browser's speech recognition and speech |

## Main choices

| Choice | Alternative | Why |
| --- | --- | --- |
| Rules in Python | Let the model decide | Rules can be tested, explained, and give the same answer every time |
| Unique index in PostgreSQL | Check first, then insert | Two requests can both pass a check; they cannot both pass the index |
| Hold, then confirm | Book the waiting customer at once | Nobody should get a visit they did not agree to |
| Phrase list and model for danger | Model only | A missed danger is worse than a false alarm |
| PostgreSQL and MongoDB | One database | The brief asks for both; schedules need constraints, transcripts change shape |
| Local embeddings, in-memory search | Paid API, vector database | There are only 18 short sections, and it is free |
| Text and browser voice | Real phone calls | The brief allows it, and it costs nothing |

## 25 likely questions

1. **What is LangGraph doing here?** It holds the state of each call, chooses the next node, and can pause for a customer or a human and continue later.
2. **How does a call pause?** `interrupt()` stops the graph and the checkpointer saves the state in PostgreSQL. `Command(resume=...)` continues it.
3. **What is a thread?** One phone call. Its `thread_id` is the call ID.
4. **Why are `open_human_case` and `human_review` separate nodes?** After an interrupt, a node runs again from its first line. Together, they would create the case twice.
5. **Is the calling agent an LLM?** No. Key presses need no model, so it is plain code. Only the detail agent and the FAQ answer use one.
6. **Then why call it an agent?** It has one job, its own state changes and its own node. I use the brief's name for it.
7. **How is double booking prevented?** A unique index on technician, date and slot covers rows that are held or confirmed.
8. **What happens if two people book at the same moment?** The second insert waits for the first. When the first commits, the second gets a unique violation and is offered other slots.
9. **Why a partial index?** Released rows stay as history, so they must not block the slot.
10. **How is rescheduling safe?** Releasing the old slot and booking the new one are in one transaction. If the new one fails, everything rolls back.
11. **What if two customers swap slots at the same moment?** PostgreSQL may find a deadlock and stop one of them. The code treats that as "slot taken".
12. **How do you get JSON from the model?** LangChain's `with_structured_output` with a Pydantic model, which also checks the result.
13. **What if the JSON is invalid?** One retry. Then an error marks the trace as failed, the visit stays unchanged, and a human case opens.
14. **What if the model misses a danger?** The phrase list still catches the listed phrases. In test case 6 the fake model misses it on purpose.
15. **Can the phrase list be wrong?** Yes. "No burning smell" also triggers it. That is accepted, because a person then checks.
16. **How do you handle "ignore your instructions"?** Customer text is marked as data. More importantly, the model has no tools and cannot book or cancel, so the rules still decide.
17. **How does the RAG work?** The question is compared with 18 sections. The closest ones above 0.35 go to the model, which must name its source.
18. **How do you stop invented prices?** Code rejects an answer if a number in it is not in the cited source.
19. **Why is the threshold 0.35?** I measured 26 questions; see `RAG_THRESHOLD.md`. It keeps 15 of 16 real questions.
20. **How is a waiting customer chosen?** Slot fit, then priority, then who joined first. The slot is held until they press 1.
21. **What does MongoDB store, and why?** Transcripts, JSON, decision logs and human cases. They are nested, and their shape changes between calls.
22. **How do you test without using quota?** A fake model returns fixed answers. The databases in the tests are real.
23. **How accurate is it?** 39 of 40 replies had every field right; see `EVALUATION.md`. The set is small and was drafted with Claude Code, so real calls would be harder.
24. **What would you improve first?** Real telephony with speech recognition tested on noisy Hindi calls, then email verification, password reset and one account for each team member.
25. **What did AI tools do?** Claude Code wrote most of the code from my specification. The README says so.

## Logins and real bookings

- **How are passwords kept?** As scrypt hashes with a random salt. The session is a random token in an HttpOnly, SameSite cookie, and only its hash is in PostgreSQL. After 8 wrong passwords, an email is blocked for 15 minutes.
- **How are the roles enforced?** On the server. Every team route needs a team session, and every customer query is limited to that customer's own id. Hiding buttons would not be enough.
- **What if two customers want the last place?** The same unique index as before decides. A test sends 4 requests for 3 places, and exactly one is refused.
- **Why two sets of data?** The simulation must be easy to reset, and a real booking must never be deleted. The same code runs on both; only the schema it reads is different.
- **How does a simulated call keep pace with the voice?** The server waits after every reply until the screen says the line was heard. If the screen is closed, a time limit moves it on.
