import os

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from . import classification, extraction, report, suggestion
from .adapters.gateway import OpenAIGateway
from .adapters.tickets import JsonlTicketSource
from .schemas import (Classification, LLMUnavailable, OrderData, PeriodInput, ReplySuggestion,
                      TicketInput, TopicsReport)

# Teto de tempo por chamada, em segundos. Cobre tentativas e fallbacks do gateway (ADR 0004).
DEADLINES = {
    classification.CAPABILITY: 14.0,
    extraction.CAPABILITY: 14.0,
    suggestion.CAPABILITY: 25.0,
    report.CAPABILITY: 50.0,
}

app = FastAPI(title="Helpdesk")
gateway = OpenAIGateway(os.environ["GATEWAY_URL"], os.environ["GATEWAY_API_KEY"], DEADLINES)
ticket_source = JsonlTicketSource("/data/tickets.jsonl")


@app.exception_handler(LLMUnavailable)
def llm_unavailable(request: Request, error: LLMUnavailable) -> JSONResponse:
    return JSONResponse({"detail": "Modelo indisponível no momento"}, status_code=503)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/tickets/classification")
async def classify_ticket(ticket: TicketInput) -> Classification:
    return await classification.classify(ticket, gateway)


@app.post("/tickets/reply-suggestion")
async def suggest_reply(ticket: TicketInput) -> ReplySuggestion:
    return await suggestion.suggest(ticket, gateway)


@app.post("/tickets/extraction")
async def extract_order_data(ticket: TicketInput) -> OrderData:
    return await extraction.extract(ticket, gateway)


@app.post("/reports/topics")
async def topics_report(period: PeriodInput) -> TopicsReport:
    return await report.topics(period, gateway, ticket_source)
