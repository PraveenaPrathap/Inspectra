import pathlib
import sys

import httpx


SERVER_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(SERVER_ROOT) not in sys.path:
    sys.path.insert(0, str(SERVER_ROOT))

from app.config import Settings
from services.osv_service import evaluate_osv_vulnerabilities, extract_dependencies


def test_extracts_exact_python_and_npm_dependencies():
    dependencies, limitations = extract_dependencies({"source_files": [
        {"path": "requirements.txt", "content": "fastapi==0.139.0\nrequests>=2\n"},
        {"path": "package.json", "content": '{"dependencies":{"lodash":"4.17.20","react":"^19.0.0"}}'},
    ]})
    assert {item["name"] for item in dependencies} == {"fastapi", "lodash"}
    assert limitations


def test_osv_results_become_security_findings():
    settings = Settings(database_url="postgresql://inspectra:test@localhost/test", _env_file=None)
    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, json={"results": [{"vulns": [{"id": "OSV-TEST-1", "summary": "Test vulnerability"}]}]})))
    result = evaluate_osv_vulnerabilities({"source_files": [{"path": "requirements.txt", "content": "demo==1.0.0\n"}]}, settings=settings, client=client)
    assert result["metrics"]["vulnerabilities"] == 1
    assert result["findings"][0]["title"] == "Known vulnerability in demo 1.0.0"
