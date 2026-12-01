"""Scoped, paginated business history. Access documents/hashes are never served here."""
from fastapi import APIRouter, Header, HTTPException, Query
from fastapi.responses import JSONResponse
import json

from app.schemas import Token
from app.revision_history import read_revision


def router(store):
    routes=APIRouter(prefix='/api/sales/{wid}/history',tags=['Sales revision history'])
    def auth(wid,header):
        secret=header[7:] if header and header.startswith('Bearer ') else ''
        if not store.authorized(wid,secret):raise HTTPException(404,detail={'code':'workspace_not_found'})
        current=store.get(wid)
        if not current or current.get('kind')!='sales':raise HTTPException(404,detail={'code':'workspace_not_found'})
        return current

    @routes.get('')
    def index(wid:Token,before_version:int|None=Query(default=None,ge=1),limit:int=Query(default=20,ge=1,le=50),
              authorization:str|None=Header(default=None)):
        current=auth(wid,authorization)
        with store.connect() as db:
            rows=db.execute('SELECT version,captured_at,payload_kind,document_hash,entry_hash,metadata FROM revision_history WHERE namespace=? AND workspace_id=? AND version<? ORDER BY version DESC LIMIT ?',
                ('business',wid,before_version if before_version is not None else current['version']+1,limit+1)).fetchall()
            first=db.execute("SELECT MIN(version) FROM revision_history WHERE namespace='business' AND workspace_id=?",(wid,)).fetchone()[0]
        entries=[dict(row)|{'metadata':json.loads(row['metadata'])} for row in rows[:limit]]
        return JSONResponse({'workspace_id':wid,'current_version':current['version'],'entries':entries,
            'next_before_version':entries[-1]['version'] if len(rows)>limit else None,'first_captured_version':first,
            'note':'Existing state is captured at first write after history support; earlier uncaptured states are not reconstructed.'},headers={'Cache-Control':'no-store'})

    @routes.get('/{version}')
    def get(wid:Token,version:int,authorization:str|None=Header(default=None)):
        auth(wid,authorization)
        with store.connect() as db:found=read_revision(db,'business',wid,version)
        if found is None:raise HTTPException(404,detail={'code':'revision_not_found'})
        document,row=found
        return JSONResponse({'workspace_id':wid,'version':version,'workspace':document,
            'document_hash':row['document_hash'],'entry_hash':row['entry_hash'],'captured_at':row['captured_at'],
            'read_only':True},headers={'Cache-Control':'no-store'})
    return routes
