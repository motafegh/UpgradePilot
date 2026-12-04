"""Bounded offline installed CLI replay of the exact retained FalkorDB ledger."""
import json
from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
from io import BytesIO, StringIO
from pathlib import Path
import socket
import sys
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qsl

from requests import Response
from requests.adapters import HTTPAdapter
from urllib3.response import HTTPResponse
from upgradepilot.cli import main
from upgradepilot.report_file import read_report

source = Path(sys.argv[1])
output = Path(sys.argv[2])
output.mkdir()
digest = lambda data: sha256(data).hexdigest()
raw_index = (source / "index.json").read_bytes()
assert digest(raw_index) == "6d7ed47e14686c020d1fca142a78771cb442bd2a6a591fa82ae2c5b679fd6223"
rows = []
for number, row in enumerate(json.loads(raw_index)["requests"], 1):
    assert row["number"] == number and row["method"] == "GET" and row["status"] == 200
    assert row["state"] == "body_complete"
    raw = (source / row["body"]).read_bytes()
    assert len(raw) == row["body_bytes"] and digest(raw) == row["body_sha256"]
    rows.append((row, raw))
assert len(rows) == 9 and sum(len(raw) for _, raw in rows) == 267452
seen = []

def url_key(value):
    u = urlsplit(value)
    assert u.scheme == "https" and u.hostname in {"api.github.com", "pypi.org"} and not u.username
    parts = u.path.split("/")
    if u.hostname == "api.github.com" and parts[1] == "repos":
        parts[2:4] = [p.casefold() for p in parts[2:4]]
    return u.hostname, tuple(parts), tuple(sorted(parse_qsl(u.query)))

def send(_adapter, request, **_kw):
    assert len(seen) < len(rows) and request.method == "GET"
    row, raw = rows[len(seen)]
    assert url_key(request.url) == url_key(row["url"]), request.url
    assert not {h.casefold() for h in request.headers} & {"authorization", "cookie", "proxy-authorization"}
    result = Response()
    result.status_code = 200
    result.url = row["response_url"]
    result.request = request
    result.headers.update({"Content-Type": "application/json", "Content-Length": str(len(raw))})
    result.raw = HTTPResponse(body=BytesIO(raw), headers=result.headers, preload_content=False)
    seen.append(result.raw)
    return result

args = [
    "FalkorDB/migrate-neo4j-falkordb", "29", "--expected-base",
    "5033cecb19be9dd9393695a41b90c212a70943dd", "--expected-head",
    "1f114dc971b29d6b93177c1bf8144078b2b7bb47", "--github-auth", "anonymous",
    "--save-report", str(output / "report.json"),
]
stream = StringIO()
with patch.object(socket.socket, "connect", side_effect=AssertionError("network forbidden")), \
     patch.object(HTTPAdapter, "send", send), redirect_stdout(stream), redirect_stderr(stream):
    code = main(args)
(output / "ordinary.txt").write_text(stream.getvalue())
assert code == 0, stream.getvalue()
assert len(seen) == 9 and sum(raw.tell() for raw in seen) == 267452
report = read_report(output / "report.json")
assert report.action.state == "abstain"
print(json.dumps({"exit":code, "requests":len(seen), "decoded_bytes":sum(raw.tell() for raw in seen),
                  "report_id":report.report_id, "sha256":digest((output / "report.json").read_bytes()),
                  "generator":report.generator_version, "action":report.action.state}, indent=2))
