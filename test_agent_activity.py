"""No-network regression tests. All sample cases here are synthetic."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

import AgentTrace as t
# Allow pure HTML tests without installing Streamlit.
try:
    import streamlit
except ImportError:
    sys.modules["streamlit"]=SimpleNamespace()
import AgentActivity as ui
import Install_Agent_Activity as installer


class Tests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.old=t.OUT;t.OUT=Path(self.temp.name)
        self.i={"incident_id":"demo-123","project_id":"D001"}
    def tearDown(self):
        t.OUT=self.old
        self.temp.cleanup()
    def test_live_success(self):
        class Tools:
            @t.trace_tool
            def call(self,name,args): return {"secret":"DO_NOT_RETAIN"}
        @t.trace_investigation
        def original(i,mode):
            t.trace_model_call(lambda **kwargs:SimpleNamespace(usage=SimpleNamespace(input_tokens=10000,output_tokens=2000)),model="claude-sonnet-5-5",messages=["PRIVATE_PROMPT"])
            Tools().call("read_source_file",{"file_id":"PRIVATE_PATH"})
            return {"status":"FIX_PROPOSED","secret":"PRIVATE_RESULT"}
        seen=[]
        with t.observe(lambda r:seen.append(r["events"][-1]["state"] if r["events"] else r["state"])):
            result=original(self.i,"LIVE_CLAUDE")
        self.assertEqual(result["status"],"FIX_PROPOSED")
        r=t.load_runs()[0]
        self.assertEqual(r["state"],"completed")
        self.assertIn("running",seen)
        self.assertEqual([e["kind"] for e in r["events"]],["stage","model","tool"])
        self.assertAlmostEqual(t.token_summary(r)["cost_usd"],.04)
        raw=json.dumps(r)
        for secret in ("PRIVATE_PROMPT","DO_NOT_RETAIN","PRIVATE_PATH","PRIVATE_RESULT"): self.assertNotIn(secret,raw)
        self.assertIn("Review required",ui.console_html(r))
    def test_failures_no_fake_cost(self):
        class Tools:
            @t.trace_tool
            def call(self,name,args): raise ValueError("SENSITIVE_ERROR")
        @t.trace_investigation
        def original(i,mode):
            try: Tools().call("check_input_files",{})
            except ValueError: pass
            t.trace_model_call(lambda **kw: (_ for _ in ()).throw(RuntimeError("HIDDEN")),model="claude-sonnet-5-5")
        with self.assertRaises(RuntimeError): original(self.i,"LIVE_CLAUDE")
        r=t.load_runs()[0]
        self.assertEqual(r["state"],"failed")
        self.assertIsNone(t.token_summary(r)["cost_usd"])
        self.assertNotIn("SENSITIVE_ERROR",json.dumps(r))
    def test_reference_no_api(self):
        class Tools:
            @t.trace_tool
            def call(self,name,args):return {}
        @t.trace_investigation
        def f(i,mode):
            Tools().call("get_incident",{})
            return {"status":"RCA_COMPLETE"}
        f(self.i,"REFERENCE")
        r=t.load_runs()[0]
        self.assertFalse(t.token_summary(r)["available"])
        self.assertIn("Not applicable",ui.console_html(r))
    def test_read_only_usage_and_legacy(self):
        r=t.run_real(lambda e: {"status":"PRODUCTION_RCA_COMPLETE","secret":e}, {"incident_id":"REAL-abc"}, "PRIVATE_LOG")
        trace=t.load_runs()[0]
        self.assertEqual(trace["kind"],"production")
        self.assertNotIn("PRIVATE_LOG",json.dumps(trace))
        self.assertIn("Read-only RCA complete",ui.console_html(trace))
        legacy=ui._legacy({"Incident":"old","Project":"D002","Status":"FIX_VALIDATED","Mode":"LIVE_CLAUDE"}, {"status":"FIX_PROPOSED","tool_calls":[{"tool":"read_source_file","result":"secret"}]})
        self.assertIsNone(legacy["events"][0]["duration_seconds"])
        self.assertIn("Historical report",ui.console_html(legacy))
        self.assertNotIn("secret",json.dumps(legacy))
    def test_locator_scope(self):
        r=t.run_locator(lambda **k:{"status":"LOCATOR_REPAIRED","tool_calls":[{"tool":"validate_locator","result":{"xpath":"PRIVATE"}}]},apply=True)
        trace=t.load_runs()[0]
        self.assertEqual(trace["kind"],"locator")
        self.assertNotIn("PRIVATE",json.dumps(trace))
        self.assertEqual(trace["events"][-1]["state"],"recorded")
        self.assertIn("Locator repaired (test scope)",ui.console_html(trace))
    def test_cache_unknown_cost(self):
        run=t.Run("hi","D001","LIVE_CLAUDE","investigation")
        with run.span("model","claude_request",model="claude-sonnet-5-5") as event:
            event["usage"]={"input_tokens":10,"output_tokens":20,"cache_creation_input_tokens":5}
        run.finish({"status":"FIX_PROPOSED"})
        self.assertIsNone(t.token_summary(run.data)["cost_usd"])
    def test_html_escaping(self):
        run=t.Run("hi","D001","REFERENCE","investigation")
        run.finish({"status":"FIX_PROPOSED"})
        html=ui.console_html(run.data,{"Project":"<script>bad</script>","Scenario":"&test"})
        self.assertNotIn("<script>bad</script>",html)
        self.assertIn("&lt;script&gt;bad&lt;/script&gt;",html)
    def test_review_exact_signature(self):
        def get_report(i): return {"status":"FIX_PROPOSED","mode":"REFERENCE"}
        def review(i,*a,**kw): return {"status":"FIX_VALIDATED"}
        # Existing Workflow function has get_report in module globals.
        review.__globals__["get_report"]=get_report
        t.trace_review(review)(self.i)
        trace=t.load_runs()[0]
        self.assertEqual(trace["report_signature"],t.report_signature(get_report(self.i)))
        self.assertEqual(trace["result_status"],"FIX_VALIDATED")
    def test_unsupported_install_unchanged(self):
        with self.assertRaises(ValueError): installer.patch_dashboard("print('custom')")


if __name__=="__main__": unittest.main()
