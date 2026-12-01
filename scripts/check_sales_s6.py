"""S6 reproducible local evaluation; each external release gate stays explicit."""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,json,os,re,shutil,sqlite3,subprocess,sys,tempfile,time,unittest
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
OUT=ROOT/'evaluation/results/sales-s6'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(name,data):
    p=OUT/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


class MeasuredResult(unittest.TextTestResult):
    def startTest(self,test):super().startTest(test);self.started=time.perf_counter_ns()
    def record(self,test,status):self.observations.append({'test':test.id(),'status':status,'machine_ms':(time.perf_counter_ns()-self.started)/1000000})
    def addSuccess(self,test):super().addSuccess(test);self.record(test,'passed')
    def addFailure(self,test,err):super().addFailure(test,err);self.record(test,'failed')
    def addError(self,test,err):super().addError(test,err);self.record(test,'error')
    def addSkip(self,test,reason):super().addSkip(test,reason);self.record(test,'skipped')
    def __init__(self,*args,**kwargs):super().__init__(*args,**kwargs);self.observations=[]


def suites(reuse=False):
    import io
    all_results=[]
    for folder in ('tests','data_tools'):
        saved=OUT/(folder+'-tests.json')
        if reuse and saved.exists():
            result=json.loads(saved.read_text(encoding='utf-8'))
            if result['passed']:all_results.append(result);continue
        suite=unittest.TestLoader().discover(str(ROOT/folder),top_level_dir=str(ROOT) if (ROOT/folder/'__init__.py').exists() else str(ROOT/folder))
        log=io.StringIO();r=unittest.TextTestRunner(stream=log,verbosity=2,resultclass=MeasuredResult).run(suite)
        result={'folder':folder,'passed':r.wasSuccessful(),'tests_run':r.testsRun,'observations':r.observations,'log':log.getvalue()};all_results.append(result)
        write(folder+'-tests.json',result);print(json.dumps({'suite':folder,'passed':r.wasSuccessful(),'count':r.testsRun}),flush=True)
    return all_results


def coverage(results):
    c=json.loads((ROOT/'evaluation/sales-workflow/coverage.json').read_text(encoding='utf-8'))
    tested={r['test']:r for suite in results for r in suite['observations']}
    rows=[]
    for case in c['cases']:
        ids=[]
        for ref in case['supporting_evidence']:
            match=re.fullmatch(r'tests/(\w+)\.py:(\w+\.test_\w+)',ref)
            if match:ids.append('tests.'+match[1]+'.'+match[2])
        deferred=case['id'] in {'SF31','SF32','SF33','SF34'}
        observations=[tested.get(t,{'test':t,'status':'missing'}) for t in sorted(set(ids))]
        passed=bool(observations) and all(t['status']=='passed' for t in observations)
        rows.append({'id':case['id'],'priority':case['priority'],'declared_status':case['status'],
            'execution':'NOT_IMPLEMENTED' if deferred else 'CHECKS_PASSED_WITH_SCOPE_GAP' if passed and case['status']=='PARTIAL' else 'CHECKS_PASSED' if passed else 'FAILED_OR_MISSING_EVIDENCE',
            'tests':observations,'scope_gap':case.get('missing_data_or_evidence',[]),
            'reason':'P1 F10 extraction/time-window/confirmation not implemented; manual S4 tasks are separate and do not satisfy this designed case.' if deferred else None,
            'review_status':case['review_status'],'reviewer':case['reviewer']})
    result={'designed':36,'implemented_scope':32,'full_technical':sum(r['execution']=='CHECKS_PASSED' for r in rows),
        'partial':sum(r['execution']=='CHECKS_PASSED_WITH_SCOPE_GAP' for r in rows),'not_implemented':4,
        'reviewed_passed':0,'rows':rows,'passed':len(rows)==36 and all(r['execution']!='FAILED_OR_MISSING_EVIDENCE' for r in rows)}
    write('coverage-execution.json',result);return result


