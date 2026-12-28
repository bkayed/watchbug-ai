"""Local validated-resolution memory. Exact reuse produces a candidate, never a deployment."""
from __future__ import annotations
import hashlib
import json
import math
import os
from pathlib import Path
import re
import sqlite3
from datetime import datetime, timezone
from collections import Counter
from contextlib import contextmanager
from DiagnosticTools import CAT, Diagnostics
import ValidationEngine as validator

BASE=Path(__file__).resolve().parent
DB=BASE/"Output"/"Knowledge"/"knowledge.sqlite3"
FIELDS=("category","confidence","root_cause","evidence","impact","recommendation","validation_plan","changes")
HISTORY_TOOL="get_previous_resolution"
ORIGINS={"DRAFT_FIXTURE_RULE","LOCAL_FIXTURE_MEASUREMENT","SIMULATED_VM_SNAPSHOT"}

def now(): return datetime.now(timezone.utc).isoformat()
def canonical(value): return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"))
def digest(value): return hashlib.sha256(canonical(value).encode()).hexdigest()

@contextmanager
def db():
    DB.parent.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(DB,timeout=5)
    c.row_factory=sqlite3.Row
    try:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS resolutions (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL, fingerprint TEXT NOT NULL,
            scope_hash TEXT NOT NULL, candidate_hash TEXT NOT NULL,
            source_incident TEXT NOT NULL, source_report_hash TEXT NOT NULL,
            source_review TEXT NOT NULL, source_mode TEXT NOT NULL,
            learned_at TEXT NOT NULL, status TEXT NOT NULL,
            candidate_json TEXT NOT NULL, evidence_json TEXT NOT NULL,
            search_text TEXT NOT NULL, active INTEGER NOT NULL DEFAULT 1
        );
        CREATE INDEX IF NOT EXISTS resolution_lookup
          ON resolutions(project_id,fingerprint,scope_hash,active);
        CREATE TABLE IF NOT EXISTS reuse_events (
            report_hash TEXT PRIMARY KEY, resolution_id TEXT NOT NULL,
            incident_id TEXT NOT NULL, project_id TEXT NOT NULL,
            created_at TEXT NOT NULL, validation_status TEXT NOT NULL DEFAULT 'REVIEW_REQUIRED'
        );
        """)
        yield c
        c.commit()
    except BaseException:
        c.rollback()
        raise
    finally:
        c.close()

def scope_signature(incident,project):
    """Require identical current source, regression tests and business contract."""
    d=Diagnostics(incident,project)
    root=d.root
    source={}
    for name in validator.FILES:
        p=root/name
        if p.is_symlink() or p.resolve(strict=True).parent!=root or p.stat().st_size>128000:
            raise ValueError("Source not eligible for local knowledge")
        source[name]=hashlib.sha256(p.read_bytes()).hexdigest()
    return digest({"files":source,"case":d.case,"scope_version":1})

def evidence_signature(report,case):
    """Return complete stable diagnostic values, excluding prior-history lookups."""
    required=set(case["tools"])-{HISTORY_TOOL}
    found={}
    for tool in report.get("tool_calls",[]):
        if tool.get("tool") not in required: continue
        e=tool.get("result")
        if not isinstance(e,dict) or e.get("project_id")!=case["id"] or e.get("evidence_origin") not in ORIGINS or not isinstance(e.get("result"),dict):
            continue
        found[tool["tool"]]={"origin":e["evidence_origin"],"result":e["result"]}
    return found if required==found.keys() else None

def _review_ok(report,validation,case):
    if not validation.get("review_id") or not validation.get("report_hash") or not validation.get("reviewer"): return False
    # A smoke-test identity is not developer acceptance. All other identities are POC self-attestations.
    if validation["reviewer"].strip().lower().startswith("automated reference"): return False
    if validation.get("status")=="FIX_VALIDATED":
        baseline=validation.get("before",{}); after=validation.get("after",{})
        return (case["patch"] and validation.get("decision")=="APPROVE_TEST"
                and report.get("status")=="FIX_PROPOSED" and report.get("category")=="CODE_BUG"
                and validation.get("originals_unchanged") is True
                and validation.get("expected_failure_reproduced") is True
                and baseline.get("passed",0)<baseline.get("tests",0)
                and after.get("ok") is True and after.get("tests",0)>0
                and after.get("passed")==after.get("tests"))
    return (not case["patch"] and validation.get("status")=="DIAGNOSIS_ACCEPTED"
            and validation.get("decision")=="ACCEPT_DIAGNOSIS"
            and report.get("category")==case["category"] and not report.get("patches")
            and validation.get("recovery_executed") is False)

def record_review(incident,project,report,validation,report_hash,scope_hash):
    """Called after a persisted hash-bound review; reject/failed review revokes that candidate."""
    if report_hash!=validation.get("report_hash") or not report_hash: return False
    if report.get("incident_id")!=incident.get("incident_id") or report.get("project_id")!=incident.get("project_id") or report.get("fingerprint")!=incident.get("fingerprint"): return False
    case=CAT[incident["project_id"]]
    if validation.get("incident_id")!=incident["incident_id"] or validation.get("project_id")!=case["id"]: return False
    with db() as c:
        c.execute("UPDATE reuse_events SET validation_status=? WHERE report_hash=?",(validation["status"],report_hash))
        if validation["status"] in ("REJECTED","VALIDATION_FAILED","DIAGNOSIS_NEEDS_EVIDENCE"):
            c.execute("UPDATE resolutions SET active=0 WHERE source_report_hash=?",(report_hash,))
            origin=(report.get("knowledge") or {}).get("resolution_id")
            if origin: c.execute("UPDATE resolutions SET active=0 WHERE id=? AND project_id=?",(origin,case["id"]))
            return False
        if not _review_ok(report,validation,case): return False
        if not scope_hash or scope_signature(incident,project)!=scope_hash: return False
        evidence=evidence_signature(report,case)
        if evidence is None:return False
        if case["patch"]:
            # Compile and verify current original SHA using the original POC validator; no tests here.
            validator.prepare(project,report)
        candidate={k:report[k] for k in FIELDS}
        candidate_hash=digest({"category":candidate["category"],"changes":candidate["changes"]})
        rid=digest([case["id"],incident["fingerprint"],scope_hash,candidate_hash])
        searchable=" ".join(str(x or "") for x in (incident.get("exception_type"),incident.get("exception_message"),
                                                    candidate["root_cause"],candidate["recommendation"],case["stage"]))[:12000]
        c.execute("""INSERT INTO resolutions VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,1)
             ON CONFLICT(id) DO UPDATE SET source_incident=excluded.source_incident,
              source_report_hash=excluded.source_report_hash,source_review=excluded.source_review,
              source_mode=excluded.source_mode,learned_at=excluded.learned_at,status=excluded.status,
              candidate_json=excluded.candidate_json,evidence_json=excluded.evidence_json,
              search_text=excluded.search_text,active=1""",
             (rid,case["id"],incident["fingerprint"],scope_hash,candidate_hash,incident["incident_id"],
              report_hash,validation["review_id"],report.get("mode","UNKNOWN"),now(),validation["status"],
              canonical(candidate),canonical(evidence),searchable))
    return True

def _exact(incident,scope_hash):
    if not DB.exists():return None
    with db() as c:
        rows=c.execute("""SELECT * FROM resolutions WHERE project_id=? AND fingerprint=? AND scope_hash=?
            AND source_incident<>? AND status='FIX_VALIDATED' AND active=1 ORDER BY learned_at DESC""",
            (incident["project_id"],incident["fingerprint"],scope_hash,incident["incident_id"])).fetchall()
        # If multiple different accepted patches exist, decline rather than choosing arbitrarily.
        return dict(rows[0]) if len(rows)==1 else None

def propose(session,project,progress=None):
    """Reconstruct an exact known patch using fresh sources and diagnostics. Never run it."""
    i=session.incident;case=session.diagnostics.case
    if not case["patch"]:return None
    try:
        signature=scope_signature(i,project)
        row=_exact(i,signature)
        if not row:return None
        candidate=json.loads(row["candidate_json"]); old_evidence=json.loads(row["evidence_json"])
        if set(candidate)!=set(FIELDS) or candidate["category"]!="CODE_BUG" or not candidate["changes"]:return None
        if digest({"category":candidate["category"],"changes":candidate["changes"]})!=row["candidate_hash"]:return None
        def call(name,args):
            if progress:progress(name)
            return session.call(name,args)
        call("get_incident",{});call("list_source_files",{})
        for name in validator.FILES: call("read_source_file",{"file_id":"root1/"+name})
        for name in case["tools"]:
            if name!=HISTORY_TOOL: call(name,{})
        fresh=evidence_signature({"tool_calls":session.audit},case)
        if fresh is None or fresh!=old_evidence or scope_signature(i,project)!=signature:return None
        candidate["evidence"]=[case["rule_id"],
            f"Exact prior validated resolution; source incident {row['source_incident']}. Current source, tests and required diagnostics matched.",
            *[f"{k} [{v['origin']}]: {canonical(v['result'])}" for k,v in fresh.items()]]
        candidate["validation_plan"]=["Review the reconstructed candidate against current source; run existing isolated regression tests.",case["criterion"]]
        call("submit_resolution",candidate)
        report={**session.resolution,"tool_calls":session.audit,
                "project_id":i["project_id"],"project":i["project"],"tokens":{"input":0,"output":0},
                "model":"Validated local knowledge","execution_mode":"KNOWLEDGE_REUSE",
                "knowledge":{"resolution_id":row["id"],"source_incident":row["source_incident"],
                             "source_review":row["source_review"],"source_mode":row["source_mode"],
                             "match":"EXACT_PROJECT_FINGERPRINT_SCOPE_EVIDENCE","prior_status":row["status"],
                             "requires_new_validation":True},
                "optimization":{"route":"KNOWLEDGE_REUSE","model_requests":0,"count_requests":0,
                      "input_tokens":0,"output_tokens":0,"cache_read_input_tokens":0,"cache_creation_input_tokens":0,
                      "cost_usd":0.0,"route_reason":"Exact validated candidate; current source, tests, rules and evidence matched.",
                      "scope":"SYNTHETIC_INVESTIGATION"}}
        validator.prepare(project,report)
        return report
    except (OSError,ValueError,KeyError,TypeError,sqlite3.Error,SyntaxError,AttributeError):
        # Failed match or corrupt local state is never accepted as evidence.
        return None

def record_reuse(report,report_hash):
    k=report.get("knowledge")
    if report.get("mode")!="KNOWLEDGE_REUSE" or not isinstance(k,dict):return
    with db() as c:
        c.execute("INSERT OR IGNORE INTO reuse_events(report_hash,resolution_id,incident_id,project_id,created_at) VALUES(?,?,?,?,?)",
                  (report_hash,k["resolution_id"],report["incident_id"],report["project_id"],now()))

def metrics():
    if not DB.exists():return {"learned":0,"active":0,"diagnoses":0,"reused":0,"revalidated":0}
    with db() as c:
        n=lambda sql: c.execute(sql).fetchone()[0]
        return {"learned":n("SELECT count(*) FROM resolutions"),"active":n("SELECT count(*) FROM resolutions WHERE active=1"),
                "diagnoses":n("SELECT count(*) FROM resolutions WHERE active=1 AND status='DIAGNOSIS_ACCEPTED'"),
                "reused":n("SELECT count(*) FROM reuse_events"),
                "revalidated":n("SELECT count(*) FROM reuse_events WHERE validation_status='FIX_VALIDATED'")}

def _words(s): return Counter(re.findall(r"[\w]+",s.lower()))
def _cos(a,b):
    if not a or not b:return 0.0
    return sum(v*b.get(k,0) for k,v in a.items())/(math.sqrt(sum(v*v for v in a.values()))*math.sqrt(sum(v*v for v in b.values())))

def search(project_id,query="",limit=15,semantic=False):
    """Project-scoped advisory retrieval. Optional local embeddings never control reuse."""
    if project_id not in CAT or not DB.exists():return [],"Lexical"
    with db() as c:
        rows=[dict(r) for r in c.execute("SELECT * FROM resolutions WHERE project_id=? AND active=1 ORDER BY learned_at DESC LIMIT 500",(project_id,))]
    method="Lexical"
    if semantic and query and rows:
        try:
            model_path=Path(os.environ.get("WATCHBUG_EMBEDDING_MODEL","")).resolve(strict=True)
            if not os.environ.get("WATCHBUG_EMBEDDING_MODEL") or not model_path.is_dir(): raise ValueError("Local model not configured")
            import numpy as np
            import faiss
            from sentence_transformers import SentenceTransformer
            model=SentenceTransformer(str(model_path),local_files_only=True,trust_remote_code=False)
            vectors=np.asarray(model.encode([r["search_text"] for r in rows],normalize_embeddings=True),dtype="float32")
            q=np.asarray(model.encode([query],normalize_embeddings=True),dtype="float32")
            index=faiss.IndexFlatIP(vectors.shape[1]);index.add(vectors)
            scores,ids=index.search(q,len(rows))
            ranked=[(rows[int(n)],float(s)) for n,s in zip(ids[0],scores[0]) if n>=0]
            method="Local embeddings + FAISS"
        except (ImportError,OSError,RuntimeError,ValueError,TypeError):
            method="Lexical (local embedding model unavailable)"
            ranked=[(r,_cos(_words(query),_words(r["search_text"]))) for r in rows]
    else:
        ranked=[(r,_cos(_words(query),_words(r["search_text"])) if query else 0.0) for r in rows]
    ranked=sorted(ranked,key=lambda t:t[1],reverse=True)
    out=[]
    for r,score in ranked[:max(1,min(50,limit))]:
        candidate=json.loads(r["candidate_json"])
        out.append({"id":r["id"],"project_id":r["project_id"],"fingerprint":r["fingerprint"],
                    "learned_at":r["learned_at"],"source_incident":r["source_incident"],
                    "source_mode":r["source_mode"],"status":r["status"],
                    "root_cause":candidate["root_cause"],"recommendation":candidate["recommendation"],
                    "score":round(score,3) if query else None})
    return out,method
