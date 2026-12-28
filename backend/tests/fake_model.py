"""A stand-in for the chat model: fixed answers by customer text, no network and no quota."""
from typing import Any

from langchain_core.runnables import RunnableLambda

from app.schemas import Extraction, FaqAnswer


def heard(language: str = "en", intent: str = "provide_details", **fields: Any) -> Extraction:
    return Extraction(language=language, intent=intent, **fields)


REPLIES: dict[str, Extraction] = {
    "Actually, I will not be home": heard(intent="not_home"),
    "4 to 6 in the evening is fine. The AC is not cooling and we live near City Mall.":
        heard(appliance="air conditioner", problem="not cooling", landmark="City Mall", preferred_slot="16-18"),
    "Come sometime after lunch, maybe": heard(intent="reschedule", slot_is_vague=True),
    "Maybe afternoon, I am not sure": heard(intent="reschedule", slot_is_vague=True),
    "Any time after lunch, let us see": heard(intent="reschedule", slot_is_vague=True),
    "Can you come between 9 and 11 in the morning?": heard(intent="reschedule", preferred_slot="09-11"),
    "Okay, 2 to 4 works. The chimney suction is very low. We are near St Mary's Church.":
        heard(appliance="chimney", problem="very low suction", landmark="St Mary's Church", preferred_slot="14-16"),
    # The model misses this one on purpose: the phrase list alone must catch it.
    "मशीन से जलने की बदबू आ रही है": heard("hi", "unclear"),
    "How much will the repair cost?": heard(intent="question", question="How much will the repair cost?"),
    "The fridge is not cooling at all. We are near Phoenix Mall.":
        heard(appliance="refrigerator", problem="not cooling", landmark="Phoenix Mall"),
    "Do not call me again": heard(intent="opt_out"),
}
# The other customers of the full-day run
REPLIES |= {
    "मशीन कपड़े नहीं सुखा रही है। हम हनुमान मंदिर के पास रहते हैं।": heard("hi", problem="does not dry", landmark="Hanuman Mandir"),
    "दोपहर 2 से 4 ठीक रहेगा। गीज़र का पानी गरम नहीं होता। बस स्टैंड के पास है।":
        heard("hi", problem="water not hot", landmark="bus stand", preferred_slot="14-16"),
    "There is a burning smell from the dishwasher": heard(is_urgent=True, urgency_reason="burning smell"),
    "TV mein picture nahi aa rahi, gurudwara ke paas ghar hai": heard("hinglish", problem="no picture", landmark="Gurudwara"),
    "visit charge kitna hai?": heard("hinglish", "question", question="What is the visit charge?"),
    "Mixer ki motor jam hai, SBI bank ke saamne": heard("hinglish", problem="motor jammed", landmark="SBI Bank"),
    "The chimney suction is low. We are near St Mary's Church.": heard(problem="low suction", landmark="St Mary's Church"),
    "Fridge bilkul band hai, railway station ke paas": heard("hinglish", problem="not working", landmark="railway station"),
    "The washing machine will not start. Our house is next to Apollo Pharmacy.":
        heard(problem="will not start", landmark="Apollo Pharmacy"),
    "गीज़र चालू नहीं होता। सरकारी स्कूल के सामने।": heard("hi", problem="will not turn on", landmark="government school"),
}
COST = FaqAnswer(answerable=True, source_ids=["price-final-cost"], answer=(
    "The final repair cost is not known until the technician inspects the appliance. The visit charge is ₹299."))


class FakeModel:
    def __init__(self, replies: dict[str, Any] | None = None, faq: FaqAnswer = COST):
        self.replies = {**REPLIES, **(replies or {})}
        self.faq = faq
        self.calls = 0

    def with_structured_output(self, schema: type) -> RunnableLambda:
        def answer(prompt: Any) -> Any:
            self.calls += 1
            text = prompt.to_messages()[-1].content
            if schema is FaqAnswer:
                return self.faq
            reply = self.replies[text.split("<reply>\n")[1].split("\n</reply>")[0]]
            if isinstance(reply, Exception):
                raise reply
            return reply
        return RunnableLambda(answer)
