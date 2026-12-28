"""Create one successful and one failed LangSmith trace, then read both back to prove they exist.

Run from backend/:  python -m scripts.make_traces
"""
import os
import time
from typing import Any

from langchain_core.output_parsers import PydanticOutputParser
from langchain_core.runnables import RunnableLambda
from langsmith import Client, traceable, uuid7

from app import calls, llm
from app.db import mongo, postgres
from app.db.seed import reset
from app.scenarios import SCENARIOS, play


class InvalidOutputModel:
    """DEMO ONLY: answers with text that is not JSON, so validation must fail."""

    def with_structured_output(self, schema: type) -> Any:
        reply = RunnableLambda(lambda _: "Sure! The customer sounds happy.", name="demo_model_with_invalid_output")
        return reply | PydanticOutputParser(pydantic_object=schema)


def successful_call(run_id: Any) -> None:
    cost_question = next(s for s in SCENARIOS if s.number == 7)

    @traceable(name="DEMO SUCCESS: customer asks the repair cost", tags=["demo-success"])
    def demo() -> dict[str, Any]:
        run = play(cost_question)
        return {"call_id": run.call_id, "status": run.last["status"], "reply": run.last["reply"]}
    demo(langsmith_extra={"run_id": run_id})


def failed_call() -> str:
    reset()
    before = postgres.active_slot(1)
    call = calls.start_call(1, 1)
    calls.send_turn(call["call_id"], "key", "1")
    real_get_model = llm.get_model
    llm.get_model = InvalidOutputModel
    try:
        result = calls.send_turn(call["call_id"], "speech", "The machine does not spin", trace_name="DEMO FAILURE: invalid model output")
    finally:
        llm.get_model = real_get_model
    case = mongo.open_cases()[0]
    after = postgres.active_slot(1)
    print(f"Failed call: status={result['status']}, human case={case['kind']}: {case['reason']}")
    print(f"Slot kept: {before['slot'] == after['slot'] and before['technician_id'] == after['technician_id']}")
    return result["call_id"]


def main() -> None:
    client = Client()
    success_id = uuid7()
    successful_call(success_id)
    call_id = failed_call()
    client.flush()
    project = client.read_project(project_name=os.environ["LANGSMITH_PROJECT"])
    deadline = time.time() + 40  # LangSmith needs a few seconds before a run can be read
    failed = None
    while time.time() < deadline and failed is None:
        time.sleep(3)
        runs = client.list_runs(project_id=project.id, is_root=True, error=True, limit=10)
        failed = next((r for r in runs if (r.metadata or {}).get("call_id") == call_id), None)
    success = client.read_run(success_id)
    for label, run in (("SUCCESS", success), ("FAILED", failed)):
        print(f"{label}: {run and run.name} | status={run and run.status} | error={(run and run.error or '')[:140]!r}")
        if run:
            print(f"   {client.get_run_url(run=run)}")


if __name__ == "__main__":
    main()
