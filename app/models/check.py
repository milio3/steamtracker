from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, JSON, ForeignKey, Text
from sqlalchemy.orm import relationship
from app.database.session import Base

class CheckStatus:
    SUCCESS = "SUCCESS"
    ERROR = "ERROR"
    RUNNING = "RUNNING"

class PriceCheck(Base):
    __tablename__ = "price_checks"

    check_id = Column(Integer, primary_key=True, index=True)
    item_id = Column(Integer, ForeignKey("tracked_items.item_id", ondelete="CASCADE"), nullable=False, index=True)
    
    trigger_type = Column(String(20), default="MANUAL", nullable=False)
    status = Column(String(20), default=CheckStatus.RUNNING, nullable=False, index=True)
    result = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    log_output = Column(Text, nullable=True)
    
    started_at = Column(DateTime, default=datetime.now, nullable=False)
    finished_at = Column(DateTime, nullable=True)

    item = relationship("TrackedItem", back_populates="checks")

    @property
    def id(self):
        return self.check_id
