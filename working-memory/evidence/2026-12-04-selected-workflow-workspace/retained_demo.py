"""Offline delivery proof using prior image-bootstrap report, not a provider-response replay.

The prior report retained the workflow, PR identity/body, change facts and empty CI
inventory finding. Reconstruct only a minimal change patch from the recorded exact
transition; unrelated raw package responses are not retained, so explicitly withhold
them. No target code, workflow execution or external calls.
"""
from pathlib import Path
from datetime import datetime
from hashlib import sha256
from unittest.mock import patch
import io
import sys
import json
from contextlib import redirect_stdout

from upgradepilot.cli import main
from upgradepilot.investigation import investigate_public_pull_request
from upgradepilot.github.pull_request import PullRequestIdentity, PullRequestDescriptionObservation, PullRequestObservation, ChangedFile
from upgradepilot.github.repository import RepositoryTextFile, UnavailableRepositoryFile
from upgradepilot.pypi.release import PackageReleaseProblem
from upgradepilot.report_file import read_report
from upgradepilot.caller_signature_delivery import open_caller_signature_checkpoint
from upgradepilot.workspace.checkpoint_store import CheckpointStore

prior_path=Path(sys.argv[1])
prior=read_report(prior_path)
assert sha256(prior_path.read_bytes()).hexdigest()=="d376b14a2cb279cdef5a86663f7afc7e52324260af84565b35d5ede518bf396a"
fields={f.name:f.value for f in prior.identity}
identity=PullRequestIdentity(repository=fields["repository"], number=int(fields["pull_number"]), title=fields["title"], state=fields["state"], merged=fields["merged"]=="true", author=fields["author"], base_ref=fields["base_ref"], base_sha=fields["base_sha"], head_ref=fields["head_ref"], head_sha=fields["head_sha"], changed_files=1)
assert (identity.repository,identity.number,identity.head_sha)==("hartwork/image-bootstrap",342,"21a4261027cfdf785088662691266c5965910967")
pr_source=next(s for s in prior.sources if s.kind=="pull_request")
pr_facts={f.name:f.value for f in pr_source.identity}
description=PullRequestDescriptionObservation(pr_facts["description_state"],pr_source.content,pr_facts["description_source_url"],datetime.fromisoformat(pr_source.retrieved_at),pr_facts["description_sha256"],int(pr_facts["description_utf8_bytes"]))
assessment=next(a for a in prior.assessments if a.assessment_id=="selected-workflow-declaration")
source=next(s for s in prior.sources if s.kind=="workflow_source" and s.source_id in assessment.source_ids)
selected={f.name:f.value for f in assessment.facts}
assert sha256(source.content.encode()).hexdigest()=="baec3671cc892965e23d270dd3458bdf087eeda067c0b2219f0a01854b3c74f7"
assert next(a for a in prior.assessments if a.assessment_id=="ci").reason=="no_exact_head_workflows"
dependency=next(a for a in prior.assessments if a.assessment_id=="dependency")
df={f.name:f.value for f in dependency.facts}
assert (df["package"],df["old_version"],df["proposed_version"])==("urllib3","1.26.15","2.0.0")
# Minimal controlled patch reconstructed from the retained exact transition, not original API bytes.
change=ChangedFile(selected["dependency_path"],"modified",1,1,2,f'-{df["package"]}=={df["old_version"]}\n+{df["package"]}=={df["proposed_version"]}')
read_counts={}
def count(key):read_counts[key]=read_counts.get(key,0)+1
class Pull:
 def get_pull_request_observation(self,repository,number):
  assert (repository,number)==(identity.repository,identity.number)
  count("retained PR observation")
  return PullRequestObservation(identity,description)
 def get_changed_files(self,pr):
  assert pr==identity;count("reconstructed patch");return (change,)
class Actions:
 def get_exact_head_workflow_runs(self,pr):
  assert pr==identity;count("retained empty run inventory");return ()
class Repository:
 def get_exact_head_text_file(self,pr,path):
  assert (pr,path)==(identity,selected["workflow_path"])
  count("retained exact workflow text")
  return RepositoryTextFile(pr.repository,path,pr.head_sha,source.content)
class Packages:
 def get_release(self,package,version):
  assert (package,version)==(df["package"],df["proposed_version"])
  count("explicit unavailable raw release input")
  return PackageReleaseProblem("acquisition_failed",package,package,version,f"https://pypi.org/pypi/{package}/{version}/json","Controlled offline replay: raw release response was not retained for this demonstration.")
class Forbidden:
 def __getattr__(self,name):raise AssertionError(f"Unexpected provider operation: {name}")
def invoke(*a,**kw):
 return investigate_public_pull_request(*a,**kw,pull_client=Pull(),actions_client=Actions(),repository_client=Repository(),package_client=Packages(),release_index_client=Forbidden(),upstream_repository_resolver=Forbidden(),tag_client=Forbidden(),changelog_client=Forbidden(),support_drop_evaluator=Forbidden())
def execute(name,selection,store):
 read_counts.clear()
 args=[identity.repository,str(identity.number),"--expected-base",identity.base_sha,"--expected-head",identity.head_sha,"--github-auth","anonymous","--save-report",name+".json"]
 if selection:
  args+=["--select-workflow",selected["workflow_path"],"--select-workflow-job",selected["static_job"]]
 if store:args+=["--workspace-store",name+"-workspace"]
 with patch("upgradepilot.cli.investigate_public_pull_request",side_effect=invoke):
  # Preserve original workflow acquisition time instead of inventing a live refresh.
  with patch("upgradepilot.ci.selected_workflow.datetime") as clock:
   clock.now.return_value=datetime.fromisoformat(source.retrieved_at)
   with redirect_stdout(io.StringIO()) as out:
    status=main(args)
 Path(name+".out").write_text(out.getvalue())
 assert status==0,(status,out.getvalue())
 r=read_report(name+".json")
 print(name,"exit",status,"inputs",read_counts,"report",r.report_id,"sha256",sha256(Path(name+".json").read_bytes()).hexdigest(),flush=True)
 if store:
  rev=out.getvalue().split("Confirmed revision: ",1)[1].splitlines()[0]
  opened=open_caller_signature_checkpoint(CheckpointStore.open(Path(name+"-workspace"),read_only=True),rev)
  assert opened.report==r
  assert opened.selected_workflow.workflow.content==source.content
  print("revision",rev,"lineage",opened.selected.revision.lineage_id,"digest",opened.selected.revision.digest(),"predecessor",opened.selected.revision.predecessor_id,flush=True)
  Path("revision.txt").write_text(rev+"\n")
  Path("predecessor.txt").write_text(opened.selected.revision.predecessor_id+"\n")
  print("selected",opened.selected_workflow.reason,opened.selected_workflow.selection,flush=True)
 return r
before=execute("ordinary",False,False)
after=execute("selected",True,True)
b={a.assessment_id:a for a in before.assessments}
a={a.assessment_id:a for a in after.assessments}
assert before.action==after.action
assert all(a[key]==b[key] for key in ("dependency","ci","runtime"))
assert a["selected-workflow-declaration"]==assessment
assert after.action.state=="abstain"
print("PASS: prior selected assessment, paired dependency/CI/runtime/action, saved Workspace report and workflow retained exactly.",flush=True)
