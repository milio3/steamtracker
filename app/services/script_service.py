import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.script import Script, ScriptState
from app.models.execution import Execution
from app.schemas.script import ScriptCreate, ScriptUpdate
from app.plugins.registry import registry
from app.worker.runner import compute_next_run
from app.services.steam_market import verify_steam_market_item

def translate_cron_to_human(cron_expr: str) -> str:
    """Traduce expresiones CRON comunes a formato legible en español."""
    expr = cron_expr.strip()
    cron_map = {
        "*/5 * * * *": "Cada 5 min",
        "*/10 * * * *": "Cada 10 min",
        "*/15 * * * *": "Cada 15 min",
        "*/30 * * * *": "Cada 30 min",
        "0 * * * *": "Cada 1 hora",
        "0 */2 * * *": "Cada 2 horas",
        "0 */4 * * *": "Cada 4 horas",
        "0 */8 * * *": "Cada 8 horas",
        "0 */12 * * *": "Cada 12 horas",
        "0 0 * * *": "Cada 1 día",
        "0 0 * * 0": "Cada 1 semana",
    }
    if expr in cron_map:
        return cron_map[expr]
    
    # Intérprete heurístico simple para otros casos
    parts = expr.split()
    if len(parts) == 5:
        m, h, dom, mon, dow = parts
        if m.startswith("*/") and h == "*" and dom == "*":
            return f"Cada {m[2:]} min"
        if m == "0" and h.startswith("*/") and dom == "*":
            return f"Cada {h[2:]} horas"
        if m == "0" and h == "0" and dom.startswith("*/"):
            return f"Cada {dom[2:]} días"
            
    return expr

