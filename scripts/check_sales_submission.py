"""Inspect Sales S7 artifacts and run the extracted source on disposable state.

This is a preparation check, never proof of cloud, human review or submission.
"""
from pathlib import Path, PurePosixPath
import argparse, hashlib, json, os, re, subprocess, sys, tempfile, time, zipfile
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/sales-s7'
EVIDENCE=ROOT/'evaluation/results/sales-s7'


def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf-8'))
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def inputs():
    result={p.relative_to(ROOT).as_posix():sha(p) for folder in ('app','tests','data','data_tools','evaluation/sales-s6','evaluation/sales-workflow')
            for p in sorted((ROOT/folder).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}
    result.update({name:sha(ROOT/name) for name in ('requirements.lock','package.json','package-lock.json','scripts/check_sales.py','scripts/check_milestones.py','scripts/local_server.py')})
    return result


def command(python,args,cwd,env,name,timeout=360):
    start=time.monotonic()
    r=subprocess.run([str(python),*args],cwd=cwd,env=env,capture_output=True,text=True,encoding='utf-8',timeout=timeout)
    (EVIDENCE/(name+'.log')).write_text(r.stdout+'\n'+r.stderr,encoding='utf-8')
    if r.returncode:raise RuntimeError(name+' failed; see local evidence log')
    return {'passed':True,'exit_code':r.returncode,'machine_seconds':time.monotonic()-start,'log':name+'.log'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--reuse-acceptance',action='store_true');args=parser.parse_args()
    EVIDENCE.mkdir(parents=True,exist_ok=True)
    manifest=read(OUT/'manifest.json')
    assert manifest['status']=='PREPARED_INCOMPLETE' and not manifest['ready_to_submit'] and not manifest['submitted']
    assert manifest['public_url'] is None and not manifest['video']['present']
    for name,meta in manifest['files'].items():
        assert sha(OUT/name)==meta['sha256'] and (OUT/name).stat().st_size==meta['bytes'],name
    guide=PdfReader(OUT/'huong-dan-sales.pdf');slides=PdfReader(OUT/'slide-sales.pdf')
    assert len(guide.pages)==1 and len(slides.pages)<=10
    assert abs(float(guide.pages[0].mediabox.width)-595.2756)<.1 and abs(float(guide.pages[0].mediabox.height)-841.8898)<.1
    assert 'Trợ lý bán hàng' in guide.pages[0].extract_text()
    assert 'PREPARED_INCOMPLETE' in ''.join(p.extract_text() for p in slides.pages)
    assert all('\ufffd' not in p.extract_text() for p in [*guide.pages,*slides.pages])
    visual=read(EVIDENCE/'pdf-visual-review.json')
    assert visual['passed'] and visual['reviewed_pages']==10
    assert visual['pdf_sha256']=={n:sha(OUT/n) for n in ('huong-dan-sales.pdf','slide-sales.pdf')}
    archive=OUT/'source-sales.zip'
    forbidden={'.runtime','.git','.aws','.agents','.codex','.venv','venv','node_modules','__pycache__'}
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        names=z.namelist();assert len(names)==len(set(names))
        source=json.loads(z.read('SOURCE-MANIFEST.json'))
        assert set(names)=={'SOURCE-MANIFEST.json',*(e['path'] for e in source['files'])}
        secret_fields=[]
        def inspect_fields(value,entry):
            if isinstance(value,dict):
                for key,v in value.items():
                    if re.fullmatch(r'(?:access_)?token|password|secret|api_key|authorization',key,re.I) and isinstance(v,str) and v:
                        secret_fields.append({'file':entry,'field':key})
                    inspect_fields(v,entry)
            elif isinstance(value,list):
                for v in value:inspect_fields(v,entry)
        for e in source['files']:
            name=e['path'];p=PurePosixPath(name);content=z.read(name)
            assert not p.is_absolute() and '..' not in p.parts and '\\' not in name and ':' not in name
            assert not forbidden.intersection(p.parts) and p.suffix.lower() not in {'.db','.sqlite','.sqlite3','.pyc','.pem','.key','.mp4','.pdf'}
            assert not (p.name.startswith('.env') and p.name not in {'.env.sales.example','.env.production.example'})
            assert hashlib.sha256(content).hexdigest()==e['sha256'] and len(content)==e['bytes']
            assert sha(ROOT/e['source_path'])==e['sha256'],'source changed after packaging: '+name
            assert not re.search(rb'sk-(?:proj-)?[A-Za-z0-9_-]{35,}',content),'credential pattern: '+name
            if name.endswith('.json'):inspect_fields(json.loads(content),name)
        assert not secret_fields,secret_fields
    fingerprint=inputs()
    previous=read(EVIDENCE/'acceptance-checkpoint.json') if (EVIDENCE/'acceptance-checkpoint.json').exists() else {}
    reuse=args.reuse_acceptance and previous.get('acceptance',{}).get('passed') and previous.get('acceptance_input_sha256')==fingerprint
    python=ROOT/'.runtime/clean-venv/Scripts/python.exe'
    if not python.is_file():python=Path(sys.executable)
    with tempfile.TemporaryDirectory(prefix='sales-s7-') as tempname:
        temp=Path(tempname);root=temp/'source';root.mkdir()
        with zipfile.ZipFile(archive) as z:z.extractall(root)
        env=os.environ.copy();env.update(PYTHONIOENCODING='utf-8',PROMOTION_DB=str(temp/'bootstrap.sqlite3'),PROMOTION_LEDGER_DB=str(temp/'bootstrap.sqlite3'),PROMOTION_PROVIDER='ollama',NODE_PATH=str(ROOT/'node_modules'))
        env.pop('PROMOTION_OLLAMA_MODEL',None);env.pop('OPENAI_API_KEY',None);env.pop('PROMOTION_OPENAI_MODEL',None)
        dependencies=command(python,['-m','pip','check'],root,env,'dependencies')
        lock_probe="import importlib.metadata as m,json;from pathlib import Path; r={};\nfor line in Path('requirements.lock').read_text().splitlines():\n if '==' in line and not line.startswith('#'):\n  n,v=line.strip().split('==');r[n]={'expected':v,'installed':m.version(n)}\nprint(json.dumps(r));assert all(v['expected']==v['installed'] for v in r.values())"
        locked=command(python,['-c',lock_probe],root,env,'locked-dependencies')
        if reuse:
            acceptance=previous['acceptance'];acceptance['reused_after_input_hash_check']=True
        else:
            run=command(python,['scripts/check_sales.py','--output-dir',str(temp/'acceptance')],root,env,'check-sales')
            base=read(temp/'acceptance/sales-checks.json');assert base['passed']
            write(EVIDENCE/'check-sales.json',base)
            acceptance={'run':run,'test_counts':[s['test_methods'] for s in base['suites']],'dom_http_scenarios':len(base['sales_dom']['scenarios']),'passed':True,'reused_after_input_hash_check':False}
            write(EVIDENCE/'acceptance-checkpoint.json',{'acceptance':acceptance,'acceptance_input_sha256':fingerprint})
        replays=[]
        for i,name in enumerate(('evaluation/results/m6/fixed-before-restart.json','evaluation/results/workspace-v2/fixed-before.json')):
            replays.append(command(python,['scripts/replay_bundle.py',name],root,env,'replay-'+str(i+1),60))
        ops_temp=temp/'ops';ops_temp.mkdir()
        ops_code="from pathlib import Path;import sys;sys.path.insert(0,'scripts');from sales_s6_ops import execute;execute(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]))"
        opsrun=command(python,['-c',ops_code,str(ops_temp),str(archive),str(EVIDENCE)],root,env,'extracted-http-ops',120)
        ops=read(EVIDENCE/'candidate-ops.json');assert ops['passed']
    s6=read(ROOT/'evaluation/results/sales-s6/report.json')
    app_unchanged=all(sha(ROOT/p)==h for p,h in s6['source_sha256'].items() if p.startswith('app/'))
    assert app_unchanged
    protected=read(ROOT/'tmp/s7-protected-before.json')
    unchanged={p:sha(ROOT/p)==h for p,h in protected.items()};assert all(unchanged.values()),[p for p,v in unchanged.items() if not v]
    import httpx
    local={}
    with httpx.Client(trust_env=False,timeout=10) as c:
        for path in ('/ready','/sales-consult'):
            r=c.get('http://127.0.0.1:53599'+path);local[path]={'status':r.status_code}
            if path=='/sales-consult':assert '/assets/sales-consult.js' in r.text
            r.raise_for_status()
    result={'status':'PREPARED_INCOMPLETE','technical_preparation_passed':True,'ready_to_submit':False,'submitted':False,
        'source_zip_sha256':sha(archive),'manifest_sha256':sha(OUT/'manifest.json'),'source_files':len(source['files']),
        'zip_crc_hashes_allowlist_current_source':True,'sensitive_JSON_string_fields_found':0,'credential_pattern_matches':0,
        'pdf_guide_pages':1,'pdf_guide_A4':True,'pdf_slide_pages':len(slides.pages),'pdf_visual_review':'pdf-visual-review.json',
        'dependencies':{'pip_check':dependencies,'locked_versions':locked,'fresh_venv_install_this_S7':False,'environment':'existing clean-venv; packages match requirements.lock','node_dependencies':'existing workspace node_modules via NODE_PATH; excluded from archive; npm ci required on a new machine'},
        'acceptance':acceptance,'acceptance_input_sha256':fingerprint,'replays':replays,'extracted_source_HTTP':opsrun,
        'ops_summary':ops,'protected_files':len(protected),'protected_unchanged':True,'S6_app_hashes_unchanged':app_unchanged,
        'S6_extended_DOM_evidence':{'scenarios':104,'rerun_this_S7':False,'reason':'application and prior evidence unchanged; fresh check_sales and extracted-source HTTP executed'},
        'local_link_read_only':local,'public_url':None,'external_link_verified':False,'demo_account_online_verified':False,
        'browser_product_visual_verified':False,'real_model_verified':False,'real_product_MP4_verified':False,'video_UI_document_consistency':'NOT_VERIFIABLE_WITHOUT_FOOTAGE',
        'container_cloud_verified':False,'human_reviewed_cases':0,'open_gates':manifest['open_gates']}
    write(EVIDENCE/'checks.json',result)
    print(json.dumps({k:result[k] for k in ('status','technical_preparation_passed','source_files','pdf_guide_pages','pdf_slide_pages','protected_files','public_url')},indent=2))


if __name__=='__main__':main()