def probe(temp):
    from app.extraction.providers import probe_availability
    import asyncio
    result=asyncio.run(probe_availability())
    result.update(env_present={k:bool(os.getenv(k)) for k in ('OPENAI_API_KEY','PROMOTION_OPENAI_MODEL','PROMOTION_INPUT_USD_PER_MILLION','PROMOTION_OUTPUT_USD_PER_MILLION','AWS_PROFILE','AWS_ACCESS_KEY_ID','GOOGLE_APPLICATION_CREDENTIALS','PROMOTION_PUBLIC_URL')},
        installed_cli={k:bool(shutil.which(k)) for k in ('docker','aws','az','gcloud','railway','flyctl','modal','ssh')},
        production_env_file_present=(ROOT/'deploy/.env.production').exists(),host_account_confirmed=False,public_url=None,
        render_plugin='available but not installed/connected at discovery; no host account accessed')
    canonical=ROOT/'.runtime/promotion.sqlite3'
    if canonical.exists():
        with sqlite3.connect(canonical.resolve().as_uri()+'?mode=ro',uri=True) as c:
            spent,count=c.execute('SELECT COALESCE(SUM(charge_microusd),0),COUNT(*) FROM calls').fetchone()
            result['canonical_ledger_read_only']={'charged_or_reserved_microusd':spent,'calls':count,'cap_microusd':5000000}
    if shutil.which('docker'):
        cfg=Path(temp)/'docker-config';cfg.mkdir()
        p=subprocess.run(['docker','--config',str(cfg),'version','--format','{{json .Server.Version}}'],capture_output=True,text=True,timeout=15)
        result['docker_daemon_available']=p.returncode==0
        result['docker_daemon_error']='engine pipe missing/unavailable' if p.returncode else None
    write('environment.json',result);return result


