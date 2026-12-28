"""Measure routing and evidence character reduction; no AI calls, no RCA report changes."""
from __future__ import annotations
import json
from pathlib import Path
from datetime import datetime,timezone
import Workflow as w
import SmartAgent as smart
from IncidentRouter import NeedsClaude
from EvidenceOptimizer import compact_incident,encoded_size,source_window

def blocked(*args,**kwargs):
    raise AssertionError("Benchmark must never create an API client.")

def main():
    # Use the existing scan and only packaged D001–D016. No SetupDemo or process execution.
    incidents=[i for i in w.current().get("incidents",[]) if i.get("project_id") in {f"D{n:03d}" for n in range(1,17)}]
    if not incidents: raise SystemExit("Scan the synthetic demo logs first.")
    rows=[]
    for i in incidents:
        try:
            result=smart.investigate(i,w.project(i),"LOCAL_ONLY",None,w.agent.MODEL,client_factory=blocked)
            rows.append({"project":i["project_id"],"route":result["execution_mode"],"model_requests":0,
                         "review":"REQUIRED","category":result["category"]})
        except NeedsClaude:
            rows.append({"project":i["project_id"],"route":"AI_REQUIRED","model_requests":0,"review":"NOT_RUN"})
        except (OSError,ValueError,KeyError,TypeError) as exc:
            rows.append({"project":i["project_id"],"route":"CHECK_FAILED","error_type":type(exc).__name__,"model_requests":0})
    local=sum(r["route"]=="LOCAL_DIAGNOSTICS" for r in rows)
    event={"message":"Synthetic repeated error","traceback":"synthetic traceback line\n"*60,"fault_location":None,"log":"test.log","timestamp":"sample"}
    original={"events":[event]*20}
    optimized=compact_incident(original)
    text="".join(f"fixture_line_{n} = {n}\n" for n in range(1,501))
    win=source_window(text,{"file":"Processing.py","line":250},"root1/Processing.py")
    report={"generated_at":datetime.now(timezone.utc).isoformat(),"scope":"SYNTHETIC_LOCAL_ONLY","incidents":len(rows),
            "local_diagnoses":local,"ai_required":sum(r["route"]=="AI_REQUIRED" for r in rows),
            "model_requests":0,"routes":rows,
            "illustrative_payload_test":{"original_json_chars":encoded_size(original),"optimized_json_chars":encoded_size(optimized),
                "duplicates_removed":optimized["duplicates_removed"],"original_source_lines":500,"returned_source_lines":len(win["source"].splitlines()),
                "note":"Controlled synthetic payloads; character/line reduction is not token or invoice savings."}}
    p=w.OUT/"OptimizationBenchmark.json"
    w.save(p,report)
    print(json.dumps(report,indent=2));print("Saved:",p)

if __name__=="__main__":main()
