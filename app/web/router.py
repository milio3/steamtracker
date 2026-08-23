import json
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.execution import Execution
from app.services.script_service import ScriptService, translate_cron_to_human, CATEGORY_COLORS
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
    categories = ScriptService.get_all_categories(db)
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "scripts": scripts,
            "metrics": metrics,
            "categories": categories
        }
    )

@router.get("/partials/scripts-list", response_class=HTMLResponse)
def partial_scripts_list(request: Request, db: Session = Depends(get_db)):
    metrics = ScriptService.get_dashboard_metrics(db)
    return templates.TemplateResponse(
        request=request,
        name="components/scripts_list_table.html",
        context={
            "metrics": metrics
        }
    )

@router.get("/api/categories", response_model=List[str])
def api_get_categories(db: Session = Depends(get_db)):
    return ScriptService.get_all_categories(db)

@router.get("/api/categories-detailed")
def api_get_categories_detailed(db: Session = Depends(get_db)):
    return ScriptService.get_all_categories_data(db)

@router.post("/web/categories/create")
def create_category_web(name: str = Form(...), color: str = Form("sky"), request: Request = None, db: Session = Depends(get_db)):
    ScriptService.create_category(db, name, color)
    referer = request.headers.get("referer", "/") if request else "/"
    return RedirectResponse(url=referer, status_code=303)

@router.post("/web/categories/rename")
def rename_category_web(old_name: str = Form(...), new_name: str = Form(...), color: Optional[str] = Form(None), request: Request = None, db: Session = Depends(get_db)):
    ScriptService.rename_category(db, old_name, new_name, color)
    referer = request.headers.get("referer", "/") if request else "/"
    return RedirectResponse(url=referer, status_code=303)

@router.post("/web/categories/delete")
def delete_category_web(name: str = Form(...), request: Request = None, db: Session = Depends(get_db)):
    ScriptService.delete_category(db, name)
    referer = request.headers.get("referer", "/") if request else "/"
    return RedirectResponse(url=referer, status_code=303)

@router.get("/scripts/new", response_class=HTMLResponse)
def new_script_view(request: Request, db: Session = Depends(get_db)):
    categories = ScriptService.get_all_categories(db)
    return templates.TemplateResponse(
        request=request,
        name="script_form.html",
        context={
            "script": None,
            "categories": categories
        }
    )

@router.post("/web/scripts/create")
def create_script_from_form(
    request: Request,
    steam_url: str = Form(...),
    name: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    cron_expression: str = Form("*/30 * * * *"),
    target_price: Optional[float] = Form(None),
    target_price_condition: str = Form("lte"),
    currency: str = Form("EUR"),
    db: Session = Depends(get_db)
):
    plugin_config = {
        "steam_url": steam_url.strip(),
        "target_price": target_price,
        "target_price_condition": target_price_condition,
        "currency": currency
    }

    try:
        script_in = ScriptCreate(
            name=name.strip() if name and name.strip() else "Nuevo Objeto",
            category=category.strip() if category and category.strip() else "Sin categorizar",
            plugin_type="steam_market",
            cron_expression=cron_expression,
            config=plugin_config
        )
        new_script = ScriptService.create_script(db, script_in)
        return RedirectResponse(url=f"/scripts/{new_script.id}", status_code=303)
    except ValueError as e:
        categories = ScriptService.get_all_categories(db)
        return templates.TemplateResponse(
            request=request,
            name="script_form.html",
            context={
                "error": str(e),
                "categories": categories,
                "form_data": {
                    "steam_url": steam_url,
                    "name": name,
                    "category": category,
                    "cron_expression": cron_expression,
                    "target_price": target_price,
                    "target_price_condition": target_price_condition,
                    "currency": currency
                }
            },
            status_code=400
        )

