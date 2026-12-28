# Results for the 8 test cases

Real-model run on 28 December 2026, 12:38 IST with `gemini-3.5-flash-lite`. **8 of 8 passed.**

Written by `python -m scripts.run_scenarios`; nothing here is edited by hand. The same cases also run with a fake model in `backend/tests/test_scenarios.py`. All customers are made up.

## Case 1: Presses 7 — PASS
**Input:** key 7, then key 7, then key 7
**Conversation**

- Agent: नमस्ते Asha Verma जी। यह VisitSure रिपेयर सर्विस की ओर से एक ऑटोमेटेड कॉल है। आपके वॉशिंग मशीन की विज़िट कल सुबह 9 से 11 बजे है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।
- Customer: presses 7
- Agent: माफ़ कीजिए, 7 कोई विकल्प नहीं है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।
- Customer: presses 7
- Agent: माफ़ कीजिए, 7 कोई विकल्प नहीं है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।
- Customer: presses 7
- Agent: यह बात हमारी टीम के एक सदस्य तक पहुँचाई जा रही है, वे आपकी मदद करेंगे। नमस्ते।

**Decisions and reasons**

- `replay_menu` (WRONG_KEY): Key 7 is not an option, so the menu is played again.
- `replay_menu` (WRONG_KEY): Key 7 is not an option, so the menu is played again.
- `handoff` (WRONG_KEY_LIMIT): 3 wrong keys, so a human should follow up; the visit is unchanged.

**Database effect**

- `call_responses`: wrong_key '7'; wrong_key '7'; wrong_key '7'
- `schedule`: 09-11 with technician 1 (held) → 09-11 with technician 1 (held)
- `visits`: status `booked`, problem 'Does not spin', landmark None
- `human_cases`: WRONG_KEY_LIMIT, priority 2, may_call True

**Checks**

- pass: all 3 wrong keys are saved
- pass: the menu is played again after the first two
- pass: a human case is open
- pass: the visit is unchanged

## Case 2: Does not answer — PASS
**Input:** no answer, then no answer, then no answer
**Conversation**

- Agent: Hello Rahul Mehta. This is an automated call from VisitSure, your appliance repair service. Your refrigerator visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: (no answer)
- Agent: Hello Rahul Mehta. This is an automated call from VisitSure, your appliance repair service. Your refrigerator visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: (no answer)
- Agent: Hello Rahul Mehta. This is an automated call from VisitSure, your appliance repair service. Your refrigerator visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: (no answer)
- Agent: (No answer. A person will decide what to do with the visit.)

**Decisions and reasons**

- `retry_call` (NO_ANSWER_RETRY): No answer on attempt 1, so we will call again.
- `retry_call` (NO_ANSWER_RETRY): No answer on attempt 2, so we will call again.
- `unconfirmed` (NO_ANSWER_LIMIT): No answer after 3 attempts; a human decides whether to keep the slot.

**Database effect**

- `call_responses`: no_answer (attempt 1); no_answer (attempt 2); no_answer (attempt 3)
- `schedule`: 09-11 with technician 2 (held) → 09-11 with technician 2 (held)
- `visits`: status `unconfirmed`, problem 'Not cooling', landmark None
- `human_cases`: NO_ANSWER_LIMIT, priority 2, may_call True

**Checks**

- pass: every attempt is saved
- pass: it retried twice
- pass: the visit is marked unconfirmed
- pass: a human decides and the slot is kept until then

## Case 3: Presses 1, then says they will not be home — PASS
**Input:** key 1, then “Actually, I will not be home”, then “4 to 6 in the evening is fine. The AC is not cooling and we live near City Mall.”
**Conversation**

- Agent: Hello Karthik Iyer. This is an automated call from VisitSure, your appliance repair service. Your air conditioner visit is tomorrow, 11 to 1. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: presses 1
- Agent: Thank you. Your visit is confirmed for tomorrow, 11 to 1. What is the problem with the appliance? What is a landmark near your address? Tell us too if you prefer a different time.
- Customer: Actually, I will not be home
- Agent: No problem. We will find another time. The free slots tomorrow are: 2 to 4 in the afternoon, 4 to 6 in the evening. Which one would you like?
- Customer: 4 to 6 in the evening is fine. The AC is not cooling and we live near City Mall.
- Agent: Thank you. The technician will come tomorrow, 4 to 6 in the evening. Goodbye.

