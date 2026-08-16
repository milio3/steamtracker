from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import List, Dict, Any

from app.database.session import get_db
from app.schemas.script import ScriptCreate, ScriptUpdate, ScriptResponse
from app.schemas.execution import ExecutionResponse
from app.services.script_service import ScriptService
from app.worker.runner import execute_script
from app.plugins.registry import registry
from app.auth.deps import authenticate_user

router = APIRouter(prefix="/api/scripts", tags=["Scripts"], dependencies=[Depends(authenticate_user)])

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
        raise HTTPException(status_code=404, detail="Script no encontrado")
    return script

@router.put("/{script_id}", response_model=ScriptResponse)
def update_script(script_id: int, script_in: ScriptUpdate, db: Session = Depends(get_db)):
    script = ScriptService.update_script(db, script_id, script_in)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    return script

@router.delete("/{script_id}")
def delete_script(script_id: int, db: Session = Depends(get_db)):
    success = ScriptService.delete_script(db, script_id)
    if not success:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    return {"message": "Script eliminado con éxito"}

@router.post("/{script_id}/toggle", response_model=ScriptResponse)
def toggle_script_state(script_id: int, db: Session = Depends(get_db)):
    script = ScriptService.toggle_state(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    return script

@router.post("/{script_id}/run", response_model=Dict[str, Any])
def run_script_now(script_id: int, background_tasks: BackgroundTasks, db: Session = Depends(get_db)):
    script = ScriptService.get_script_by_id(db, script_id)
    if not script:
        raise HTTPException(status_code=404, detail="Script no encontrado")
    
    # Ejecutamos de forma asíncrona mediante BackgroundTasks de FastAPI
    background_tasks.add_task(execute_script, db, script_id)
    return {"message": "Ejecución iniciada en segundo plano", "script_id": script_id}

@router.get("/{script_id}/executions", response_model=List[ExecutionResponse])
def get_script_executions(script_id: int, db: Session = Depends(get_db)):
    return ScriptService.get_executions_for_script(db, script_id)
