"""Allowlisted runnable candidate; not a submission ZIP or a deployed image."""
from pathlib import Path
import hashlib,json,re,zipfile
ROOT=Path(__file__).resolve().parents[1]


def files():
    result=[p for folder in ('app','examples') for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    result += [ROOT/name for name in ('Dockerfile','.dockerignore','requirements.lock','THIRD_PARTY_NOTICES.md')]
    result += [ROOT/'data/sales'/name for name in ('source-registry.json','reference-facts.json')]
    result += [ROOT/'data/sales/starter-v1/inputs'/name for name in ('shop.json','catalog.json','customers.json','shipping.json','promotions.json','historical-orders.json','conversations.json')]
    result += [ROOT/'data/sales/scenarios-v1/inputs'/name for name in ('catalog.json','customers.json','historical-orders.json','shipping.json','promotions.json','scenarios.json')]
    result += [ROOT/'deploy'/name for name in ('sales.compose.yaml','Caddyfile','.env.sales.example','sales-model-attestation.example.json')]
    return sorted(set(result))


def build(out):
    out.mkdir(parents=True,exist_ok=True);archive=out/'sales-s6-candidate.zip'
    payload={p.relative_to(ROOT).as_posix():p.read_bytes() for p in files()}
    payload['README.md']=b'''# Sales S6 runnable candidate

Prepared locally, not deployed or submitted. Synthetic demo; model/review/browser/public-host gates remain open.
See RUNBOOK.md. On an authorized Linux Docker host, privately copy deploy/.env.sales.example to deploy/.env.sales,
set an owned domain, then run:

    docker compose --env-file deploy/.env.sales -f deploy/sales.compose.yaml config --quiet
    docker compose --env-file deploy/.env.sales -f deploy/sales.compose.yaml up -d --build

Use /sales-consult. Keep the persistent /state volume and one worker. No real API key is included.
Do not reset or split the project-wide $5 ledger. No reservation/payment/outbound sending is connected.
This archive contains only runtime sources and allowlisted synthetic/public inputs; evaluation labels are outside it.
'''
    runbook=(ROOT/'topic/sales-s6-runbook.md').read_text(encoding='utf-8')
    runbook=re.sub(r'\[([^]]+)\]\(([^)]+)\)',lambda m:m[0] if '://' in m[2] else m[1]+' (evidence in repository)',runbook)
    payload['RUNBOOK.md']=runbook.encode('utf-8')
    entries={name:hashlib.sha256(content).hexdigest() for name,content in payload.items()}
    with zipfile.ZipFile(archive,'w',zipfile.ZIP_DEFLATED) as z:
        for name,content in payload.items():z.writestr(name,content)
    result={'kind':'runnable_local_candidate_not_submitted_not_deployed','files':entries,'archive':archive.relative_to(ROOT).as_posix(),
        'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(),'runtime_data_files':sum(name.startswith('data/') for name in entries),
        'excludes':['runtime databases/tokens/ledger','evaluation and expected/labels','tests','real secrets','submission artifacts'],
        'container_built':False,'public_url':None}
    (out/'candidate-manifest.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8');return result


if __name__=='__main__':print(json.dumps(build(ROOT/'output/sales-s6-candidate'),indent=2))
