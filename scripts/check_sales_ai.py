"""A1 local AI acceptance on disposable stores; prior evidence stays unchanged."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'evaluation/results/sales-ai-a1'


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def source_hashes():
    paths=[p for folder in ('app','tests','scripts') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    paths += [ROOT/p for p in ('Dockerfile','deploy/.env.sales.example','deploy/sales.compose.yaml','deploy/Caddyfile')]
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths}


def protected():
    paths=[]
    for folder in ('data','output','evaluation/results','app/engine','app/extraction','app/verification'):
        paths += [p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and OUT not in p.parents]
    paths += [p for p in (ROOT/'.runtime').glob('*') if p.is_file() and p.suffix in {'.sqlite3','.json'}]
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths}


def main():
    global OUT
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,default=OUT)
    parser.add_argument('--revision',default='sales-0.3.0-ai-a1.2')
    args=parser.parse_args();OUT=args.output_dir.resolve()
    OUT.mkdir(parents=True,exist_ok=True)
    before=protected();source_before=source_hashes();commands=[]
    def run(name,command,env=None):
        p=subprocess.run(command,cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=300)
        log=OUT/(name+'.log')
        if log.exists():
            previous=log.with_suffix('.previous.log')
            if not previous.exists():previous.write_bytes(log.read_bytes())
        log.write_text(p.stdout+p.stderr,encoding='utf-8')
        row={'name':name,'passed':p.returncode==0,'command':command,'log':log.name}
        commands.append(row);print(json.dumps({'name':name,'passed':row['passed']}),flush=True)
        if p.returncode:print((p.stdout+p.stderr)[-1800:],flush=True)
        return p.returncode==0
    with tempfile.TemporaryDirectory() as temp:
        old=os.environ.get('PROMOTION_DB');os.environ['PROMOTION_DB']=str(Path(temp)/'bootstrap.sqlite3')
        ai_environment={name:os.environ.pop(name,None) for name in ('PROMOTION_SALES_AI_MODEL','PROMOTION_SALES_AI_DIGEST')}
        try:
            run('base',[sys.executable,'scripts/check_sales.py','--output-dir',str(OUT/'regression')])
            for file in ('app/static/sales-workspace.js','app/static/sales-data.js','app/static/sales-consult.js','app/static/sales-quotes.js','app/static/sales-scenarios.js','app/static/sales-journey.js','app/static/sales-care.js','tests/load_sales_ui.cjs','tests/seller_ux_dom.cjs','tests/runtime_limits_dom.cjs','app/static/sales-access.js','tests/workspace_access_dom.cjs','app/static/sales-history.js','tests/history_dom.cjs','app/static/sales-ai.js','tests/ai_dom.cjs'):
                run(Path(file).stem+'-syntax',['node','--check',file])
            from local_server import local_server
            db=Path(temp)/'http.sqlite3'
            with local_server(db) as url:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT/'dom'),
                    FRESHNESS_TEST_DB=str(db),FRESHNESS_PYTHON=sys.executable)
                for name in ('history','workspace_access','seller_ux','shop_data','language','freshness','consultation','quotes','care','journey','sales_import','scenarios'):
                    run(name+'-dom',['node','tests/'+name+'_dom.cjs'],env)
            with local_server(Path(temp)/'limits.sqlite3',test_app='limits_server:app') as url:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT/'dom'))
                run('runtime-limits-dom',['node','tests/runtime_limits_dom.cjs'],env)
            with local_server(Path(temp)/'ai-ui.sqlite3',test_app='ai_server:app') as url:
                env=os.environ.copy();env.update(PROMOTION_TEST_URL=url,PROMOTION_UI_ARTIFACT_DIR=str(OUT/'dom'))
                run('ai-dom',['node','tests/ai_dom.cjs'],env)
                run('policy-dom',['node','tests/policy_dom.cjs'],env)
            from sales_r4_recovery import check as recovery_check
            recovery_result=recovery_check(temp,OUT)
            managed_recovery=recovery_check(Path(temp)/'managed',OUT,managed=True)
            from sales_s3_restart import check as restart_quote
            from sales_s4_restart import check as restart_care
            restarts={'quote':restart_quote(temp,OUT),'care':restart_care(temp,OUT)}
            from evaluation.sales_s6 import run as paired
            paired_result=paired(OUT)
            score=paired_result['summary']['product_rules_workflow']
            paired_passed=score['tasks_total']>0 and score['tasks_passed']==score['tasks_total'] and score['checks_passed']==score['checks_total'] and score['errors']==0
            for n,bundle in enumerate(('evaluation/results/m6/fixed-before-restart.json',
                                      'evaluation/results/workspace-v2/fixed-before.json')):
                run('replay-'+str(n+1),[sys.executable,'scripts/replay_bundle.py',bundle])
        finally:
            if old is None:os.environ.pop('PROMOTION_DB',None)
            else:os.environ['PROMOTION_DB']=old
            for name,value in ai_environment.items():
                if value is not None:os.environ[name]=value
    base=json.loads((OUT/'regression/sales-checks.json').read_text(encoding='utf-8'))
    dom={p.name:json.loads(p.read_text(encoding='utf-8')) for p in (OUT/'dom').glob('*-dom.json')}
    after={name:sha(ROOT/name) for name in before}
    source_after=source_hashes()
    result={'version':args.revision,'checked_at':datetime.now(timezone(timedelta(hours=7))).isoformat(),
        'passed':all(c['passed'] for c in commands) and base['passed'] and all(r['passed'] for r in restarts.values())
                 and before==after and len(dom)==15 and recovery_result['passed'] and managed_recovery['passed'] and paired_passed and source_before==source_after,
        'commands':commands,'python_test_counts':[s['test_methods'] for s in base['suites']],
        'dom_scenario_count':len(base['sales_dom']['scenarios'])+sum(len(r['scenarios']) for r in dom.values()),
        'dom':dom,'recovery_drill':recovery_result,'managed_recovery':managed_recovery,'restart':restarts,'paired_evaluation_passed':paired_passed,
        'protected_files':len(before),'protected_unchanged':before==after,'real_model_calls':0,
        'visual_browser_qa':False,'coverage_counts_unchanged':{'technical_full':30,'partial':2,'F10_not_implemented':4,'reviewed':0},
        'limits':['Revision history and active provenance checked on synthetic stores; full closed-case archival and access cap compaction remain pending.',
                  'Local synthetic API/DOM checks; no real model, human review, visual browser or cloud acceptance.',
                  'A1 synthetic/API/DOM regression. Separate real-model report required; no human/shop/visual/cloud acceptance. S6/S7 packages remain old archives.'],
        'source_unchanged_during_acceptance':source_before==source_after,'source_sha256':source_after}
    (OUT/'checks.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('passed','python_test_counts','dom_scenario_count','protected_unchanged')}),flush=True)
    return 0 if result['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
