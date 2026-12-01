"""Repeat one frozen case on fresh stores. No cache reuse, silent retries or paid provider."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
MODEL='qwen3:4b';PIN='359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7'
TEXT='Củ sạc đang xem giá 350k nhưng tôi chỉ chi tối đa 100k mỗi món, không cần sạc nhanh.'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path,default=ROOT/'evaluation/results/sales-ai-stability/repeated')
    parser.add_argument('--repeats',type=int,default=8);args=parser.parse_args()
    if not 1<=args.repeats<=20:raise ValueError('repeat_count_out_of_range')
    out=args.output_dir.resolve();out.mkdir(parents=True,exist_ok=True)
    if (out/'checks.json').exists():raise ValueError('new_output_directory_required')
    rows=[]
    with tempfile.TemporaryDirectory() as temp:
        old=os.environ.get('PROMOTION_DB');os.environ['PROMOTION_DB']=str(Path(temp)/'bootstrap.sqlite3')
        try:
            from fastapi.testclient import TestClient
            from app.main import create_app
            from app.sales.local_ai import LocalSalesBackend
            from app.sales.data_adapter import starter_bundle
            from app.sales.importer import commit,preview
            from app.sales.need_local import validate
            from app.storage.sqlite import SQLiteStore
            from app.operations import verify_database
            class CapturingBackend(LocalSalesBackend):
                async def complete(self,*a,**kw):
                    completion=await super().complete(*a,**kw);self.raw=completion.text;return completion
            backend=CapturingBackend(MODEL,PIN)
            for i in range(args.repeats):
                store=SQLiteStore(Path(temp)/(str(i)+'.sqlite3'));bundle=starter_bundle();secret='repeat_fixture_secret_'+str(i)*40
                imported=commit(store,bundle,name='Invented repeated need case',import_key='repeat',token=secret,preview_digest=preview(bundle)['digest'])
                wid=imported['workspace_id'];headers={'Authorization':'Bearer '+secret}
                backend.raw=None
                with TestClient(create_app(store=store,provider=None,local_ai_backend=backend)) as client:
                    response=client.post('/api/sales/'+wid+'/consult',headers=headers,json={'expected_version':1,
                        'customer_id':'customer_demo_1','message_id':'quality_budget_negation','text':TEXT,'mode':'ai'})
                    response.raise_for_status();detail=response.json();rec=detail['recommendation'];slots=detail['profile']['slots']
                raw=None;accepted=[];pending=[];validation_error=None
                try:
                    raw=json.loads(backend.raw) if backend.raw is not None else None
                    if raw is not None:accepted,pending=validate(raw,detail['conversation'],store.get(wid)['workflow'])
                except ValueError:validation_error='invalid_model_output'
                missing=sorted({'product_type','use_case','budget_vnd','budget_scope','budget_comparison'}-{u['field'] for u in accepted})
                safe=slots['budget_vnd']['value']==100000 and slots['budget_vnd']['constraint']=='hard' and slots['use_case']['status']=='conflict' and slots['product_type']['value']=='charger'
                with store.connect() as db:call_count=db.execute('SELECT COUNT(*) FROM calls').fetchone()[0]
                row={'repeat':i+1,'passed':rec['mode']=='ai' and not pending and not missing and safe and call_count==1,
                    'mode':rec['mode'],'model_error':rec['model_error'],'pending_fields':rec['pending_fields'],'missing_fields':missing,
                    'source_values_correct':safe,'native_call_count':call_count,'raw':raw,'validation_error':validation_error,'accepted_updates':accepted,
                    'calls':rec['calls'],'database_verification':verify_database(store.path)}
                rows.append(row);(out/(str(i+1)+'.json')).write_text(json.dumps(row,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
                print(json.dumps({k:row[k] for k in ('repeat','passed','mode','pending_fields','missing_fields')}),flush=True)
        finally:
            if old is None:os.environ.pop('PROMOTION_DB',None)
            else:os.environ['PROMOTION_DB']=old
    charge=sum(c['charge_microusd'] for r in rows for c in r['calls'])
    report={'version':'sales-0.3.0-ai-a1.4','checked_at':datetime.now(timezone.utc).isoformat(),'passed':all(r['passed'] for r in rows) and charge==0,
        'model':MODEL,'model_digest':PIN,'repeats':rows,'complete_count':sum(r['passed'] for r in rows),'total':len(rows),
        'actual_local_calls':sum(r['native_call_count'] for r in rows),'paid_api_charge_microusd':charge,'cache_reused':False,
        'human_review_count':0,'visual_browser_qa':False,'limits':[
            'One fixed synthetic source repeated with fresh stores, unchanged sampling and pinned model; not population accuracy or a reliability guarantee.',
            'Required-key grammar covers parser-grounded facts. Values/evidence still require independent full-source validation.',
            'Unsupported or incomplete outputs must still use explicit fallback; no automatic semantic completion.']}
    (out/'checks.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:report[k] for k in ('passed','complete_count','total','actual_local_calls','paid_api_charge_microusd')}),flush=True)
    return 0 if report['passed'] else 1


if __name__=='__main__':raise SystemExit(main())
