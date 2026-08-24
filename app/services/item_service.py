import datetime
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from app.models.item import TrackedItem, ItemState
from app.models.check import PriceCheck, CheckStatus
from app.models.category import Category
from app.schemas.item import TrackedItemCreate, TrackedItemUpdate
from app.worker.runner import compute_next_run
from app.services.steam_market import verify_steam_market_item
from app.services.category_service import CategoryService, CATEGORY_COLORS
from app.utils.cron_helpers import translate_cron_to_human, get_uptime_human

class ItemService:

    @staticmethod
    def get_all_items(db: Session) -> List[TrackedItem]:
        return db.query(TrackedItem).order_by(TrackedItem.item_id.desc()).all()

    @staticmethod
    def get_item_by_id(db: Session, item_id: int) -> Optional[TrackedItem]:
        return db.query(TrackedItem).filter(TrackedItem.item_id == item_id).first()

    # --- Delegación de Categorías a CategoryService ---
    @staticmethod
    def get_all_categories_data(db: Session) -> List[Dict[str, Any]]:
        return CategoryService.get_all_categories_data(db)

    @staticmethod
    def get_all_categories(db: Session) -> List[str]:
        return CategoryService.get_all_categories(db)

    @staticmethod
    def create_category(db: Session, name: str, color: str = "sky", appid: Optional[int] = None) -> Optional[Category]:
        return CategoryService.create_category(db, name, color, appid)

    @staticmethod
    def rename_category(db: Session, old_name: str, new_name: str, color: Optional[str] = None) -> bool:
        return CategoryService.rename_category(db, old_name, new_name, color)

    @staticmethod
    def delete_category(db: Session, name: str) -> bool:
        return CategoryService.delete_category(db, name)

    @staticmethod
    def update_item_category(db: Session, item_id: int, new_category: str) -> Optional[TrackedItem]:
        """Asigna un item a una categoría mediante su steam_app_id."""
        item = ItemService.get_item_by_id(db, item_id)
        if not item:
            return None

        clean_cat = new_category.strip()
        if not clean_cat or clean_cat == "Sin categorizar":
            item.steam_app_id = None
        else:
            cat_obj = db.query(Category).filter(Category.cat_name == clean_cat).first()
            if cat_obj and cat_obj.steam_app_id:
                item.steam_app_id = cat_obj.steam_app_id
            elif not cat_obj:
                new_cat = CategoryService.create_category(db, clean_cat)
                if new_cat and new_cat.steam_app_id:
                    item.steam_app_id = new_cat.steam_app_id

        item.updated_at = datetime.datetime.now()
        db.commit()
        db.refresh(item)
        return item

    # --- Métodos de Creación y Edición de TrackedItems ---
    @staticmethod
    def create_item(db: Session, item_in: TrackedItemCreate) -> TrackedItem:
        steam_url = item_in.steam_url.strip() if hasattr(item_in, 'steam_url') and item_in.steam_url else ""
        currency = "EUR"

        # Verificar artículo en Steam Community Market
        info = verify_steam_market_item(steam_url, currency=currency)
        if not info.get("exists"):
            err_msg = info.get("error") or "No se pudo verificar el objeto en Steam Community Market. Revisa la URL."
            raise ValueError(err_msg)

        canonical_hash_name = info.get("market_hash_name") or info.get("item_title") or "Objeto Steam"
        item_title = canonical_hash_name
        appid = info.get("appid") or 730
        game_name = info.get("game_name") or "Steam"
        item_icon_url = info.get("item_icon_url")

        # Asegurar categoría en base al juego
        final_category = item_in.category.strip() if hasattr(item_in, 'category') and item_in.category and item_in.category.strip() else game_name
        if final_category and final_category != "Sin categorizar":
            existing_cat = db.query(Category).filter(Category.cat_name == final_category).first()
            if not existing_cat:
                cat_obj = ItemService.create_category(db, name=final_category, color="sky", appid=appid)
                final_app_id = cat_obj.steam_app_id if cat_obj else appid
            else:
                if not existing_cat.steam_app_id and appid:
                    existing_cat.steam_app_id = appid
                    db.commit()
                final_app_id = existing_cat.steam_app_id or appid
        else:
            final_app_id = appid

        target_p = None
        target_cond = "lte"
        if hasattr(item_in, 'target_price') and item_in.target_price is not None:
            target_p = item_in.target_price
        if hasattr(item_in, 'target_price_condition') and item_in.target_price_condition:
            target_cond = item_in.target_price_condition

        # Comprobar si ya existe este objeto
        existing_item = db.query(TrackedItem).filter(
            (TrackedItem.market_hash_name == canonical_hash_name) | 
            (TrackedItem.steam_url == steam_url)
        ).first()

        cron_expr = item_in.cron_expression or "*/30 * * * *"

        telegram_enabled = getattr(item_in, 'telegram_notifications_enabled', False) or False
        alert_cd = getattr(item_in, 'alert_cooldown', "1d") or "1d"

        if existing_item:
            existing_item.steam_url = steam_url
            existing_item.steam_app_id = final_app_id
            existing_item.item_icon_url = item_icon_url or existing_item.item_icon_url
            
            # Si cambia el target price, resetear last_alert_sent_at
            if existing_item.target_price != target_p:
                existing_item.last_alert_sent_at = None

            existing_item.target_price = target_p
            existing_item.target_price_condition = target_cond
            existing_item.currency = currency
            existing_item.cron_expression = cron_expr
            existing_item.telegram_notifications_enabled = telegram_enabled
            existing_item.alert_cooldown = alert_cd
            existing_item.state = ItemState.ACTIVE
            existing_item.next_run_at = compute_next_run(existing_item.cron_expression)
            existing_item.updated_at = datetime.datetime.now()
            db.commit()
            db.refresh(existing_item)
            return existing_item

        next_run = compute_next_run(cron_expr)

        new_item = TrackedItem(
            market_hash_name=item_title,
            steam_app_id=final_app_id,
            steam_url=steam_url,
            item_icon_url=item_icon_url,
            target_price=target_p,
            target_price_condition=target_cond,
            currency=currency,
            description=item_in.description if hasattr(item_in, 'description') else None,
            state=ItemState.ACTIVE,
            cron_expression=cron_expr,
            telegram_notifications_enabled=telegram_enabled,
            alert_cooldown=alert_cd,
            last_alert_sent_at=None,
            created_at=datetime.datetime.now(),
            updated_at=datetime.datetime.now(),
            next_run_at=next_run
        )
        db.add(new_item)
        db.commit()
        db.refresh(new_item)
        return new_item

    @staticmethod
    def update_item(db: Session, item_id: int, item_in: TrackedItemUpdate) -> Optional[TrackedItem]:
        item = ItemService.get_item_by_id(db, item_id)
        if not item:
            return None

        if hasattr(item_in, 'market_hash_name') and item_in.market_hash_name:
            item.market_hash_name = item_in.market_hash_name.strip()
        elif hasattr(item_in, 'name') and item_in.name:
            item.market_hash_name = item_in.name.strip()

        if hasattr(item_in, 'steam_url') and item_in.steam_url:
            item.steam_url = item_in.steam_url.strip()
        if hasattr(item_in, 'item_icon_url') and item_in.item_icon_url:
            item.item_icon_url = item_in.item_icon_url.strip()
        if hasattr(item_in, 'target_price') and item_in.target_price is not None:
            if item.target_price != item_in.target_price:
                item.last_alert_sent_at = None
            item.target_price = item_in.target_price
        if hasattr(item_in, 'target_price_condition') and item_in.target_price_condition:
            item.target_price_condition = item_in.target_price_condition
        if hasattr(item_in, 'currency') and item_in.currency:
            item.currency = item_in.currency.strip().upper()
        if hasattr(item_in, 'description') and item_in.description is not None:
            item.description = item_in.description
        if hasattr(item_in, 'telegram_notifications_enabled') and item_in.telegram_notifications_enabled is not None:
            item.telegram_notifications_enabled = item_in.telegram_notifications_enabled
        if hasattr(item_in, 'alert_cooldown') and item_in.alert_cooldown:
            item.alert_cooldown = item_in.alert_cooldown.strip()
        if hasattr(item_in, 'state') and item_in.state:
            item.state = item_in.state
            if item.state == ItemState.ACTIVE and not item.next_run_at:
                item.next_run_at = compute_next_run(item.cron_expression)
            elif item.state != ItemState.ACTIVE:
                item.next_run_at = None

        if hasattr(item_in, 'category') and item_in.category is not None:
            clean_c = item_in.category.strip()
            if not clean_c or clean_c == "Sin categorizar":
                item.steam_app_id = None
            else:
                cat_obj = db.query(Category).filter(Category.cat_name == clean_c).first()
                if cat_obj and cat_obj.steam_app_id:
                    item.steam_app_id = cat_obj.steam_app_id
                else:
                    new_c = ItemService.create_category(db, clean_c)
                    if new_c and new_c.steam_app_id:
                        item.steam_app_id = new_c.steam_app_id

        if hasattr(item_in, 'cron_expression') and item_in.cron_expression:
            item.cron_expression = item_in.cron_expression.strip()
            if item.state == ItemState.ACTIVE:
                item.next_run_at = compute_next_run(item.cron_expression)

        item.updated_at = datetime.datetime.now()
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def toggle_state(db: Session, item_id: int) -> Optional[TrackedItem]:
        item = ItemService.get_item_by_id(db, item_id)
        if not item:
            return None

        if item.state == ItemState.ACTIVE:
            item.state = ItemState.INACTIVE
            item.next_run_at = None
        else:
            item.state = ItemState.ACTIVE
            item.next_run_at = compute_next_run(item.cron_expression)

        item.updated_at = datetime.datetime.now()
        db.commit()
        db.refresh(item)
        return item

    @staticmethod
    def delete_item(db: Session, item_id: int) -> bool:
        item = ItemService.get_item_by_id(db, item_id)
        if not item:
            return False
        db.delete(item)
        db.commit()
        return True

    # --- Comprobaciones de Precios (Checks) ---
    @staticmethod
    def get_checks_for_item(db: Session, item_id: int, limit: int = 100) -> List[PriceCheck]:
        return db.query(PriceCheck).filter(PriceCheck.item_id == item_id).order_by(PriceCheck.started_at.desc()).limit(limit).all()

    @staticmethod
    def get_paginated_checks_for_item(db: Session, item_id: int, page: int = 1, page_size: int = 10) -> Tuple[List[PriceCheck], int, int, int]:
        query = db.query(PriceCheck).filter(PriceCheck.item_id == item_id).order_by(PriceCheck.started_at.desc())
        total_count = query.count()
        total_pages = (total_count + page_size - 1) // page_size if total_count > 0 else 1

        if page < 1:
            page = 1
        if page > total_pages:
            page = total_pages

        offset = (page - 1) * page_size
        items = query.offset(offset).limit(page_size).all()
        return items, total_count, page, total_pages

    @staticmethod
    def delete_check(db: Session, check_id: int) -> bool:
        check = db.query(PriceCheck).filter(PriceCheck.check_id == check_id).first()
        if not check:
            return False
        db.delete(check)
        db.commit()
        return True

    @staticmethod
    def get_dashboard_metrics(db: Session) -> Dict[str, Any]:
        items = ItemService.get_all_items(db)
        total_items = len(items)
        active_items = sum(1 for it in items if it.state == ItemState.ACTIVE)
        inactive_items = sum(1 for it in items if it.state == ItemState.INACTIVE)
        error_items = sum(1 for it in items if it.state == ItemState.ERROR)

        active_items_list = [it for it in items if it.state == ItemState.ACTIVE]
        paused_items_list = [it for it in items if it.state != ItemState.ACTIVE]

        cats_data = ItemService.get_all_categories_data(db)
        categories_colors = {c["name"]: c["color"] for c in cats_data}
        categories_dict: Dict[str, List[Dict[str, Any]]] = {c["name"]: [] for c in cats_data}

        def build_item_dict(it: TrackedItem):
            latest_check = db.query(PriceCheck).filter(PriceCheck.item_id == it.item_id).order_by(PriceCheck.started_at.desc()).first()
            current_price = None
            listings_count = None
            volume = None
            if latest_check and latest_check.result and isinstance(latest_check.result, dict) and "data" in latest_check.result:
                d = latest_check.result["data"]
                current_price = d.get("lowest_price") or d.get("price")
                listings_count = d.get("listings_count")
                volume = d.get("volume")

            return {
                "item": it,
                "current_price": current_price,
                "listings_count": listings_count,
                "volume": volume,
                "freq_human": translate_cron_to_human(it.cron_expression),
                "latest_check": latest_check
            }

        for it in active_items_list:
            cat_name = it.category or "Sin categorizar"
            if cat_name not in categories_dict:
                categories_dict[cat_name] = []
                categories_colors[cat_name] = "slate"
            categories_dict[cat_name].append(build_item_dict(it))

        for cat in categories_dict:
            categories_dict[cat].sort(key=lambda x: (x["item"].market_hash_name or "").lower())

        sorted_cat_keys = sorted([k for k in categories_dict.keys() if k != "Sin categorizar"], key=lambda k: k.lower())
        
        final_categories_dict: Dict[str, Dict[str, Any]] = {}
        for cat_k in sorted_cat_keys:
            if len(categories_dict[cat_k]) > 0:
                c_color = categories_colors.get(cat_k, "sky")
                final_categories_dict[cat_k] = {
                    "items": categories_dict[cat_k],
                    "color": c_color,
                    "style": CATEGORY_COLORS.get(c_color, CATEGORY_COLORS["sky"])
                }

        if "Sin categorizar" in categories_dict and len(categories_dict["Sin categorizar"]) > 0:
            c_color = categories_colors.get("Sin categorizar", "slate")
            final_categories_dict["Sin categorizar"] = {
                "items": categories_dict["Sin categorizar"],
                "color": c_color,
                "style": CATEGORY_COLORS.get(c_color, CATEGORY_COLORS["slate"])
            }

        def is_card_on_target(card):
            it = card["item"]
            c_p = card["current_price"]
            if c_p is not None and it.target_price is not None:
                try:
                    t_p = float(it.target_price)
                    cond = it.target_price_condition or "lte"
                    if (cond == "gte" and float(c_p) >= t_p) or (cond != "gte" and float(c_p) <= t_p):
                        return True
                except (ValueError, TypeError):
                    return False
            return False

        all_built_active = [build_item_dict(it) for it in active_items_list]
        all_built_active.sort(key=lambda x: (
            0 if is_card_on_target(x) else 1,
            (x["item"].category or "Sin categorizar").lower(),
            (x["item"].market_hash_name or "").lower()
        ))
        all_built_paused = [build_item_dict(it) for it in paused_items_list]
        all_built_paused.sort(key=lambda x: (
            (x["item"].category or "Sin categorizar").lower(),
            (x["item"].market_hash_name or "").lower()
        ))
        all_items_cards = all_built_active + all_built_paused

        on_target_count = 0
        for it_card in all_built_active:
            if is_card_on_target(it_card):
                on_target_count += 1

        # Cargar las últimas comprobaciones recientes (máximo 15 registros)
        recent_checks_raw = db.query(PriceCheck).order_by(PriceCheck.started_at.desc()).limit(15).all()
        recent_checks = []
        for chk in recent_checks_raw:
            trend = "equal"
            cur_p = None
            if chk.result and isinstance(chk.result, dict) and "data" in chk.result:
                cur_p = chk.result["data"].get("lowest_price") or chk.result["data"].get("price")
            
            if cur_p is not None and chk.item_id:
                prev_chk = db.query(PriceCheck).filter(
                    PriceCheck.item_id == chk.item_id,
                    PriceCheck.check_id < chk.check_id
                ).order_by(PriceCheck.check_id.desc()).first()

                if prev_chk and prev_chk.result and isinstance(prev_chk.result, dict) and "data" in prev_chk.result:
                    prev_p = prev_chk.result["data"].get("lowest_price") or prev_chk.result["data"].get("price")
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
            
            recent_checks.append({
                "check": chk,
                "trend": trend
            })

        total_checks_count = db.query(PriceCheck).count()
        success_checks_count = db.query(PriceCheck).filter(PriceCheck.status == CheckStatus.SUCCESS).count()
        success_rate = round((success_checks_count / total_checks_count) * 100, 1) if total_checks_count > 0 else 100.0

        total_games_count = db.query(Category).filter(Category.cat_name != "Sin categorizar").count()
        if total_games_count == 0:
            total_games_count = len([k for k in final_categories_dict.keys() if k != "Sin categorizar"])

        return {
            "total_items": total_items,
            "active_items": active_items,
            "inactive_items": inactive_items,
            "error_items": error_items,
            "on_target_items": on_target_count,
            "active_items_cards": all_built_active,
            "paused_items_cards": all_built_paused,
            "all_items_cards": all_items_cards,
            "grouped_categories": final_categories_dict,
            "categories_colors": categories_colors,
            "recent_checks": recent_checks,
            "recent_executions": recent_checks,
            "uptime_human": get_uptime_human(),
            "total_checks_count": total_checks_count,
            "success_checks_count": success_checks_count,
            "success_rate_percent": success_rate,
            "total_games_count": total_games_count
        }

    @staticmethod
    def get_grouped_items_with_metrics(db: Session) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        metrics = ItemService.get_dashboard_metrics(db)
        return metrics["grouped_categories"], metrics
