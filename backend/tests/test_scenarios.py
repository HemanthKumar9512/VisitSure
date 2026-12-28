"""The 8 required test cases, with a fake model."""
import pytest

from app.scenarios import SCENARIOS, Scenario, play

pytestmark = pytest.mark.usefixtures("fresh_data")


@pytest.mark.parametrize("scenario", SCENARIOS, ids=lambda s: f"case{s.number}")
def test_required_case(scenario: Scenario, fake_model) -> None:
    run = play(scenario)
    failed = [name for name, passed in scenario.check(run).items() if not passed]
    assert not failed, f"{failed}\n" + "\n".join(f"{r['status']}: {r['reply']} {r['decision']}" for r in run.results)
