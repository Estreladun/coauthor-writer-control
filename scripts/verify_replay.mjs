import fs from 'node:fs';import path from 'node:path';
const root=path.resolve(import.meta.dirname,'..');const reference=JSON.parse(fs.readFileSync(path.join(root,'results/audit/replay_reference.json'),'utf8'));let compared=0,nonmonotonic=0,eventsTotal=0;const mismatches=[];
for(const [sid,expected] of Object.entries(reference)){
 const rows=fs.readFileSync(path.join(root,'data/raw/sessions',sid+'.jsonl'),'utf8').trim().split('\n').map(JSON.parse);let text=rows.find(x=>x.eventName==='system-initialize').currentDoc;
 for(let i=0;i<rows.length;i++){
  const e=rows[i];if(i&&e.eventTimestamp<rows[i-1].eventTimestamp)nonmonotonic++;
  if(e.eventName!=='text-insert'&&e.eventName!=='text-delete')continue;
  let pos=0,parts=[];
  for(const op of e.textDelta.ops){
   if('retain'in op){parts.push(text.slice(pos,pos+op.retain));pos+=op.retain}
   if('delete'in op)pos+=op.delete;
   if('insert'in op)parts.push(typeof op.insert==='string'?op.insert:String.fromCharCode(65532));
  }
  text=parts.join('')+text.slice(pos);
 }
 if(text!==expected)mismatches.push(sid);compared++;eventsTotal+=rows.length;
}
const result={implementation:'Independent JavaScript native UTF-16 replay compared with Python outputs',sessions_compared:compared,events:eventsTotal,mismatches,nonmonotonic_timestamp_steps:nonmonotonic,status:mismatches.length?'failed':'passed'};
fs.writeFileSync(path.join(root,'results/audit/independent_replay_qa.json'),JSON.stringify(result,null,2));console.log(JSON.stringify(result,null,2));if(mismatches.length)process.exitCode=1;
