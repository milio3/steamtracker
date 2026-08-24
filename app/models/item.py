from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Float, Text, ForeignKey, Boolean
from sqlalchemy.orm import relationship, foreign
from app.database.session import Base
from app.models.category import Category

class ItemState:
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    RUNNING = "RUNNING"
    ERROR = "ERROR"

class TrackedItem(Base):
    __tablename__ = "tracked_items"

    item_id = Column(Integer, primary_key=True, index=True)
    market_hash_name = Column(String(255), nullable=False, index=True)
    steam_app_id = Column(Integer, ForeignKey("categories.steam_app_id"), nullable=True, index=True)
    steam_url = Column(Text, nullable=False)
    item_icon_url = Column(Text, nullable=True)
    target_price = Column(Float, nullable=True)
    target_price_condition = Column(String(10), default="lte", nullable=False)
    currency = Column(String(10), default="EUR", nullable=False)
    description = Column(String(255), nullable=True)
    state = Column(String(20), default=ItemState.ACTIVE, nullable=False, index=True)
    
    cron_expression = Column(String(100), nullable=False, default="*/30 * * * *")
    
    # Configuración de Alertas y Notificaciones Telegram
    telegram_notifications_enabled = Column(Boolean, default=False, nullable=False)
    alert_cooldown = Column(String(50), default="1d", nullable=False)
    last_alert_sent_at = Column(DateTime, nullable=True)
    
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)
    next_run_at = Column(DateTime, nullable=True)

    checks = relationship("PriceCheck", back_populates="item", cascade="all, delete-orphan", order_by="desc(PriceCheck.started_at)")
    alerts = relationship("ItemAlert", back_populates="item", cascade="all, delete-orphan", order_by="desc(ItemAlert.created_at)")
    category_rel = relationship("Category", foreign_keys=[steam_app_id], primaryjoin="TrackedItem.steam_app_id == foreign(Category.steam_app_id)", uselist=False)

    @property
    def id(self):
        return self.item_id

    @property
    def name(self):
        return self.market_hash_name

    @property
    def category(self):
        if self.category_rel:
            return getattr(self.category_rel, "cat_name", "Sin categorizar")
        return "Sin categorizar"

    @property
    def plugin_type(self):
        return "steam_market"

    @property
    def config(self):
        return {
            "steam_url": self.steam_url,
            "target_price": self.target_price,
            "target_price_condition": self.target_price_condition,
            "currency": self.currency,
            "item_icon_url": self.item_icon_url,
            "market_hash_name": self.market_hash_name,
            "appid": self.steam_app_id,
            "telegram_notifications_enabled": self.telegram_notifications_enabled,
            "alert_cooldown": self.alert_cooldown,
            "last_alert_sent_at": self.last_alert_sent_at.isoformat() if self.last_alert_sent_at else None
        }
