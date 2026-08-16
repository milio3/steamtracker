from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Dict, Any
import datetime

class ScriptBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=255)
    category: str = Field("Sin categorizar", max_length=100)
    plugin_type: str = Field(..., min_length=1, max_length=50)
    cron_expression: str = Field("*/30 * * * *", description="Cron format: min hour day month dow")
    config: Dict[str, Any] = Field(default_factory=dict)

class ScriptCreate(ScriptBase):
    pass

class ScriptUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    cron_expression: Optional[str] = None
    config: Optional[Dict[str, Any]] = None
    state: Optional[str] = None

class ScriptResponse(ScriptBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    state: str
    created_at: datetime.datetime
    updated_at: datetime.datetime
    next_run_at: Optional[datetime.datetime] = None
