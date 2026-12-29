<div align="center">

<img src="docs/images/banner.png" alt="VisitSure: every repair visit, confirmed" width="100%">

![Python](https://img.shields.io/badge/Python_3.12-0d211c?style=for-the-badge&logo=python&logoColor=6fe3c0)
![FastAPI](https://img.shields.io/badge/FastAPI-0d211c?style=for-the-badge&logo=fastapi&logoColor=6fe3c0)
![LangGraph](https://img.shields.io/badge/LangGraph-0d211c?style=for-the-badge&logo=langgraph&logoColor=6fe3c0)
![React](https://img.shields.io/badge/React_19-0d211c?style=for-the-badge&logo=react&logoColor=6fe3c0)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-0d211c?style=for-the-badge&logo=postgresql&logoColor=6fe3c0)
![MongoDB](https://img.shields.io/badge/MongoDB-0d211c?style=for-the-badge&logo=mongodb&logoColor=6fe3c0)

### [Open the live demo](https://visitsure-q9od.onrender.com)

The free server sleeps when idle, so the first visit can take about a minute.

**[Quick start](#quick-start)** · **[How it works](#how-it-works)** · **[Results](#results)** · **[Proof for each requirement](#proof-for-each-requirement)** · **[Limitations](#limitations)**

</div>

---

Repair technicians lose hours to locked doors. **VisitSure calls tomorrow's customers, confirms who will be home, refills cancelled slots from a waiting list, and gives the team a schedule without double bookings.**

> **The model understands language. Plain Python rules decide. PostgreSQL enforces.**
> The model can never book, cancel or judge safety on its own.

![The control room after a full simulated day](docs/images/laptop.png)

## What it does

| Feature | What happens |
| :-- | :-- |
| **Understands real speech** | Replies in English, Hindi or Hinglish become checked JSON: problem, landmark, slot and intent |
| **Puts safety first** | A burning smell, sparks or gas stops the normal call, gives safety advice and alerts a person |
| **Never double-books** | A database index allows one active visit per technician and slot, even when requests arrive together |
| **Refills cancelled slots** | A freed slot is held for the best waiting customer, who is called at once |
| **Answers from documents only** | Prices and policies come from the FAQ and price list. If the answer is not there, a person gets the question |
| **Explains every decision** | Each one is saved with the customer's words, the JSON, the rule and a one-line reason |

## Two sides of the app

<table>
<tr>
<td width="50%"><img src="docs/images/customer.png" alt="Customer page: choose a day and slot, and follow each visit"></td>
<td width="50%"><img src="docs/images/bookings.png" alt="Team page: requests to review beside the schedule"></td>
</tr>
<tr>
<td valign="top"><b>Customers</b> create an account, book up to 7 days ahead, move or cancel their own visits, and follow each request.</td>
<td valign="top"><b>The team</b> approves, declines or moves requests, adds bookings for people who phone in, and runs the calls.</td>
</tr>
</table>

A request holds its slot at once, so nobody else can take it while the team decides. The day before the visit, the agent calls the customer to confirm. Calls are simulated in the browser, by voice or text.

The **Simulation** tab plays a full day or any of the 8 test cases. It has its own data, so a reset never touches a real booking.

## How it works

```mermaid
flowchart LR
    C([Customer]) --> UI[React app]
    T([Team]) --> UI
    UI <--> API[FastAPI]
    API --> G{{LangGraph call flow}}
    G --> A1[Calling agent]
    G --> A2[Detail agent]
    G --> A3[Decision agent]
    A2 --> M[Gemini]
    A3 --> R[policy.py rules]
    A3 -. question .-> F[FAQ and price list]
    A3 -. unclear or urgent .-> H([Human])
    A3 --> P[(PostgreSQL)]
    G --> D[(MongoDB)]
    G -. traces .-> L[LangSmith]

    classDef agent fill:#daeee8,stroke:#0a6b5c,color:#13211d
    class A1,A2,A3 agent
```

1. **Calling agent** checks the do-not-call list, plays the menu, and saves every key press and missed call.
2. **Detail agent** turns speech into JSON. A phrase list also checks for danger and "do not call", so safety never depends on the model alone.
3. **Decision agent** passes the facts to [`policy.py`](backend/app/policy.py), which returns one action and one reason.
4. **Human handoff** pauses the graph until a person keeps or releases the slot.

The rules run in this order: danger, do not call, cancel or not at home, question, slot choice, normal confirmation.

<details>
<summary><b>See the full LangGraph flow</b></summary>

<br>

![Every node and route in the call graph](docs/images/flow_diagram.png)

An automated test checks that this diagram matches the real graph.

</details>

### Why two databases

| Database | What it holds | Why it fits |
| :-- | :-- | :-- |
| **PostgreSQL** | Customers, technicians, visits, schedule, waiting list, call responses | These records refer to each other and must obey strict rules. That needs keys, constraints and transactions |
| **MongoDB** | Transcripts, extracted JSON, decision logs, human cases | Every call has a different shape. One nested document keeps it together without many empty columns |

LangGraph checkpoints are also in PostgreSQL, so a paused call survives a restart.

### How double booking is prevented

A partial unique index covers every `held` or `confirmed` slot. If two requests arrive together, PostgreSQL accepts one and rejects the other, and the app then shows other free slots. Moving a visit frees the old slot and books the new one in a single transaction, so a failure keeps the old slot. Tests prove this with simultaneous requests, and **Try to double-book** shows it live.

## Results

| Check | Result | Evidence |
| :-- | :-- | :-- |
| Required test cases, real Gemini | **8 of 8 passed** | [Test results](docs/TEST_RESULTS.md) |
| Automated tests, fake model and real databases | **92 of 92 passed** | [Tests](backend/tests) |
| Replies with every field right | **39 of 40** | [Evaluation](docs/EVALUATION.md) |
| Danger replies caught | **3 of 3** | [Evaluation](docs/EVALUATION.md) |
| Full simulated day | **14 calls, 9 confirmed, 3 slots refilled, 0 double bookings** | [Full-day run](docs/FULL_DAY_RUN.md) |

The accuracy set is small, and Claude Code drafted its replies and labels as well as the prompt. Real calls will be harder.

## Quick start

**You need** Docker Desktop, Python 3.12, Node 22 or newer, and a free [Gemini API key](https://aistudio.google.com/apikey). A [LangSmith](https://smith.langchain.com) key is optional. The commands are for Windows PowerShell.

**1. Settings.** In `.env`, add `GOOGLE_API_KEY` and choose a `TEAM_PASSWORD`. Then add `LANGSMITH_API_KEY`, or set `LANGSMITH_TRACING=false`.

```powershell
Copy-Item .env.example .env
notepad .env
```

**2. Databases and backend**

```powershell
docker compose up -d --wait
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m app.db.seed
.venv\Scripts\python -m uvicorn app.api:app --port 8000
```

**3. Frontend, in a second terminal**

```powershell
cd frontend
npm install
npm run dev
```

**4. Open http://127.0.0.1:5173.** Sign in with `TEAM_EMAIL` and `TEAM_PASSWORD` from `.env`, or create a customer account.

The first question a customer asks downloads a 220 MB embedding model once. If LangSmith answers 403, set `LANGSMITH_ENDPOINT` to your account's region, as shown in `.env.example`.

<details>
<summary><b>Tests and other commands</b></summary>

<br>

Run these from `backend`:

| Command | What it does |
| :-- | :-- |
| `.venv\Scripts\python scripts\check_setup.py` | Check both databases and the model |
| `.venv\Scripts\python -m pytest` | Run the tests with a fake model, using no quota |
| `.venv\Scripts\python -m scripts.run_scenarios` | Run the 8 cases with the real model |
| `.venv\Scripts\python -m scripts.run_day` | Run the full day with the real model |
| `.venv\Scripts\python -m scripts.evaluate` | Measure accuracy on 40 replies |
| `.venv\Scripts\python -m scripts.make_traces` | Create one successful and one failed trace |
| `.venv\Scripts\python -m app.db.seed` | Reset the simulation data |

</details>

<details>
<summary><b>Deploy on free plans</b></summary>

<br>

[`Dockerfile`](Dockerfile) puts the page and the API in one container. [`render.yaml`](render.yaml) sets up a Render web service and PostgreSQL. MongoDB runs on an Atlas cluster.

1. Create a free Atlas cluster and copy its connection string.
2. In Render, choose **New**, then **Blueprint**, and select this repository.
3. Enter `MONGODB_URL` and `GOOGLE_API_KEY`. Render creates `TEAM_PASSWORD` and shows it under **Environment**.

The local embedding model does not fit in 512 MB of memory, so the container uses Gemini embeddings. With them it peaked at 180 MB in a test with that limit.

</details>

## Proof for each requirement

| Requirement | Where to look |
| :-- | :-- |
| Calling, detail and decision agents | [`backend/app/agents`](backend/app/agents) |
| LangGraph state, routing and human handoff | [`graph.py`](backend/app/graph.py), [`state.py`](backend/app/state.py) |
| LangChain prompts and structured output | [`llm.py`](backend/app/llm.py), [`schemas.py`](backend/app/schemas.py) |
| RAG on the FAQ and price list | [`rag.py`](backend/app/rag.py), [relevance threshold](docs/RAG_THRESHOLD.md) |
| PostgreSQL schema, MongoDB document and both queries | [Database proof](docs/DATABASE_PROOF.md) |
| Integration with a booking platform | [Integration design](docs/INTEGRATION_DESIGN.md) |
| 8 test cases with transcripts | [Test results](docs/TEST_RESULTS.md) |
| 10 training samples | [`training_samples.jsonl`](data/training_samples.jsonl) |

Also useful: [review notes](docs/REVIEW_NOTES.md) and the [demo script](docs/DEMO_SCRIPT.md).

## Security

- Passwords are stored as scrypt hashes. Session tokens are stored as hashes and sent in an HttpOnly cookie.
- Roles are checked on the server for every request, and customers can reach only their own visits.
- After 8 wrong passwords, an email is blocked for 15 minutes.
- No keys or passwords are in this repository.

## Limitations

- No real phone calls are made. Speech recognition needs Chrome and may send audio to an online service.
- The agent calls only about tomorrow's visits. Technician skills and travel time are ignored.
- The phrase list does not understand "no", so "no burning smell" also goes to a person.
- Email addresses and phone numbers are not verified, and there is no password reset.
- The team shares one account, one simulation and one free model limit.
- Google may use data sent on the free Gemini plan to improve its products, so use made-up details only.
- Groq and Ollama can be chosen in `.env` but have not been tested.

## AI tools used

I wrote the specification and rules. Claude Code (Claude Opus 5.6) wrote most of the code, tests and documents from it, and ran the tests. Gemini is the model inside the product.
