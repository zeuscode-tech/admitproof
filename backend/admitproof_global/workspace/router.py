"""FastAPI router, mounted at /v3 by admitproof_global.main; browser capabilities never enter URLs."""
from __future__ import annotations

import re
import sqlite3
from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query, Request, Response
from fastapi.routing import APIRoute
from pydantic import BaseModel, ConfigDict
from starlette.responses import JSONResponse

from ..api import opened as open_catalog
from . import store
from .finance import finance_listing
from .models import FinanceRequest, WorkspaceInput
from .plan import build_plan, validate_update


class PrivateRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def private(request: Request):
            if request.method in ("POST","PUT","DELETE") and request.headers.get("sec-fetch-site") == "cross-site":
                raise HTTPException(403, detail="Cross-site mutation not accepted.")
            if request.method in ("POST","PUT"):
                declared = request.headers.get("content-length")
                if declared and (not declared.isdigit() or int(declared) > store.MAX_BODY_BYTES):
                    raise HTTPException(413, detail="Request exceeds workspace limit.")
                # Content-Length is advisory; cap streamed/chunked bodies as well.
                body = bytearray()
                async for chunk in request.stream():
                    if len(body) + len(chunk) > store.MAX_BODY_BYTES:
                        raise HTTPException(413, detail="Request exceeds workspace limit.")
                    body.extend(chunk)
                request._body = bytes(body)
            try:
                result = await handle(request)
            except store.Missing:
                raise HTTPException(404, detail="This anonymous workspace is unavailable or expired.") from None
            except store.Stale:
                raise HTTPException(409, detail="Workspace changed. Refresh its latest revision before saving.") from None
            except store.Capacity:
                raise HTTPException(429, detail="Workspace capacity reached. Try again later.") from None
            except (sqlite3.Error, OSError):
                raise HTTPException(503, detail="Local workspace storage is unavailable; keep the browser copy.") from None
            result.headers["Cache-Control"] = "private, no-store"
            result.headers["Referrer-Policy"] = "no-referrer"
            result.headers["X-Content-Type-Options"] = "nosniff"
            return result

        return private


router = APIRouter(route_class=PrivateRoute, tags=["application workspace"])


def bearer(authorization: str | None = Header(default=None)) -> str:
    if not authorization or not re.fullmatch(r"Bearer [A-Za-z0-9_-]{43}", authorization):
        raise HTTPException(401, detail="Workspace capability required.", headers={"WWW-Authenticate":"Bearer"})
    return authorization[7:]


class Empty(BaseModel):
    model_config=ConfigDict(extra="forbid")


@router.post("/workspace",status_code=201)
def create_workspace(empty: Empty | None = Body(default=None)):
    token, workspace = store.create()
    return {"token":token,"workspace":workspace}


@router.get("/workspace")
def get_workspace(token: str = Depends(bearer)):
    return store.read(token)


@router.put("/workspace")
def update_workspace(req: WorkspaceInput, token: str = Depends(bearer)):
    old = store.read(token, private=True)
    if req.revision != old["revision"]:
        raise store.Stale
    try:
        refs = {}
        if req.saved or req.applications or req.notes or req.research:
            with open_catalog() as cat:
                refs = validate_update(cat, req, old)
        payload = req.model_dump(mode="json",exclude={"revision"},exclude_none=True)
        # Nullable program_id is a real unscoped application, not an empty string or ID.
        for a in payload["applications"]:
            a.setdefault("program_id", None)
        payload["_snapshot_metadata"] = refs
        return store.replace(token, req.revision, payload)
    except ValueError:
        raise HTTPException(422, detail="Invalid workspace reference, scope or size.") from None


@router.delete("/workspace",status_code=204)
def delete_workspace(revision: int = Query(ge=1,le=2_147_483_647), token: str = Depends(bearer)):
    store.delete(token, revision)
    return Response(status_code=204)


@router.get("/workspace/plan")
def plan(token: str = Depends(bearer)):
    state = store.read(token,private=True)
    if not any(state.get(k) for k in ("saved","applications","notes","research")):
        return build_plan(None, state)
    with open_catalog() as cat:
        return build_plan(cat, state)


@router.get("/workspace/export")
def export_plan(token: str = Depends(bearer)):
    state = store.read(token,private=True)
    if any(state.get(k) for k in ("saved","applications","notes","research")):
        with open_catalog() as cat:
            data = build_plan(cat,state)
    else:
        data = build_plan(None,state)
    return JSONResponse(data,
           headers={"Content-Disposition":'attachment; filename="AdmitProof-application-plan.json"'})


@router.post("/finance")
def finances(req: FinanceRequest):
    try:
        with open_catalog() as cat:
            return finance_listing(cat, req)
    except ValueError:
        raise HTTPException(422,detail="Unknown or mismatched program selection.") from None
    except RuntimeError:
        raise HTTPException(503,detail="Reviewed finance evidence is unavailable.") from None
