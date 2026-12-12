from langgraph.types import Command
from workflow import graph

cfg = {"configurable": {"thread_id": "t1"}}
out = graph.invoke({"question": "Le voyant orange de POMPE-01 est allumé, que faire ?",
                    "user": "claire"}, cfg)
print("PAUSE :", out["__interrupt__"][0].value)
choix = input("Approuver ? (approve/reject) : ")
out = graph.invoke(Command(resume=choix), cfg)
print(out["final"])