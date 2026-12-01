"""Offline owner recovery for a NEW restored database. Never print generated secrets."""
import argparse
import json
from pathlib import Path
import secrets
import hashlib
import uuid
import os

from app.access_control import AccessService, AccessError, access_document, utcnow


def lock_restored_access(store):
    service = AccessService(store)
    count = 0
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        for wid, raw in db.execute('SELECT workspace_id,document FROM sales_access').fetchall():
            old = json.loads(raw); doc = json.loads(raw)
            doc['recovery_locked'] = True
            for key in doc['credentials']:
                if not key['revoked_at']: key['revoked_at'] = utcnow().isoformat()
            service.audit(doc, None, 'lock_access_after_restore')
            service.persist(db, doc, old); count += 1
    return count


def recover_owner(store, wid, name, destination):
    destination = Path(destination).resolve()
    served = Path(__file__).resolve().parent/'static'
    if destination == served or served in destination.parents: raise ValueError('private_token_file_required')
    destination.parent.mkdir(parents=True,exist_ok=True)
    # Create exclusively before DB changes; a failed transaction removes only this new file.
    secret = secrets.token_urlsafe(48)
    descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor,'w',encoding='utf-8') as stream: stream.write(secret+'\n')
    try:
        service = AccessService(store)
        with store.connect() as db:
            db.execute('BEGIN IMMEDIATE');old = access_document(db,wid)
            if old is None or not old['recovery_locked']: raise ValueError('restored_locked_workspace_required')
            if len(old['principals']) >= 100 or len(old['credentials']) >= 500: raise ValueError('access_record_limit')
            doc = json.loads(json.dumps(old))
            person = {'id':'person_'+uuid.uuid4().hex,'name':name,'role':'owner','created_at':utcnow().isoformat()}
            doc['principals'].append(person)
            key = service.credential(doc,person,hashlib.sha256(secret.encode()).hexdigest())
            doc['recovery_locked'] = False
            service.audit(doc,person,'recover_workspace_owner',key['id']);service.persist(db,doc,old)
    except Exception:
        destination.unlink(missing_ok=True)
        raise
    return {'recovered':True,'workspace_id':wid,'credential_id':key['id'],
            'note':'Read the new private token file to join this restored workspace. Previous keys stay revoked; model recovery hold remains.'}


def main():
    parser=argparse.ArgumentParser(description='Recover a workspace owner on an offline restored DB; keep the token file private')
    parser.add_argument('--database',type=Path,required=True);parser.add_argument('--workspace',required=True)
    parser.add_argument('--name',required=True);parser.add_argument('--token-file',type=Path,required=True)
    args=parser.parse_args()
    from app.sales.models import Name
    from pydantic import TypeAdapter
    try:
        name=TypeAdapter(Name).validate_python(args.name)
        if not args.database.is_file():raise ValueError('existing_restored_database_required')
        from app.storage.sqlite import SQLiteStore
        result=recover_owner(SQLiteStore(args.database),args.workspace,name,args.token_file)
        print(json.dumps(result,indent=2));return 0
    except Exception:
        print(json.dumps({'error':'owner_recovery_failed','note':'Use an existing restored/locked workspace and a NEW private token file. Existing files are never overwritten.'}));return 1


if __name__=='__main__':raise SystemExit(main())
