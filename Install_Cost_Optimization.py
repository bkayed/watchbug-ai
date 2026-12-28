"""Add Smart mode without replacing the existing WatchBug source files."""
from __future__ import annotations
import ast
import shutil
from datetime import datetime
from pathlib import Path

BASE=Path(__file__).resolve().parent
MARK="# WATCHBUG_COST_OPTIMIZATION_V1"

class Edit:
    def __init__(self,s):
        self.s=s;self.tree=ast.parse(s);self.lines=s.splitlines(keepends=True);self.edits=[]
    def pos(self,line,col):
        return sum(map(len,self.lines[:line-1]))+len(self.lines[line-1].encode()[:col].decode())
    def span(self,n): return self.pos(n.lineno,n.col_offset),self.pos(n.end_lineno,n.end_col_offset)
    def replace(self,n,s): a,b=self.span(n);self.edits.append((a,b,s))
    def before(self,n,s): a=self.pos(n.lineno,0);self.edits.append((a,a,s))
    def after(self,n,s): a=self.pos(n.end_lineno+1,0) if n.end_lineno<len(self.lines) else len(self.s);self.edits.append((a,a,s))
    def inject_import(self,s):
        body=self.tree.body;idx=0
        if body and isinstance(body[0],ast.Expr) and isinstance(body[0].value,ast.Constant) and isinstance(body[0].value.value,str):idx+=1
        while idx<len(body) and isinstance(body[idx],ast.ImportFrom) and body[idx].module=="__future__":idx+=1
        self.before(body[idx],MARK+"\n"+s+"\n")
    def done(self):
        out=self.s
        for a,b,v in sorted(self.edits,reverse=True):out=out[:a]+v+out[b:]
        compile(out,"<watchbug-cost-optimized>","exec");return out

def unique(items,msg):
    l=list(items)
    if len(l)!=1:raise ValueError(msg+f" (found {len(l)})")
    return l[0]

def func(tree,name): return unique((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name),"Missing function "+name)
def assigned(n,name):return isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in n.targets)
def compare(n,name,value):
    return isinstance(n,ast.Compare) and isinstance(n.left,ast.Name) and n.left.id==name and len(n.ops)==1 and isinstance(n.ops[0],ast.Eq) and isinstance(n.comparators[0],ast.Constant) and n.comparators[0].value==value

def patch_workflow(s):
    e=Edit(s);e.inject_import("import SmartAgent as _wb_smart")
    f=func(e.tree,"investigate")
    if [a.arg for a in f.args.args][:6]!=["i","mode","key","model","progress","feedback"]:
        raise ValueError("Unexpected Workflow.investigate signature")
    branch=unique((n for n in f.body if isinstance(n,ast.If) and compare(n.test,"mode","LIVE_CLAUDE")),"Missing existing live investigation branch")
    a,_=e.span(branch)
    if not e.s[a:].startswith("if "):raise ValueError("Unexpected branch syntax")
    indent=" "*branch.col_offset
    e.edits.append((a,a+2,"elif"))
    e.before(branch,indent+"if mode in ('SMART', 'LOCAL_ONLY'):\n"+indent+"    r = _wb_smart.investigate(i,p,mode,key,model,progress=progress,feedback=feedback)\n"+indent+"    mode = r.pop('execution_mode')\n")
    return e.done()

def patch_dashboard(s):
    e=Edit(s);e.inject_import("import CostUI as _wb_cost_ui")
    mode=unique((n for n in ast.walk(e.tree) if assigned(n,"mode") and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=="st.radio"),"Missing investigation mode radio")
    radio=mode.value
    options=radio.args[1] if len(radio.args)>1 else next((k.value for k in radio.keywords if k.arg=="options"),None)
    if not isinstance(options,(ast.List,ast.Tuple)) or [getattr(x,"value",None) for x in options.elts] != ["REFERENCE","LIVE_CLAUDE"]:
        raise ValueError("Unexpected existing investigation modes")
    e.replace(options,"['REFERENCE','LIVE_CLAUDE','SMART','LOCAL_ONLY']")
    label=unique((n for n in e.tree.body if assigned(n,"MODE")),"Missing provenance mapping")
    e.after(label,"MODE.update(_wb_cost_ui.MODES)\n")
    # Only the sidebar credentials/consent gate changes. D017 and real-log gates stay Live Claude only.
    sidebar=unique((n for n in e.tree.body if isinstance(n,ast.With) and any(ast.unparse(x.context_expr)=="st.sidebar" for x in n.items)),"Missing sidebar")
    auth=unique((n for n in sidebar.body if isinstance(n,ast.If) and compare(n.test,"mode","LIVE_CLAUDE")),"Missing sidebar authorization gate")
    if not any(isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="authorized" for t in n.targets) and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=="st.checkbox" for n in ast.walk(auth)):
        raise ValueError("Missing synthetic evidence approval checkbox")
    e.replace(auth.test,"mode in ('LIVE_CLAUDE','SMART')")
    e.after(auth," "*auth.col_offset+"if mode == 'LOCAL_ONLY': st.caption('No Claude requests. Unconfirmed cases require Smart or Live Claude.')\n")
    err=func(e.tree,"error_text")
    e.after(err,"_wb_original_error_text = error_text\ndef error_text(exc):\n    if type(exc).__name__ in ('NeedsClaude','BudgetExceeded'): return str(exc)\n    return _wb_original_error_text(exc)\n")
    # Add report metrics just before ordinary incident workflow (not D017/production).
    anchor=unique((n for n in e.tree.body if isinstance(n,ast.If) and isinstance(n.test,ast.UnaryOp) and isinstance(n.test.op,ast.Not) and isinstance(n.test.operand,ast.Name) and n.test.operand.id=="r"),"Missing standard incident report gate")
    e.before(anchor,"if r: _wb_cost_ui.render_summary(r)\n")
    return e.done()