def main():
    sys.stdout.reconfigure(encoding='utf-8');OUT.mkdir(parents=True,exist_ok=True)
    parser=argparse.ArgumentParser();parser.add_argument('--reuse-tests',action='store_true');parser.add_argument('--reuse-dom',action='store_true');args=parser.parse_args()
    from prepare_sales_s6 import prepare
    plan=prepare()
    prior=OUT/'report.json'
    if (args.reuse_tests or args.reuse_dom) and prior.exists():
        previous_sources=json.loads(prior.read_text(encoding='utf-8'))['source_sha256']
        for name,h in previous_sources.items():
            relevant=(args.reuse_tests and name.endswith('.py') and name.startswith(('app/','tests/','evaluation/'))) or (args.reuse_dom and name.startswith(('app/','tests/')) and name.endswith(('.js','.cjs','.css','.html')))
            if relevant and (not (ROOT/name).is_file() or sha(ROOT/name)!=h):raise ValueError('cannot_reuse_evidence_after_source_change:'+name)
    protected_path=ROOT/'tmp/s6-protected-before.json'
    if protected_path.exists():protected=json.loads(protected_path.read_text(encoding='utf-8'))
    else:
        paths=[p for p in (ROOT/'.runtime').glob('*') if p.is_file() and not p.name.startswith('sales-s6') and (p.suffix in {'.json','.sqlite3'} or p.name.endswith(('-wal','-shm')))]
        paths += [p for f in ('app/engine','app/verification','app/extraction','data/sales','data/review','evaluation/results/sales-workflow') for p in (ROOT/f).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
        paths += [ROOT/'app/schemas.py',ROOT/'evaluation/sales-workflow/review-packet.json']
        protected={p.relative_to(ROOT).as_posix():sha(p) for p in paths if p.exists()}
    with tempfile.TemporaryDirectory() as temp:
        previous={k:os.environ.get(k) for k in ('PROMOTION_DB','PROMOTION_PROVIDER','PROMOTION_OLLAMA_MODEL')}
        env_probe=probe(temp)
        os.environ.update(PROMOTION_DB=str(Path(temp)/'bootstrap.sqlite3'),PROMOTION_PROVIDER='ollama');os.environ.pop('PROMOTION_OLLAMA_MODEL',None)
        try:
            results=suites(args.reuse_tests);cov=coverage(results)
            from evaluation.sales_s6 import run
            paired=run(OUT)
            from evaluation.sales_s6_model import configured
            model,_,_=configured()
            model.update(prompt_contract='sales-need-0.2',prompt_source_sha256=sha(ROOT/'app/sales/need_proposal.py'),real_model_calls=0,token_count=None,cost_microusd=0,latency_ms=None)
            write('model-gate.json',model)
            from sales_s6_release import build
            candidate=build(ROOT/'output/sales-s6-candidate')
            from sales_s6_ops import execute
            ops=execute(temp,ROOT/candidate['archive'],OUT)
            stage=Path(temp)/'candidate';shutil.copyfile(stage/'deploy/.env.sales.example',stage/'deploy/.env.sales')
            cp=subprocess.run(['docker','compose','--env-file',str(stage/'deploy/.env.sales'),'-f',str(stage/'deploy/sales.compose.yaml'),'config','--quiet'],capture_output=True,text=True,timeout=20)
            compose={'passed':cp.returncode==0,'command':'docker compose --env-file <temporary fake env> -f <candidate>/deploy/sales.compose.yaml config --quiet','stderr':cp.stderr,'container_built':False}
            write('compose-config.json',compose)
            from local_server import local_server
            commands=json.loads((OUT/'dom-commands.json').read_text(encoding='utf-8')) if args.reuse_dom else []
            if args.reuse_dom and not all(c['passed'] for c in commands):raise ValueError('cannot_reuse_failed_DOM_evidence')
            if not args.reuse_dom:
              with local_server() as url:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT/'dom'))
                for name in ('sales','sales_import','consultation','quotes','care','scenarios','journey'):
                    p=subprocess.run(['node','tests/'+name+'_dom.cjs'],env=env,cwd=ROOT,capture_output=True,text=True,encoding='utf-8',timeout=90)
                    commands.append({'command':'node tests/'+name+'_dom.cjs','passed':p.returncode==0,'stdout':p.stdout,'stderr':p.stderr})
                    print(json.dumps({'dom':name,'passed':p.returncode==0}),flush=True)
            write('dom-commands.json',commands)
        finally:
            for k,v in previous.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v
    unchanged=all((ROOT/p).is_file() and sha(ROOT/p)==h for p,h in protected.items())
    psummary=paired['summary']['product_rules_workflow']
    passed=all(r['passed'] for r in results) and cov['passed'] and psummary['tasks_passed']==psummary['tasks_total'] and ops['passed'] and compose['passed'] and all(c['passed'] for c in commands) and unchanged
    report={'milestone':'6/S6','status':'LOCAL_EVALUATION_DONE_EXTERNAL_GATES_PENDING' if passed else 'LOCAL_CHECKS_FAILED',
        'checked_at':datetime.now(timezone.utc).isoformat(),'technical_local_passed':passed,'suites':[{k:r[k] for k in ('folder','tests_run','passed')} for r in results],
        'coverage':{k:v for k,v in cov.items() if k!='rows'},'new_synthetic_evaluation':paired['summary'],'shared_baseline_checks':paired['shared_pre_event_constraint_and_money_checks'],
        'gates':{'technical_local':passed,'independent_review':False,'real_model':False,'browser_visual':False,'external_user':False,'container_runtime':False,'online':False},
        'environment':env_probe,'model':model,'candidate':candidate,'ops':ops,'protected_files':len(protected),'protected_unchanged':unchanged,
        'human_metrics':plan['human_metrics'],'public_url':None,'actual_api_charge_microusd':0,
        'observed_and_fixed':['Runnable Docker candidate previously omitted Sales runtime input files; now includes an allowlist only',
            'Canonical Sales ledger path in a read-only container now points to the persistent /state volume',
            'Three initial new evaluation packets had missing source closure in the evaluator adapter; fixed adapter only, expected/input hashes unchanged. Initial evidence retained.',
            'Baseline packets with zero applicable checks excluded from its denominator; only equal pre-event checks are compared'],
        'source_sha256':{p.relative_to(ROOT).as_posix():sha(p) for f in ('app','tests','evaluation','scripts','deploy') for p in (ROOT/f).rglob('*') if p.is_file() and '__pycache__' not in p.parts and 'results' not in p.parts and not (p.name.startswith('.env') and not p.name.endswith('.example'))}}
    write('report.json',report)
    print(json.dumps({'technical_local_passed':passed,'suites':report['suites'],'coverage':report['coverage'],'gates':report['gates'],'protected_unchanged':unchanged},indent=2))
    return 0 if passed else 1


if __name__=='__main__':raise SystemExit(main())
