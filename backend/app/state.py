"""The data one call carries through the graph. Plain JSON types only, so it can be checkpointed."""
from typing import Any, Literal, TypedDict


class Turn(TypedDict):
    type: Literal["key", "speech", "no_answer"]
    value: str


class CallState(TypedDict, total=False):
    # who is being called
    call_id: str
    customer_id: int
    customer_name: str
    visit_id: int
    waiting_id: int | None          # set only for waiting-list customers
    language: str                   # "hi" or "en", used for the agent's replies
    # progress
    attempt: int
    wrong_keys: int
    clarifications: int
    menu_done: bool
    needs_new_slot: bool
    details: dict[str, str]         # problem and landmark collected so far
    # the current turn
    turn: Turn
    extraction: dict[str, Any] | None
    danger: str | None
    opt_out: bool
    decision: dict[str, Any]
    reply: str
    # results
    status: Literal["active", "blocked", "ended", "human"]
    case_id: str | None
    freed: list[dict[str, Any]]     # slots this call gave up
    next_calls: list[dict[str, Any]]  # waiting customers now holding those slots
