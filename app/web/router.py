import json
import re
from pathlib import Path
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Request, Depends, Form, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.check import PriceCheck
from app.services.item_service import ItemService, translate_cron_to_human, CATEGORY_COLORS
from app.schemas.item import TrackedItemCreate, TrackedItemUpdate
from app.auth.deps import authenticate_user

router = APIRouter(include_in_schema=False, dependencies=[Depends(authenticate_user)])

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

@router.get("/", response_class=HTMLResponse)
@router.head("/", response_class=HTMLResponse)
def index_view(request: Request, db: Session = Depends(get_db)):
    items = ItemService.get_all_items(db)
    metrics = ItemService.get_dashboard_metrics(db)
    categories = ItemService.get_all_categories(db)
    return templates.TemplateResponse(
        request=request,
        name="dashboard.html",
        context={
            "items": items,
            "metrics": metrics,
            "categories": categories
        }
    )

@router.get("/partials/items-list", response_class=HTMLResponse)
def partial_items_list(request: Request, db: Session = Depends(get_db)):
    metrics = ItemService.get_dashboard_metrics(db)
    return templates.TemplateResponse(
        request=request,
        name="components/items_list_table.html",
        context={
            "metrics": metrics
        }
    )

@router.get("/api/categories", response_model=List[str])
def api_get_categories(db: Session = Depends(get_db)):
    return ItemService.get_all_categories(db)

@router.get("/api/categories-detailed")
def api_get_categories_detailed(db: Session = Depends(get_db)):
    return ItemService.get_all_categories_data(db)

@router.post("/web/categories/create")
def create_category_web(name: str = Form(...), color: str = Form("sky"), request: Request = None, db: Session = Depends(get_db)):
    ItemService.create_category(db, name, color)
    referer = request.headers.get("referer", "/") if request else "/"
    return RedirectResponse(url=referer, status_code=303)

@router.post("/web/categories/rename")
def rename_category_web(old_name: str = Form(...), new_name: str = Form(...), color: Optional[str] = Form(None), request: Request = None, db: Session = Depends(get_db)):
    ItemService.rename_category(db, old_name, new_name, color)
    referer = request.headers.get("referer", "/") if request else "/"
    return RedirectResponse(url=referer, status_code=303)

@router.post("/web/categories/delete")
def delete_category_web(name: str = Form(...), request: Request = None, db: Session = Depends(get_db)):
    ItemService.delete_category(db, name)
    referer = request.headers.get("referer", "/") if request else "/"
    return RedirectResponse(url=referer, status_code=303)

@router.get("/web/categories/data")
def get_categories_data_json(db: Session = Depends(get_db)):
    grouped_data, _ = ItemService.get_grouped_items_with_metrics(db)
    result = {}
    for cat_name, cat_val in grouped_data.items():
        result[cat_name] = {
            "color": cat_val["color"],
            "style": cat_val["style"],
            "items": [
                {
                    "item_id": item_dict["item"].item_id,
                    "market_hash_name": item_dict["item"].market_hash_name,
                    "state": item_dict["item"].state,
                    "cron_expression": item_dict["item"].cron_expression,
                    "freq_human": item_dict["freq_human"],
                    "target_price": item_dict["item"].target_price,
                    "target_price_condition": item_dict["item"].target_price_condition,
                    "currency": item_dict["item"].currency,
                    "steam_url": item_dict["item"].steam_url,
                    "item_icon_url": item_dict["item"].item_icon_url,
                    "current_price": item_dict["current_price"],
                    "listings_count": item_dict.get("listings_count"),
                    "volume": item_dict.get("volume"),
                    "latest_check": {
                        "status": item_dict["latest_check"].status,
                        "finished_at": item_dict["latest_check"].finished_at.strftime('%d/%m/%Y %H:%M:%S') if item_dict["latest_check"].finished_at else None,
                        "result": item_dict["latest_check"].result
                    } if item_dict["latest_check"] else None
                }
                for item_dict in cat_val["items"]
            ]
        }
    return JSONResponse(content=result)

