"""Conservative, evidence-gated diagnostic routes for the packaged synthetic cases."""
from __future__ import annotations
import json
from EvidenceOptimizer import basename

# Explicit allow-list; a project ID alone can NEVER establish a diagnosis.
RULES={
 "D005":("SessionNotCreatedException","start_browser","driver supports major","CONFIGURATION"),
 "D006":("ConnectionError","open_portal","connectivity probe failed before upload","INFRASTRUCTURE"),
 "D008":("FileNotFoundError","validate_inputs","suspension report missing","DATA"),
 "D009":("ValueError","validate_age","report is stale","DATA"),
 "D010":("KeyError","validate_schema","missing status column","DATA"),
 "D011":("FileNotFoundError","start_driver","webdriver missing","CONFIGURATION"),
}

class NeedsClaude(RuntimeError):
    """No local result with sufficient evidence; no candidate saved."""


def _matching_incident(i,case):
    rule=RULES.get(i.get("project_id"))
    if not rule or case.get("patch") is not False: return False
    exc,fn,phrase,_=rule
    loc=i.get("fault_location") or {}
    types={str(x).split(".")[-1] for x in i.get("exception_types",[]) if x}
    if types and types!={exc}: return False
    return (str(i.get("exception_type","")).split(".")[-1]==exc
            and basename(loc.get("file")).lower()=="processing.py"
            and loc.get("function")==fn
            and phrase in str(i.get("exception_message","")).lower())


def _result(pid,ev):
    """Require explicit current measurements and consistency; never infer missing from absence."""
    def v(tool): return ev[tool]["result"]
    if pid in ("D005","D011"):
        path=v("check_driver_path"); vers=v("check_driver_version")
        if pid=="D011" and path.get("exists") is False:
            return ("The configured synthetic driver marker is missing.",
                    "Restore or provision the approved driver in the affected test environment. Recheck path and compatibility before starting Selenium.")
        if pid=="D005" and path.get("exists") is True and vers.get("major_match") is False:
            b=vers.get("browser_version");d=vers.get("driver_version")
            if all(isinstance(n,str) and n.split(".")[0].isdigit() for n in (b,d)) and b.split(".")[0]!=d.split(".")[0]:
                return (f"The simulated VM snapshot shows browser {b} and WebDriver {d} with incompatible major versions.",
                        "Use the existing separately approved driver-repair workflow or ask operations to restore a compatible driver. Measure real versions on the affected VM first.")
    if pid=="D006":
        if v("check_connectivity").get("reachable") is False:
            return ("The isolated fixture TCP probe failed, consistent with the logged pre-upload connectivity failure.",
                    "Have operations verify the authorized application endpoint and restore connectivity. Do not upload while connectivity is unavailable.")
    if pid in ("D008","D009","D010"):
        files=v("check_input_files").get("files",[])
        present={f.get("name"):f.get("exists") for f in files}
        if pid=="D008" and present.get("suspension.xlsx") is False and present.get("discount.xlsx") is True:
            return ("The mandatory synthetic suspension.xlsx report is absent.",
                    "Obtain the current suspension report from its owner, verify its schema and freshness, and leave pending records unchanged.")
        if present.get("suspension.xlsx") is not True or present.get("discount.xlsx") is not True: return None
        if pid=="D009":
            stale=[f for f in v("check_file_freshness").get("files",[]) if f.get("name")=="suspension.xlsx" and f.get("fresh") is False and isinstance(f.get("age_hours"),(int,float)) and f["age_hours"]>f.get("max_hours",24)]
            if stale:
                f=stale[0]
                return (f"The synthetic suspension report is {f['age_hours']} hours old (maximum {f['max_hours']} hours).",
                        "Obtain a fresh approved report, check freshness and schema, and do not substitute outdated data.")
        if pid=="D010":
            schema=v("validate_excel_schema")
            if schema.get("status")=="FAIL" and any(
                issue.get("sheet")=="net" and "status" in issue.get("missing_columns",[]) for issue in schema.get("issues",[])
            ):
                return ("The synthetic suspension workbook lacks the required status column in the net sheet.",
                        "Request a corrected workbook matching the approved schema; recheck headers before processing.")
    return None


def try_local(session, progress=None):
    """Run the existing scoped tools and use deterministic diagnosis only on positive evidence."""
    i=session.incident; case=session.diagnostics.case; pid=i.get("project_id")
    if not _matching_incident(i,case): return None,"No matching local rule or incident signature."
    evidence={}
    try:
        for name in case["tools"]:
            if name not in {"check_driver_version","check_driver_path","check_connectivity","check_input_files","check_file_freshness","validate_excel_schema","read_business_requirements"}:
                return None,"Unrecognized diagnostic requirement."
            if progress: progress(name)
            e=session.call(name,{})
            if not isinstance(e,dict) or e.get("project_id")!=pid or not isinstance(e.get("result"),dict): return None,"Diagnostic evidence incomplete."
            # Never treat a production check as equivalent to a synthetic fixture.
            if e.get("evidence_origin") not in {"SIMULATED_VM_SNAPSHOT","LOCAL_FIXTURE_MEASUREMENT","DRAFT_FIXTURE_RULE"}: return None,"Evidence provenance not recognized."
            evidence[name]=e
        diagnosis=_result(pid,evidence)
        if diagnosis is None: return None,"Current checks do not corroborate the logged failure."
        if evidence["read_business_requirements"]["result"].get("rule_id")!=case["rule_id"]: return None,"Business rule mismatch."
    except (OSError,KeyError,ValueError,TypeError,AttributeError):
        return None,"Local diagnostics incomplete; additional investigation is required."
    cause,recommendation=diagnosis
    args={"category":RULES[pid][3],"confidence":"HIGH","root_cause":cause,
          "evidence":[case["rule_id"],"Logged exception: "+str(i.get("exception_type"))]+
              [f"{k} [{x['evidence_origin']}]: "+json.dumps(x["result"],ensure_ascii=False) for k,x in evidence.items()],
          "impact":"Synthetic process interrupted; preserve pending records. No production impact measured.",
          "recommendation":recommendation,"validation_plan":[case["criterion"],"Developer review of current fixture evidence; no recovery executed."],"changes":[]}
    if progress: progress("submit_resolution")
    session.call("submit_resolution",args)
    return {**session.resolution,"tool_calls":session.audit,"tokens":{"input":0,"output":0},
            "model":"Deterministic local diagnostics","execution_mode":"LOCAL_DIAGNOSTICS",
            "optimization":{"route":"LOCAL_DIAGNOSTICS","model_requests":0,"count_requests":0,
                            "input_tokens":0,"output_tokens":0,"cache_read_input_tokens":0,
                            "cache_creation_input_tokens":0,"route_reason":"Current fixture checks corroborate the incident signature.",
                            "cost_usd":0.0,"scope":"SYNTHETIC_DIAGNOSIS_ONLY"}},None
