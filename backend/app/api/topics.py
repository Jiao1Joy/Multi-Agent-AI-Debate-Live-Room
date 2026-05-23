from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from app.db.database import get_db
from app.db.models import DebateTopic, TopicStatus

router = APIRouter(prefix="/api/topics", tags=["topics"])


@router.get("")
async def list_topics(
    status: str = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, le=100),
    db: AsyncSession = Depends(get_db),
):
    query = select(DebateTopic).order_by(DebateTopic.created_at.desc())
    if status:
        query = query.where(DebateTopic.status == TopicStatus(status))

    total = (await db.execute(select(func.count()).select_from(query.subquery()))).scalar()
    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    topics = result.scalars().all()

    return {
        "items": [
            {
                "id": str(t.id),
                "title": t.title,
                "background": t.background,
                "pro_position": t.pro_position,
                "con_position": t.con_position,
                "source": t.source,
                "source_url": t.source_url,
                "status": t.status.value if t.status else "pending",
                "created_at": t.created_at.isoformat() if t.created_at else None,
            }
            for t in topics
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{topic_id}")
async def get_topic(topic_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(DebateTopic).where(DebateTopic.id == topic_id))
    topic = result.scalar_one_or_none()
    if not topic:
        return {"error": "not found"}, 404
    return {
        "id": str(topic.id),
        "title": topic.title,
        "background": topic.background,
        "pro_position": topic.pro_position,
        "con_position": topic.con_position,
        "source": topic.source,
        "source_url": topic.source_url,
        "status": topic.status.value if topic.status else "pending",
        "created_at": topic.created_at.isoformat() if topic.created_at else None,
    }
