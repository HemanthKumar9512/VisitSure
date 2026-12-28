# Full-day run

Simulation with made-up customers, 28 December 2026, 12:40 IST, model `gemini-3.5-flash-lite`. Written by `python -m scripts.run_day`.

## Calls

| # | customer | from | result | last reason |
| --- | --- | --- | --- | --- |
| 1 | Asha Verma | booked | ended | Visit confirmed and all details collected. |
| 2 | Rahul Mehta | booked | ended | Customer pressed 2 to cancel, so the slot is freed. |
| 3 | Vikram Rathore | waiting list | ended | Visit confirmed and all details collected. |
| 4 | Sunita Devi | booked | human | No answer after 3 attempts; a human decides whether to keep the slot. |
| 5 | Karthik Iyer | booked | ended | Requested slot 16-18 is free, so it is booked. |
| 6 | Arjun Das | waiting list | ended | Customer pressed 2 to cancel, so the slot is freed. |
| 7 | Meena Pillai | waiting list | ended | Visit confirmed and all details collected. |
| 8 | Farah Khan | booked | human | Customer asked not to be called again; a human decides about the visit without calling. |
| 9 | Manoj Tiwari | booked | ended | Requested slot 14-16 is free, so it is booked. |
| 10 | Kavita Sharma | waiting list | ended | Visit confirmed and all details collected. |
| 11 | Priya Reddy | booked | human | Possible danger reported (burning), so a human must act now. |
| 12 | Harpreet Singh | booked | ended | Visit confirmed and all details collected. |
| 13 | Neha Joshi | booked | ended | Visit confirmed and all details collected. |
| 14 | Joseph D'Souza | booked | ended | Visit confirmed and all details collected. |

## Final schedule

`held` means a person still has to decide about that visit.

| technician | slot | customer | appliance | landmark | status |
| --- | --- | --- | --- | --- | --- |
| Ramesh Yadav | 09-11 | Asha Verma | Washing machine | Hanuman Mandir | confirmed |
| Ramesh Yadav | 11-13 | Meena Pillai | Washing machine | Apollo Pharmacy | confirmed |
| Ramesh Yadav | 14-16 | Priya Reddy | Dishwasher |  | confirmed |
| Ramesh Yadav | 16-18 | Neha Joshi | Mixer grinder | SBI bank | confirmed |
| Imran Sheikh | 09-11 | Vikram Rathore | Refrigerator | railway station | confirmed |
| Imran Sheikh | 11-13 | Farah Khan | Microwave |  | held |
| Imran Sheikh | 14-16 | Harpreet Singh | Television | gurudwara | confirmed |
| Imran Sheikh | 16-18 | Karthik Iyer | Air conditioner | City Mall | confirmed |
| Lakshmi Nair | 09-11 | Sunita Devi | Water purifier |  | held |
| Lakshmi Nair | 11-13 | Kavita Sharma | Geyser | Sarkari School | confirmed |
| Lakshmi Nair | 14-16 | Manoj Tiwari | Geyser | bus stand | confirmed |
| Lakshmi Nair | 16-18 | Joseph D'Souza | Chimney | St Mary's Church | confirmed |

Free slots left: none

## Impact (simulation)

| confirmed_visits | refilled_slots | urgent_cases | other_human_cases | double_bookings |
| --- | --- | --- | --- | --- |
| 10 | 3 | 1 | 2 | 0 |

## Every decision and its reason

| customer | action | reason |
| --- | --- | --- |
| Asha Verma | confirm | Customer pressed 1 to confirm the visit. |
| Asha Verma | complete | Visit confirmed and all details collected. |
| Rahul Mehta | cancel | Customer pressed 2 to cancel, so the slot is freed. |
| Vikram Rathore | hold_for_waiting | Vikram Rathore prefers this slot (priority 1), so slot 09-11 is held until they confirm. |
| Vikram Rathore | confirm | Customer pressed 1 to confirm the visit. |
| Vikram Rathore | complete | Visit confirmed and all details collected. |
| Sunita Devi | retry_call | No answer on attempt 1, so we will call again. |
| Sunita Devi | retry_call | No answer on attempt 2, so we will call again. |
| Sunita Devi | unconfirmed | No answer after 3 attempts; a human decides whether to keep the slot. |
| Karthik Iyer | confirm | Customer pressed 1 to confirm the visit. |
| Karthik Iyer | offer_slots | Customer will not be home, which overrides any earlier confirmation. |
| Karthik Iyer | book | Requested slot 16-18 is free, so it is booked. |
| Arjun Das | hold_for_waiting | Arjun Das prefers this slot (priority 2), so slot 11-13 is held until they confirm. |
| Arjun Das | cancel | Customer pressed 2 to cancel, so the slot is freed. |
| Meena Pillai | hold_for_waiting | Meena Pillai is the best remaining match (priority 2), so slot 11-13 is held until they confirm. |
| Meena Pillai | confirm | Customer pressed 1 to confirm the visit. |
| Meena Pillai | complete | Visit confirmed and all details collected. |
| Farah Khan | opt_out | Customer asked not to be called again; a human decides about the visit without calling. |
| Manoj Tiwari | ask_new_slot | Customer pressed 3; the old slot is kept until a new one is booked. |
| Manoj Tiwari | book | Requested slot 14-16 is free, so it is booked. |
| Kavita Sharma | hold_for_waiting | Kavita Sharma is the best remaining match (priority 3), so slot 11-13 is held until they confirm. |
| Kavita Sharma | confirm | Customer pressed 1 to confirm the visit. |
| Kavita Sharma | complete | Visit confirmed and all details collected. |
| Priya Reddy | confirm | Customer pressed 1 to confirm the visit. |
| Priya Reddy | urgent_handoff | Possible danger reported (burning), so a human must act now. |
| Harpreet Singh | confirm | Customer pressed 1 to confirm the visit. |
| Harpreet Singh | complete | Visit confirmed and all details collected. |
| Neha Joshi | confirm | Customer pressed 1 to confirm the visit. |
| Neha Joshi | answer_question | Customer asked a question, so the FAQ and price list are checked. |
| Neha Joshi | answer | Answered from price-visit. |
| Neha Joshi | complete | Visit confirmed and all details collected. |
| Joseph D'Souza | replay_menu | Key 7 is not an option, so the menu is played again. |
| Joseph D'Souza | confirm | Customer pressed 1 to confirm the visit. |
| Joseph D'Souza | complete | Visit confirmed and all details collected. |
