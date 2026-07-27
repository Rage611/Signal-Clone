from enum import Enum
from typing import Dict, Any
from pydantic import BaseModel, Field


class WSEventType(str, Enum):
    MESSAGE_NEW = "MESSAGE_NEW"
    MESSAGE_STATUS = "MESSAGE_STATUS"
    TYPING_START = "TYPING_START"
    TYPING_STOP = "TYPING_STOP"
    PRESENCE_UPDATE = "PRESENCE_UPDATE"


class WSMessage(BaseModel):
    type: str
    payload: Dict[str, Any]
    meta: Dict[str, Any] = Field(default_factory=dict)
