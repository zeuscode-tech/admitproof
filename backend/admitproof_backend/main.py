"""No authentication or mutable accounts. No request-body persistence or remote egress."""
import json, os, sqlite3
from pathlib import Path
from fastapi import FastAPI,HTTPException,Response,Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse
from .agent import run
from .catalog import Catalog
from .models import SCOPE,Ask,Compare,Profile,Money,FinancialEvidence
from .version import implementation_sha256
from .reports import independent_reports
from .quality import GuardFailure
from .tracing import execute
app=FastAPI(title="AdmitProof API",version="0.1.0")
DEFAULT=Path(__file__).resolve().parent.parent/"data"
PUBLIC_FIELDS=set(("body","query","path","reading","writing","listening","speaking")) | set(Ask.model_fields) | set(Profile.model_fields) | set(Money.model_fields) | set(FinancialEvidence.model_fields)
SAFE_MESSAGES=("IELTS overall does not match the four section bands. Check your score report.","IELTS overall must be in 0.5-band increments","IELTS components must be valid half bands","Unknown IELTS component","Expected subject names","Expected up to ten subject scores","Expected unique program identifiers","Expected short exam names")
@app.exception_handler(RequestValidationError)
async def sanitized_validation(request:Request,exc:RequestValidationError):
    # Never reflect input values, arbitrary dictionary keys, or Pydantic exception context.
    cleaned=[]
    for err in exc.errors():
        typ=err.get("type","value_error")
        message=str(err.get("msg",""))
        known=next((msg for msg in SAFE_MESSAGES if msg in message),None)
        loc=[x if type(x) is int or x in PUBLIC_FIELDS else "<field>" for x in err.get("loc",())]
        cleaned.append({"type":typ,"loc":loc,"msg":known or "Invalid request field."})
    return JSONResponse(status_code=422,content={"detail":cleaned})

def open_cat():
    try:return Catalog(os.environ.get("ADMITPROOF_CATALOG",DEFAULT/"catalog.sqlite3"))
    except (ValueError,sqlite3.Error,FileNotFoundError) as ex:raise HTTPException(503,detail={"code":"catalog_unavailable","message":"No approved local catalog is ready."}) from ex
@app.middleware("http")
async def no_store(request,call_next):
    response=await call_next(request);response.headers["Cache-Control"]="no-store";response.headers["X-Content-Type-Options"]="nosniff";return response
@app.get("/health")
def health():
    with open_cat() as c:return {"status":"ok","catalog_version":c.meta["catalog_version"],"program_count":len(c.programs()),"scope":SCOPE,"is_fixture":c.meta["fixture"]=="true","local_only":True}
@app.get("/v1/programs")
def programs():
    with open_cat() as c:return {"catalog_version":c.meta["catalog_version"],"scope":SCOPE,"mode":"synthetic_fixture" if c.meta["fixture"]=="true" else "reviewed","programs":c.programs(),"limitations":json.loads(c.meta["limitations"]),"sources":c.sources()}
@app.get("/v1/evidence/{eid}")
def evidence(eid:str):
    with open_cat() as c:
        e=c.evidence(eid)
        if not e:raise HTTPException(404,detail="Evidence ID not found")
        return e
def _answer(req,question=None):
    with open_cat() as c:
        try:return execute(c,req,question)
        except KeyError as ex:raise HTTPException(422,detail="Unknown program identifier") from ex
        except GuardFailure as ex:raise HTTPException(503,detail={"code":"quality_gate_rejected","message":"A verification step was unavailable; no unchecked answer was released."}) from ex
@app.post("/v1/compare")
def compare(req:Compare):return _answer(req)
@app.post("/v1/ask")
def ask(req:Ask):return _answer(req,req.question)
@app.get("/v1/reliability")
def reliability():
    with open_cat() as c:
        source_observations=c.observation_summary()
        independent_v2=independent_reports(c)
        path=Path(os.environ.get("ADMITPROOF_REPORT",DEFAULT/"reliability.json"))
        try:d=json.loads(path.read_text())
        except (OSError,ValueError):return {"status":"not_run","measured":False,"message":"No measured evaluation for this catalog.","source_observations":source_observations,"independent_v2":independent_v2}
        if d.get("catalog_sha256")!=c.meta["sha256"] or d.get("measured") is not True or d.get("implementation_sha256")!=implementation_sha256():return {"status":"not_run","measured":False,"message":"Report does not match the exact catalog and implementation; rerun local evaluation.","source_observations":source_observations,"independent_v2":independent_v2}
        return dict(d,source_observations=source_observations,independent_v2=independent_v2)
