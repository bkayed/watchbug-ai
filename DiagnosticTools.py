"""Scoped read-only diagnostics. Demo snapshots are not production observations."""
import json, socket, time, hashlib
from pathlib import Path
from datetime import datetime, timezone
from openpyxl import load_workbook
BASE=Path(__file__).resolve().parent
CAT={c['id']:c for c in json.loads((BASE/'CaseCatalog.json').read_text())}
DESCRIPTIONS={
 'check_driver_version':'Compare captured browser and driver versions for the affected fixture VM; snapshot is simulated.',
 'check_driver_path':'Check existence of the configured synthetic driver marker (not an executable).',
 'check_connectivity':'Perform a real TCP probe against an isolated loopback test socket, not the real DemoPortal endpoint.',
 'check_input_files':'Check presence of mandatory synthetic input files without returning row data.',
 'validate_excel_schema':'Inspect required sheet and headers of configured fixture workbook; no customer rows returned.',
 'check_file_freshness':'Compare configured fixture report timestamps with maximum age.',
 'read_business_requirements':'Read the scoped draft fixture requirement and acceptance criterion; not a signed production BRD.',
 'get_previous_resolution':'Retrieve up to three prior validated resolutions for the same project and fingerprint, with provenance.'}

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def file_hash(p): return hashlib.sha256(p.read_bytes()).hexdigest()
class Diagnostics:
    def __init__(self,incident,project):
        self.incident=incident; self.case=CAT[incident['project_id']]; self.pid=self.case['id']
        self.root=(BASE/'AI_RCA_Demo_Projects'/self.case['vm']/self.case['name']).resolve()
        paths=[Path(p['path']).resolve() for p in project['paths'] if p['type']=='source' and p['status']=='OK']
        if paths!=[self.root]: raise ValueError('Diagnostic access limited to packaged synthetic project')
        self.folder=self.root/'Fixtures'; self.config=read(self.folder/'diagnostic.json')
    def path(self,name):
        p=(self.folder/name).resolve()
        if not p.is_relative_to(self.folder.resolve()): raise ValueError('Outside fixture root')
        return p
    def call(self,name):
        stamp=datetime.now(timezone.utc).isoformat()
        c=self.config; origin='LOCAL_FIXTURE_MEASUREMENT'
        if name=='check_driver_version':
            origin='SIMULATED_VM_SNAPSHOT'; a=c['browser_version']; b=c['driver_version']; value={'browser_version':a,'driver_version':b,'major_match':a.split('.')[0]==b.split('.')[0],'snapshot_vm':self.case['vm']}
        elif name=='check_driver_path':
            value={'configured_marker':'driver.marker','exists':self.path('driver.marker').is_file(),'executable_checked':False}
        elif name=='check_connectivity':
            # Reserve a random loopback port, listen only for the healthy fixture.
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as srv:
                srv.bind(('127.0.0.1',0)); port=srv.getsockname()[1]
                if c['tcp_available']: srv.listen(1)
                start=time.monotonic()
                try:
                    with socket.create_connection(('127.0.0.1',port),timeout=1): pass
                    ok=True; error=None
                except OSError as exc: ok=False; error=type(exc).__name__
                value={'endpoint':'127.0.0.1 (ephemeral demo socket)','reachable':ok,'error':error,'elapsed_ms':round((time.monotonic()-start)*1000,2),'real_amom_checked':False}
        elif name=='check_input_files':
            value={'files':[{'name':n,'exists':self.path(n).is_file()} for n in c['required_files']]}
        elif name=='validate_excel_schema':
            p=self.path(c['schema_file'])
            if not p.is_file(): value={'file':p.name,'status':'MISSING'}
            else:
                wb=load_workbook(p,read_only=True,data_only=True)
                try:
                    missing=[]; observed={}
                    for sheet,headers in c['schema'].items():
                        if sheet not in wb.sheetnames: missing.append({'sheet':sheet,'missing_sheet':True}); continue
                        cols=[str(x) for x in next(wb[sheet].iter_rows(min_row=1,max_row=1,values_only=True),()) if x is not None]
                        observed[sheet]=cols; absent=sorted(set(headers)-set(cols))
                        if absent: missing.append({'sheet':sheet,'missing_columns':absent})
                    value={'file':p.name,'headers':observed,'issues':missing,'status':'FAIL' if missing else 'PASS'}
                finally: wb.close()
        elif name=='check_file_freshness':
            rows=[]
            for n in c['required_files']:
                p=self.path(n); hours=round((time.time()-p.stat().st_mtime)/3600,2) if p.is_file() else None
                rows.append({'name':n,'age_hours':hours,'max_hours':24,'fresh':hours is not None and 0<=hours<=24})
            value={'files':rows}
        elif name=='read_business_requirements':
            origin='DRAFT_FIXTURE_RULE'; value={k:self.case[k] for k in ('rule_id','rule','criterion','stage')}
        elif name=='get_previous_resolution':
            origin='LOCAL_VALIDATION_HISTORY'; rows=[]; out=BASE/'Output'
            for p in sorted((out/'Validation').glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True):
                try:
                    v=read(p); r=read(out/'RCA_Reports'/p.name)
                    if v.get('status')!='FIX_VALIDATED' or r.get('project_id')!=self.pid or r.get('fingerprint')!=self.incident.get('fingerprint') or r.get('incident_id')==self.incident['incident_id']: continue
                    if v.get('report_hash')!=file_hash(out/'RCA_Reports'/p.name): continue
                    rows.append({k:r.get(k) for k in ('incident_id','mode','root_cause','recommendation','fingerprint') }|{'validated_at':v.get('validated_at'),'source_unchanged':v.get('originals_unchanged')})
                    if len(rows)==3: break
                except (OSError,ValueError,KeyError): continue
            value={'matches':rows,'note':'Historical evidence only; revalidate current source.'}
        else: raise ValueError('Unknown diagnostic')
        return {'tool':name,'project_id':self.pid,'evidence_origin':origin,'measured_at':stamp,'result':value}
