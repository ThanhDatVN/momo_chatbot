"""Append-only revision chains with bounded reconstruction from periodic checkpoints."""
from copy import deepcopy
from datetime import datetime, timezone
import json

from app.sales.workflow import digest

CHECKPOINT_INTERVAL = 25


class HistoryError(Exception):
    pass


def initialize_history(db):
    db.executescript('''
        CREATE TABLE IF NOT EXISTS revision_history(
            namespace TEXT NOT NULL, workspace_id TEXT NOT NULL, version INTEGER NOT NULL,
            captured_at TEXT NOT NULL, payload_kind TEXT NOT NULL, payload TEXT NOT NULL,
            payload_hash TEXT NOT NULL, document_hash TEXT NOT NULL, previous_hash TEXT,
            entry_hash TEXT NOT NULL, metadata TEXT NOT NULL,
            PRIMARY KEY(namespace,workspace_id,version));
        CREATE TRIGGER IF NOT EXISTS revision_history_no_update BEFORE UPDATE ON revision_history
            BEGIN SELECT RAISE(ABORT,'immutable_revision_history'); END;
        CREATE TRIGGER IF NOT EXISTS revision_history_no_delete BEFORE DELETE ON revision_history
            BEGIN SELECT RAISE(ABORT,'immutable_revision_history'); END;
    ''')


def changes(before, after, path=()):
    if type(before) is not type(after):
        return [{'op':'set','path':list(path),'value':deepcopy(after)}]
    if not isinstance(before,(dict,list)) and before == after:
        return []
    if isinstance(before, dict):
        result=[{'op':'remove','path':[*path,key]} for key in sorted(before.keys()-after.keys())]
        for key in sorted(after):
            if key not in before: result.append({'op':'set','path':[*path,key],'value':deepcopy(after[key])})
            else: result.extend(changes(before[key],after[key],(*path,key)))
        return result
    if isinstance(before,list):
        result=[]
        for index in range(min(len(before),len(after))):
            result.extend(changes(before[index],after[index],(*path,index)))
        if len(after)>len(before):result.append({'op':'append','path':list(path),'value':deepcopy(after[len(before):])})
        elif len(after)<len(before):result.append({'op':'truncate','path':list(path),'length':len(after)})
        return result
    return [{'op':'set','path':list(path),'value':deepcopy(after)}]


def apply_changes(document, operations):
    result=deepcopy(document)
    try:
        for operation in operations:
            path=operation['path'];op=operation['op']
            if not isinstance(path,list) or any(type(p) not in (int,str) for p in path):raise ValueError
            if not path and op=='set':result=deepcopy(operation['value']);continue
            target=result
            route=path if op in {'append','truncate'} else path[:-1]
            for part in route:
                if isinstance(target,list) and (type(part) is not int or not 0<=part<len(target)):raise ValueError
                if isinstance(target,dict) and type(part) is not str:raise ValueError
                target=target[part]
            if op=='set':
                key=path[-1]
                if isinstance(target,list) and (type(key) is not int or not 0<=key<len(target)):raise ValueError
                if isinstance(target,dict) and type(key) is not str:raise ValueError
                target[key]=deepcopy(operation['value'])
            elif op=='remove':
                if not isinstance(target,dict):raise ValueError
                del target[path[-1]]
            elif op=='append':
                if not isinstance(target,list) or not isinstance(operation['value'],list):raise ValueError
                target.extend(deepcopy(operation['value']))
            elif op=='truncate':
                length=operation['length']
                if not isinstance(target,list) or type(length) is not int or not 0<=length<=len(target):raise ValueError
                del target[length:]
            else:raise ValueError
        return result
    except (KeyError,IndexError,TypeError,ValueError):raise HistoryError('history_integrity_failed') from None


def entry_value(row):
    return {key:row[key] for key in ('namespace','workspace_id','version','captured_at','payload_kind',
        'payload_hash','document_hash','previous_hash')} | {'metadata':json.loads(row['metadata'])}


def check_entry(row):
    try:
        payload=json.loads(row['payload'])
        if digest(payload)!=row['payload_hash'] or digest(entry_value(row))!=row['entry_hash']:raise ValueError
        if row['payload_kind'] not in {'snapshot','delta'}:raise ValueError
        if row['payload_kind']=='snapshot' and (not isinstance(payload,dict) or payload.get('version')!=row['version']):raise ValueError
        if row['payload_kind']=='delta' and not isinstance(payload,list):raise ValueError
        return payload
    except (ValueError,TypeError,KeyError):raise HistoryError('history_integrity_failed') from None


def _append(db, namespace, wid, document, previous, payload, kind, metadata):
    at=datetime.now(timezone.utc).isoformat();version=document['version']
    values={'namespace':namespace,'workspace_id':wid,'version':version,'captured_at':at,'payload_kind':kind,
        'payload_hash':digest(payload),'document_hash':digest(document),
        'previous_hash':previous['entry_hash'] if previous else None,'metadata':metadata}
    db.execute('INSERT INTO revision_history VALUES(?,?,?,?,?,?,?,?,?,?,?)',
        (namespace,wid,version,at,kind,json.dumps(payload,ensure_ascii=False,allow_nan=False),values['payload_hash'],
         values['document_hash'],values['previous_hash'],digest(values),json.dumps(metadata,ensure_ascii=False)))


