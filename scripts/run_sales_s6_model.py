"""Explicit paid evaluation entry point; rejects absent attestation/ledger/provider."""
import argparse,asyncio,hashlib,json,sys,tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from evaluation.sales_s6_model import configured
from evaluation.sales_s6 import packet,product,score,validate_split
from app.storage.sqlite import SQLiteStore


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--attestation',type=Path,required=True);args=parser.parse_args()
    out=ROOT/'evaluation/results/sales-s6/model';out.mkdir(parents=True,exist_ok=True)
    gate,backend,ledger=configured(args.attestation)
    if backend is None:
        (out/'gate.json').write_text(json.dumps(gate,indent=2)+'\n',encoding='utf-8');print(json.dumps(gate));return 2
    source=ROOT/'evaluation/sales-s6';plan=json.loads((source/'plan.json').read_text(encoding='utf-8'))
    for name in ('inputs.json','expected.json'):
        if hashlib.sha256((source/name).read_bytes()).hexdigest()!=plan[name+'_sha256']:raise ValueError('frozen_fixture_changed')
    cases=json.loads((source/'inputs.json').read_text(encoding='utf-8'));validate_split(cases)
    pin={'model':backend.fingerprint(),'prompt_contract':'sales-need-0.2','prompt_source_sha256':hashlib.sha256((ROOT/'app/sales/need_proposal.py').read_bytes()).hexdigest(),'plan':plan,'budget_before':ledger.budget()}
    (out/'pin-before-calls.json').write_text(json.dumps(pin,indent=2)+'\n',encoding='utf-8')
    observations=[]
    with tempfile.TemporaryDirectory() as temp:
        store=SQLiteStore(Path(temp)/'model-workspaces.sqlite3')
        for case in cases:
            if case['split']=='reserved_unrun':continue
            answer=asyncio.run(product(packet(case),store,'real_'+case['id'],backend,ledger))
            observations.append({'id':case['id'],'answer':answer})
    expected=json.loads((source/'expected.json').read_text(encoding='utf-8'));indexed={c['id']:c for c in cases}
    for row in observations:row['score']=score(row['answer'],expected[row['id']],packet(indexed[row['id']]))
    calls={c['id']:c for row in observations for c in row['answer']['calls']}
    result={'kind':'actual_provider_on_synthetic_inputs_not_human_or_unseen_holdout','calls':list(calls.values()),'observations':observations,
        'actual_provider_calls':len(calls),'budget_after':ledger.budget(),'budget_before':pin['budget_before'],
        'input_tokens':sum(c['input_tokens'] or 0 for c in calls.values()) if all(c['usage_known'] for c in calls.values()) else None,
        'output_tokens':sum(c['output_tokens'] or 0 for c in calls.values()) if all(c['usage_known'] for c in calls.values()) else None,
        'human_reviews':0,'claim_error_rate':None,'baseline_LLM_ran':False,'review_gate':'pending'}
    (out/'report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');print(json.dumps({'actual_provider_calls':len(calls),'budget_after':result['budget_after']}));return 0


if __name__=='__main__':raise SystemExit(main())