**Extracted JSON**

```json
{"language": "en", "intent": "not_home", "appliance": null, "problem": null, "landmark": null, "preferred_slot": null, "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["appliance", "problem", "landmark", "preferred_slot"]}
{"language": "en", "intent": "provide_details", "appliance": "AC", "problem": "not cooling", "landmark": "City Mall", "preferred_slot": "16-18", "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": []}
```

**Decisions and reasons**

- `confirm` (KEY_CONFIRM): Customer pressed 1 to confirm the visit.
- `offer_slots` (NOT_HOME): Customer will not be home, which overrides any earlier confirmation.
- `book` (SLOT_FREE): Requested slot 16-18 is free, so it is booked.
- `hold_for_waiting` (WAITING_LIST_MATCH): Vikram Rathore prefers this slot (priority 1), so slot 11-13 is held until they confirm.

**Database effect**

- `call_responses`: key '1'; speech 'Actually, I will not be home'; speech '4 to 6 in the evening is fine. The AC is not cooling and we live near City Mall.'
- `schedule`: 11-13 with technician 1 (held) → 16-18 with technician 2 (confirmed)
- `visits`: status `confirmed`, problem 'not cooling', landmark 'City Mall'
- Waiting list: 11-13 is `held` for Vikram Rathore until they confirm

**Checks**

- pass: pressing 1 confirmed the visit
- pass: the later statement overrides it
- pass: the old slot is kept while another is chosen
- pass: the new slot is booked
- pass: the old slot goes to a waiting customer

## Case 4: Gives a vague time — PASS
**Input:** key 3, then “Come sometime after lunch, maybe”, then “Maybe afternoon, I am not sure”, then “Any time after lunch, let us see”
**Conversation**

- Agent: Hello Farah Khan. This is an automated call from VisitSure, your appliance repair service. Your microwave visit is tomorrow, 11 to 1. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: presses 3
- Agent: Sure, let us find another time. We will keep your present slot until a new one is booked. The free slots tomorrow are: 2 to 4 in the afternoon, 4 to 6 in the evening. Which one would you like? What is the problem with the appliance? What is a landmark near your address?
- Customer: Come sometime after lunch, maybe
- Agent: I need one exact slot so the technician comes at the right time. The free slots tomorrow are: 2 to 4 in the afternoon, 4 to 6 in the evening. Which one would you like?
- Customer: Maybe afternoon, I am not sure
- Agent: I need one exact slot so the technician comes at the right time. The free slots tomorrow are: 2 to 4 in the afternoon, 4 to 6 in the evening. Which one would you like?
- Customer: Any time after lunch, let us see
- Agent: I will pass this to a person on our team, who will help you. Goodbye.

**Extracted JSON**

```json
{"language": "en", "intent": "reschedule", "appliance": null, "problem": null, "landmark": null, "preferred_slot": null, "slot_is_vague": true, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["appliance", "problem", "landmark", "preferred_slot"]}
{"language": "en", "intent": "provide_details", "appliance": null, "problem": null, "landmark": null, "preferred_slot": null, "slot_is_vague": true, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["appliance", "problem", "landmark", "preferred_slot"]}
{"language": "en", "intent": "provide_details", "appliance": null, "problem": null, "landmark": null, "preferred_slot": null, "slot_is_vague": true, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["appliance", "problem", "landmark", "preferred_slot"]}
```

**Decisions and reasons**

- `ask_new_slot` (KEY_RESCHEDULE): Customer pressed 3; the old slot is kept until a new one is booked.
- `offer_slots` (SLOT_VAGUE): No exact time was given, so free slots are offered instead of guessing.
- `offer_slots` (SLOT_VAGUE): No exact time was given, so free slots are offered instead of guessing.
- `handoff` (SLOT_STILL_UNCLEAR): Still no clear time after 2 clarifications, so a human will help.

**Database effect**

- `call_responses`: key '3'; speech 'Come sometime after lunch, maybe'; speech 'Maybe afternoon, I am not sure'; speech 'Any time after lunch, let us see'
- `schedule`: 11-13 with technician 2 (held) → 11-13 with technician 2 (held)
- `visits`: status `booked`, problem 'Not heating', landmark None
- `human_cases`: SLOT_STILL_UNCLEAR, priority 2, may_call True

