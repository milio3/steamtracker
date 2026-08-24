import json
import asyncio
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from app.database.session import get_db, SessionLocal
from app.schemas.item import TrackedItemCreate, TrackedItemUpdate, TrackedItemResponse
from app.schemas.check import PriceCheckResponse
from app.services.item_service import ItemService
from app.worker.runner import execute_check
from app.auth.deps import authenticate_user

router = APIRouter(prefix="/api/items", tags=["Objetos de Seguimiento"], dependencies=[Depends(authenticate_user)])

@router.get("/", response_model=List[TrackedItemResponse])
def list_items(db: Session = Depends(get_db)):
    return ItemService.get_all_items(db)

@router.post("/", response_model=TrackedItemResponse)
def create_item(item_in: TrackedItemCreate, db: Session = Depends(get_db)):
    try:
        return ItemService.create_item(db, item_in)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/{item_id}", response_model=TrackedItemResponse)
def get_item(item_id: int, db: Session = Depends(get_db)):
    item = ItemService.get_item_by_id(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento")
    return item

@router.put("/{item_id}", response_model=TrackedItemResponse)
def update_item(item_id: int, item_in: TrackedItemUpdate, db: Session = Depends(get_db)):
    item = ItemService.update_item(db, item_id, item_in)
    if not item:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento")
    return item

@router.delete("/{item_id}")
def delete_item(item_id: int, db: Session = Depends(get_db)):
    success = ItemService.delete_item(db, item_id)
    if not success:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento")
    return {"message": "Objeto eliminado de la lista de seguimiento con éxito"}

@router.post("/{item_id}/toggle", response_model=TrackedItemResponse)
def toggle_item_state(item_id: int, db: Session = Depends(get_db)):
    item = ItemService.toggle_state(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Objeto no encontrado")
    return item

@router.post("/{item_id}/run")
def run_item_now(item_id: int, db: Session = Depends(get_db)):
    """Ejecuta sincrónicamente una comprobación y devuelve JSON."""
    item = ItemService.get_item_by_id(db, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Objeto no encontrado")
    
    check = execute_check(db, item_id, trigger_type="MANUAL")
    return {
        "success": check.status == "SUCCESS" if check else False,
        "item_id": item_id,
        "market_hash_name": item.market_hash_name,
        "name": item.market_hash_name,
        "result": check.result if check else None,
        "error": check.error_message if check else "No se pudo ejecutar"
    }

@router.get("/{item_id}/checks", response_model=List[PriceCheckResponse])
def get_item_checks(item_id: int, db: Session = Depends(get_db)):
    return ItemService.get_checks_for_item(db, item_id)

# --- Endpoint de Comprobación Masiva con Server-Sent Events (SSE) ---
@router.get("/check/all/stream")
async def stream_check_all_items():
    """
    Transmite en tiempo real el progreso paso a paso de la comprobación
    de todos los objetos activos en SteamTracker vía Server-Sent Events.
    """
    async def event_generator():
        with SessionLocal() as db:
            items = ItemService.get_all_items(db)
            total = len(items)

        yield f"data: {json.dumps({'type': 'init', 'total': total, 'message': f'Iniciando comprobación de {total} objetos...'})}\n\n"
        await asyncio.sleep(0.2)

        for idx, it in enumerate(items, 1):
            start_msg = f'Consultando Steam Market para "{it.market_hash_name}"...'
            yield f"data: {json.dumps({'type': 'step_start', 'current': idx, 'total': total, 'item_id': it.item_id, 'name': it.market_hash_name, 'message': start_msg})}\n\n"
            await asyncio.sleep(0.3)

            # Ejecutar en hilo de fondo sincrónico
            def run_single(it_id):
                with SessionLocal() as db_session:
                    return execute_check(db_session, it_id, trigger_type="MANUAL")

            check = await asyncio.to_thread(run_single, it.item_id)
            
            price_str = "No disponible"
            listings_str = ""
            status_ok = False
            if check and check.status == "SUCCESS" and check.result and "data" in check.result:
                d = check.result["data"]
                status_ok = True
                p_val = d.get("lowest_price") or d.get("price")
                curr = d.get("currency", "EUR")
                if p_val:
                    price_str = f"{p_val:.2f} {curr}".replace(".", ",")
                if d.get("listings_count"):
                    listings_str = f" ({d.get('listings_count')} en venta)"

            msg = f"✓ {it.market_hash_name}: {price_str}{listings_str}" if status_ok else f"⚠ {it.market_hash_name}: Error al consultar precio"

            yield f"data: {json.dumps({'type': 'step_done', 'current': idx, 'total': total, 'item_id': it.item_id, 'name': it.market_hash_name, 'price': price_str, 'success': status_ok, 'message': msg})}\n\n"
            await asyncio.sleep(0.4)

        yield f"data: {json.dumps({'type': 'finished', 'total': total, 'message': '¡Comprobación masiva completada con éxito!'})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")
