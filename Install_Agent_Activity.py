"""Install a minimal AST-guided additive WatchBug Agent Activity patch."""
from __future__ import annotations
import ast
import shutil
from datetime import datetime
from pathlib import Path

BASE=Path(__file__).resolve().parent
MARK="# WATCHBUG_AGENT_ACTIVITY_V1"


class Edit:
    def __init__(self, text):
        self.text=text
        self.tree=ast.parse(text)
        self.lines=text.splitlines(keepends=True)
        self.edits=[]

    def pos(self, lineno, col):
        return sum(map(len,self.lines[:lineno-1]))+len(self.lines[lineno-1].encode()[:col].decode())

    def span(self,n):
        return self.pos(n.lineno,n.col_offset),self.pos(n.end_lineno,n.end_col_offset)

    def replace(self,n,text):
        a,b=self.span(n);self.edits.append((a,b,text))

    def before(self,n,text):
        i=self.pos(n.lineno,0);self.edits.append((i,i,text))

    def add_import(self,module):
        # Keep the module docstring and any future imports at the top.
        items=self.tree.body
        idx=0
        if items and isinstance(items[0],ast.Expr) and isinstance(items[0].value,ast.Constant) and isinstance(items[0].value.value,str): idx+=1
        while idx<len(items) and isinstance(items[idx],ast.ImportFrom) and items[idx].module=="__future__": idx+=1
        if idx==len(items):
            raise ValueError("No valid import anchor")
        self.before(items[idx],MARK+"\n"+module+"\n")

    def wrap_call(self,n,wrapper,extra=""):
        if not n.args: raise ValueError("Expected positional arguments for "+ast.unparse(n.func))
        fn=ast.get_source_segment(self.text,n.func)
        self.replace(n.func,wrapper)
        a,_=self.span(n.args[0]);self.edits.append((a,a,fn+", "+extra))

    def done(self):
        out=self.text
        for a,b,v in sorted(self.edits,reverse=True):
            out=out[:a]+v+out[b:]
        ast.parse(out); compile(out,"<watchbug-patched>","exec")
        return out


def fn(tree,name):
    matches=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name==name]
    if len(matches)!=1: raise ValueError("Missing unique function: "+name)
    return matches[0]


def attr(n, value):
    return isinstance(n,ast.Call) and ast.unparse(n.func)==value


def patch_agent(source):
    e=Edit(source)
    e.add_import("import AgentTrace as _wb_trace")
    cls=[n for n in e.tree.body if isinstance(n,ast.ClassDef) and n.name=="Investigation"]
    if len(cls)!=1: raise ValueError("Missing Investigation class")
    call=fn(cls[0],"call")
    if [a.arg for a in call.args.args[:3]]!=["self","name","args"]:
        raise ValueError("Unexpected Investigation.call signature")
    e.before(call," "*call.col_offset+"@_wb_trace.trace_tool\n")
    invest=fn(e.tree,"investigate")
    matches=[n for n in ast.walk(invest) if attr(n,"client.messages.create")]
    if len(matches)!=1: raise ValueError("Unexpected Claude model request location")
    n=matches[0]
    # This SDK call uses keyword arguments only in WatchBug.
    a,b=e.span(n.func); suffix=e.text[b:]
    if not suffix.lstrip().startswith("("): raise ValueError("Unexpected SDK call syntax")
    i=b+suffix.index("(")+1
    e.replace(n.func,"_wb_trace.trace_model_call")
    e.edits.append((i,i,"client.messages.create, "))
    return e.done()


def patch_workflow(source):
    e=Edit(source); e.add_import("import AgentTrace as _wb_trace")
    for name,deco in (("investigate","trace_investigation"),("submit_review","trace_review")):
        n=fn(e.tree,name)
        if not n.args.args or n.args.args[0].arg!="i": raise ValueError("Unexpected "+name+" signature")
        if name=="investigate" and [a.arg for a in n.args.args[:2]]!=["i","mode"]: raise ValueError("Unexpected investigate arguments")
        e.before(n,"@_wb_trace."+deco+"\n")
    return e.done()


def patch_real(source):
    e=Edit(source);e.add_import("import AgentTrace as _wb_trace")
    invest=fn(e.tree,"investigate")
    m=[n for n in ast.walk(invest) if attr(n,"client.messages.create")]
    if len(m)!=1: raise ValueError("Unexpected real-log model request location")
    n=m[0];_,b=e.span(n.func); suffix=e.text[b:]
    if not suffix.lstrip().startswith("("): raise ValueError("Unexpected SDK call")
    i=b+suffix.index("(")+1
    e.replace(n.func,"_wb_trace.trace_model_call")
    e.edits.append((i,i,"client.messages.create, "))
    return e.done()


