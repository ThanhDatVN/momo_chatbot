"""Check all prepared cases against their public APIs and independent fixture labels."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import httpx
from scripts.demo_kit import ROOT, RUNTIME, OUTPUT, DB, dump


def main():
    os.environ['PROMOTION_DB'] = str(DB)
    from app.storage.sqlite import SQLiteStore
    from app.sales.quotes import QuoteService
    from app.operations import backup_database, verify_database
    manifest = json.loads((RUNTIME/'private-cases.json').read_text(encoding='utf-8'))
    meta = json.loads((RUNTIME/'server.json').read_text(encoding='utf-8'))
    labels = {v['scenario_id']:v for v in json.loads((ROOT/'data/sales/scenarios-v1/labels/behavior.json').read_text(encoding='utf-8'))}
    store=SQLiteStore(DB); quotes=QuoteService(store)
    # Seed the two change demonstrations once. Other calls below are read-only business operations.
    for row in manifest['cases']:
        if row['id'] not in ('price_changes','stock_changes') or row['observations'].get('change_prepared'): continue
        wid,token,cid=row['session']['id'],row['session']['token'],row['selection']['cid']
        q=store.get(wid)['workflow']['quotes'][-1]
        quotes.demo_event(wid,cid,q['id'],token,{'expected_version':store.get(wid)['version'],'kind':'price' if row['id']=='price_changes' else 'stock'})
        result=quotes.confirm(wid,cid,q['id'],token,{'expected_version':store.get(wid)['version'],'quote_version':q['version'],
            'idempotency_key':'kit_changed_'+row['id'],'acknowledged_snapshot_hash':q['snapshot_hash']})
        assert result['http_status']==409
        row['observations'].update(change_prepared=True,revalidation_http_status=409,
            quote_status_after_change=result['quote']['status'],payable_after_change=result['quote']['payable_vnd'])
    dump(RUNTIME/'private-cases.json',manifest)
    public=deepcopy(manifest)
    for row in public['cases']:
        row['workspace_id']=row.pop('session')['id'];row['open_path']='/demo/open/'+row['id']
    dump(OUTPUT/'case-matrix.json',public)
    results=[]; independent=0; money_count=0
    with httpx.Client(base_url=meta['origin'],trust_env=False,timeout=20) as client:
        assert client.get('/demo').status_code==200
        for row in manifest['cases']:
            wid=row['session']['id'];cid=row['selection'].get('cid');headers={'Authorization':'Bearer '+row['session']['token']}
            assert client.get('/demo/open/'+row['id']).status_code==200,row['id']
            me=client.get('/api/sales/'+wid+'/access/me',headers=headers)
            assert me.status_code==200,(row['id'],me.text)
            data=client.get('/api/sales/'+wid+'/data',headers=headers)
            assert data.status_code==200,(row['id'],data.text)
            wf=store.get(wid)['workflow']
            if row['page']=='/sales-care':
                r=client.get(f'/api/sales/{wid}/care/{cid}/cases/{row["case_id"]}',headers=headers)
                assert r.status_code==200,(row['id'],r.text)
                assert r.json()['handoff'] and r.json()['tasks']
            elif cid:
                r=client.get(f'/api/sales/{wid}/consult/{cid}',headers=headers)
                assert r.status_code==200,(row['id'],r.text)
            if row['id'] in labels and labels[row['id']]['money_expected'] is not None:
                # Compare the original immutable quote, before any synthetic change event.
                expected=labels[row['id']]['money_expected'];q=wf['quotes'][0]
                keys=('status','subtotal_vnd','shipping_vnd','discount_vnd','other_charges_vnd','payable_vnd')
                assert {k:q[k] for k in keys}=={k:expected[k] for k in keys},row['id']
                money_count+=1
            if row['id'] in labels and labels[row['id']]['assertions']:
                p=next((p for p in reversed(wf['profiles']) if p['conversation_id']==cid),None)
                rec=next((r for r in reversed(wf['recommendations']) if r['conversation_id']==cid),None)
                if p and rec:
                    checks=labels[row['id']]['assertions']
                    for field,value in checks.get('slots',{}).items():assert p['slots'][field]['value']==value,(row['id'],field)
                    if 'state' in checks: assert rec['state']==checks['state'],row['id']
                    if 'question_field' in checks: assert rec['question']['field']==checks['question_field'],row['id']
                    independent+=1
            if row['id'].startswith('role_'):
                assert me.json()['principal']['role']==row['id'][5:]
                if row['id'] in ('role_seller','role_viewer'):
                    forbidden=client.post('/api/sales/'+wid+'/data/commit',headers=headers,json={})
                    assert forbidden.status_code==403,(row['id'],forbidden.text)
            results.append({'id':row['id'],'opened':True,'authenticated':True,'data_read':True,'passed':True})
        assert client.get('/demo/open/unknown').status_code==404
        assert client.get('/demo',headers={'Host':'untrusted.example'}).status_code==403
        # A workspace token cannot read another synthetic workspace.
        a,b=manifest['cases'][:2]
        assert client.get('/api/sales/'+b['session']['id']+'/data',headers={'Authorization':'Bearer '+a['session']['token']}).status_code==404
        status=client.get('/api/sales-ai/status').json()
    backup=RUNTIME/'verified-backup.sqlite3'
    if not backup.exists():backup_database(DB,backup)
    backup_result=verify_database(backup)
    before=json.loads((RUNTIME/'protected-before.json').read_text(encoding='utf-8'))
    changed=[p for p,h in before.items() if not (ROOT/p).is_file() or sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    report={'passed':not changed,'scope':'prepared_synthetic_cases_and_live_http','case_count':len(results),
        'independent_consultations_checked':independent,'independent_quote_totals_checked':money_count,
        'roles_checked':5,'seller_viewer_write_denied':True,'cross_workspace_denied':True,'untrusted_host_denied':True,
        'backup':backup_result,'backup_scope':'pre_native_AI_snapshot', 'live_database':verify_database(DB),
        'model_ready_at_check':status.get('ready'), 'protected_files':len(before),'protected_changed':changed,
        'human_reviewed':0,'f10_implemented':False,'cases':results}
    dump(OUTPUT/'checks.json',report)
    matrix=['# Ma trận ca demo ngày 01/12/2026','', '59 lối mở trên 52 workspace hư cấu. Kết quả dưới đây là quan sát lúc tạo dữ liệu, không là nhãn do người bán thật duyệt.','',
        '| Mã | Nhóm / tình huống | Quan sát đã lưu |','| --- | --- | --- |']
    for row in public['cases']:
        matrix.append('| `'+row['id']+'` | '+row['group']+' / '+row['title']+' | '+json.dumps(row['observations'],ensure_ascii=False).replace('|','/')+' |')
    (OUTPUT/'MA-TRAN-CA.md').write_text('\n'.join(matrix)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='cases'},ensure_ascii=True))
    if changed:raise SystemExit(1)


if __name__=='__main__':main()
