"""Generate local config and synthetic data, including fresh paired failure logs."""
import json, os, sys, time, subprocess
from pathlib import Path
from openpyxl import Workbook
BASE=Path(__file__).resolve().parent
CASES=json.loads((BASE/'CaseCatalog.json').read_text())
def write_xlsx(path,sheets):
    wb=Workbook(); wb.remove(wb.active)
    for name,rows in sheets.items():
        ws=wb.create_sheet(name)
        for row in rows: ws.append(row)
    wb.save(path)
def setup():
    projects=[['Project_ID','VM','Project_Name','Enabled']]; paths=[['Project_ID','Type','Path']]
    for c in CASES:
        pid=c['id']; d=BASE/'AI_RCA_Demo_Projects'/c['vm']/c['name']; f=d/'Fixtures'; f.mkdir(exist_ok=True)
        projects.append([pid,c['vm'],c['name'],'TRUE']); paths.extend([[pid,'Source',str(d)],[pid,'Logs',str(d/'Logs')]])
        cfg={'browser_version':'131.0.0.0','driver_version':'130.0.0.0' if pid=='D005' else '131.0.0.0','tcp_available':pid not in ('D006','D013'),'required_files':['discount.xlsx','suspension.xlsx'],'schema_file':'suspension.xlsx','schema':{'net':['customer_code','status']}}
        (f/'diagnostic.json').write_text(json.dumps(cfg,indent=2))
        marker=f/'driver.marker'; marker.unlink(missing_ok=True)
        if pid!='D011': marker.write_text('Synthetic marker only; not a driver executable.')
        write_xlsx(f/'discount.xlsx',{'mobile':[['customer_code','confirmed_payment','required_payment'],['SYNTH-001',None if pid=='D007' else 20,10]],'net':[['customer_code','confirmed_payment','required_payment'],['SYNTH-002',20,10]]})
        suspension=f/'suspension.xlsx'; suspension.unlink(missing_ok=True)
        if pid!='D008':
            write_xlsx(suspension,{'net':[['customer_code'] if pid=='D010' else ['customer_code','status'],['SYNTH-002'] if pid=='D010' else ['SYNTH-002','SUSPENDED']]})
            if pid=='D009': os.utime(suspension,(time.time()-72*3600,)*2)
        result=subprocess.run([sys.executable,str(d/'Main.py')],cwd=d,timeout=15,capture_output=True,text=True)
        if result.returncode!=1: raise RuntimeError(f'{pid}: expected failure exit 1; got {result.returncode}')
        print(pid,'intentional failure generated',flush=True)
    write_xlsx(BASE/'Config.xlsx',{'Projects':projects,'Paths':paths,'Settings':[['Key','Value'],['LogExtensions','.log'],['LookbackDays','365']]})
    print('Configuration regenerated for this installation; existing Output history preserved.')
if __name__=='__main__': setup()
