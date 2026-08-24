from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.orm import relationship
from app.database.session import Base

class Category(Base):
    __tablename__ = "categories"

    cat_id = Column(Integer, primary_key=True, index=True)
    cat_name = Column(String(100), unique=True, nullable=False, index=True)
    steam_app_id = Column(Integer, unique=True, nullable=True, index=True)
    color = Column(String(50), default="sky", nullable=False)
    created_at = Column(DateTime, default=datetime.now, nullable=False)

    @property
    def id(self):
        return self.cat_id

    @property
    def name(self):
        return self.cat_name

    @property
    def appid(self):
        return self.steam_app_id
