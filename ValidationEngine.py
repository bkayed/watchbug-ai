"""Phase 4 POC: validate reviewed patches against the three synthetic demo projects.
Not a security sandbox. Run only on a disposable offline development environment.
"""
import argparse
import ast
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime

BASE = Path(__file__).resolve().parent
DEMO = {c['id']:(c['name'],c['test']) for c in json.loads((BASE/'CaseCatalog.json').read_text())}
FILES = ('Main.py', 'Processing.py', 'test_processing.py')
# Exact names for the known synthetic fixtures. Never execute Main.py directly.
RUNNER = '''import unittest, json
suite = unittest.defaultTestLoader.discover('.', pattern='test_processing.py')
result = unittest.TextTestRunner(verbosity=2).run(suite)
print('RCA_RESULT=' + json.dumps({'tests': result.testsRun, 'failures': [t.id() for t,_ in result.failures], 'errors': [t.id() for t,_ in result.errors], 'skipped': [t.id() for t,_ in result.skipped], 'unexpected_successes': len(result.unexpectedSuccesses), 'expected_failures': len(result.expectedFailures), 'ok': result.wasSuccessful()}))
'''

def read_json(p):
    return json.loads(p.read_text(encoding='utf-8-sig'))

def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def run_tests(folder):
    # Do not inherit API keys, proxies, or arbitrary application credentials.
    env = {k:v for k,v in os.environ.items() if k.upper() in {'SYSTEMROOT','WINDIR','COMSPEC','PATH','LANG','LC_ALL'}}
    env.update({'TEMP':str(folder),'TMP':str(folder),'TMPDIR':str(folder),'HOME':str(folder),'USERPROFILE':str(folder)})
    result = subprocess.run([sys.executable,'-E','-s','-B','-c',RUNNER], cwd=folder, env=env,
                            capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30)
    records = [line[len('RCA_RESULT='):] for line in result.stdout.splitlines() if line.startswith('RCA_RESULT=')]
    if len(records)!=1 or result.returncode!=0:
        raise ValueError('Test runner did not return a valid result: '+result.stderr[-1000:])
    data=json.loads(records[0]); data['passed']=data['tests']-len(data['failures'])-len(data['errors'])-len(data['skipped'])-data['expected_failures']-data['unexpected_successes']
    data['output']=result.stderr[-10000:]
    return data

def prepare(project, report):
    pid=project['project_id']; name=DEMO[pid][0]
    if DEMO[pid][1] is None:
        raise ValueError('Diagnosis-only synthetic scenario: code patch execution is prohibited')
    if project['project']!=name or report['project']!=name or report['project_id']!=pid:
        raise ValueError('Not an expected synthetic demo project')
    roots=[Path(p['path']).resolve(strict=True) for p in project['paths'] if p['type']=='source' and p['status']=='OK']
    if len(roots)!=1 or roots[0].name!=name or not roots[0].is_relative_to((BASE/'AI_RCA_Demo_Projects').resolve()):
        raise ValueError('POC permits only the original demo directory layout, with one source root')
    root=roots[0]; originals={}
    for name in FILES:
        path=root/name
        if path.is_symlink() or path.resolve(strict=True).parent!=root or path.stat().st_size>128000:
            raise ValueError('Invalid demo source file')
        originals[name]=path.read_bytes().decode('utf-8-sig')
    if report.get('category')!='CODE_BUG' or report.get('status')!='FIX_PROPOSED':
        raise ValueError('No proposed code fix')
    patches=report.get('patches',[])
    if not patches: raise ValueError('Empty patch list')
    updated=dict(originals); seen=set()
    for patch in patches:
        fid=patch['file_id']
        if fid not in ('root1/Main.py','root1/Processing.py') or fid in seen:
            raise ValueError('Unexpected or repeated patch; test edits prohibited')
        seen.add(fid); name=fid.split('/')[1]
        if digest(originals[name])!=patch['original_sha256']:
            raise ValueError('Source changed since investigation; regenerate RCA')
        proposed=patch['proposed_source']
        if proposed==originals[name] or len(proposed.encode())>128000:
            raise ValueError('Invalid replacement')
        ast.parse(proposed,filename=name); updated[name]=proposed
    return root, originals, updated

def validate(project, report, reviewed):
    root, original, patched=prepare(project,report)
    import difflib
    for name in FILES:
        if original[name]!=patched[name]:
            print(''.join(difflib.unified_diff(original[name].splitlines(True), patched[name].splitlines(True),fromfile='original/'+name,tofile='proposed/'+name)))
    if not reviewed:
        return {'status':'REVIEW_REQUIRED'}
    # Separate copies, identical test file. This does NOT confine OS access.
    with tempfile.TemporaryDirectory(prefix='rca_demo_') as tmp:
        before=Path(tmp)/'before'; after=Path(tmp)/'after'
        for directory, sources in ((before,original),(after,patched)):
            directory.mkdir()
            for name,code in sources.items(): (directory/name).write_bytes(code.encode('utf-8'))
        baseline=run_tests(before); candidate=run_tests(after)
        unchanged=all((root/name).read_bytes().decode('utf-8-sig')==text for name,text in original.items())
        expected=DEMO[project['project_id']][1]
        reproduced=any(t.rsplit('.',1)[-1]==expected for t in baseline['errors']+baseline['failures'])
        clean=lambda r: r['tests']==3 and not r['skipped'] and not r['expected_failures'] and not r['unexpected_successes']
        passed=unchanged and reproduced and clean(baseline) and clean(candidate) and candidate['ok'] and candidate['passed']==3
        return {'status':'FIX_VALIDATED' if passed else 'VALIDATION_FAILED','before':baseline,'after':candidate,'originals_unchanged':unchanged,'expected_failure_reproduced':reproduced,'validated_at':datetime.now().isoformat()}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--output',type=Path,default=BASE/'Output'); p.add_argument('--project',action='append',required=True,choices=DEMO)
    p.add_argument('--run-reviewed-demo-code',action='store_true',help='Confirm code reviewed and running in disposable offline environment')
    args=p.parse_args(); projects={v['project_id']:v for v in read_json(args.output/'ProjectInventory.json')['projects']}
    reports=args.output/'RCA_Reports'; dest=args.output/'Validation'; dest.mkdir(parents=True,exist_ok=True)
    if not args.run_reviewed_demo_code: print('REVIEW ONLY: no code executed. Review all changes before running.')
    total=failed=0
    for path in sorted(reports.glob('*.json')):
        report=read_json(path); pid=report.get('project_id'); iid=report.get('incident_id','')
        if pid not in args.project: continue
        if not re.fullmatch('[a-f0-9]{24}',iid) or path.stem!=iid: continue
        total+=1
        try:
            result=validate(projects[pid],report,args.run_reviewed_demo_code)
        except (OSError,ValueError,KeyError,SyntaxError,subprocess.SubprocessError) as e:
            result={'status':'VALIDATION_FAILED','reason':str(e)}
        if result['status']=='VALIDATION_FAILED': failed+=1
        print(f"{pid} | {result['status']}")
        if 'before' in result: print(f"  Before: {result['before']['passed']}/{result['before']['tests']} | After: {result['after']['passed']}/{result['after']['tests']}")
        if 'reason' in result: print('  '+result['reason'])
        if args.run_reviewed_demo_code:
            target=dest/(iid+'.json'); target.write_text(json.dumps({'incident_id':iid,'project_id':pid,**result},indent=2),encoding='utf-8')
    if not total: p.error('No matching RCA reports found')
    print('Validation reports:',dest)
    return int(bool(failed))

if __name__=='__main__': raise SystemExit(main())
