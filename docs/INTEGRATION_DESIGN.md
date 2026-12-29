# Integration design: plugging VisitSure into a booking platform

This is a design. The demo in this repository uses mock data and a simulated phone.

![Integration diagram](images/integration_diagram.png)

**Ownership.** The booking platform stays the owner of customers and visits. VisitSure owns calls, slot holds and decisions, and reports every result back. 

**APIs**

| Direction | Call | Use |
| --- | --- | --- |
| VisitSure → platform | `GET /visits?date=` | Load tomorrow's visits each evening |
| VisitSure → platform | `PATCH /visits/{id}` with the visit's version number | Confirm, move or cancel; refused if the visit changed meanwhile |
| Platform → VisitSure | `POST /campaigns` | Start calls for a date |
| Platform → VisitSure | `GET /schedule?date=`, `GET /cases?status=open` | Read the schedule and the human queue |
| VisitSure → telephony | `POST /calls` | Place a call, after checking `do_not_call` |

**Webhooks.** The platform sends `visit.booked`, `visit.changed` and `visit.cancelled`. Telephony sends `call.key`, `call.speech` and `call.no_answer`. VisitSure sends `visit.confirmed`, `visit.rescheduled`, `visit.cancelled` and `case.opened`.
- **Signature:** each request carries an HMAC-SHA256 of its timestamp and raw body. A wrong signature, or one older than 5 minutes, gets 401.
- **Idempotency key:** the event ID is saved in `webhook_events` with a unique constraint. A repeat gets 200 and does nothing.
- **Fast reply:** save the event, answer 202, then do the work from the queue.

**Database tables added to the demo's schema.** `webhook_events` (event ID, payload, status), `outbox` (event to send, attempts, next try) and `external_ids` (platform ID to VisitSure ID). The booking and its outbox row are saved in one transaction, so a result is never lost between the two systems.

**Failure handling**

| Failure | What happens |
| --- | --- |
| Temporary error | Retry with growing waits (1, 2, 4, 8, 16 s, plus a random part), at most 5 times |
| Duplicate or late event | Dropped by event ID; an older visit version is ignored |
| Telephony down | Stop placing calls, keep them queued, resume later; no calls outside allowed hours |
| Model down or invalid output | Try once more, then keep the visit unchanged and open a human case. Key presses 1 and 2 still work |
| Two bookings for one slot | The unique index rejects the second; the customer is offered other free slots |
| Platform down | Results wait in the outbox and are sent later |
| Still failing after all retries | Move to the dead-letter queue, alert a person, and allow a replay from the control room |

**Privacy.** Phone numbers are not sent to the model or written to traces. `do_not_call` is sent to the platform at once and checked before every call.