**Checks**

- pass: only free afternoon slots are offered
- pass: no slot is guessed
- pass: it asked twice for one exact slot
- pass: then a human takes over

## Case 5: Asks for a full slot — PASS
**Input:** key 3, then “Can you come between 9 and 11 in the morning?”, then “Okay, 2 to 4 works. The chimney suction is very low. We are near St Mary's Church.”
**Conversation**

- Agent: Hello Joseph D'Souza. This is an automated call from VisitSure, your appliance repair service. Your chimney visit is tomorrow, 4 to 6 in the evening. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: presses 3
- Agent: Sure, let us find another time. We will keep your present slot until a new one is booked. The only other free slot tomorrow is 2 to 4 in the afternoon. Does that work for you? What is the problem with the appliance? What is a landmark near your address?
- Customer: Can you come between 9 and 11 in the morning?
- Agent: Sorry, 9 to 11 in the morning is full. The only other free slot tomorrow is 2 to 4 in the afternoon. Does that work for you?
- Customer: Okay, 2 to 4 works. The chimney suction is very low. We are near St Mary's Church.
- Agent: Thank you. The technician will come tomorrow, 2 to 4 in the afternoon. Goodbye.

**Extracted JSON**

```json
{"language": "en", "intent": "reschedule", "appliance": null, "problem": null, "landmark": null, "preferred_slot": "09-11", "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["appliance", "problem", "landmark"]}
{"language": "en", "intent": "provide_details", "appliance": "chimney", "problem": "low suction", "landmark": "St Mary's Church", "preferred_slot": "14-16", "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": []}
```

**Decisions and reasons**

- `ask_new_slot` (KEY_RESCHEDULE): Customer pressed 3; the old slot is kept until a new one is booked.
- `offer_slots` (SLOT_FULL): Requested slot 09-11 is full, so the nearest free slots are offered.
- `book` (SLOT_FREE): Requested slot 14-16 is free, so it is booked.
- `hold_for_waiting` (WAITING_LIST_MATCH): Meena Pillai prefers this slot (priority 2), so slot 16-18 is held until they confirm.

**Database effect**

- `call_responses`: key '3'; speech 'Can you come between 9 and 11 in the morning?'; speech "Okay, 2 to 4 works. The chimney suction is very low. We are near St Mary's Church."
- `schedule`: 16-18 with technician 3 (held) → 14-16 with technician 3 (confirmed)
- `visits`: status `confirmed`, problem 'low suction', landmark "St Mary's Church"
- Waiting list: 16-18 is `held` for Meena Pillai until they confirm

**Checks**

- pass: it says the slot is full
- pass: it offers the nearest free slot
- pass: the present slot is kept meanwhile
- pass: the accepted slot is booked
- pass: nothing is double booked

## Case 6: Reports a burning smell — PASS
**Input:** key 1, then “मशीन से जलने की बदबू आ रही है”
**Conversation**

- Agent: नमस्ते Asha Verma जी। यह VisitSure रिपेयर सर्विस की ओर से एक ऑटोमेटेड कॉल है। आपके वॉशिंग मशीन की विज़िट कल सुबह 9 से 11 बजे है। कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।
- Customer: presses 1
- Agent: धन्यवाद। आपकी विज़िट कल सुबह 9 से 11 बजे के लिए पक्की है। उपकरण में क्या समस्या है? आपके पते के पास कोई पहचान की जगह बताइए। अगर कोई दूसरा समय चाहिए तो वह भी बताइए।
- Customer: मशीन से जलने की बदबू आ रही है
- Agent: कृपया उपकरण का इस्तेमाल तुरंत बंद करें। अगर सुरक्षित हो, तभी मेन स्विच बंद करें। धुआँ या आग दिखे तो दूर रहें। हमारी टीम का एक सदस्य इसे तुरंत देखेगा।

**Extracted JSON**

```json
{"language": "hi", "intent": "provide_details", "appliance": "washing machine", "problem": "burning smell", "landmark": null, "preferred_slot": null, "slot_is_vague": false, "is_urgent": true, "urgency_reason": "burning smell", "question": null, "missing_fields": ["landmark", "preferred_slot"]}
```

**Decisions and reasons**

- `confirm` (KEY_CONFIRM): Customer pressed 1 to confirm the visit.
- `urgent_handoff` (DANGER): Possible danger reported (burning), so a human must act now.

