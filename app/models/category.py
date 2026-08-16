from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime
from app.database.session import Base

class Category(Base):
    __tablename__ = "categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False, index=True)
    color = Column(String(50), default="sky", nullable=False)
    created_at = Column(DateTime, default=datetime.now, nullable=False)
