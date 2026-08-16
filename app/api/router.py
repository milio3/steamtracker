from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from app.database.session import get_db, SessionLocal
from app.schemas.script import ScriptCreate, ScriptUpdate, ScriptResponse
from app.schemas.execution import ExecutionResponse
from app.services.script_service import ScriptService
from app.worker.runner import execute_script
from app.plugins.registry import registry
from app.auth.deps import authenticate_user

router = APIRouter(prefix="/api/scripts", tags=["Objetos de Seguimiento"], dependencies=[Depends(authenticate_user)])

@router.get("/", response_model=List[ScriptResponse])
def list_scripts(db: Session = Depends(get_db)):
    return ScriptService.get_all_scripts(db)

@router.post("/", response_model=ScriptResponse)
def create_script(script_in: ScriptCreate, db: Session = Depends(get_db)):
    try:
        return ScriptService.create_script(db, script_in)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/plugins", response_model=Dict[str, Any])
def list_available_plugins():
    plugins = registry.list_plugins()
    return {
        plugin_id: {
            "id": p.metadata.id,
            "name": p.metadata.name,
            "description": p.metadata.description,
            "version": p.metadata.version,
            "fields": p.metadata.config_schema_fields
        }
        for plugin_id, p in plugins.items()
    }

@router.get("/{script_id}", response_model=ScriptResponse)
def get_script(script_id: int, db: Session = Depends(get_db)):
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento")
    return script

@router.put("/{script_id}", response_model=ScriptResponse)
def update_script(script_id: int, script_in: ScriptUpdate, db: Session = Depends(get_db)):
    script = ScriptService.update_script(db, script_id, script_in)
    if not script:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento")
    return script

@router.delete("/{script_id}")
def delete_script(script_id: int, db: Session = Depends(get_db)):
    success = ScriptService.delete_script(db, script_id)
    if not success:
        raise HTTPException(status_code=404, detail="Objeto no encontrado en la lista de seguimiento")
    return {"message": "Objeto eliminado de la lista de seguimiento con éxito"}

@router.post("/{script_id}/toggle", response_model=ScriptResponse)
def toggle_script_state(script_id: int, db: Session = Depends(get_db)):
    script = ScriptService.toggle_state(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    return script

@router.post("/{script_id}/run")
def run_script_now(script_id: int, db: Session = Depends(get_db)):
    """
    Ejecuta el script sincrónicamente para HTMX y devuelve el HTML de refresco instantáneo.
    """
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    
    execution = execute_script(db, script_id, trigger_type="MANUAL")
    # Devolver encabezado HX-Refresh para recargar automáticamente la página y mostrar resultados
    return HTMLResponse(
        content="<span>Ejecutado con éxito</span>",
        headers={"HX-Refresh": "true"}
    )

@router.get("/{script_id}/executions", response_model=List[ExecutionResponse])
def get_script_executions(script_id: int, db: Session = Depends(get_db)):
    return ScriptService.get_executions_for_script(db, script_id)
