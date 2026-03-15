from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.entities import Agent, Ticket


def assign_agent(db: Session) -> Agent | None:
    return (
        db.execute(
            select(Agent)
            .where(Agent.active.is_(True))
            .outerjoin(Ticket, Ticket.assigned_agent_id == Agent.id)
            .group_by(Agent.id)
            .order_by(func.count(Ticket.id).asc(), Agent.created_at.asc())
        )
        .scalars()
        .first()
    )
