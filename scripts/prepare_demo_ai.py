"""Generate real local-model previews on fictional kit data, preserving business snapshots."""
import json
import httpx
from scripts.demo_kit import RUNTIME, OUTPUT, DB, dump
from app.storage.sqlite import SQLiteStore


def main():
    manifest=json.loads((RUNTIME/'private-cases.json').read_text(encoding='utf-8'))
    origin=json.loads((RUNTIME/'server.json').read_text(encoding='utf-8'))['origin']
    store=SQLiteStore(DB); results=[]
    with httpx.Client(base_url=origin,trust_env=False,timeout=120) as client:
        assert client.get('/api/sales-ai/status').json()['ready']
        for case_id in ('ai_natural','policy_conditional','policy_future'):
            row=next(r for r in manifest['cases'] if r['id']==case_id)
            wid=row['session']['id'];cid=row['selection']['cid'];headers={'Authorization':'Bearer '+row['session']['token']}
            before=store.get(wid)
            path=f'/api/sales/{wid}/ai/assist/{cid}'
            response=client.get(path,headers=headers);result=response.json()
            if result.get('state')!='complete' or result.get('stale'):
                response=client.post(path,headers=headers,json={'expected_version':before['version'],'idempotency_key':'demo_kit_real_'+case_id})
                result=response.json()
            assert response.status_code==200 and result['state']=='complete',(case_id,result)
            assert store.get(wid)==before,'AI preview changed business data'
            results.append({'case_id':case_id,'business_unchanged':True,'result':result})
    dump(OUTPUT/'ai-demo-evidence.json',{'provider':'ollama','model':'qwen3:4b','paid_api_cost':0,'synthetic_only':True,
        'free_summary_quality_pending':True,'eligibility':'not_assessed','cases':results})
    print(json.dumps({'cases':[r['case_id'] for r in results],'real_local':True,'business_unchanged':True}))


if __name__=='__main__':main()
