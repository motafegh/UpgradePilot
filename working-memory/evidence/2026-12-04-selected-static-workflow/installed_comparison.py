import base64, hashlib, json, os, sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import requests
from upgradepilot.cli import main
from upgradepilot.report_file import read_report

root=Path.cwd()
cases={
 "image-bootstrap": ("hartwork/image-bootstrap",342,"61f325aafa4c243370ee2b397f0c0843c8ab63ff","21a4261027cfdf785088662691266c5965910967",".github/workflows/run-test-suite.yml","install_and_run"),
 "tautulli": ("Tautulli/Tautulli",2059,"fe4fba353e600d45ec30d381f60b68afdc67f8b5","92539576f79dea91b066f3aecd8e0ba0d46011f5",".github/workflows/pull-requests.yml","check-branch"),
}
original=requests.adapters.HTTPAdapter.send
cache={}
active=None
counts={}
capture=False
def response_for(request, status, data, headers):
 r=requests.Response()
 r.status_code=status; r.url=request.url; r.request=request; r.headers.update(headers)
 r._content=data; r._content_consumed=True
 return r
def guard(self, request, **kwargs):
 global counts
 name, repo, number, base, head, workflow, job=active
 u=urlsplit(request.url)
 pr=f"/repos/{repo}/pulls/{number}"
 workflow_url=f"/repos/{repo}/contents/{workflow}"
 allowed_github=(pr,pr+"/files",f"/repos/{repo}/actions/runs",workflow_url)
 allowed_pypi=("/pypi/urllib3/2.0.0/json","/pypi/urllib3/1.26.15/json")
 if request.method!="GET" or u.scheme!="https" or (
    not (u.hostname=="api.github.com" and u.path in allowed_github)
    and not (u.hostname=="pypi.org" and u.path in allowed_pypi)
 ) or "Authorization" in request.headers or len(counts["rows"])>=10:
  print("REFUSED",u.hostname,u.path,request.method,flush=True)
  raise requests.exceptions.ConnectionError("read-only demonstration boundary")
 key=request.url
 if u.hostname=="api.github.com" and u.path==workflow_url:
  if parse_qs(u.query)!={"ref":[head]}:
   raise AssertionError("workflow ref was not exact")
  # Reconstruct only the provider envelope around the qualified exact blob.
  raw=(root/(name+".yml")).read_bytes()
  payload={"type":"file","path":workflow,"encoding":"base64","content":base64.b64encode(raw).decode()}
  data=json.dumps(payload,separators=(",",":")).encode()
  r=response_for(request,200,data,{"Content-Type":"application/json"})
  origin="retained-workflow"
 elif key in cache and not capture:
  status,data,headers=cache[key]
  r=response_for(request,status,data,headers)
  origin="retained-ordinary"
 else:
  kwargs["timeout"]=10
  r=original(self,request,**kwargs)
  body=bytearray()
  for chunk in r.iter_content(16384):
   body.extend(chunk)
   if len(body)>1000000:
    r.close();raise requests.exceptions.ConnectionError("body cap")
  data=bytes(body)
  r._content=data;r._content_consumed=True
  if r.status_code==200: cache[key]=(r.status_code,data,dict(r.headers))
  origin="live-public"
 if counts["bytes"]+len(data)>3000000:raise requests.exceptions.ConnectionError("aggregate cap")
 counts["bytes"]+=len(data); counts["rows"].append([origin,r.status_code,len(data),u.path])
 print("READ",origin,r.status_code,len(data),u.path,flush=True)
 return r
requests.adapters.HTTPAdapter.send=guard
def execute(name, selected, title, capture_live):
 global active,counts,capture
 active=(name,*cases[name])
 _,repo,n,base,head,path,job=active
 capture=capture_live;counts={"rows":[],"bytes":0}
 report=root/(title+".json")
 args=[repo,str(n),"--expected-base",base,"--expected-head",head,"--github-auth","anonymous","--save-report",str(report)]
 if selected:args+=["--select-workflow",path,"--select-workflow-job",job]
 print("BEGIN",title,flush=True)
 status=main(args)
 print("END",title,"exit",status,"counts",json.dumps(counts),flush=True)
 if status!=0: raise SystemExit(status)
 r=read_report(report)
 a={a.assessment_id:a for a in r.assessments}
 print("RESULT",title, "report",r.report_id,"sha256",hashlib.sha256(report.read_bytes()).hexdigest(),"ci",a["ci"].state,"runtime",a["runtime"].state,"action",r.action.state,"selection",a.get("selected-workflow-declaration"),flush=True)
 return r
before=execute("image-bootstrap",False,"before",True)
after=execute("image-bootstrap",True,"after",False)
b={a.assessment_id:a for a in before.assessments}
a={a.assessment_id:a for a in after.assessments}
assert before.action==after.action
assert all(a[k]==b[k] for k in ("dependency","ci","runtime"))
assert a["selected-workflow-declaration"].state=="declared"
s=next(s for s in after.sources if s.kind=="workflow_source" and s.source_id in a["selected-workflow-declaration"].source_ids)
assert s.content.encode()==(root/"image-bootstrap.yml").read_bytes()
print("PAIR_OK",s.source_id,flush=True)
# Shared exact release metadata reused; distinct PR/CI sources remain live.
negative=execute("tautulli",True,"refusal",False)
a={a.assessment_id:a for a in negative.assessments}
assert a["selected-workflow-declaration"].state=="unresolved"
assert negative.action.state=="abstain"
print("REFUSAL_OK",a["selected-workflow-declaration"].reason,flush=True)
