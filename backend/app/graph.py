"""The LangGraph graph that connects the three agents. One thread is one phone call."""
from functools import lru_cache

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from app import config
from app.agents.calling import calling_agent, route_turn, start_call, wait_for_customer
from app.agents.decision import decision_agent, refill_slots, route_decision
from app.agents.detail import detail_agent
from app.agents.handoff import faq_agent, human_review, open_human_case, route_faq
from app.state import CallState


def build_graph() -> StateGraph:
    graph = StateGraph(CallState)
    for node in (start_call, wait_for_customer, calling_agent, detail_agent, decision_agent, faq_agent,
                 open_human_case, human_review, refill_slots):
        graph.add_node(node.__name__, node)

    graph.add_edge(START, "start_call")
    graph.add_conditional_edges("start_call", lambda s: END if s["status"] == "blocked" else "wait_for_customer",
                                [END, "wait_for_customer"])
    graph.add_conditional_edges("wait_for_customer", route_turn, ["calling_agent", "detail_agent"])
    graph.add_edge("calling_agent", "decision_agent")
    graph.add_edge("detail_agent", "decision_agent")
    graph.add_conditional_edges("decision_agent", route_decision,
                                ["start_call", "wait_for_customer", "faq_agent", "open_human_case", "refill_slots"])
    graph.add_conditional_edges("faq_agent", route_faq, ["wait_for_customer", "refill_slots"])
    graph.add_edge("open_human_case", "human_review")
    graph.add_edge("human_review", "refill_slots")
    graph.add_edge("refill_slots", END)
    return graph


@lru_cache
def get_graph() -> CompiledStateGraph:
    pool = ConnectionPool(config.DATABASE_URL, min_size=1, max_size=5, open=True, check=ConnectionPool.check_connection,
                          kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
    checkpointer = PostgresSaver(pool)
    checkpointer.setup()
    return build_graph().compile(checkpointer=checkpointer)
