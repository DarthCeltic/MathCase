(() => {
  'use strict';
  const DOSSIER_PATH='/ui/prototype/sqrt2-infinite-descent-dossier.json';
  const EXPECTED_DOSSIER_SHA='5abfad63e0de702b23a7d2b05ec97f12c856ec4fbeb318cd2fe69344e91a228a';
  const REVIEW_PREFIX='mathcase-local-sqrt2-infinite-descent-review-v1:';
  const $=id=>document.getElementById(id);
  const hex=bytes=>Array.from(new Uint8Array(bytes)).map(x=>x.toString(16).padStart(2,'0')).join('');
  async function sha256(bytes){return hex(await crypto.subtle.digest('SHA-256',bytes));}
  async function read(path){const r=await fetch(path,{cache:'no-store',credentials:'same-origin'});if(!r.ok)throw new Error('Could not reopen '+path+' (HTTP '+r.status+').');return new Uint8Array(await r.arrayBuffer());}
  function add(parent,tag,text,className){const n=document.createElement(tag);n.textContent=String(text);if(className)n.className=className;parent.appendChild(n);return n;}
  function status(message,state){$('status').textContent=message;$('status').dataset.state=state||'';}
  function refLink(parent,ref,label){const a=document.createElement('a');a.className='link';a.href='/'+ref.path;a.target='_blank';a.rel='noopener';a.textContent=label;parent.appendChild(a);}
  function renderReview(dossier,drafts,sha){
    const host=$('review-rows'),form=$('review');host.replaceChildren();
    const rows=[...dossier.review_questions.map(x=>({key:x.id,label:x.question})),...drafts.drafts.map(x=>({key:'draft_'+x.tier,label:x.tier.replaceAll('_',' ')+' explanation'}))];
    const allowed=new Set(rows.map(x=>x.key));let prior=null;
    try{const value=JSON.parse(localStorage.getItem(REVIEW_PREFIX+sha)||'null');if(value&&value.dossier_sha256===sha&&value.identity_status==='UNVERIFIED_LOCAL_BROWSER_NOTE'&&value.gate_effect==='NONE'&&value.items&&Object.keys(value.items).length===allowed.size&&Object.keys(value.items).every(k=>allowed.has(k)))prior=value;}catch{}
    const controls=[];
    for(const row of rows){
      const wrap=document.createElement('div');wrap.className='review-row';
      const left=document.createElement('label');left.textContent=row.label;
      const select=document.createElement('select');
      for(const pair of [['NOT_REVIEWED','Not reviewed'],['CLEAR','Looks correct'],['NEEDS_REVISION','Needs revision']]){const o=document.createElement('option');o.value=pair[0];o.textContent=pair[1];select.appendChild(o);}
      const note=document.createElement('textarea');note.maxLength=2000;note.setAttribute('aria-label','Optional note for '+row.label);
      select.value=prior&&prior.items[row.key]?prior.items[row.key].rating:'NOT_REVIEWED';note.value=prior&&prior.items[row.key]?prior.items[row.key].comment:'';
      const right=document.createElement('label');right.textContent='Optional note';right.appendChild(note);left.appendChild(select);wrap.append(left,right);host.appendChild(wrap);controls.push({key:row.key,select,note});
    }
    form.onsubmit=event=>{event.preventDefault();const items={};for(const x of controls)items[x.key]={rating:x.select.value,comment:x.note.value.trim()};if(!Object.values(items).some(x=>x.rating!=='NOT_REVIEWED'||x.comment)){ $('review-status').textContent='Choose a rating or write a note first.';return;}const record={schema_version:'mathcase-local-sqrt2-infinite-descent-review-v1',dossier_sha256:sha,recorded_at_utc:new Date().toISOString(),identity_status:'UNVERIFIED_LOCAL_BROWSER_NOTE',items,gate_effect:'NONE',m7_effect:'NONE',training_effect:'NOT_AUTHORIZED'};try{localStorage.setItem(REVIEW_PREFIX+sha,JSON.stringify(record));$('review-status').textContent='Saved locally '+record.recorded_at_utc+'; reviewer identity is unverified and there is no gate effect.';}catch{$('review-status').textContent='Browser storage is unavailable; the review form remains usable.';}};
    $('review-status').textContent=prior?'Local notes reopened; reviewer identity remains unverified.':'No local notes are saved for this dossier in this browser.';
  }
  async function reopen(){
    status('Reopening the dossier and verifying each linked file hash…','');$('content').hidden=true;
    try{
      const bytes=await read(DOSSIER_PATH),dossierSha=await sha256(bytes);
      if(dossierSha!==EXPECTED_DOSSIER_SHA)throw new Error('The dossier digest does not match the page identity.');
      const dossier=JSON.parse(new TextDecoder().decode(bytes));
      if(dossier.schema_version!=='mathcase-local-proof-case-dossier-v1'||dossier.case_id!=='sqrt2-infinite-descent-local-r1')throw new Error('Unsupported case dossier identity.');
      const reopened={};
      for(const entry of Object.entries(dossier.evidence_files)){const key=entry[0],ref=entry[1],raw=await read('/'+ref.path);const digest=await sha256(raw);if(digest!==ref.sha256)throw new Error('Hash mismatch for '+key+': '+ref.path);reopened[key]=raw;}
      const record=JSON.parse(new TextDecoder().decode(reopened.run_record));
      const chunks=JSON.parse(new TextDecoder().decode(reopened.proof_chunks));
      const drafts=JSON.parse(new TextDecoder().decode(reopened.explanation_drafts));
      const source=new TextDecoder().decode(reopened.source);
      if(record.exit_code!==0||record.source_sha256!==dossier.proof.source_sha256||record.sorryAx_present!==false||record.standard_m4_receipt!=='NOT_CREATED'||record.gate_promotion!==false)throw new Error('The local Lean receipt does not match the dossier boundary.');
      if(drafts.drafts.length!==5||chunks.chunks.length!==5)throw new Error('Expected five proof chunks and five explanation drafts.');
      if(!source.includes('theorem no_positive_integer_pair')||!source.includes('theorem sqrt_two_irrational')||!source.includes('0 < p → 0 < q'))throw new Error('The checked source does not contain the stated pair theorem and real result.');
      $('question').textContent=dossier.question;
      const statements=$('statements');statements.replaceChildren();for(const claim of dossier.formal_statements)add(statements,'p',claim,'code');
      $('metrics').textContent='Local Lean check: PASS · M6 proof-shape metrics: NOT PERFORMED · independent review: PENDING · official gate promotion: NONE.';
      const chunkHost=$('chunks');chunkHost.replaceChildren();for(const chunk of chunks.chunks){const li=document.createElement('li');li.className='step';const theorem=chunk.theorem||(chunk.theorems||[]).join(' · ');add(li,'strong',chunk.id.replaceAll('-',' ')+' · '+theorem);add(li,'p',chunk.mathematical_step);chunkHost.appendChild(li);}
      $('source').textContent=source;$('output').textContent=new TextDecoder().decode(reopened.lean_output);
      const draftHost=$('drafts');draftHost.replaceChildren();for(const item of drafts.drafts){const card=document.createElement('article');card.className='draft';add(card,'h3',item.tier.replaceAll('_',' ')+' · '+item.title);add(card,'p',item.explanation);add(card,'p','Boundary: '+item.boundary,'small');draftHost.appendChild(card);}
      const evidenceHost=$('evidence');evidenceHost.replaceChildren();for(const entry of Object.entries(dossier.evidence_files)){const card=document.createElement('div');card.className='metric';add(card,'strong',entry[0].replaceAll('_',' '));refLink(card,entry[1],entry[1].path);add(card,'span','SHA-256 '+entry[1].sha256);evidenceHost.appendChild(card);}
      renderReview(dossier,drafts,dossierSha);
      $('digest').textContent='Exact dossier SHA-256: '+dossierSha+'. Run '+record.run_id+'; axioms '+record.observed_axioms.join(', ')+'.';
      $('dossier').textContent=JSON.stringify(dossier,null,2);$('download').href=DOSSIER_PATH;$('answer').hidden=false;$('content').hidden=false;
      status('Dossier, Lean output, proof chunks, five drafts, and prior failed attempt reopened with matching hashes.','pass');
    }catch(error){status('Reopen failed: '+error.message,'fail');}
  }
  $('reopen').addEventListener('click',reopen);
  reopen();
})();