@router.get("/scripts/{script_id}", response_class=HTMLResponse)
def script_detail_view(request: Request, script_id: int, page: int = 1, db: Session = Depends(get_db)):
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento.")

    all_executions = db.query(Execution).filter(
        Execution.script_id == script_id
    ).order_by(Execution.started_at.desc()).all()

    total_executions = len(all_executions)
    per_page = 10
    total_pages = max(1, (total_executions + per_page - 1) // per_page)
    current_page = max(1, min(page, total_pages))

    start_idx = (current_page - 1) * per_page
    paginated_executions = all_executions[start_idx:start_idx + per_page]

    # Construir lista con numeración relativa al objeto (#1 es la primera histórica, #N la última)
    executions_with_relative_num = []
    for i, ex in enumerate(paginated_executions):
        relative_num = total_executions - (start_idx + i)
        executions_with_relative_num.append({
            "execution": ex,
            "relative_num": relative_num
        })

    latest_execution = all_executions[0] if all_executions else None
    metrics = ScriptService.get_dashboard_metrics(db)

    chart_data = []
    for exec in reversed(all_executions[:30]):
        if exec.result and isinstance(exec.result, dict) and "data" in exec.result:
            data = exec.result["data"]
            price = data.get("lowest_price") or data.get("price")
            if price is not None:
                chart_data.append({
                    "date": exec.started_at.strftime("%d/%m/%Y %H:%M"),
                    "price": round(float(price), 2)
                })

    freq_human = translate_cron_to_human(script.cron_expression)

    return templates.TemplateResponse(
        request=request,
        name="script_detail.html",
        context={
            "script": script,
            "executions_list": executions_with_relative_num,
            "total_executions": total_executions,
            "current_page": current_page,
            "total_pages": total_pages,
            "latest_execution": latest_execution,
            "chart_data": chart_data,
            "freq_human": freq_human,
            "metrics": metrics
        }
    )

@router.get("/scripts/{script_id}/edit", response_class=HTMLResponse)
def edit_script_view(request: Request, script_id: int, db: Session = Depends(get_db)):
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Objeto no encontrado")
    categories = ScriptService.get_all_categories(db)
    metrics = ScriptService.get_dashboard_metrics(db)
    return templates.TemplateResponse(
        request=request,
        name="script_form.html",
        context={
            "script": script,
            "categories": categories,
            "metrics": metrics
        }
    )

@router.post("/web/scripts/{script_id}/edit")
def update_script_from_form(
    request: Request,
    script_id: int,
    steam_url: str = Form(...),
    name: str = Form(...),
    category: Optional[str] = Form(None),
    cron_expression: str = Form("*/30 * * * *"),
    target_price: Optional[float] = Form(None),
    target_price_condition: str = Form("lte"),
    currency: str = Form("EUR"),
    db: Session = Depends(get_db)
):
    plugin_config = {
        "steam_url": steam_url.strip(),
        "target_price": target_price,
        "target_price_condition": target_price_condition,
        "currency": currency
    }

    try:
        script_update = ScriptUpdate(
            name=name,
            category=category.strip() if category and category.strip() else "Sin categorizar",
            cron_expression=cron_expression,
            config=plugin_config
        )
        ScriptService.update_script(db, script_id, script_update)
        return RedirectResponse(url=f"/scripts/{script_id}", status_code=303)
    except ValueError as e:
        script = ScriptService.get_script_by_id(db, script_id)
        categories = ScriptService.get_all_categories(db)
        metrics = ScriptService.get_dashboard_metrics(db)
        return templates.TemplateResponse(
            request=request,
            name="script_form.html",
            context={
                "script": script,
                "categories": categories,
                "metrics": metrics,
                "error": str(e)
            },
            status_code=400
        )

@router.post("/web/scripts/{script_id}/move-category")
def move_script_category_web(script_id: int, request: Request, category: str = Form(...), db: Session = Depends(get_db)):
    ScriptService.update_script_category(db, script_id, category)
    metrics = ScriptService.get_dashboard_metrics(db)
    return templates.TemplateResponse(
        request=request,
        name="components/scripts_list_table.html",
        context={
            "metrics": metrics
        }
    )

@router.post("/web/scripts/{script_id}/toggle", response_class=HTMLResponse)
def toggle_script_web(request: Request, script_id: int, db: Session = Depends(get_db)):
    ScriptService.toggle_state(db, script_id)
    return HTMLResponse(
        content="<span>OK</span>",
        headers={"HX-Refresh": "true"}
    )

@router.post("/web/scripts/{script_id}/delete")
def delete_script_web(script_id: int, db: Session = Depends(get_db)):
    ScriptService.delete_script(db, script_id)
    return RedirectResponse(url="/", status_code=303)

@router.post("/web/executions/{execution_id}/delete")
def delete_execution_web(execution_id: int, request: Request, db: Session = Depends(get_db)):
    ScriptService.delete_execution(db, execution_id)
    referer = request.headers.get("referer", "/")
    return RedirectResponse(url=referer, status_code=303)
