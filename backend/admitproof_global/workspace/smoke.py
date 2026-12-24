"""python -m admitproof_global.workspace.smoke: two real loopback servers, one disposable plan."""
from __future__ import annotations

from contextlib import contextmanager
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time
from urllib import error, request


def call(base,path,method="GET",body=None,token=None):
    headers={"Accept":"application/json"}
    if body is not None:
        headers["Content-Type"]="application/json"
    if token:
        headers["Authorization"]="Bearer "+token
    obj=request.Request(base+path, method=method, headers=headers,
                        data=None if body is None else json.dumps(body).encode())
    try:
        with request.urlopen(obj,timeout=8) as response:
            raw=response.read()
            return response.status, json.loads(raw) if raw else None, response.headers
    except error.HTTPError as e:
        with e:
            return e.code, json.loads(e.read()), e.headers


@contextmanager
def serve(directory):
    # Separate processes simulate a genuine application restart on persistent local
    # disk. All network traffic in this smoke is to a random loopback port.
    with socket.socket() as probe:
        probe.bind(("127.0.0.1",0))
        port=probe.getsockname()[1]
    env={**os.environ, "FI_AUTO_INSTRUMENT":"0","LITELLM_LOCAL_MODEL_COST_MAP":"True",
         "ADMITPROOF_WORKSPACE_DB":str(directory/"workspace.sqlite3"),
         "ADMITPROOF_RESEARCH_DB":str(directory/"research.sqlite3"),"ADMITPROOF_RESEARCH_NETWORK":"off"}
    base="http://127.0.0.1:"+str(port)
    proc=subprocess.Popen([sys.executable,"-m","uvicorn","admitproof_global.main:app",
                           "--host","127.0.0.1","--port",str(port),"--no-access-log","--log-level","error"],
                          env=env,stdout=subprocess.DEVNULL)
    try:
        stop=time.monotonic()+20
        while True:
            if proc.poll() is not None:raise RuntimeError("Local server exited")
            try:
                status,health,_=call(base,"/v3/health")
                if status!=200 or health.get("ranked_total")!=1000 or health.get("fixture") is not False:
                    raise RuntimeError("A compiled, nonfixture 1,000-university index is required")
                break
            except (error.URLError,ConnectionError):
                if time.monotonic()>stop:raise RuntimeError("Local server did not start") from None
                time.sleep(.1)
        yield base,health
    finally:
        proc.terminate()
        try:proc.wait(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()


def run():
    with tempfile.TemporaryDirectory(prefix="admitproof-plan-smoke-") as td:
        root=Path(td)
        with serve(root) as (base,health):
            code,finance,_=call(base,"/v3/finance","POST",{"profile":{"budget":{"amount":"30000","currency":"CNY"}}})
            assert code==200 and len(finance["items"])>=13
            by={i["program_id"]:i for i in finance["items"]}
            buaa=by["buaa-cst"];assert buaa["university_id"] and buaa["budget_status"]=="within_budget"
            assert buaa["proof_of_funds"]["amount"]=="120000"
            assert by["sjtu-gc-cst"]["scholarship"]["amount"] is None
            assert {v["amount"] for v in by["sjtu-gc-cst"]["scholarship"]["conflicts"]}=={"1000","1100"}
            assert {a["amount"] for a in by["oxford-msc-advanced-cs"]["tuition"]["alternatives"]}=={"20100","46350"}
            uid=buaa["university_id"]
            code,created,_=call(base,"/v3/workspace","POST",{});assert code==201
            token=created["token"]
            _,peer,_=call(base,"/v3/workspace","POST",{})
            state={"revision":1,"profile":{"degree":"bachelor","discipline":"computer_science","intake":"2027-autumn",
                        "scholarship_preference":"required","budget":{"amount":"30000","currency":"CNY"}},
                   "saved":[uid],"applications":[{"university_id":uid,"program_id":"buaa-cst",
                                                 "status":"preparing","completed":["buaa.doc_diploma"]}],
                   "notes":[{"university_id":uid,"text":"Confirm whether the school recommendation is ready."}]}
            code,updated,_=call(base,"/v3/workspace","PUT",state,token);assert code==200 and updated["revision"]==2
            assert call(base,"/v3/workspace","PUT",state,token)[0]==409
            assert call(base,"/v3/workspace",token=peer["token"])[1]["saved"]==[]
        with serve(root) as (base,_):
            code,refreshed,_=call(base,"/v3/workspace",token=token);assert code==200 and refreshed==updated
            code,plan,headers=call(base,"/v3/workspace/export",token=token)
            assert code==200 and "attachment" in headers["Content-Disposition"] and token not in json.dumps(plan)
            assert plan["universities"][0]["progress"]["completed"]==1
            assert all(src["url"].startswith("https://") and src["locator"] for src in plan["universities"][0]["sources"])
            assert any(event["date"]=="2027-04-30" and event["kind"]=="scholarship" for event in plan["calendar"])
            assert any(event["date"]=="2027-05-30" and event["kind"]=="application" for event in plan["calendar"])
            assert call(base,"/v3/workspace?revision=2","DELETE",token=token)[0]==204
            assert call(base,"/v3/workspace",token=token)[0]==404
        return {"result":"pass","environment":"local loopback; two uvicorn processes, one disposable SQLite DB",
                "ranked_universities":health["ranked_total"],"index_sha256":health["catalog_sha256"],
                "finance_program_rows":len(finance["items"]),"published_plan_dates":len(plan["calendar"]),
                "cited_plan_evidence":len(plan["universities"][0]["sources"]),
                "checks":["fee and financial-evidence distinction","scholarship conflict withheld","fee groups separated",
                          "private state across a full process restart","second workspace isolation","stale write rejected",
                          "personal checklist, note and status persisted","separate funded and application deadlines",
                          "source-bearing export without capability","explicit deletion and capability invalidation"],
                "live_external_calls":False,"public_deployment_test":False}

if __name__=="__main__":
    print(json.dumps(run(),indent=2))
