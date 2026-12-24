"""Combined entrypoint. Register v3 without editing audited v2 modules or frozen metrics."""
from __future__ import annotations
import importlib
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from starlette.responses import JSONResponse
from admitproof_backend.main import app,sanitized_validation as legacy_validation
from .api import router
from .security import V3Safety
from .profile import ApplicantProfile,Budget,Grade,Exam
from .recommendations import RecommendRequest,CompareRequest
from .catalog import get_catalog,CatalogUnavailable

app.include_router(router,prefix="/v3")
components={"catalog":True}
for name,module in (("workspace","admitproof_global.workspace.router"),("research","admitproof_global.research.api")):
    try:
        part=importlib.import_module(module)
    except ModuleNotFoundError as e:
        # During independent lane development, not-yet-created modules are explicit absent components.
        # Fail startup on a missing dependency within an existing component instead of hiding it.
        if e.name not in (module,module.rsplit(".",1)[0]):raise
        components[name]=False
    else:
        app.include_router(part.router,prefix="/v3");components[name]=True

app.add_middleware(V3Safety)
PUBLIC=set(("body","query","path","profile","university_id","q","country","degree","discipline","rank_min","rank_max","status","sort","page","page_size","include_supplementary","budget_max","budget_currency","reading","writing","listening","speaking"))
for cls in (ApplicantProfile,Budget,Grade,Exam,RecommendRequest,CompareRequest):PUBLIC.update(cls.model_fields)

@app.exception_handler(RequestValidationError)
async def validation(request:Request,exc:RequestValidationError):
    if not (request.url.path=="/v3" or request.url.path.startswith("/v3/")):return await legacy_validation(request,exc)
    safe=[]
    for error in exc.errors():
        safe.append({"type":error.get("type","value_error"),"msg":"Invalid request field.","loc":[x if type(x) is int or isinstance(x,str) and x in PUBLIC else "<field>" for x in error.get("loc",())]})
    return JSONResponse({"detail":safe},status_code=422)

@app.get("/v3/health")
def v3_health():
    try:
        with get_catalog() as cat:
            s=cat.summary()
            result={"status":"ok" if all(components.values()) else "partial","components":components,"ranked_total":s["total"],"indexed_total":s["indexed_total"],"catalog_sha256":s["catalog_sha256"],"fixture":s["is_fixture"],"paid_ai_enabled":False}
            return result if all(components.values()) else JSONResponse(result,status_code=503)
    except CatalogUnavailable:
        return JSONResponse({"status":"not_ready","components":components,"catalog_available":False,"paid_ai_enabled":False},status_code=503)
