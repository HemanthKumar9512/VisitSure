# Extraction accuracy

40 labelled replies, `gemini-3.5-flash-lite`, 28 December 2026. Written by `python -m scripts.evaluate`.

| Field | Correct | Accuracy |
| --- | --- | --- |
| language | 40/40 | 100% |
| intent | 39/40 | 98% |
| preferred_slot | 40/40 | 100% |
| slot_is_vague | 40/40 | 100% |
| is_urgent | 40/40 | 100% |
| problem | 40/40 | 100% |
| landmark | 40/40 | 100% |
| question | 40/40 | 100% |
| **Every field right** | 39/40 | 98% |

Danger caught by the model or the phrase list: **3 of 3**.

`language`, `intent`, `preferred_slot`, `slot_is_vague` and `is_urgent` must match exactly. `problem`, `landmark` and `question` count as right when both sides are null, or when the answer contains a key word listed in the data.

The set is small. Claude Code drafted the replies, the labels and the prompt, so real calls will be harder than this.

## Every mistake

| # | Reply | Field | Label | Model |
| --- | --- | --- | --- | --- |
| 24 | Lunch ke baad dekh lena | intent | provide_details | reschedule |
