import uuid
from datetime import datetime
from sqlalchemy import Column, String, Text, Integer, Float, DateTime, ForeignKey, Enum as SAEnum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.db.database import Base
import enum


class TopicStatus(str, enum.Enum):
    PENDING = "pending"
    DEBATING = "debating"
    FINISHED = "finished"


class DebateStatus(str, enum.Enum):
    OPENING = "opening"
    FREE_DEBATE = "free_debate"
    CLOSING = "closing"
    JUDGING = "judging"
    FINISHED = "finished"


class VoteChoice(str, enum.Enum):
    PRO = "pro"
    CON = "con"
    NEUTRAL = "neutral"


class DebateTopic(Base):
    __tablename__ = "debate_topics"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    title = Column(String(500), nullable=False)
    background = Column(Text, nullable=False)
    pro_position = Column(String(500), nullable=False)
    con_position = Column(String(500), nullable=False)
    source = Column(String(100), nullable=True)
    source_url = Column(String(1000), nullable=True)
    status = Column(SAEnum(TopicStatus), default=TopicStatus.PENDING)
    created_at = Column(DateTime, default=datetime.utcnow)

    debates = relationship("Debate", back_populates="topic")


class Debate(Base):
    __tablename__ = "debates"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    topic_id = Column(UUID(as_uuid=True), ForeignKey("debate_topics.id"), nullable=False)
    status = Column(SAEnum(DebateStatus), default=DebateStatus.OPENING)
    started_at = Column(DateTime, default=datetime.utcnow)
    finished_at = Column(DateTime, nullable=True)

    topic = relationship("DebateTopic", back_populates="debates")
    rounds = relationship("DebateRound", back_populates="debate", order_by="DebateRound.created_at")
    scores = relationship("JudgeScore", back_populates="debate")


class DebateRound(Base):
    __tablename__ = "debate_rounds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    debate_id = Column(UUID(as_uuid=True), ForeignKey("debates.id"), nullable=False)
    stage = Column(String(50), nullable=False)
    round_number = Column(Integer, nullable=False)
    agent_role = Column(String(50), nullable=False)
    content = Column(Text, nullable=False)
    fact_check_result = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    debate = relationship("Debate", back_populates="rounds")


class Vote(Base):
    __tablename__ = "votes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    debate_id = Column(UUID(as_uuid=True), ForeignKey("debates.id"), nullable=False)
    user_token = Column(String(100), nullable=False)
    pre_vote = Column(SAEnum(VoteChoice), nullable=True)
    post_vote = Column(SAEnum(VoteChoice), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)


class JudgeScore(Base):
    __tablename__ = "judge_scores"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    debate_id = Column(UUID(as_uuid=True), ForeignKey("debates.id"), nullable=False)
    logic_score = Column(Float, nullable=False)
    evidence_score = Column(Float, nullable=False)
    rebuttal_score = Column(Float, nullable=False)
    clarity_score = Column(Float, nullable=False)
    summary = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    debate = relationship("Debate", back_populates="scores")
