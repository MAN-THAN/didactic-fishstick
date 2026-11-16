from dataclasses import dataclass
from sqlalchemy.orm import Session
from typing import Callable
from app.models.user_model import User


@dataclass(frozen=True)
class TaskAgentContext:
    current_user: User
    session_factory: Callable[[], Session]