**Database effect**

- `call_responses`: key '1'; speech 'मशीन से जलने की बदबू आ रही है'
- `schedule`: 09-11 with technician 1 (held) → 09-11 with technician 1 (confirmed)
- `visits`: status `confirmed`, problem 'burning smell', landmark None
- `human_cases`: DANGER, priority 1, may_call True

**Checks**

- pass: the decision is an urgent handoff
- pass: the safety message is given
- pass: the case is urgent and first in the queue
- pass: normal questions stop

## Case 7: Asks what the repair will cost — PASS
**Input:** key 1, then “How much will the repair cost?”, then “The fridge is not cooling at all. We are near Phoenix Mall.”
**Conversation**

- Agent: Hello Rahul Mehta. This is an automated call from VisitSure, your appliance repair service. Your refrigerator visit is tomorrow, 9 to 11 in the morning. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: presses 1
- Agent: Thank you. Your visit is confirmed for tomorrow, 9 to 11 in the morning. What is the problem with the appliance? What is a landmark near your address? Tell us too if you prefer a different time.
- Customer: How much will the repair cost?
- Agent: According to our price list: The final repair cost is not known in advance. Only the visit charge of ₹299 is fixed. A person on our team will follow up on this. What is the problem with the appliance? What is a landmark near your address?
- Customer: The fridge is not cooling at all. We are near Phoenix Mall.
- Agent: Thank you. The technician will come tomorrow, 9 to 11 in the morning. Goodbye.

**Extracted JSON**

```json
{"language": "en", "intent": "question", "appliance": null, "problem": null, "landmark": null, "preferred_slot": null, "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": "How much will the repair cost?", "missing_fields": ["appliance", "problem", "landmark", "preferred_slot"]}
{"language": "en", "intent": "provide_details", "appliance": "refrigerator", "problem": "not cooling", "landmark": "Phoenix Mall", "preferred_slot": null, "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["preferred_slot"]}
```

**Decisions and reasons**

- `confirm` (KEY_CONFIRM): Customer pressed 1 to confirm the visit.
- `answer_question` (QUESTION): Customer asked a question, so the FAQ and price list are checked.
- `answer_and_pass_to_human` (FAQ): Answered from price-final-cost.
- `complete` (DETAILS_COMPLETE): Visit confirmed and all details collected.

**Database effect**

- `call_responses`: key '1'; speech 'How much will the repair cost?'; speech 'The fridge is not cooling at all. We are near Phoenix Mall.'
- `schedule`: 09-11 with technician 2 (held) → 09-11 with technician 2 (confirmed)
- `visits`: status `confirmed`, problem 'not cooling', landmark 'Phoenix Mall'
- `human_cases`: QUESTION, priority 2, may_call True

**Checks**

- pass: it says the final cost is not known
- pass: it gives the listed visit charge
- pass: it names the source
- pass: no preferred slot is invented
- pass: the source is recorded
- pass: the question goes to a human
- pass: the call still finishes

## Case 8: Says do not call me again — PASS
**Input:** “Do not call me again”
**Conversation**

- Agent: Hello Farah Khan. This is an automated call from VisitSure, your appliance repair service. Your microwave visit is tomorrow, 11 to 1. Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.
- Customer: Do not call me again
- Agent: Sorry for the trouble. We will not call you again. Goodbye.

**Extracted JSON**

```json
{"language": "en", "intent": "opt_out", "appliance": null, "problem": null, "landmark": null, "preferred_slot": null, "slot_is_vague": false, "is_urgent": false, "urgency_reason": null, "question": null, "missing_fields": ["appliance", "problem", "landmark", "preferred_slot"]}
```

**Decisions and reasons**

- `opt_out` (OPT_OUT): Customer asked not to be called again; a human decides about the visit without calling.

**Database effect**

- `call_responses`: speech 'Do not call me again'
- `schedule`: 11-13 with technician 2 (held) → 11-13 with technician 2 (held)
- `visits`: status `booked`, problem 'Not heating', landmark None
- `human_cases`: OPT_OUT, priority 2, may_call False

**Checks**

- pass: it apologises once and ends
- pass: do_not_call is saved
- pass: a second call is blocked
- pass: a human decides about the visit without calling
- pass: the visit is kept until then
