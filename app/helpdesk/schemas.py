from datetime import date

from pydantic import BaseModel, Field


class TicketInput(BaseModel):
    ticket_id: str = Field(min_length=1)
    text: str = Field(min_length=1)


class Classification(BaseModel):
    ticket_id: str
    category: str
    priority: str


class OrderData(BaseModel):
    ticket_id: str
    order_number: str | None
    product: str | None


class PeriodInput(BaseModel):
    start: date
    end: date


class Topic(BaseModel):
    topic: str
    count: int
    examples: list[str]


class TopicsReport(BaseModel):
    start: date
    end: date
    total_tickets: int
    topics: list[Topic]


class ReportJob(BaseModel):
    """Estado de um pedido de relatório: pending, running, done ou failed."""

    id: str
    state: str = "pending"
    done: int = 0
    total: int = 0
    reason: str | None = None
    result: TopicsReport | None = None


class LLMUnavailable(Exception):
    """Nenhum destino da capacidade respondeu (falha, limite ou tempo esgotado)."""
