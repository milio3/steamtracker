import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.script import Script, ScriptState
from app.models.execution import Execution
from app.models.category import Category
from app.schemas.script import ScriptCreate, ScriptUpdate
from app.plugins.registry import registry
from app.worker.runner import compute_next_run
from app.services.steam_market import verify_steam_market_item

CATEGORY_COLORS = {
    "sky": {"border": "border-sky-500/40", "bg": "bg-sky-950/40", "text": "text-sky-400", "dot": "bg-sky-400", "tag_bg": "bg-sky-950/70", "tag_border": "border-sky-800"},
    "indigo": {"border": "border-indigo-500/40", "bg": "bg-indigo-950/40", "text": "text-indigo-400", "dot": "bg-indigo-400", "tag_bg": "bg-indigo-950/70", "tag_border": "border-indigo-800"},
    "violet": {"border": "border-violet-500/40", "bg": "bg-violet-950/40", "text": "text-violet-400", "dot": "bg-violet-400", "tag_bg": "bg-violet-950/70", "tag_border": "border-violet-800"},
    "teal": {"border": "border-teal-500/40", "bg": "bg-teal-950/40", "text": "text-teal-400", "dot": "bg-teal-400", "tag_bg": "bg-teal-950/70", "tag_border": "border-teal-800"},
    "amber": {"border": "border-amber-500/40", "bg": "bg-amber-950/40", "text": "text-amber-400", "dot": "bg-amber-400", "tag_bg": "bg-amber-950/70", "tag_border": "border-amber-800"},
    "cyan": {"border": "border-cyan-500/40", "bg": "bg-cyan-950/40", "text": "text-cyan-400", "dot": "bg-cyan-400", "tag_bg": "bg-cyan-950/70", "tag_border": "border-cyan-800"},
    "slate": {"border": "border-slate-700/60", "bg": "bg-slate-900/50", "text": "text-slate-300", "dot": "bg-slate-400", "tag_bg": "bg-slate-900/70", "tag_border": "border-slate-700"}
}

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

    # --- Métodos de Gestión de Categorías Persistentes con Colores ---
    @staticmethod
    def get_all_categories_data(db: Session) -> List[Dict[str, Any]]:
        """Devuelve categorías con su información completa y color."""
        db_cats = db.query(Category).all()
        cats_dict = {c.name: c.color for c in db_cats}
        
        script_cats = db.query(Script.category).distinct().all()
        for sc in script_cats:
            if sc[0] and sc[0] not in cats_dict:
                cats_dict[sc[0]] = "slate"

        if "Sin categorizar" not in cats_dict:
            cats_dict["Sin categorizar"] = "slate"

        result = []
        # Orden alfabético de categorías con 'Sin categorizar' siempre al final
        named_cats = sorted([k for k in cats_dict.keys() if k != "Sin categorizar"], key=lambda s: s.lower())
        ordered_keys = named_cats + ["Sin categorizar"]

        for name in ordered_keys:
            color = cats_dict[name]
            color_key = color if color in CATEGORY_COLORS else "sky"
            result.append({
                "name": name,
                "color": color_key,
                "style": CATEGORY_COLORS[color_key]
            })
        return result

    @staticmethod
    def get_all_categories(db: Session) -> List[str]:
        """Obtiene solo los nombres únicos de categorías en orden alfabético."""
        cats_data = ScriptService.get_all_categories_data(db)
        return [c["name"] for c in cats_data]

    @staticmethod
    def get_category_color(db: Session, name: str) -> str:
        cat = db.query(Category).filter(Category.name == name.strip()).first()
        if cat and cat.color in CATEGORY_COLORS:
            return cat.color
        return "slate" if name.strip() == "Sin categorizar" else "sky"

    @staticmethod
    def create_category(db: Session, name: str, color: str = "sky") -> Optional[Category]:
        cleaned = name.strip()
        if not cleaned:
            return None
        valid_color = color if color in CATEGORY_COLORS else "sky"
        existing = db.query(Category).filter(Category.name == cleaned).first()
        if existing:
            existing.color = valid_color
            db.commit()
            return existing
        new_cat = Category(name=cleaned, color=valid_color)
        db.add(new_cat)
        db.commit()
        db.refresh(new_cat)
        return new_cat

    @staticmethod
    def rename_category(db: Session, old_name: str, new_name: str, color: Optional[str] = None) -> bool:
        cleaned_old = old_name.strip()
        cleaned_new = new_name.strip()
        if not cleaned_new:
            return False
        cat = db.query(Category).filter(Category.name == cleaned_old).first()
        if cat:
            cat.name = cleaned_new
            if color and color in CATEGORY_COLORS:
                cat.color = color
        else:
            db.add(Category(name=cleaned_new, color=color or "sky"))
        db.query(Script).filter(Script.category == cleaned_old).update({"category": cleaned_new})
        db.commit()
        return True

    @staticmethod
    def delete_category(db: Session, name: str) -> bool:
        cleaned = name.strip()
        if not cleaned or cleaned == "Sin categorizar":
            return False
        cat = db.query(Category).filter(Category.name == cleaned).first()
        if cat:
            db.delete(cat)
        db.query(Script).filter(Script.category == cleaned).update({"category": "Sin categorizar"})
        db.commit()
        return True

    # --- Métodos de Scripts ---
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
        enriched_config["target_price_condition"] = script_in.config.get("target_price_condition", "lte")

        name = script_in.name.strip()
        if not name or name.lower() in ["nuevo objeto", "steam item", ""]:
            name = verification.get("item_title", verification.get("market_hash_name"))

        category = (script_in.category or "").strip()
        if not category:
            category = "Sin categorizar"
        else:
            ScriptService.create_category(db, category)

        db_script = Script(
            name=name,
            description=None,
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
                update_data["config"]["target_price_condition"] = update_data["config"].get("target_price_condition", "lte")

        if "category" in update_data:
            cat_val = (update_data["category"] or "").strip()
            if cat_val:
                ScriptService.create_category(db, cat_val)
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
        db_script = ScriptService.get_script_by_id(db, script_id)
        if not db_script:
            return None
        cat = new_category.strip() if new_category and new_category.strip() else "Sin categorizar"
        ScriptService.create_category(db, cat)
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
        
        # Mapeo de colores y categorías
        cats_data = ScriptService.get_all_categories_data(db)
        categories_colors = {c["name"]: c["color"] for c in cats_data}
        categories_dict: Dict[str, List[Dict[str, Any]]] = {c["name"]: [] for c in cats_data}

        for s in scripts:
            cat_name = (s.category or "Sin categorizar").strip()
            if not cat_name:
                cat_name = "Sin categorizar"
            if cat_name not in categories_dict:
                categories_dict[cat_name] = []
                categories_colors[cat_name] = "slate"
            
            latest_exec = db.query(Execution).filter(Execution.script_id == s.id).order_by(Execution.started_at.desc()).first()
            current_price = None
            if latest_exec and latest_exec.result and isinstance(latest_exec.result, dict) and "data" in latest_exec.result:
                d = latest_exec.result["data"]
                current_price = d.get("lowest_price") or d.get("price")

            freq_human = translate_cron_to_human(s.cron_expression)

            categories_dict[cat_name].append({
                "script": s,
                "current_price": current_price,
                "freq_human": freq_human,
                "latest_exec": latest_exec
            })

        # Ordenar alfabéticamente los objetos
        for cat in categories_dict:
            categories_dict[cat].sort(key=lambda item: item["script"].name.lower())

        # Ordenar categorías alfabéticamente ("Sin categorizar" siempre al final)
        sorted_cat_keys = sorted([k for k in categories_dict.keys() if k != "Sin categorizar"], key=lambda k: k.lower())
        
        final_categories_dict: Dict[str, Dict[str, Any]] = {}
        for cat_k in sorted_cat_keys:
            c_color = categories_colors.get(cat_k, "sky")
            final_categories_dict[cat_k] = {
                "items": categories_dict[cat_k],
                "color": c_color,
                "style": CATEGORY_COLORS.get(c_color, CATEGORY_COLORS["sky"])
            }

        if "Sin categorizar" in categories_dict and len(categories_dict["Sin categorizar"]) > 0:
            final_categories_dict["Sin categorizar"] = {
                "items": categories_dict["Sin categorizar"],
                "color": "slate",
                "style": CATEGORY_COLORS["slate"]
            }

        return {
            "total_scripts": total_scripts,
            "active_scripts": active_scripts,
            "inactive_scripts": inactive_scripts,
            "error_scripts": error_scripts,
            "recent_executions": recent_executions,
            "grouped_categories": final_categories_dict,
            "category_colors_map": categories_colors,
            "available_colors": list(CATEGORY_COLORS.keys())
        }
