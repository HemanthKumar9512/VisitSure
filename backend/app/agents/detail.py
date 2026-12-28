"""Detail agent: turns a free-text reply into JSON and remembers the details. It decides nothing."""
from typing import Any

from app import llm, safety
from app.agents.calling import save_response
from app.db import mongo, postgres
from app.schemas import Extraction
from app.state import CallState


def detail_agent(state: CallState) -> dict[str, Any]:
    text = state["turn"]["value"]
    save_response(state, "speech", text)
    danger, opt_out = safety.danger_in(text), safety.opt_out_in(text)
    extraction = _extract(state, text, must_continue=bool(danger or opt_out))
    if extraction.is_urgent and not danger:  # either the phrase list or the model is enough
        danger = extraction.urgency_reason or "unsafe appliance"
    mongo.save("extractions", {"call_id": state["call_id"], "customer_id": state["customer_id"],
                               "text": text, "json": extraction.model_dump()})
    return {
        "extraction": extraction.model_dump(),
        "danger": danger,
        "opt_out": opt_out or extraction.intent == "opt_out",
        "details": _remember(state, extraction),
        "language": _reply_language(state, text, extraction),
        "needs_new_slot": state.get("needs_new_slot", False) or extraction.intent in ("reschedule", "not_home"),
        "menu_done": state.get("menu_done", False) or extraction.intent in ("reschedule", "not_home"),
    }


def _extract(state: CallState, text: str, must_continue: bool) -> Extraction:
    slot = postgres.active_slot(state["visit_id"])
    context = f"{state['reply']} (The customer's present slot is {slot['slot'] if slot else 'none'}.)"
    try:
        return llm.extract(text, context)
    except llm.ModelError:
        if not must_continue:
            raise
        # A phrase match already tells us what to do; a model failure must not hide a danger or an opt-out.
        return Extraction(language="en", intent="unclear")


def _remember(state: CallState, extraction: Extraction) -> dict[str, str]:
    """Keep what is already known, add what is new, and copy it to the visit."""
    heard = {name: getattr(extraction, name) for name in ("problem", "landmark") if getattr(extraction, name)}
    if heard:
        postgres.execute("""UPDATE visits SET problem = COALESCE(:problem, problem),
                            landmark = COALESCE(:landmark, landmark) WHERE id = :id""",
                         problem=heard.get("problem"), landmark=heard.get("landmark"), id=state["visit_id"])
    return {**state.get("details", {}), **heard}


def _reply_language(state: CallState, text: str, extraction: Extraction) -> str:
    """Follow the customer's language, but not on the strength of one or two words."""
    if len(text.split()) < 3:
        return state["language"]
    return "en" if extraction.language == "en" else "hi"