def patch_dashboard(source):
    e=Edit(source);e.add_import("import AgentActivity as _wb_activity_ui")
    radios=[]
    for n in ast.walk(e.tree):
        if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="page" for t in n.targets) and attr(n.value,"st.radio"):
            radios.append(n.value)
    if len(radios)!=1: raise ValueError("Could not locate unique page radio")
    radio=radios[0]
    opts=radio.args[1] if len(radio.args)>1 else next((k.value for k in radio.keywords if k.arg=="options"),None)
    if not isinstance(opts,(ast.List,ast.Tuple)) or not all(isinstance(a,ast.Constant) and isinstance(a.value,str) for a in opts.elts):
        raise ValueError("Page options must be a literal list")
    names=[a.value for a in opts.elts]
    if "Agent Activity" in names: raise ValueError("Activity menu already exists without installation marker")
    names.insert(names.index("Incidents")+1 if "Incidents" in names else len(names),"Agent Activity")
    e.replace(opts,repr(names))
    fmt=next((k.value for k in radio.keywords if k.arg=="format_func"),None)
    if fmt is not None:
        # User's radio may have custom labels: keep every original mapping.
        if not isinstance(fmt,ast.Lambda) or len(fmt.args.args)!=1: raise ValueError("Unsupported navigation format_func")
        variable=fmt.args.args[0].arg
        previous=ast.get_source_segment(source,fmt.body)
        e.replace(fmt.body,"('Agent Activity' if "+variable+" == 'Agent Activity' else ("+previous+"))")
    # Branch after the shared rows are built but before existing page handling.
    anchors=[n for n in e.tree.body if isinstance(n,ast.If) and isinstance(n.test,ast.Compare) and
             isinstance(n.test.left,ast.Name) and n.test.left.id=="page" and any(isinstance(v,ast.Constant) and v.value=="Coverage" for v in n.test.comparators)]
    if len(anchors)!=1: raise ValueError("Cannot locate Coverage route")
    e.before(anchors[0],"""if page == 'Agent Activity':
    _wb_activity_ui.render_page(rows, incidents, w, active_locator_report, real_incidents)
    st.stop()

""")
    # Keep existing approval and error handling. The wrapper only renders metadata and calls the original function.
    counts={"w.investigate":0,"w.submit_review":0,"real.investigate":0}
    wrappers={"w.investigate":"run_investigation","w.submit_review":"run_review","real.investigate":"run_production"}
    for n in ast.walk(e.tree):
        if isinstance(n,ast.Call):
            name=ast.unparse(n.func)
            if name in wrappers:
                e.wrap_call(n,"_wb_activity_ui."+wrappers[name],"item, " if name=="real.investigate" else "")
                counts[name]+=1
            elif name=="run_demo":
                _,b=e.span(n.func);suffix=e.text[b:]
                if not suffix.lstrip().startswith("("): raise ValueError("Unexpected run_demo call")
                opening=b+suffix.index("(")+1
                e.replace(n.func,"_wb_activity_ui.run_locator")
                e.edits.append((opening,opening,"run_demo, "))
    if not all(counts.values()): raise ValueError("Missing dashboard call site: "+repr(counts))
    # Require that expected variables from the saved real-log version are still present.
    assigned={t.id for n in ast.walk(e.tree) if isinstance(n,ast.Assign) for t in n.targets if isinstance(t,ast.Name)}
    expected={"rows","incidents","active_locator_report","real_incidents","item"}
    if not expected <= assigned: raise ValueError("Dashboard differs from saved real-log layout: "+repr(expected-assigned))
    return e.done()


PATCHES={"ClaudeAgent.py":patch_agent,"Workflow.py":patch_workflow,"RealLogAgent.py":patch_real,"Dashboard.py":patch_dashboard}


def main():
    for f in ("AgentTrace.py","AgentActivity.py",*PATCHES):
        if not (BASE/f).is_file(): raise SystemExit("Missing "+f+"; extract next to Dashboard.py.")
    sources={f:(BASE/f).read_text(encoding="utf-8-sig") for f in PATCHES}
    markers=[MARK in s for s in sources.values()]
    if all(markers):
        print("WatchBug Agent Activity is already installed.");return
    if any(markers): raise SystemExit("Partial installation detected; restore the original backup first.")
    try:
        updated={f:PATCHES[f](s) for f,s in sources.items()}
    except (SyntaxError,ValueError,UnicodeError) as exc:
        raise SystemExit("No files changed. "+str(exc))
    backup=BASE/("WatchBug_Activity_Backup_"+datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
    backup.mkdir()
    for f in PATCHES: shutil.copy2(BASE/f,backup/f)
    try:
        for f,s in updated.items():
            p=BASE/f
            temp=p.with_suffix(".activity.tmp")
            temp.write_text(s,encoding="utf8");temp.replace(p)
    except BaseException:
        for f in PATCHES: shutil.copy2(backup/f,BASE/f)
        raise
    print("Installed Agent Activity. Existing overview and workflow retained.")
    print("Backups:",backup)


if __name__=="__main__":
    main()
