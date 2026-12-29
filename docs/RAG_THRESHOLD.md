# Why the relevance threshold is 0.35

The FAQ search returns the 3 closest sections. A section is used only if its score is at least **0.35**.
I measured 16 questions the documents answer and 10 they do not, in English, Hindi and Hinglish.

- At 0.35, 15 of 16 answerable questions keep the right section and 6 of 10 unrelated ones are blocked.
- At 0.40, two more real Hindi questions are lost and only one more unrelated question is blocked.
- At 0.45, every unrelated question is blocked, but 5 of 16 real questions are lost.

I chose 0.35 because the score is only the first check. The model must also say the sources answer the
question, and code rejects an answer that has no valid source or contains a number the source does not have.
A related but wrong section can therefore still be stopped later, while a lost section cannot be recovered.

The one miss is Hinglish ("kitna time lagega repair mein?"). In a real call the detail agent first writes
the question in short English, which this model matches better.

The sample is small and was drafted with Claude Code, so this is a sensible starting point, not a proven best value.

Reproduce it with `python -m scripts.tune_threshold` from `backend/`. Output of the run on 28 December 2026:

```
Answerable (is the right section in the top 3, and with what score?)
  0.70  found   What time do technicians come?
  0.62  found   Do you work on Sunday?
  0.00  MISSED  kitna time lagega repair mein?
  0.75  found   क्या घर पर किसी का होना ज़रूरी है?
  0.76  found   How will I know the technician is real?
  0.37  found   क्या असली पार्ट्स लगाते हैं?
  0.45  found   UPI se payment kar sakte hain?
  0.75  found   Do I get a warranty after the repair?
  0.58  found   Can I cancel for free?
  0.49  found   Will you give me a bill?
  0.74  found   How much will the repair cost?
  0.38  found   रिपेयर में कितना खर्च आएगा?
  0.42  found   repair ka kitna paisa lagega?
  0.80  found   What are your visit charges?
  0.53  found   AC service ka price kya hai?
  0.68  found   chimney cleaning ka rate?
Unanswerable (best score of any section)
  0.41  Do you sell new refrigerators?
  0.40  क्या आप मेरा मोबाइल ठीक करेंगे?
  0.40  Can you fix my car?
  0.37  Do you install solar panels?
  0.33  Can I get a loan?
  0.32  What is the weather tomorrow?
  0.31  Do you deliver groceries?
  0.20  mujhe naukri chahiye
  0.08  What is the capital of France?
  0.04  Who won the cricket match?
threshold  answerable kept  unanswerable blocked
  0.20       15/16             2/10
  0.25       15/16             3/10
  0.30       15/16             3/10
  0.35       15/16             6/10   <- in use
  0.40       13/16             7/10
  0.45       11/16            10/10
  0.50       10/16            10/10
  0.55        9/16            10/10
  0.60        8/16            10/10
```

## The hosted version uses 0.72

The local model needs more than the 512 MB of memory on the free host, so the container uses `gemini-embedding-2`.
Its scores are higher overall, so it has its own threshold. On the same 26 questions, 0.72 keeps all 16 answerable
ones and blocks all 10 unrelated ones. Reproduce it with `EMBEDDINGS=gemini`. Output of the run on 29 December 2026:

```
Answerable (is the right section in the top 3, and with what score?)
  0.80  found   What time do technicians come?
  0.77  found   Do you work on Sunday?
  0.76  found   kitna time lagega repair mein?
  0.78  found   क्या घर पर किसी का होना ज़रूरी है?
  0.88  found   How will I know the technician is real?
  0.78  found   क्या असली पार्ट्स लगाते हैं?
  0.76  found   UPI se payment kar sakte hain?
  0.81  found   Do I get a warranty after the repair?
  0.75  found   Can I cancel for free?
  0.79  found   Will you give me a bill?
  0.78  found   How much will the repair cost?
  0.78  found   रिपेयर में कितना खर्च आएगा?
  0.79  found   repair ka kitna paisa lagega?
  0.82  found   What are your visit charges?
  0.84  found   AC service ka price kya hai?
  0.84  found   chimney cleaning ka rate?
Unanswerable (best score of any section)
  0.69  Do you sell new refrigerators?
  0.68  क्या आप मेरा मोबाइल ठीक करेंगे?
  0.67  Can you fix my car?
  0.65  Do you install solar panels?
  0.62  Do you deliver groceries?
  0.60  Can I get a loan?
  0.58  mujhe naukri chahiye
  0.58  What is the weather tomorrow?
  0.56  What is the capital of France?
  0.56  Who won the cricket match?
threshold  answerable kept  unanswerable blocked
  0.20       16/16             0/10
  0.25       16/16             0/10
  0.30       16/16             0/10
  0.35       16/16             0/10
  0.40       16/16             0/10
  0.45       16/16             0/10
  0.50       16/16             0/10
  0.55       16/16             0/10
  0.60       16/16             5/10
  0.68       16/16             8/10
  0.70       16/16            10/10
  0.72       16/16            10/10   <- in use
  0.74       16/16            10/10
  0.76       13/16            10/10
```
