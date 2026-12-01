'use strict';
// DOM unit harness only; actual browser actions and video use computer-use.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {JSDOM}=require('jsdom');
const root=path.resolve(__dirname,'..'),runtime=path.join(root,'.runtime/demo-kit-2026-12-01');
const manifest=JSON.parse(fs.readFileSync(path.join(runtime,'private-cases.json'),'utf8'));
const server=JSON.parse(fs.readFileSync(path.join(runtime,'server.json'),'utf8'));
(async()=>{
  const rows=[];
  for(const row of manifest.cases){
    const response=await fetch(server.origin+'/demo/open/'+row.id);assert.equal(response.status,200,row.id);
    const html=await response.text(),script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
    assert(script.includes('location.replace(r.page);'));
    const dom=new JSDOM('<body></body>',{url:server.origin,runScripts:'outside-only'});
    const w=dom.window,ls=w.localStorage;
    ls.setItem('sales.workflow.sessions',JSON.stringify([{id:'unrelated_fixture',token:'unrelated_local_fixture',name:'Preserve'}]));
    ls.setItem('sales.data.draft.unrelated_fixture','unchanged');
    w.eval(script.replace('location.replace(r.page);','window.demoDestination=r.page;'));
    const active=JSON.parse(ls.getItem('sales.workflow.active'));
    assert.equal(active.id,row.session.id);assert.equal(active.token,row.session.token);
    assert.equal(w.demoDestination,row.page);
    assert(JSON.parse(ls.getItem('sales.workflow.sessions')).some(v=>v.id==='unrelated_fixture'));
    assert.equal(ls.getItem('sales.data.draft.unrelated_fixture'),'unchanged');
    assert.deepEqual(JSON.parse(ls.getItem('sales.workflow.context.'+active.id)),row.selection);
    if(row.case_id)assert.equal(JSON.parse(ls.getItem('sales.care.'+active.id+'.'+row.selection.cid+'.selected')),row.case_id);
    if(html.includes('"quote_id":'))assert(JSON.parse(ls.getItem('sales.quote.current.'+active.id+'.'+row.selection.cid)));
    rows.push({id:row.id,passed:true});dom.window.close();
  }
  const matrix=fs.readFileSync(path.join(root,'output/demo-2026-12-01/case-matrix.json'),'utf8');
  for(const row of manifest.cases)assert(!matrix.includes(row.session.token),'Public matrix contains a capability');
  fs.writeFileSync(path.join(root,'output/demo-2026-12-01/bootstrap-checks.json'),JSON.stringify({passed:true,cases:rows.length,preserves_unrelated_sessions_and_drafts:true,public_matrix_has_no_tokens:true,results:rows},null,2)+'\n');
  console.log(JSON.stringify({passed:true,cases:rows.length}));
})().catch(e=>{console.error(e.message);process.exitCode=1;});
