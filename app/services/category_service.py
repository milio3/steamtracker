from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models.category import Category
from app.models.item import TrackedItem

CATEGORY_COLORS = {
    "sky": {"border": "border-sky-500/40", "bg": "bg-sky-950/40", "text": "text-sky-400", "dot": "bg-sky-400", "tag_bg": "bg-sky-950/70", "tag_border": "border-sky-800"},
    "indigo": {"border": "border-indigo-500/40", "bg": "bg-indigo-950/40", "text": "text-indigo-400", "dot": "bg-indigo-400", "tag_bg": "bg-indigo-950/70", "tag_border": "border-indigo-800"},
    "violet": {"border": "border-violet-500/40", "bg": "bg-violet-950/40", "text": "text-violet-400", "dot": "bg-violet-400", "tag_bg": "bg-violet-950/70", "tag_border": "border-violet-800"},
    "teal": {"border": "border-teal-500/40", "bg": "bg-teal-950/40", "text": "text-teal-400", "dot": "bg-teal-400", "tag_bg": "bg-teal-950/70", "tag_border": "border-teal-800"},
    "amber": {"border": "border-amber-500/40", "bg": "bg-amber-950/40", "text": "text-amber-400", "dot": "bg-amber-400", "tag_bg": "bg-amber-950/70", "tag_border": "border-amber-800"},
    "cyan": {"border": "border-cyan-500/40", "bg": "bg-cyan-950/40", "text": "text-cyan-400", "dot": "bg-cyan-400", "tag_bg": "bg-cyan-950/70", "tag_border": "border-cyan-800"},
    "slate": {"border": "border-slate-700/60", "bg": "bg-slate-900/50", "text": "text-slate-300", "dot": "bg-slate-400", "tag_bg": "bg-slate-900/70", "tag_border": "border-slate-700"}
}

class CategoryService:
    """Servicio dedicado a la gestión y asignación de categorías y paletas de colores."""

    @staticmethod
    def get_all_categories_data(db: Session) -> List[Dict[str, Any]]:
        """Devuelve todas las categorías con su información completa y estilo visual."""
        db_cats = db.query(Category).all()
        cats_dict = {c.cat_name: {"cat_id": c.cat_id, "color": c.color, "steam_app_id": c.steam_app_id} for c in db_cats}
        
        # Asegurar 'Sin categorizar'
        if "Sin categorizar" not in cats_dict:
            cats_dict["Sin categorizar"] = {"cat_id": 0, "color": "slate", "steam_app_id": None}

        named_cats = sorted([k for k in cats_dict.keys() if k != "Sin categorizar"], key=lambda s: s.lower())
        ordered_keys = named_cats + ["Sin categorizar"]

        result = []
        for name in ordered_keys:
            info = cats_dict[name]
            color = info["color"]
            color_key = color if color in CATEGORY_COLORS else "sky"
            result.append({
                "cat_id": info["cat_id"],
                "id": info["cat_id"],
                "name": name,
                "cat_name": name,
                "steam_app_id": info["steam_app_id"],
                "appid": info["steam_app_id"],
                "color": color_key,
                "style": CATEGORY_COLORS[color_key]
            })
        return result

    @staticmethod
    def get_all_categories(db: Session) -> List[str]:
        """Obtiene solo los nombres únicos de categorías en orden alfabético."""
        cats_data = CategoryService.get_all_categories_data(db)
        return [c["name"] for c in cats_data]

    @staticmethod
    def create_category(db: Session, name: str, color: str = "sky", appid: Optional[int] = None) -> Optional[Category]:
        """Crea una nueva categoría o actualiza sus propiedades."""
        name = name.strip()
        if not name or name == "Sin categorizar":
            return None
        existing = db.query(Category).filter(Category.cat_name == name).first()
        if existing:
            existing.color = color
            if appid is not None:
                existing.steam_app_id = appid
            db.commit()
            db.refresh(existing)
            return existing
        
        new_cat = Category(cat_name=name, color=color, steam_app_id=appid)
        db.add(new_cat)
        db.commit()
        db.refresh(new_cat)
        return new_cat

    @staticmethod
    def rename_category(db: Session, old_name: str, new_name: str, new_color: Optional[str] = None) -> bool:
        """Renombra una categoría y actualiza su color."""
        old_name = old_name.strip()
        new_name = new_name.strip()
        if not old_name or not new_name or old_name == "Sin categorizar":
            return False

        cat = db.query(Category).filter(Category.cat_name == old_name).first()
        if not cat:
            cat = Category(cat_name=new_name, color=new_color or "sky")
            db.add(cat)
        else:
            cat.cat_name = new_name
            if new_color:
                cat.color = new_color

        db.commit()
        return True

    @staticmethod
    def delete_category(db: Session, name: str) -> bool:
        """Elimina una categoría reasignando sus ítems a 'Sin categorizar' (cat_id NULL)."""
        name = name.strip()
        if not name or name == "Sin categorizar":
            return False

        cat = db.query(Category).filter(Category.cat_name == name).first()
        if cat:
            db.query(TrackedItem).filter(TrackedItem.steam_app_id == cat.steam_app_id).update({TrackedItem.steam_app_id: None})
            db.delete(cat)
            db.commit()
            return True
        return False

    @staticmethod
    def ensure_category_for_game(db: Session, game_name: Optional[str], appid: Optional[int] = None) -> Optional[Category]:
        """Asegura la existencia de una categoría automática basada en el juego de Steam."""
        if not game_name or not game_name.strip():
            return None
        game_clean = game_name.strip()
        existing = db.query(Category).filter(Category.cat_name == game_clean).first()
        if not existing and appid:
            existing = db.query(Category).filter(Category.steam_app_id == appid).first()
            
        if existing:
            if appid and not existing.steam_app_id:
                existing.steam_app_id = appid
                db.commit()
                db.refresh(existing)
            return existing

        color_palette = ["sky", "indigo", "violet", "teal", "amber", "cyan"]
        total_cats = db.query(Category).count()
        assigned_color = color_palette[total_cats % len(color_palette)]

        new_cat = Category(cat_name=game_clean, steam_app_id=appid, color=assigned_color)
        db.add(new_cat)
        db.commit()
        db.refresh(new_cat)
        return new_cat
