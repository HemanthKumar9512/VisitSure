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
