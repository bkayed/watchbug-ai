"""End-to-end synthetic knowledge regression in an isolated disposable source copy."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

BASE = Path(__file__).resolve().parent

def worker():
    import Workflow as w
    import KnowledgeBase as kb
    import SmartAgent as smart
    from SetupDemo import setup
    from DiagnosticTools import file_hash, Diagnostics
    from IncidentRouter import NeedsClaude

    def fresh(pid):
        setup()
        return next(i for i in w.scan()["incidents"] if i["project_id"] == pid)

    def review(i, decision="APPROVE_TEST", reviewer="Synthetic integration test identity"):
        return w.submit_review(i, reviewer, "Automated integration fixture, not human approval",
                               decision, file_hash(w.report_path(i)), True)

    def refuses(i):
        try:
            w.investigate(i, "LOCAL_ONLY")
        except NeedsClaude:
            assert w.get_report(i) is None, "Rejected match saved a candidate"
        else:
            raise AssertionError("Unsafe knowledge reuse")

    with patch.object(smart, "_client", side_effect=AssertionError("Claude must not be called")):
        i = fresh("D001")
        source = Diagnostics(i, w.project(i)).root
        hashes = {p.name: file_hash(p) for p in source.glob("*.py")}
        w.investigate(i, "REFERENCE")
        assert review(i, reviewer="Automated reference smoke test")["status"] == "FIX_VALIDATED"
        assert kb.metrics()["learned"] == 0
        print("PASS: automated reference smoke approval is excluded", flush=True)

        assert review(i)["status"] == "FIX_VALIDATED"
        assert kb.metrics()["learned"] == 1
        assert kb.metrics()["active"] == 1
        results, method = kb.search("D001", "payment amount")
        assert len(results) == 1 and results[0]["score"] > 0 and method == "Lexical"
        assert kb.search("D002", "payment amount")[0] == []
        assert kb._exact(i, kb.scope_signature(i, w.project(i))) is None
        print("PASS: scoped learning and project-isolated search", flush=True)

        j = fresh("D001")
        assert j["incident_id"] != i["incident_id"] and j["fingerprint"] == i["fingerprint"]
        r = w.investigate(j, "LOCAL_ONLY")
        assert r["mode"] == "KNOWLEDGE_REUSE" and r["status"] == "FIX_PROPOSED"
        assert r["tokens"] == {"input": 0, "output": 0}
        assert r["optimization"]["model_requests"] == 0 and r["optimization"]["cost_usd"] == 0
        assert r["knowledge"]["source_incident"] == i["incident_id"]
        assert w.get_validation(j) is None
        assert {p.name: file_hash(p) for p in source.glob("*.py")} == hashes
        assert kb.metrics()["reused"] == 1 and kb.metrics()["revalidated"] == 0
        v = review(j)
        assert v["status"] == "FIX_VALIDATED" and v["before"]["passed"] == 2 and v["after"]["passed"] == 3
        assert kb.metrics()["revalidated"] == 1 and kb.metrics()["learned"] == 1
        print("PASS: exact reuse, zero API, fresh review, 2/3 -> 3/3, no source edits", flush=True)

        k = fresh("D001")
        test = source / "test_processing.py"
        original = test.read_bytes()
        test.write_bytes(original + b"\n# changed test identity\n")
        refuses(k)
        test.write_bytes(original)
        # Current evidence no longer agrees, even though the fingerprint and source are unchanged.
        call = Diagnostics.call
        def altered(self, name):
            evidence = call(self, name)
            if name == "read_business_requirements":
                evidence["result"]["rule"] = "Different business rule"
            return evidence
        with patch.object(Diagnostics, "call", altered):
            refuses(k)
        assert kb._exact({**k, "fingerprint": "different"}, kb.scope_signature(k, w.project(k))) is None
        assert kb._exact({**k, "project_id": "D002"}, kb.scope_signature(k, w.project(k))) is None
        print("PASS: changed tests, evidence, fingerprint and project refuse reuse", flush=True)

        assert w.investigate(k, "LOCAL_ONLY")["mode"] == "KNOWLEDGE_REUSE"
        assert review(k, "REJECT")["status"] == "REJECTED"
        assert kb.metrics()["active"] == 0
        m = fresh("D001")
        refuses(m)
        print("PASS: rejected reuse revoked prior knowledge", flush=True)

        d = next(x for x in w.current()["incidents"] if x["project_id"] == "D005")
        assert w.investigate(d, "LOCAL_ONLY")["mode"] == "LOCAL_DIAGNOSTICS"
        assert review(d,"ACCEPT_DIAGNOSIS")["status"] == "DIAGNOSIS_ACCEPTED"
        assert kb.metrics()["diagnoses"] == 1
        assert kb.search("D005")[0][0]["status"] == "DIAGNOSIS_ACCEPTED"
        assert kb._exact(d, kb.scope_signature(d, w.project(d))) is None
        assert {p.name: file_hash(p) for p in source.glob("*.py")} == hashes
        assert kb.metrics() == {"learned":2,"active":1,"diagnoses":1,"reused":2,"revalidated":1}
        print("PASS: diagnosis-only history is advisory", flush=True)
        print("Knowledge integration: 6/6 checks passed. Synthetic no-network test.", flush=True)

def main():
    # Copy only source, not existing user logs, databases, configs, or reports.
    with tempfile.TemporaryDirectory(prefix="watchbug_knowledge_") as tmp:
        target = Path(tmp)
        for p in BASE.glob("*.py"):
            shutil.copy2(p, target / p.name)
        for name in ("CaseCatalog.json", "ReferenceAnswers.json"):
            shutil.copy2(BASE / name, target / name)
        shutil.copytree(BASE / "AI_RCA_Demo_Projects", target / "AI_RCA_Demo_Projects",
                        ignore=shutil.ignore_patterns("Logs", "Fixtures", "__pycache__", "*.pyc"))
        subprocess.run([sys.executable, str(target / Path(__file__).name), "--worker"],
                       cwd=target, check=True, timeout=240)

if __name__ == "__main__":
    if "--worker" in sys.argv:
        worker()
    else:
        main()