class ScriptService:

    @staticmethod
    def get_all_scripts(db: Session) -> List[Script]:
        return db.query(Script).order_by(Script.id.desc()).all()

    @staticmethod
    def get_script_by_id(db: Session, script_id: int) -> Optional[Script]:
        return db.query(Script).filter(Script.id == script_id).first()

    @staticmethod
    def get_all_categories(db: Session) -> List[str]:
        """Obtiene la lista única de todas las categorías existentes."""
        categories = db.query(Script.category).distinct().all()
        cat_list = [c[0] for c in categories if c[0]]
        if "Sin categorizar" not in cat_list:
            cat_list.append("Sin categorizar")
        return cat_list

    @staticmethod
    def create_script(db: Session, script_in: ScriptCreate) -> Script:
        steam_url = script_in.config.get("steam_url")
        if not steam_url:
            raise ValueError("Debes proporcionar el enlace del objeto en Steam Community Market.")

        currency = script_in.config.get("currency", "EUR")
        verification = verify_steam_market_item(steam_url, currency=currency)
        if not verification.get("exists"):
            raise ValueError(f"El objeto no pudo ser verificado en Steam Market: {verification.get('error', 'Enlace no válido.')}")

        enriched_config = dict(script_in.config)
        enriched_config["market_hash_name"] = verification.get("market_hash_name")
        enriched_config["appid"] = verification.get("appid", 730)
        enriched_config["game_name"] = verification.get("game_name", "Steam Game")
        enriched_config["item_icon_url"] = verification.get("item_icon_url")
        enriched_config["steam_url"] = verification.get("market_url", steam_url)
        enriched_config["currency"] = currency

        name = script_in.name.strip()
        if not name or name.lower() in ["nuevo objeto", "steam item", ""]:
            name = verification.get("item_title", verification.get("market_hash_name"))

        category = (script_in.category or "").strip()
        if not category:
            category = "Sin categorizar"

        db_script = Script(
            name=name,
            description=script_in.description or f"Tracking Steam Market ({verification.get('market_hash_name')})",
            category=category,
            plugin_type=script_in.plugin_type,
            cron_expression=script_in.cron_expression,
            config=enriched_config,
            state=ScriptState.ACTIVE,
            next_run_at=compute_next_run(script_in.cron_expression)
        )
        db.add(db_script)
        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def update_script(db: Session, script_id: int, script_in: ScriptUpdate) -> Optional[Script]:
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return None

        update_data = script_in.model_dump(exclude_unset=True)

        if "config" in update_data and update_data["config"] is not None:
            steam_url = update_data["config"].get("steam_url")
            if steam_url:
                currency = update_data["config"].get("currency", "EUR")
                verification = verify_steam_market_item(steam_url, currency=currency)
                if not verification.get("exists"):
                    raise ValueError(f"Error al verificar en Steam Market: {verification.get('error')}")
                update_data["config"]["market_hash_name"] = verification.get("market_hash_name")
                update_data["config"]["appid"] = verification.get("appid", 730)
                update_data["config"]["game_name"] = verification.get("game_name", "Steam Game")
                update_data["config"]["item_icon_url"] = verification.get("item_icon_url")
                update_data["config"]["steam_url"] = verification.get("market_url", steam_url)

        if "category" in update_data:
            cat_val = (update_data["category"] or "").strip()
            update_data["category"] = cat_val if cat_val else "Sin categorizar"

        if "cron_expression" in update_data and update_data["cron_expression"]:
            if db_script.state == ScriptState.ACTIVE:
                db_script.next_run_at = compute_next_run(update_data["cron_expression"])

        for field, value in update_data.items():
            setattr(db_script, field, value)

        db_script.updated_at = datetime.datetime.now()
        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def update_script_category(db: Session, script_id: int, new_category: str) -> Optional[Script]:
        """Actualiza la categoría de un script (usado al arrastrar y soltar)."""
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return None
        cat = new_category.strip() if new_category and new_category.strip() else "Sin categorizar"
        db_script.category = cat
        db_script.updated_at = datetime.datetime.now()
        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def toggle_state(db: Session, script_id: int) -> Optional[Script]:
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return None

        if db_script.state == ScriptState.ACTIVE:
            db_script.state = ScriptState.INACTIVE
            db_script.next_run_at = None
        else:
            db_script.state = ScriptState.ACTIVE
            db_script.next_run_at = compute_next_run(db_script.cron_expression)

        db.commit()
        db.refresh(db_script)
        return db_script

    @staticmethod
    def delete_script(db: Session, script_id: int) -> bool:
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return False
        db.delete(db_script)
        db.commit()
        return True

    @staticmethod
    def delete_execution(db: Session, execution_id: int) -> bool:
        exec_item = db.query(Execution).filter(Execution.id == execution_id).first()
        if not exec_item:
            return False
        db.delete(exec_item)
        db.commit()
        return True

    @staticmethod
    def get_executions_for_script(db: Session, script_id: int, limit: int = 50) -> List[Execution]:
        return db.query(Execution).filter(
            Execution.script_id == script_id
        ).order_by(Execution.started_at.desc()).limit(limit).all()

    @staticmethod
    def get_dashboard_metrics(db: Session) -> Dict[str, Any]:
        scripts = db.query(Script).all()
        total_scripts = len(scripts)
        active_scripts = sum(1 for s in scripts if s.state == ScriptState.ACTIVE)
        inactive_scripts = sum(1 for s in scripts if s.state == ScriptState.INACTIVE)
        error_scripts = sum(1 for s in scripts if s.state == ScriptState.ERROR)

        recent_executions = db.query(Execution).order_by(Execution.started_at.desc()).limit(10).all()
        
        # Agrupar scripts por categoría personalizada (y mapear última ejecución y precio)
        categories_dict: Dict[str, List[Dict[str, Any]]] = {}
        for s in scripts:
            cat_name = (s.category or "Sin categorizar").strip()
            if not cat_name:
                cat_name = "Sin categorizar"
            if cat_name not in categories_dict:
                categories_dict[cat_name] = []
            
            # Obtener última ejecución para conocer el precio actual
            latest_exec = db.query(Execution).filter(Execution.script_id == s.id).order_by(Execution.started_at.desc()).first()
            current_price = None
            if latest_exec and latest_exec.result and isinstance(latest_exec.result, dict) and "data" in latest_exec.result:
                d = latest_exec.result["data"]
                current_price = d.get("lowest_price") or d.get("price")

            # Formatear frecuencia en lenguaje humano
            freq_human = translate_cron_to_human(s.cron_expression)

            categories_dict[cat_name].append({
                "script": s,
                "current_price": current_price,
                "freq_human": freq_human,
                "latest_exec": latest_exec
            })

        return {
            "total_scripts": total_scripts,
            "active_scripts": active_scripts,
            "inactive_scripts": inactive_scripts,
            "error_scripts": error_scripts,
            "recent_executions": recent_executions,
            "grouped_categories": categories_dict
        }
