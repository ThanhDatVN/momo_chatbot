"""Read-only reconciliation plan. This module never releases a hold or calls a provider."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from typing import Literal, Annotated

from pydantic import Field
from app.schemas import StrictModel, Timestamp
from app.sales.models import Name
from app.sales.workflow import digest


class BillingEvidence(StrictModel):
    operator: Name
    source_note: Annotated[str,Field(strict=True,min_length=1,max_length=4000)]
    period_end: Timestamp
    billed_microusd: Annotated[int,Field(strict=True,ge=0)]
    includes_all_project_calls: Literal[True]


def read_ledger(source):
    source=Path(source).resolve()
    if not source.is_file():raise ValueError('existing_ledger_required')
    with closing(sqlite3.connect(source.as_uri()+'?mode=ro',uri=True)) as db:
        db.row_factory=sqlite3.Row;db.execute('BEGIN')
        if db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('ledger_integrity_failed')
        rows=[dict(r) for r in db.execute('SELECT * FROM calls ORDER BY id')]
    if any(type(r['charge_microusd']) is not int or r['charge_microusd']<0 for r in rows):raise ValueError('invalid_ledger_charge')
    return rows


def plan_reconciliation(database,canonical_ledger=None,billing_evidence=None):
    database=Path(database).resolve();canonical=Path(canonical_ledger or database).resolve()
    local=read_ledger(database);latest=local if canonical==database else read_ledger(canonical)
    evidence=BillingEvidence.model_validate(billing_evidence) if billing_evidence is not None else None
    holds=[r for r in local if r['provider']=='recovery_hold' and r['status']=='recovery_hold_not_billing']
    merged={};conflicts=0
    for row in local+latest:
        if row['provider']=='recovery_hold':continue
        old=merged.get(row['id'])
        if old:
            if any(old[k]!=row[k] for k in ('provider','model','model_result','prompt_hash')):conflicts+=1
            # A plan never credits an earlier reservation merely because another copy is lower.
            if row['charge_microusd']>old['charge_microusd']:merged[row['id']]=row
        else:merged[row['id']]=row
    recorded=sum(r['charge_microusd'] for r in merged.values())
    unknown=sum(not r['usage_known'] for r in merged.values())
    conservative=max(recorded,evidence.billed_microusd if evidence else 0)
    blockers=[]
    if not holds:blockers.append('no_local_recovery_hold')
    if evidence is None:blockers.append('billing_evidence_required')
    if conflicts:blockers.append('ledger_record_identity_conflict')
    if unknown:blockers.append('unresolved_call_usage')
    if conservative>=5_000_000:blockers.append('global_budget_exhausted')
    return {'format':'model-reconciliation-plan-1','opens_model_access':False,
        'ready_for_operator_review':not blockers,'blockers':blockers,
        'local_ledger_digest':digest(local),'canonical_ledger_digest':digest(latest),
        'same_ledger':canonical==database,'union_call_count':len(merged),'identity_conflicts':conflicts,
        'unknown_usage_count':unknown,'recovery_hold_count':len(holds),
        'recorded_or_reserved_microusd':recorded,'conservative_accounted_microusd':conservative,
        'global_limit_microusd':5_000_000,'remaining_upper_bound_microusd':max(0,5_000_000-conservative),
        'billing_evidence_digest':digest(evidence.model_dump(mode='json')) if evidence else None,
        'identity_basis':'operator_supplied_billing_evidence_not_provider_verified',
        'required_next_steps':['Verify actual provider billing and all usage-unknown calls.',
            'Consolidate the project ledger and verify deployment uses the same canonical ledger.',
            'Keep recovery holds until an explicit reviewed reconciliation operation is implemented and authorized.']}


def main():
    parser=argparse.ArgumentParser(description='Prepare a private read-only model billing review plan; never unlock AI')
    parser.add_argument('--database',type=Path,required=True)
    parser.add_argument('--canonical-ledger',type=Path)
    parser.add_argument('--billing-evidence',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    try:
        evidence=json.loads(args.billing_evidence.read_text(encoding='utf-8')) if args.billing_evidence else None
        result=plan_reconciliation(args.database,args.canonical_ledger,evidence)
        target=args.output.resolve();served=Path(__file__).resolve().parent/'static'
        if target==served or served in target.parents:raise ValueError('private_output_required')
        target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('x',encoding='utf-8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2);stream.write('\n')
        print(json.dumps({'prepared':True,'opens_model_access':False,'ready_for_operator_review':result['ready_for_operator_review'],'blockers':result['blockers']}))
        return 0
    except (ValueError,OSError,sqlite3.Error):
        print(json.dumps({'error':'reconciliation_plan_failed','note':'Use existing private ledger paths, valid evidence and a NEW private output. No ledger or hold was changed.'}));return 1


if __name__=='__main__':raise SystemExit(main())
