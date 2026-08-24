from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Float, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database.session import Base

class AlertStatus:
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"

class ItemAlert(Base):
    __tablename__ = "item_alerts"

    alert_id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("tracked_items.item_id", ondelete="CASCADE"), nullable=False, index=True)
    check_id = Column(Integer, ForeignKey("price_checks.check_id", ondelete="SET NULL"), nullable=True, index=True)
    
    trigger_price = Column(Float, nullable=False)
    target_price = Column(Float, nullable=True)
    condition = Column(String(10), default="lte", nullable=False)
    status = Column(String(20), default=AlertStatus.PENDING, nullable=False, index=True)
    
    response_id = Column(Integer, nullable=True)
    error_message = Column(Text, nullable=True)
    
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    sent_at = Column(DateTime, nullable=True)

    item = relationship("TrackedItem", back_populates="alerts")
    check = relationship("PriceCheck")

    @property
    def id(self):
        return self.alert_id
