import logging

from sqlalchemy.orm import Session
from sqlalchemy import select
from fastapi import HTTPException

from redis import Redis
from redis.exceptions import RedisError

from app.models.user_model import User
from app.schemas.user_schema import User_Response, User_Update

logger = logging.getLogger(__name__)

USER_CACHE_TTL = 60


def getUserInfo(user, db: Session, redis: Redis):

    cache_key = f"user:info:{user.id}"

    # Check Redis
    try:
        cached_user = redis.get(cache_key)

        if cached_user:
            print("User cache HIT")
            logger.info("User cache HIT")
            return User_Response.model_validate_json(cached_user)

    except RedisError:
        logger.exception("Redis GET failed")

    # Cache MISS - Fetch from PostgreSQL
    stmt = select(User).where(User.id == user.id)
    result = db.execute(stmt)
    curr_user = result.scalar_one_or_none()

    if curr_user is None:
        raise HTTPException(status_code=404, detail="No user found")

    response = User_Response.model_validate(curr_user)

    # Store in Redis
    try:
        redis.set(
            cache_key,
            response.model_dump_json(),
            ex=USER_CACHE_TTL
        )
    except RedisError:
        logger.exception("Redis SET failed")

    return response


def updateUserInfo(
    user,
    payload: User_Update,
    db: Session,
    redis: Redis
):

    stmt = select(User).where(User.id == user.id)
    result = db.execute(stmt)
    curr_user = result.scalar_one_or_none()

    if curr_user is None:
        raise HTTPException(status_code=404, detail="No user found")

    # Get only fields provided by the client
    update_data = payload.model_dump(
        exclude_unset=True,
        exclude_none=True
    )

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No fields provided for update"
        )

    # Update user fields
    for field, value in update_data.items():
        setattr(curr_user, field, value)

    try:
        db.commit()
        db.refresh(curr_user)

    except Exception:
        db.rollback()
        raise

    # Invalidate cache
    try:
        redis.delete(f"user:info:{user.id}")
    except RedisError:
        logger.exception("Redis cache invalidation failed")

    return User_Response.model_validate(curr_user)