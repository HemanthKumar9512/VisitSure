import re

from app import config
from app.graph import build_graph


def test_diagram_matches_the_real_graph() -> None:
    diagram = (config.ROOT / "docs" / "flow_diagram.mmd").read_text(encoding="utf-8")
    drawn = set(re.findall(r"^\s+(\w+)(?:\([^)]*\]\))? -->(?:\|[^|]*\|)? (\w+)", diagram, re.M))
    names = {"__start__": "START", "__end__": "END"}
    real = {(names.get(e.source, e.source), names.get(e.target, e.target)) for e in build_graph().compile().get_graph().edges}
    assert drawn == real