def record_revision(db, namespace, wid, before, after):
    """Use the caller's transaction. A receipt replay must not call this function."""
    if namespace=='business' and after.get('kind')!='sales':
        if before and before.get('kind')=='sales':raise HistoryError('history_kind_change_forbidden')
        return
    previous=db.execute('SELECT * FROM revision_history WHERE namespace=? AND workspace_id=? ORDER BY version DESC LIMIT 1',(namespace,wid)).fetchone()
    if previous is None and before is not None:
        _append(db,namespace,wid,before,None,before,'snapshot',{'kind':'baseline_existing_state','actor':None})
        previous=db.execute('SELECT * FROM revision_history WHERE namespace=? AND workspace_id=? ORDER BY version DESC LIMIT 1',(namespace,wid)).fetchone()
    if previous:
        check_entry(previous)
        if before is None or previous['version']!=before['version'] or previous['document_hash']!=digest(before) or after['version']!=before['version']+1:
            raise HistoryError('history_head_conflict')
    elif before is not None or after['version']!=1:
        raise HistoryError('history_head_conflict')
    audit=after.get('audit',[]);last=audit[-1] if audit else {}
    metadata={'kind':last.get('kind') or last.get('action') or 'record_change',
              'actor':last.get('actor'), 'principal_id':last.get('principal_id') or last.get('actor_id'),
              'credential_id':last.get('credential_id')}
    first=db.execute('SELECT MIN(version) FROM revision_history WHERE namespace=? AND workspace_id=?',(namespace,wid)).fetchone()[0]
    checkpoint=previous is None or (after['version']-(first or 1))%CHECKPOINT_INTERVAL==0
    payload=after if checkpoint else changes(before,after)
    _append(db,namespace,wid,after,previous,payload,'snapshot' if checkpoint else 'delta',metadata)


def read_revision(db, namespace, wid, version):
    checkpoint=db.execute("SELECT * FROM revision_history WHERE namespace=? AND workspace_id=? AND version<=? AND payload_kind='snapshot' ORDER BY version DESC LIMIT 1",(namespace,wid,version)).fetchone()
    if checkpoint is None:return None
    document=check_entry(checkpoint)
    if digest(document)!=checkpoint['document_hash']:raise HistoryError('history_integrity_failed')
    previous=checkpoint
    for row in db.execute('SELECT * FROM revision_history WHERE namespace=? AND workspace_id=? AND version>? AND version<=? ORDER BY version',(namespace,wid,checkpoint['version'],version)):
        if row['version']!=previous['version']+1 or row['previous_hash']!=previous['entry_hash']:raise HistoryError('history_integrity_failed')
        payload=check_entry(row)
        document=payload if row['payload_kind']=='snapshot' else apply_changes(document,payload)
        if digest(document)!=row['document_hash']:raise HistoryError('history_integrity_failed')
        previous=row
    return (document,dict(previous)) if previous['version']==version else None


def verify_history(db):
    table=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='revision_history'").fetchone()
    if not table:return {'history_entries':0,'history_chains':0}
    chains=0;entries=0;previous=None;document=None;chain=None
    for row in db.execute('SELECT * FROM revision_history ORDER BY namespace,workspace_id,version'):
        key=(row['namespace'],row['workspace_id'])
        if key!=chain:
            if previous:_verify_head(db,previous,document)
            chain=key;previous=None;document=None;chains+=1
        payload=check_entry(row)
        if previous is None:
            if row['previous_hash'] is not None or row['payload_kind']!='snapshot':raise HistoryError('history_integrity_failed')
        elif row['previous_hash']!=previous['entry_hash'] or row['version']!=previous['version']+1:raise HistoryError('history_integrity_failed')
        document=payload if row['payload_kind']=='snapshot' else apply_changes(document,payload)
        if digest(document)!=row['document_hash'] or document.get('version')!=row['version']:raise HistoryError('history_integrity_failed')
        previous=row;entries+=1
    if previous:_verify_head(db,previous,document)
    return {'history_entries':entries,'history_chains':chains}


def _verify_head(db,row,document):
    if row['namespace']=='business':
        saved=db.execute('SELECT document,version FROM projects WHERE id=?',(row['workspace_id'],)).fetchone()
    elif row['namespace']=='access':
        saved=db.execute('SELECT document,version FROM sales_access WHERE workspace_id=?',(row['workspace_id'],)).fetchone()
    else:raise HistoryError('history_integrity_failed')
    if not saved or saved['version']!=row['version'] or digest(json.loads(saved['document']))!=digest(document):raise HistoryError('history_head_conflict')
