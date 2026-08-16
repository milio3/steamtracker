from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any
import datetime

class ExecutionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    script_id: int
    started_at: datetime.datetime
    finished_at: Optional[datetime.datetime] = None
    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    log_output: Optional[str] = None
