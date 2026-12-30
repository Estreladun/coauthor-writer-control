from pathlib import Path
import subprocess,json,hashlib,datetime,zipfile,concurrent.futures,time,requests
R=Path(__file__).resolve().parents[1]
commit='6d377df36a4f8601a631336f483687c66c50b0a8'
root='https://raw.githubusercontent.com/vishalraj247/CoAuthorViz_Dashboard/'+commit+'/'
items=[('data/raw/coauthor_mirror_v1.zip',root+'chi2022-coauthor-v1.0.zip','809e4e66899ebe820e1bf326c7ed59477a4f9b37'),('data/raw/metadata_argumentative.csv',root+'CoAuthorViz/csv/CoAuthor_Metadata_argumentative.csv','8f616ad5fa640560d7cf730d922bde435fb7cd34'),('data/raw/metadata_creative.csv',root+'CoAuthorViz/csv/CoAuthor_Metadata_creative.csv','da5f76ae36cf47d9f2f5aa4be8c256400a7e85e8')]
for f in ['editor.js','dropdown.js','async.js','config.js']:
 items.append(('sources/'+f,'https://raw.githubusercontent.com/minalee-research/coauthor-interface/main/frontend/js/'+f,None))
items.append(('sources/mirror_readme.md',root+'README.md',None))
def download(item):
 name,url,expected=item;p=R/name
 if not p.exists():
  print('FETCH',name,flush=True)
  for attempt in range(4):
   try:
    actual=url.replace('https://raw.githubusercontent.com/','https://github.com/').replace('/'+commit+'/', '/raw/'+commit+'/') if name.endswith('.zip') else url
    with requests.get(actual,timeout=(15,120),stream=True) as response:
     response.raise_for_status()
     with open(str(p)+'.part','wb') as target:
      for chunk in response.iter_content(1024*1024): target.write(chunk)
    break
   except Exception:
    if attempt==3:raise
    time.sleep(2)
  Path(str(p)+'.part').replace(p)
 b=p.read_bytes();gitsha=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\x00'+b).hexdigest()
 if expected and gitsha!=expected:raise ValueError('Git blob hash mismatch: '+name)
 print('VERIFIED',name,len(b),flush=True)
 return dict(file=name,url=url,bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),git_blob_sha1=gitsha,expected_git_blob_sha1=expected,retrieved_utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
 out=list(pool.map(download,items))
(R/'sources/source_manifest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))
with zipfile.ZipFile(R/'data/raw/coauthor_mirror_v1.zip') as z:
 names=[n for n in z.namelist() if n.endswith('.jsonl') and '__MACOSX' not in n]
 print('ZIP_JSONL',len(names),'UNCOMPRESSED_BYTES',sum(z.getinfo(n).file_size for n in names),flush=True)
 dest=R/'data/raw/sessions';dest.mkdir(exist_ok=True)
 for n in names:
  (dest/Path(n).name).write_bytes(z.read(n))
 (R/'checkpoints/acquisition_complete.json').write_text(json.dumps({'sessions':len(names),'zip_members':len(z.namelist()),'zip_crc_test':z.testzip()},indent=2))
print('ACQUISITION_COMPLETE',flush=True)
