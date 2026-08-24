from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any
import datetime

class PriceCheckResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    check_id: int
    item_id: int
    trigger_type: str = "MANUAL"
    status: str
    result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    log_output: Optional[str] = None
    started_at: datetime.datetime
    finished_at: Optional[datetime.datetime] = None
