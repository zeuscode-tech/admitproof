"""Global discovery API (same origin; read-only actions except the separate workspace/research routers)."""
from __future__ import annotations
from contextlib import contextmanager
from typing import Literal
from decimal import Decimal
import sqlite3
from fastapi import APIRouter,HTTPException,Query,Path
from .catalog import get_catalog,CatalogUnavailable,id_valid,STATUSES
from .profile import Degree,Discipline
from .recommendations import RecommendRequest,CompareRequest,match_catalog

router=APIRouter(tags=["Global catalogue"])
@contextmanager
def opened():
    try:
        with get_catalog() as c:
            # One bounded local history lookup, not a live request to any university.
            try:
                from .research.api import partially_researched_ids
                c.set_partial_overlay(partially_researched_ids())
            except (ImportError,OSError,ValueError,RuntimeError,sqlite3.Error):
                pass
            yield c
    except CatalogUnavailable:raise HTTPException(503,detail={"code":"global_catalog_unavailable","message":"The approved global ranking catalogue is not ready."})

@router.get("/catalog")
def catalogue():
    with opened() as cat:return cat.summary()

@router.get("/universities")
def university_directory(
    q:str|None=Query(default=None,min_length=1,max_length=120),
    country:str|None=Query(default=None,pattern=r"^[A-Z]{2}$"),
    degree:Degree|None=None,discipline:Discipline|None=None,
    rank_min:int|None=Query(default=None,ge=1,le=100000),rank_max:int|None=Query(default=None,ge=1,le=100000),
    status:Literal["indexed","partially_researched","verified_programs"]|None=None,
    sort:Literal["rank","name","country"]="rank",
    page:int=Query(default=1,ge=1,le=10000),page_size:int=Query(default=24,ge=1,le=100),
    include_supplementary:bool=False,budget_max:Decimal|None=Query(default=None,ge=0,le=100000000,decimal_places=2),budget_currency:str|None=Query(default=None,pattern=r"^[A-Z]{3}$")):
    if rank_min is not None and rank_max is not None and rank_min>rank_max:raise HTTPException(422,detail="Ranking bounds are reversed.")
    if (budget_max is None)!=(budget_currency is None):raise HTTPException(422,detail="Both annual tuition budget and currency are required for budget filtering.")
    with opened() as cat:return cat.search(q=q,country=country,degree=degree,discipline=discipline,rank_min=rank_min,rank_max=rank_max,status=status,sort=sort,page=page,page_size=page_size,include_supplementary=include_supplementary,budget_max=budget_max,budget_currency=budget_currency)

@router.get("/map")
def map_data(include_supplementary:bool=True):
    with opened() as cat:
        entries=[u for u in cat.all_universities() if include_supplementary or not u["is_supplementary"]]
        markers=[{k:u[k] for k in ("id","name","country_code","country_name","rank","research_status","latitude","longitude","is_supplementary")} for u in entries if u["latitude"] is not None and u["longitude"] is not None]
        return {"markers":markers,"total":len(entries),"plotted":len(markers),"missing_coordinates":len(entries)-len(markers),"countries":cat.summary()["countries"],"coverage_note":"Coordinates are registry metadata, not campus boundaries. Records without coordinates are not plotted. Beyond-1000 coverage entries retain their original rank."}

@router.get("/verified-programs")
def verified_programs():
    with opened() as cat:
        return {"programs":cat.verified_programs(),"scope":"Five independently reviewed Chinese English-taught bachelor CS-related routes, autumn 2027. Other programs and intake years are not verified here."}

@router.get("/universities/{university_id}")
def university_detail(university_id:str=Path(min_length=1,max_length=120)):
    if not id_valid(university_id):raise HTTPException(404,detail="University not found.")
    with opened() as cat:
        detail=cat.detail(university_id)
        if not detail:raise HTTPException(404,detail="University not found.")
    # Additional actual source observations may establish partial research, never program verification.
    try:
        from .research.api import latest_review_state
        state=latest_review_state(university_id)
    except (ImportError,OSError,ValueError,RuntimeError,sqlite3.Error):state=None
    if state and state.get("status")=="partially_researched":
        detail["research_observation"]=state
        if detail["research_status"]=="indexed":
            detail["research_status"]=detail["status"]="partially_researched"
            detail["university"]["research_status"]=detail["university"]["status"]="partially_researched"
    else:detail["research_observation"]=None
    return detail

@router.post("/recommend")
def recommend(req:RecommendRequest):
    try:
        with opened() as cat:return match_catalog(cat,req.profile,req.university_ids or None,req.limit)
    except KeyError:raise HTTPException(404,detail="One or more universities are not in the approved catalogue.")
@router.post("/compare")
def compare(req:CompareRequest):
    try:
        with opened() as cat:return match_catalog(cat,req.profile,req.university_ids,comparison=True)
    except KeyError:raise HTTPException(404,detail="One or more universities are not in the approved catalogue.")
