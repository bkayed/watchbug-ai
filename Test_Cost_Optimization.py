"""Non-network tests; benchmark on a fresh disposable copy of the synthetic project."""
from __future__ import annotations
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as N
from unittest.mock import patch
import EvidenceOptimizer as evidence
import TokenManager as tm
from IncidentRouter import _matching_incident,_result,try_local,NeedsClaude

class CoreTests(unittest.TestCase):
    def test_dedup_exact_not_distinct(self):
        a={"message":"failed","traceback":"oops","fault_location":None,"timestamp":"a","log":"one.log"}
        b={**a,"timestamp":"b","log":"two.log"}
        c={**a,"traceback":"different"}
        r=evidence.compact_incident({"events":[a,b,c]})
        self.assertEqual(r["duplicates_removed"],1)
        self.assertEqual(len(r["events"]),2)
        self.assertEqual(r["events"][0]["occurrences"],2)
        self.assertEqual(len(r["events"][0]["log_refs"]),2)
    def test_window_fault_location(self):
        text="".join(f"line_{n}\n" for n in range(1,501))
        r=evidence.source_window(text,{"file":r"C:\\test\\Processing.py","line":300},"root1/Processing.py")
        self.assertTrue(r["partial"]);self.assertIn("line_300\n",r["source"])
        self.assertEqual(len(r["source"].splitlines()),120)
        self.assertIn("line_"+str(r["start_line"]),r["source"])
    def test_invalid_window(self):
        with self.assertRaises(ValueError):evidence.source_window("a\n",{},"root1/x.py",0)
    def test_guard_unseen_patch(self):
        s=N(incident={},call=lambda n,a:{"file_id":"root1/x.py","source":"".join(f"line_{i}\n" for i in range(500))})
        tools=[{"name":"read_source_file"},{"name":"submit_resolution"}]
        opt=evidence.OptimizedTools(s,tools)
        opt.call("read_source_file",{})
        with self.assertRaises(ValueError):opt.call("submit_resolution",{"changes":[{"file_id":"root1/x.py","old_text":"line_400\n","new_text":"other"}]})
    def test_local_requires_log_and_current_evidence(self):
        i={"project_id":"D008","exception_type":"FileNotFoundError","exception_message":"Current Net suspension report missing",
           "fault_location":{"file":"Processing.py","function":"validate_inputs"}}
        self.assertTrue(_matching_incident(i,{"patch":False}))
        self.assertFalse(_matching_incident({**i,"exception_type":"TypeError"},{"patch":False}))
        self.assertFalse(_matching_incident({**i,"exception_types":["FileNotFoundError","TypeError"]},{"patch":False}))
        self.assertIsNone(_result("D008",{"check_input_files":{"result":{"files":[{"name":"suspension.xlsx","exists":True},{"name":"discount.xlsx","exists":True}]}}}))
    def test_preflight_blocks_generation(self):
        client=N(messages=N(count_tokens=lambda **kw:N(input_tokens=5000),create=lambda **kw:self.fail("Generation must not run")))
        with patch.dict(os.environ,{"WATCHBUG_INPUT_BUDGET":"1000"}):
            b=tm.Budget()
            with self.assertRaises(tm.BudgetExceeded):b.create(client,"model","sys",[],[],lambda fn,**kw:fn(**kw))
            self.assertEqual(b.model_requests,0)
    def test_budget_counts_usage(self):
        client=N(messages=N(count_tokens=lambda **kw:N(input_tokens=17),create=lambda **kw:N(usage=N(input_tokens=18,output_tokens=7,cache_read_input_tokens=3,cache_creation_input_tokens=2))))
        b=tm.Budget();b.create(client,"model","sys",[],[],lambda fn,**kw:fn(**kw))
        self.assertEqual((b.input,b.output,b.cache_read,b.cache_write),(18,7,3,2))
    def test_select_scoped_tools_without_mutation(self):
        names=["get_incident","list_source_files","read_source_file","submit_resolution","read_business_requirements","check_driver_path"]
        tools=[{"name":n,"input_schema":{"properties":{}}} for n in names]
        out=evidence.selected_tools(tools,{"tools":[]})
        self.assertNotIn("check_driver_path",[x["name"] for x in out])
        self.assertNotIn("start_line",tools[2]["input_schema"]["properties"])
    def test_payload_reduction(self):
        event={"message":"duplicate","traceback":"traceback detail "*100,"fault_location":None,"log":"a.log","timestamp":"a"}
        old={"events":[event]*20}
        new=evidence.compact_incident(old)
        self.assertLess(evidence.encoded_size(new),evidence.encoded_size(old)/5)

if __name__=="__main__":unittest.main()