@router.post("/web/items/create")
def create_item_from_form(
    request: Request,
    steam_url: str = Form(...),
    category: Optional[str] = Form(None),
    cron_expression: str = Form("*/30 * * * *"),
    target_price: Optional[str] = Form(None),
    target_price_condition: str = Form("lte"),
    currency: Optional[str] = Form(None),
    name: Optional[str] = Form(None),
    description: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    parsed_target_price = None
    if target_price:
        target_price_clean = re.sub(r"[^\d,\.]", "", str(target_price)).replace(",", ".")
        if target_price_clean:
            try:
                parsed_target_price = float(target_price_clean)
            except ValueError:
                raise ValueError("El precio objetivo debe ser un número válido")

    final_currency = currency.strip().upper() if currency and currency.strip() else "EUR"

    try:
        item_in = TrackedItemCreate(
            market_hash_name=name.strip() if name and name.strip() else None,
            description=description.strip() if description and description.strip() else None,
            steam_url=steam_url.strip(),
            category=category.strip() if category and category.strip() else None,
            cron_expression=cron_expression,
            target_price=parsed_target_price,
            target_price_condition=target_price_condition if target_price_condition in ["lte", "gte"] else "lte",
            currency=final_currency
        )
        ItemService.create_item(db, item_in)
        return RedirectResponse(url="/", status_code=303)
    except ValueError as e:
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"success": False, "error": str(e)}, status_code=400)
        return RedirectResponse(url="/", status_code=303)

@router.get("/partials/items/{item_id}/modal", response_class=HTMLResponse)
def partial_item_modal_view(request: Request, item_id: int, db: Session = Depends(get_db)):
    item = ItemService.get_item_by_id(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Objeto no encontrado")

    all_checks = ItemService.get_checks_for_item(db, item_id, limit=200)
    total_checks = len(all_checks)
    success_checks = sum(1 for c in all_checks if c.status == "SUCCESS")
    error_checks = sum(1 for c in all_checks if c.status == "ERROR")
    categories = ItemService.get_all_categories(db)
    
    cond = item.target_price_condition or "lte"
    target_p = item.target_price

    checks_with_relative_num = []
    for i, chk in enumerate(all_checks[:3]):
        relative_num = total_checks - i
        trend = "equal"
        cur_p = chk.result.get("data", {}).get("price") if (chk.result and isinstance(chk.result, dict) and "data" in chk.result) else None
        
        if cur_p is not None and (i + 1) < total_checks:
            prev_chk = all_checks[i + 1]
            if prev_chk.result and isinstance(prev_chk.result, dict) and "data" in prev_chk.result:
                prev_p = prev_chk.result["data"].get("price")
                if prev_p is not None:
                    try:
                        if float(cur_p) > float(prev_p):
                            trend = "up"
                        elif float(cur_p) < float(prev_p):
                            trend = "down"
                        else:
                            trend = "equal"
                    except (ValueError, TypeError):
                        trend = "equal"

        is_good = False
        if cur_p is not None and target_p is not None:
            try:
                if (cond == "gte" and float(cur_p) >= float(target_p)) or (cond != "gte" and float(cur_p) <= float(target_p)):
                    is_good = True
            except (ValueError, TypeError):
                is_good = False

        checks_with_relative_num.append({
            "check": chk,
            "relative_num": relative_num,
            "trend": trend,
            "is_good": is_good
        })

    latest_check = all_checks[0] if all_checks else None
    chart_labels = []
    chart_prices = []
    for chk in reversed(all_checks[:24]):
        if chk.result and isinstance(chk.result, dict) and "data" in chk.result:
            p = chk.result["data"].get("lowest_price") or chk.result["data"].get("price")
            if p is not None:
                try:
                    chart_labels.append(chk.started_at.strftime("%d/%m %H:%M"))
                    chart_prices.append(float(p))
                except (ValueError, TypeError):
                    pass

    latest_alert = item.alerts[0] if item.alerts else None

    return templates.TemplateResponse(
        request=request,
        name="components/item_detail_modal.html",
        context={
            "item": item,
            "latest_check": latest_check,
            "latest_alert": latest_alert,
            "checks_list": checks_with_relative_num,
            "total_checks": total_checks,
            "success_checks": success_checks,
            "error_checks": error_checks,
            "chart_labels": chart_labels,
            "chart_prices": chart_prices,
            "target_price": target_p,
            "categories": categories,
            "cond": cond,
            "freq_human": translate_cron_to_human(item.cron_expression)
        }
    )

@router.post("/web/items/{item_id}/edit")
def update_item_from_form(
    request: Request,
    item_id: int,
    steam_url: Optional[str] = Form(None),
    name: Optional[str] = Form(None),
    category: Optional[str] = Form(None),
    cron_expression: Optional[str] = Form("*/30 * * * *"),
    target_price: Optional[str] = Form(None),
    target_price_condition: Optional[str] = Form("lte"),
    currency: Optional[str] = Form(None),
    telegram_notifications_enabled: Optional[str] = Form(None),
    alert_cooldown: Optional[str] = Form("1d"),
    db: Session = Depends(get_db)
):
    current_item = ItemService.get_item_by_id(db, item_id)
    if not current_item:
        raise HTTPException(status_code=404, detail="Objeto no encontrado")
        
    final_steam_url = steam_url.strip() if steam_url and steam_url.strip() else current_item.steam_url
    final_name = name.strip() if name and name.strip() else current_item.market_hash_name
    final_category = category.strip() if category and category.strip() else (current_item.category_rel.cat_name if current_item.category_rel else None)
    final_cron = cron_expression.strip() if cron_expression and cron_expression.strip() else current_item.cron_expression
    final_cond = target_price_condition if target_price_condition in ["lte", "gte"] else current_item.target_price_condition
    final_telegram_enabled = True if telegram_notifications_enabled in ["true", "on", "1", "True", True] else False
    final_cooldown = alert_cooldown.strip() if alert_cooldown and alert_cooldown.strip() else "1d"

    parsed_target_price = None
    if target_price:
        clean_tp = re.sub(r"[^\d,\.]", "", str(target_price)).replace(",", ".")
        if clean_tp:
            try:
                parsed_target_price = float(clean_tp)
            except ValueError:
                parsed_target_price = None

    final_currency = currency.strip().upper() if currency and currency.strip() else current_item.currency

    try:
        item_update = TrackedItemUpdate(
            market_hash_name=final_name,
            steam_url=final_steam_url,
            category=final_category,
            cron_expression=final_cron,
            target_price=parsed_target_price,
            target_price_condition=final_cond,
            currency=final_currency,
            telegram_notifications_enabled=final_telegram_enabled,
            alert_cooldown=final_cooldown
        )
        ItemService.update_item(db, item_id, item_update)
        
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"success": True, "message": "Cambios guardados correctamente"})
            
        return RedirectResponse(url="/", status_code=303)
    except Exception as e:
        if request.headers.get("x-requested-with") == "XMLHttpRequest" or "application/json" in request.headers.get("accept", ""):
            return JSONResponse({"success": False, "error": str(e)}, status_code=400)
            
        return RedirectResponse(url="/", status_code=303)

