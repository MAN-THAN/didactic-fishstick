from fastapi import APIRouter, Depends
from app.services import user_service
from sqlalchemy.orm import Session
from app.database import get_db
from app.dependencies.auth_dependency import get_current_user
from app.schemas.user_schema import User_Response, User_Update
from app.models.user_model import User
from redis import Redis
from app.core.redis_client import get_redis



router = APIRouter(prefix='/user', tags=['User'])

@router.get('/me', response_model=User_Response)
def get_user_info(current_user : User = Depends(get_current_user) , db : Session = Depends(get_db), redis : Redis = Depends(get_redis)):
    return user_service.getUserInfo(current_user, db, redis)


@router.patch("/me", response_model=User_Response)
def update_user_info(
    payload: User_Update,
    user=Depends(get_current_user),
    db: Session = Depends(get_db),
    redis: Redis = Depends(get_redis)
):
    return user_service.updateUserInfo(user, payload, db, redis)