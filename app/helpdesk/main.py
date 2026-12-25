import os

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import JSONResponse, StreamingResponse

from . import classification, extraction, report, suggestion
from .adapters.gateway import OpenAIGateway
from .adapters.jobs import InMemoryJobStore
from .adapters.tickets import JsonlTicketSource
from .schemas import (Classification, LLMUnavailable, OrderData, PeriodInput, ReportJob,
                      TicketInput, TopicsReport)

# Teto de tempo por chamada, em segundos. Cobre tentativas e fallbacks do gateway (ADR 0004).
DEADLINES = {
    classification.CAPABILITY: 14.0,
    extraction.CAPABILITY: 14.0,
    # F2 é streaming: o teto vale até o primeiro trecho.
    suggestion.CAPABILITY: 13.0,
    report.CAPABILITY: 50.0,
}

app = FastAPI(title="Helpdesk")
gateway = OpenAIGateway(os.environ["GATEWAY_URL"], os.environ["GATEWAY_API_KEY"], DEADLINES)
ticket_source = JsonlTicketSource("/data/tickets.jsonl")
# Estado em memória: exige um único processo do uvicorn (ADR 0009).
jobs = InMemoryJobStore()
RETRY_AFTER_SECONDS = "5"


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
async def suggest_reply(ticket: TicketInput) -> StreamingResponse:
    events = await suggestion.suggest(ticket, gateway)
    # A borda bufferiza por padrão; o cabeçalho X-Accel-Buffering desliga isso só nesta resposta.
    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events, media_type="text/event-stream", headers=headers)


@app.post("/tickets/extraction")
async def extract_order_data(ticket: TicketInput) -> OrderData:
    return await extraction.extract(ticket, gateway)


@app.post("/reports/topics", status_code=202)
async def request_topics_report(period: PeriodInput) -> Response:
    job_id = report.start(period, gateway, ticket_source, jobs)
    # Location relativo: a borda repassa o Host sem a porta.
    headers = {"Location": f"/reports/topics/status/{job_id}", "Retry-After": RETRY_AFTER_SECONDS}
    return Response(status_code=202, headers=headers)


@app.get("/reports/topics/status/{job_id}")
async def topics_report_status(job_id: str) -> Response:
    job = find_job(job_id)
    if job.state == "done":
        return Response(status_code=303, headers={"Location": f"/reports/topics/{job.id}"})
    if job.state == "failed":
        return JSONResponse({"state": job.state, "reason": job.reason})
    body = {"state": job.state, "progress": f"{job.done}/{job.total}"}
    return JSONResponse(body, headers={"Retry-After": RETRY_AFTER_SECONDS})


@app.get("/reports/topics/{job_id}")
async def topics_report_result(job_id: str) -> TopicsReport:
    job = find_job(job_id)
    if job.result is None:
        raise HTTPException(status_code=404, detail="Relatório ainda não disponível")
    return job.result


def find_job(job_id: str) -> ReportJob:
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Pedido de relatório não encontrado")
    return job