@router.post("/web/items/{item_id}/move-category")
def move_item_category_web(item_id: int, request: Request, category: str = Form(...), db: Session = Depends(get_db)):
    ItemService.update_item_category(db, item_id, category)
    metrics = ItemService.get_dashboard_metrics(db)
    return templates.TemplateResponse(
        request=request,
        name="components/items_list_table.html",
        context={
            "metrics": metrics
        }
    )

@router.post("/web/items/{item_id}/toggle", response_class=HTMLResponse)
def toggle_item_web(request: Request, item_id: int, db: Session = Depends(get_db)):
    ItemService.toggle_state(db, item_id)
    return HTMLResponse(
        content="<span>OK</span>",
        headers={"HX-Refresh": "true"}
    )

@router.post("/web/items/{item_id}/delete")
def delete_item_web(item_id: int, request: Request, db: Session = Depends(get_db)):
    ItemService.delete_item(db, item_id)
    if request.headers.get("x-requested-with") == "XMLHttpRequest" or "application/json" in request.headers.get("accept", ""):
        return JSONResponse({"success": True, "message": "Objeto eliminado correctamente"})
    return RedirectResponse(url="/", status_code=303)

@router.post("/web/checks/{check_id}/delete")
def delete_check_web(check_id: int, request: Request, db: Session = Depends(get_db)):
    ItemService.delete_check(db, check_id)
    referer = request.headers.get("referer", "/")
    return RedirectResponse(url=referer, status_code=303)
