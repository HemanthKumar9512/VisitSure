"""Measure retrieval scores for answerable and unanswerable questions. Set EMBEDDINGS=gemini to measure the hosted model.

Run from backend/:  python -m scripts.tune_threshold
"""
from app.rag import MIN_SCORE, TOP_K, search

ANSWERABLE = {
    "What time do technicians come?": "faq-hours",
    "Do you work on Sunday?": "faq-days",
    "kitna time lagega repair mein?": "faq-duration",
    "क्या घर पर किसी का होना ज़रूरी है?": "faq-home",
    "How will I know the technician is real?": "faq-id",
    "क्या असली पार्ट्स लगाते हैं?": "faq-parts",
    "UPI se payment kar sakte hain?": "faq-payment",
    "Do I get a warranty after the repair?": "faq-warranty",
    "Can I cancel for free?": "faq-reschedule",
    "Will you give me a bill?": "faq-invoice",
    "How much will the repair cost?": "price-final-cost",
    "रिपेयर में कितना खर्च आएगा?": "price-final-cost",
    "repair ka kitna paisa lagega?": "price-final-cost",
    "What are your visit charges?": "price-visit",
    "AC service ka price kya hai?": "price-ac-service",
    "chimney cleaning ka rate?": "price-chimney-clean",
}
UNANSWERABLE = [
    "Do you sell new refrigerators?", "Can you fix my car?", "What is the weather tomorrow?",
    "Who won the cricket match?", "क्या आप मेरा मोबाइल ठीक करेंगे?", "Can I get a loan?",
    "Do you deliver groceries?", "mujhe naukri chahiye", "What is the capital of France?", "Do you install solar panels?",
]


def main() -> None:
    print(f"Answerable (is the right section in the top {TOP_K}, and with what score?)")
    right = []
    for question, wanted in ANSWERABLE.items():
        scores = {doc.id: score for doc, score in search(question)}
        right.append(scores.get(wanted))
        print(f"  {scores.get(wanted) or 0:.2f}  {'found ' if wanted in scores else 'MISSED'}  {question}")
    print("Unanswerable (best score of any section)")
    wrong = [search(question)[0][1] for question in UNANSWERABLE]
    for question, score in sorted(zip(UNANSWERABLE, wrong), key=lambda pair: -pair[1]):
        print(f"  {score:.2f}  {question}")
    print("threshold  answerable kept  unanswerable blocked")
    for step in [*range(20, 65, 5), 68, 70, 72, 74, 76]:
        limit = step / 100
        kept = sum(score is not None and score >= limit for score in right)
        blocked = sum(score < limit for score in wrong)
        print(f"  {limit:.2f}       {kept:>2}/{len(right)}            {blocked:>2}/{len(wrong)}{'   <- in use' if limit == MIN_SCORE else ''}")


if __name__ == "__main__":
    main()
