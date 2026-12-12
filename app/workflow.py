import re
from typing import TypedDict, Optional
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import interrupt
from mcp_client import call_tool
from agent import ask_agent_full


class State(TypedDict, total=False):
    question: str
    user: str
    equipment_id: Optional[str]
    rag_answer: str
    history: list
    open_tickets: list
    draft: dict
    final: str


def detect_equipment(state):
    m = re.search(r"\b([A-Z]{3,6}-\d{2})\b", state["question"].upper())
    return {"equipment_id": m.group(1) if m else None}


def rag_node(state):
    answer, _, _ = ask_agent_full(state["question"])
    return {"rag_answer": answer}


def history_node(state):
    h = call_tool("get_equipment_history", equipment_id=state["equipment_id"], user=state["user"])
    t = call_tool("get_open_tickets", equipment_id=state["equipment_id"], user=state["user"])
    return {"history": h if isinstance(h, list) else [h],
            "open_tickets": t if isinstance(t, list) else [t]}


def draft_node(state):
    last = state["history"][-1] if state["history"] else {}
    title = f"Intervention requise sur {state['equipment_id']}"
    desc = (f"Demande : {state['question']}\n"
            f"Dernière intervention : {last.get('date', 'n/a')} - {last.get('action', 'n/a')}\n"
            f"Réponse documentaire : {state['rag_answer'][:300]}")
    return {"draft": {"equipment_id": state["equipment_id"], "title": title, "description": desc}}


def approval_node(state):
    # PAUSE : le workflow s'arrête ici jusqu'à décision humaine
    decision = interrupt({"draft": state["draft"], "open_tickets": state["open_tickets"]})
    if decision != "approve":
        return {"final": "Ticket annulé : aucune création."}

    d = state["draft"]
    token = call_tool("issue_approval_token", equipment_id=d["equipment_id"],
                      title=d["title"], description=d["description"],
                      user=state["user"])
    if not isinstance(token, str):
        return {"final": f"Échec émission du jeton : {token}"}

    res = call_tool("create_ticket", equipment_id=d["equipment_id"],
                    title=d["title"], description=d["description"],
                    user=state["user"], approval_token_value=token)
    return {"final": f"Résultat création : {res}"}


def answer_only_node(state):
    return {"final": state["rag_answer"]}


def route_after_rag(state):
    return "history" if state.get("equipment_id") else "answer_only"


g = StateGraph(State)
g.add_node("detect", detect_equipment)
g.add_node("rag", rag_node)
g.add_node("history", history_node)
g.add_node("draft", draft_node)
g.add_node("approval", approval_node)
g.add_node("answer_only", answer_only_node)
g.add_edge(START, "detect")
g.add_edge("detect", "rag")
g.add_conditional_edges("rag", route_after_rag, {"history": "history", "answer_only": "answer_only"})
g.add_edge("history", "draft")
g.add_edge("draft", "approval")
g.add_edge("approval", END)
g.add_edge("answer_only", END)

graph = g.compile(checkpointer=MemorySaver())