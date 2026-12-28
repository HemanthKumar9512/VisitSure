# VisitSure

VisitSure is a voice AI agent that confirms home appliance repair visits. It calls tomorrow's customers, understands replies in English, Hindi and Hinglish, and builds a technician schedule without double bookings.

![The control room after a full day](docs/images/laptop.png)

**The model understands language. Plain Python rules decide. PostgreSQL enforces.** The model can never book, cancel or judge safety on its own.

All customers are made up, and phone calls are simulated by text or browser voice.

## Setup

You need Docker Desktop, Python 3.12, Node 22 and a free [Gemini API key](https://aistudio.google.com/apikey). A free [LangSmith](https://smith.langchain.com) key is optional. These commands are for Windows PowerShell.

```powershell
# 1. Settings: add GOOGLE_API_KEY to .env. Add LANGSMITH_API_KEY too, or set LANGSMITH_TRACING=false.
Copy-Item .env.example .env
notepad .env

# 2. Databases
docker compose up -d --wait

# 3. Backend
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m app.db.seed
.venv\Scripts\python -m uvicorn app.api:app --port 8000

# 4. Frontend, in a second terminal
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173. The first question a customer asks downloads a 220 MB embedding model once.

If LangSmith answers 403, set `LANGSMITH_ENDPOINT` to your account's region, as shown in `.env.example`.

Other commands, from `backend`:

| Command | What it does |
| --- | --- |
| `.venv\Scripts\python -m app.db.seed` | Restore the starting data |
| `.venv\Scripts\python scripts\check_setup.py` | Check both databases and the model |
| `.venv\Scripts\python -m pytest` | Run the tests with a fake model, using no quota |
| `.venv\Scripts\python -m scripts.run_scenarios` | Run the 8 cases with the real model |
| `.venv\Scripts\python -m scripts.run_day` | Run the full day with the real model |
| `.venv\Scripts\python -m scripts.make_traces` | Create one successful and one failed trace |
| `.venv\Scripts\python -m scripts.evaluate` | Measure accuracy on 40 replies |

## How it works

![Flow diagram](docs/images/flow_diagram.png)

- **Calling agent:** checks the do-not-call list, plays the menu, and saves every key press and missed call.
- **Detail agent:** turns free text into JSON. A phrase list checks for danger and "do not call" as well.
- **Decision agent:** gives the facts to `policy.py`, which returns one action and a one-line reason. It also refills freed slots.
- **FAQ:** answers from the FAQ and price list. Code rejects an answer with no valid source or with a number the source does not contain.
- **Human handoff:** the graph pauses until a person keeps or releases the slot.

The rules run in this order: danger, do not call, cancel or not at home, question, slot choice, normal confirmation.

## Which data goes where

| Database | Data | Why |
| --- | --- | --- |
| PostgreSQL | Customers, technicians, visits, waiting list, call responses, schedule | These records refer to each other and must obey strict rules, such as one visit per technician slot. That needs keys, constraints and transactions |
| MongoDB | Transcripts, extracted JSON, decision logs, human cases | Each call has a different number of turns, and each decision different evidence. One nested document keeps it together without many empty columns |

The LangGraph checkpoints are also in PostgreSQL, so a paused call survives a restart. The schema, queries and real output are in [DATABASE_PROOF.md](docs/DATABASE_PROOF.md).

## How double booking is prevented

A partial unique index on technician, date and slot covers every `held` or `confirmed` row. If two requests arrive together, PostgreSQL accepts one and rejects the other, and that customer is offered other free slots. Rescheduling frees the old slot and books the new one in one transaction, so a failure keeps the old slot.

Tests prove this with two simultaneous transactions. **Try to double-book** shows it live.

## Results

- **Test cases:** 8 of 8 pass with `gemini-3.5-flash-lite`. See [TEST_RESULTS.md](docs/TEST_RESULTS.md).
- **Automated tests:** all 74 pass with a fake model and real databases.
- **Full day (simulation):** 14 calls, 9 confirmed visits, 3 freed slots refilled, 3 cases sent to a person and no double bookings. See [FULL_DAY_RUN.md](docs/FULL_DAY_RUN.md).
- **Accuracy:** 39 of 40 test replies had every field right, and all 3 danger replies were caught. See [EVALUATION.md](docs/EVALUATION.md).

## Limitations

- No real phone calls are made. The browser's speech recognition needs Chrome and may send audio to an online service.
- The accuracy set is small. Claude Code drafted its replies and labels as well as the prompt, so real calls will be harder.
- The phrase list does not understand "no", so "no burning smell" also goes to a human.
- Only tomorrow's slots are handled, and technician skills and travel time are ignored.
- The control room has no login. It is for local use only.
- The free Gemini plan is slow under load, and Google may use the data to improve its products. Do not enter real personal data.
- Groq and Ollama can be chosen in `.env`, but I have not tested them.

## More

[Integration design](docs/INTEGRATION_DESIGN.md) · [Review notes](docs/REVIEW_NOTES.md) · [Demo script](docs/DEMO_SCRIPT.md) · [Relevance threshold](docs/RAG_THRESHOLD.md) · [Training samples](data/training_samples.jsonl)

## AI tools used

I wrote the specification and rules. Claude Code (Claude Opus 5.6) wrote most of the code, tests and documents from it, and ran the tests. Gemini is the model inside the product.
