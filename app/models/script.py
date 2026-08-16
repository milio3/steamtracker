from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, JSON
from sqlalchemy.orm import relationship
from app.database.session import Base

class ScriptState:
    ACTIVE = "ACTIVE"
    INACTIVE = "INACTIVE"
    RUNNING = "RUNNING"
    ERROR = "ERROR"

class Script(Base):
    __tablename__ = "scripts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)
    category = Column(String(100), default="Sin categorizar", nullable=False, index=True)
    plugin_type = Column(String(50), nullable=False, index=True)
    state = Column(String(20), default=ScriptState.INACTIVE, nullable=False, index=True)
    
    # Expresión cron (ej. '*/15 * * * *' para cada 15 min)
    cron_expression = Column(String(100), nullable=False, default="*/30 * * * *")
    
    # Configuración específica en formato JSON dict
    config = Column(JSON, nullable=False, default=dict)
    
    created_at = Column(DateTime, default=datetime.now, nullable=False)
    updated_at = Column(DateTime, default=datetime.now, onupdate=datetime.now, nullable=False)
    next_run_at = Column(DateTime, nullable=True)

    # Relación con las ejecuciones históricas
    executions = relationship("Execution", back_populates="script", cascade="all, delete-orphan", order_by="desc(Execution.started_at)")
