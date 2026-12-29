# Demo script (3 minutes)

**Before recording:** start both servers, sign in as the team, open **Simulation**, press **Reset**, run the full day once so replies are cached, then reset again. Keep these open: the control room, a terminal in the project folder, and the two LangSmith traces. Close other programs, because recording needs CPU.

| Time | Show | Say |
| --- | --- | --- |
| 0:00–0:15 | **Simulation**, the board | "Technicians waste trips when homes are locked. VisitSure calls tomorrow's 10 customers, confirms each visit and builds a schedule the business can trust. The model understands language, plain Python rules decide, and PostgreSQL enforces." |
| 0:15–0:50 | Call **Harpreet Singh**. Press 1. Type `TV mein picture nahi aa rahi, gurudwara ke paas ghar hai`. Click the slot. | "Harpreet presses 1, then explains in Hinglish. The detail agent turns that into JSON. Clicking the slot shows the customer's words, the JSON, the rule and a one-line reason." |
| 0:50–1:30 | Call **Asha Verma**. Press 1. Type or say `मशीन से जलने की बदबू आ रही है`. Point at the red slot and the queue. | "A burning smell overrides everything. The agent stops its questions and gives a safety message in Hindi. The case goes to the top of the human queue. A phrase list and the model both check for danger, and either one is enough." |
| 1:30–1:55 | Call **Rahul Mehta**. Press 2. Then call **Vikram Rathore** from the top of the list and press 1. | "Rahul cancels. The best waiting customer is chosen by slot fit, priority and joining time. The slot is only held for Vikram. It is booked after he confirms." |
| 1:55–2:15 | **Try to double-book** | "Two real transactions ask for one slot. PostgreSQL accepts one, and a unique index rejects the other." |
| 2:15–2:40 | Terminal: the two commands below | "PostgreSQL lists tomorrow's schedule by technician. MongoDB finds the cases sent to a human." |
| 2:40–2:55 | Successful trace, then failed trace | "This call succeeded. In this one the model returned invalid output. The run is marked failed, the visit stayed unchanged, and a human got the case." |
| 2:55–3:00 | The board | "Every decision has a reason, and unclear cases go to a person. Thank you." |

```powershell
docker compose exec postgres psql -U visitsure -d visitsure -c "SELECT t.name AS technician, s.slot, c.name AS customer, v.appliance, s.status FROM schedule s JOIN technicians t ON t.id = s.technician_id JOIN visits v ON v.id = s.visit_id JOIN customers c ON c.id = v.customer_id WHERE s.visit_date = (now() AT TIME ZONE 'Asia/Kolkata')::date + 1 AND s.status IN ('held','confirmed') ORDER BY t.id, s.slot;"

docker compose exec mongo mongosh visitsure --quiet --eval "db.human_cases.find({status:'open'},{_id:0,customer_name:1,kind:1,priority:1,reason:1}).sort({priority:1,created_at:1})"
```

If a live reply is slow, the free model limit was probably reached. Wait a minute, or run them from **Test cases**, which use saved replies.

**If there is time, show the real bookings (30 seconds):** sign in as a customer in a second browser window and request a slot. It appears at once under **Bookings** for the team. Approve it, and the customer's page changes to "Approved" within 15 seconds.

**Sound:** each call moves on only after its line has been spoken. Use the **Speed** menu, or turn the sound off, to save time.
