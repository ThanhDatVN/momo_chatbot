"""Targeted UI checks on disposable HTTP stores, preserving user/demo business data."""
import json,os,subprocess,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'scripts'))
from scripts.demo_product_film import RUN
from local_server import local_server


def main():
    out=RUN/'regression';out.mkdir(parents=True,exist_ok=True);results=[]
    with tempfile.TemporaryDirectory() as tmp:
        with local_server(Path(tmp)/'checks.sqlite3') as origin:
            env=os.environ.copy();env.update(PROMOTION_TEST_URL=origin,PROMOTION_UI_ARTIFACT_DIR=str(out),FRESHNESS_TEST_DB=str(Path(tmp)/'checks.sqlite3'),FRESHNESS_PYTHON=sys.executable)
            for name in ('seller_ux','shop_data','workspace_access','consultation','quotes','care','journey'):
                p=subprocess.run(['node',f'tests/{name}_dom.cjs'],cwd=ROOT,env=env,capture_output=True,text=True,encoding='utf-8',timeout=180,creationflags=subprocess.CREATE_NO_WINDOW)
                (out/(name+'.log')).write_text(p.stdout+p.stderr,encoding='utf-8');results.append({'suite':name,'passed':p.returncode==0})
                print(json.dumps(results[-1]),flush=True)
    report={'passed':all(r['passed'] for r in results),'suites':results,'disposable_database':True,'scope':'Existing product DOM/HTTP regression; native visual review is separate'}
    (RUN/'regression-checks.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    if not report['passed']:raise SystemExit(1)


if __name__=='__main__':main()