def patch_activity(s):
    e=Edit(s);e.inject_import("import CostUI as _wb_cost_ui")
    modes=unique((n for n in e.tree.body if assigned(n,"MODES")),"Missing Activity mode mapping")
    e.after(modes,"MODES.update(_wb_cost_ui.MODES)\n")
    f=func(e.tree,"_select_run")
    anchor=unique((n for n in f.body if assigned(n,"reports")),"Missing Activity current report collection")
    e.after(anchor,"    _wb_cost_ui.render_portfolio(reports)\n")
    disp=unique((n for n in f.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=="st.markdown" and n.value.args and isinstance(n.value.args[0],ast.Call) and ast.unparse(n.value.args[0].func)=="console_html"),"Missing Activity console render")
    e.after(disp,"    if exact and run.get('kind') != 'review': _wb_cost_ui.render_summary(reports.get(iid))\n")
    # Accurately report the zero usage of a successfully completed local diagnosis.
    tok=func(e.tree,"_tokens")
    e.before(tok.body[0],"    if trace.get('mode') == 'LOCAL_DIAGNOSTICS' and trace.get('state') == 'completed':\n        return {'available':True,'complete':True,'input_tokens':0,'output_tokens':0,'cache_creation_input_tokens':0,'cache_read_input_tokens':0,'cost_usd':0.0}\n")
    return e.done()

def patch_trace(s):
    e=Edit(s);e.inject_import("# Smart route metadata only")
    cls=unique((n for n in e.tree.body if isinstance(n,ast.ClassDef) and n.name=="Run"),"Missing AgentTrace.Run")
    f=func(cls,"finish")
    # Insert before persisting final state, preserving requested mode if failed.
    anchor=unique((n for n in f.body if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and ast.unparse(n.value.func)=="self.publish"),"Missing trace completion publish")
    e.before(anchor,"        if isinstance(result, dict) and result.get('mode') in ('LOCAL_DIAGNOSTICS','SMART_CLAUDE'):\n            self.data['mode'] = result['mode']\n")
    return e.done()

def main():
    patches={"Workflow.py":patch_workflow,"Dashboard.py":patch_dashboard}
    optional=["AgentActivity.py","AgentTrace.py"]
    if any((BASE/f).exists() for f in optional):
        if not all((BASE/f).is_file() for f in optional):raise SystemExit("Previous Agent Activity add-on is incomplete; restore or install it first.")
        patches.update({"AgentActivity.py":patch_activity,"AgentTrace.py":patch_trace})
    for f in (*patches,"SmartAgent.py","EvidenceOptimizer.py","IncidentRouter.py","TokenManager.py","CostUI.py"):
        if not (BASE/f).is_file():raise SystemExit("Missing "+f+"; extract next to Dashboard.py")
    sources={f:(BASE/f).read_text(encoding="utf-8-sig") for f in patches}
    done=[MARK in s for s in sources.values()]
    if all(done):print("Cost optimization already installed.");return
    # Allow optional Activity add-on installed later, only if main patch is complete.
    if any(done[:2]) and not all(done[:2]):raise SystemExit("Partial main installation; restore backup first.")
    try: updated={f:patches[f](s) for f,s in sources.items() if MARK not in s}
    except (ValueError,SyntaxError,UnicodeError) as e:raise SystemExit("No existing files changed. "+str(e))
    backup=BASE/("WatchBug_Cost_Backup_"+datetime.now().strftime("%Y%m%d_%H%M%S_%f"));backup.mkdir()
    for f in updated:shutil.copy2(BASE/f,backup/f)
    try:
        for f,s in updated.items():
            p=BASE/f;t=p.with_suffix(".cost.tmp");t.write_text(s,encoding="utf-8");t.replace(p)
    except BaseException:
        for f in updated:shutil.copy2(backup/f,BASE/f)
        raise
    print("Installed Smart optimized and Local diagnostics only modes.")
    print("Backups:",backup)

if __name__=="__main__": main()
