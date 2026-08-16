import json
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.services.script_service import ScriptService
from app.schemas.script import ScriptCreate, ScriptUpdate
from app.plugins.registry import registry
from app.auth.deps import authenticate_user

router = APIRouter(include_in_schema=False, dependencies=[Depends(authenticate_user)])

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

@router.get("/", response_class=HTMLResponse)
def index_view(request: Request, db: Session = Depends(get_db)):
    scripts = ScriptService.get_all_scripts(db)
    metrics = ScriptService.get_dashboard_metrics(db)
    return templates.TemplateResponse("dashboard.html", {
        "request": request,
        "scripts": scripts,
        "metrics": metrics
    })

@router.get("/partials/scripts-list", response_class=HTMLResponse)
def partial_scripts_list(request: Request, db: Session = Depends(get_db)):
    scripts = ScriptService.get_all_scripts(db)
    return templates.TemplateResponse("components/scripts_list_table.html", {
        "request": request,
        "scripts": scripts
    })

@router.get("/scripts/new", response_class=HTMLResponse)
def new_script_view(request: Request):
    plugins = {p_id: p.metadata for p_id, p in registry.list_plugins().items()}
    return templates.TemplateResponse("script_form.html", {
        "request": request,
        "plugins": plugins
    })

@router.post("/web/scripts/create")
def create_script_from_form(
    name: str = Form(...),
    description: Optional[str] = Form(None),
    plugin_type: str = Form(...),
    cron_expression: str = Form("*/30 * * * *"),
    cfg_item_name: str = Form(...),
    cfg_wear: str = Form("Factory New"),
    cfg_is_stattrak: Optional[str] = Form(None),
    cfg_target_price: Optional[float] = Form(None),
    cfg_currency: str = Form("EUR"),
    db: Session = Depends(get_db)
):
    plugin_config = {
        "item_name": cfg_item_name,
        "wear": cfg_wear,
        "is_stattrak": True if cfg_is_stattrak in ["on", "true", "1", "True"] else False,
        "target_price": cfg_target_price,
        "currency": cfg_currency
    }

    script_in = ScriptCreate(
        name=name,
        description=description,
        plugin_type=plugin_type,
        cron_expression=cron_expression,
        config=plugin_config
    )
    new_script = ScriptService.create_script(db, script_in)
    return RedirectResponse(url=f"/scripts/{new_script.id}", status_code=303)

@router.get("/scripts/{script_id}", response_class=HTMLResponse)
def script_detail_view(request: Request, script_id: int, db: Session = Depends(get_db)):
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")

    executions = ScriptService.get_executions_for_script(db, script_id, limit=30)
    latest_execution = executions[0] if executions else None

    # Preparar series de datos para Chart.js (SkinsMonkey vs Steam)
    chart_data = []
    for exec in reversed(executions):
        if exec.result and isinstance(exec.result, dict) and "data" in exec.result:
            data = exec.result["data"]
            sm_p = data.get("skinsmonkey_price") or data.get("price")
            st_p = data.get("steam_price") or data.get("price")
            if sm_p is not None:
                chart_data.append({
                    "date": exec.started_at.strftime("%d/%m %H:%M"),
                    "price_sm": round(float(sm_p), 2),
                    "price_steam": round(float(st_p), 2) if st_p else round(float(sm_p), 2)
                })

    return templates.TemplateResponse("script_detail.html", {
        "request": request,
        "script": script,
        "executions": executions,
        "latest_execution": latest_execution,
        "chart_data": chart_data
    })

@router.get("/scripts/{script_id}/edit", response_class=HTMLResponse)
def edit_script_view(request: Request, script_id: int, db: Session = Depends(get_db)):
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    plugins = {p_id: p.metadata for p_id, p in registry.list_plugins().items()}
    return templates.TemplateResponse("script_form.html", {
        "request": request,
        "plugins": plugins,
        "script": script
    })

@router.post("/web/scripts/{script_id}/edit")
def update_script_from_form(
    script_id: int,
    name: str = Form(...),
    description: Optional[str] = Form(None),
    cron_expression: str = Form("*/30 * * * *"),
    cfg_item_name: str = Form(...),
    cfg_wear: str = Form("Factory New"),
    cfg_is_stattrak: Optional[str] = Form(None),
    cfg_target_price: Optional[float] = Form(None),
    cfg_currency: str = Form("EUR"),
    db: Session = Depends(get_db)
):
    plugin_config = {
        "item_name": cfg_item_name,
        "wear": cfg_wear,
        "is_stattrak": True if cfg_is_stattrak in ["on", "true", "1", "True"] else False,
        "target_price": cfg_target_price,
        "currency": cfg_currency
    }

    script_update = ScriptUpdate(
        name=name,
        description=description,
        cron_expression=cron_expression,
        config=plugin_config
    )
    ScriptService.update_script(db, script_id, script_update)
    return RedirectResponse(url=f"/scripts/{script_id}", status_code=303)

@router.post("/web/scripts/{script_id}/toggle", response_class=HTMLResponse)
def toggle_script_web(request: Request, script_id: int, db: Session = Depends(get_db)):
    ScriptService.toggle_state(db, script_id)
    scripts = ScriptService.get_all_scripts(db)
    return templates.TemplateResponse("components/scripts_list_table.html", {
        "request": request,
        "scripts": scripts
    })

@router.post("/web/scripts/{script_id}/delete")
def delete_script_web(script_id: int, db: Session = Depends(get_db)):
    ScriptService.delete_script(db, script_id)
    return RedirectResponse(url="/", status_code=303)
