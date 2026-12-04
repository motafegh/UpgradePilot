import base64, hashlib, json, sys
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import requests
from upgradepilot.cli import main
from upgradepilot.report_file import read_report
repo="hartwork/image-bootstrap"
number=342
base="61f325aafa4c243370ee2b397f0c0843c8ab63ff"
head="21a4261027cfdf785088662691266c5965910967"
workflow=".github/workflows/run-test-suite.yml"
job="install_and_run"
pr=f"/repos/{repo}/pulls/{number}"
path=f"/repos/{repo}/contents/{workflow}"
gh={pr,pr+"/files",f"/repos/{repo}/actions/runs",path}
pypi={"/pypi/urllib3/2.0.0/json","/pypi/urllib3/1.26.15/json"}
retained=Path("image-bootstrap.yml").read_bytes()
raw=requests.adapters.HTTPAdapter.send
count=0
total=0
def guard(self, request, **kw):
 global count,total
 url=urlsplit(request.url)
 if request.method!="GET" or url.scheme!="https" or "Authorization" in request.headers or not ((url.hostname=="api.github.com" and url.path in gh) or (url.hostname=="pypi.org" and url.path in pypi)) or count>=8:
  raise requests.exceptions.ConnectionError("bounded public read guard")
 if url.path==path and parse_qs(url.query)!={"ref":[head]}:raise AssertionError("incorrect ref")
 count+=1
 kw["timeout"]=10
 response=raw(self,request,**kw)
 data=bytearray()
 for chunk in response.iter_content(16384):
  data.extend(chunk)
  if len(data)>1000000 or total+len(data)>3000000:
   response.close();raise requests.exceptions.ConnectionError("body cap")
 body=bytes(data)
 response._content=body;response._content_consumed=True
 total+=len(body)
 print("READ",response.status_code,len(body),url.path,flush=True)
 if url.path==path and response.status_code==200:
  item=json.loads(body)
  assert base64.b64decode(item["content"])==retained
  print("EXACT_BLOB_MATCH",item.get("sha"),hashlib.sha256(retained).hexdigest(),flush=True)
 return response
requests.adapters.HTTPAdapter.send=guard
report=Path("live-selected.json")
status=main([repo,str(number),"--expected-base",base,"--expected-head",head,"--github-auth","anonymous","--select-workflow",workflow,"--select-workflow-job",job,"--save-report",str(report)])
print("COUNTS",count,total,"EXIT",status,flush=True)
if report.exists():
 r=read_report(report)
 a={a.assessment_id:a for a in r.assessments}
 print("RESULT",r.report_id,hashlib.sha256(report.read_bytes()).hexdigest(),a.get("selected-workflow-declaration").state,a.get("selected-workflow-declaration").reason,a["ci"].state,a["runtime"].state,r.action.state,flush=True)
sys.exit(status)
