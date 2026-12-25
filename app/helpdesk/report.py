import asyncio
import json
import logging

from fastapi import HTTPException

from .ports import JobStore, LLMGateway, TicketSource
from .schemas import LLMUnavailable, PeriodInput, ReportJob, Topic, TopicsReport

CAPABILITY = "relatorio-temas"
TICKETS_PER_CALL = 150
# 34 lotes de ~10 s: com 8 em paralelo o mês sai em menos de 1 minuto.
CONCURRENT_CALLS = 8

logger = logging.getLogger("uvicorn.error")
# O asyncio só guarda referência fraca das tarefas: sem isto elas podem ser coletadas.
_running: set[asyncio.Task] = set()


def start(period: PeriodInput, gateway: LLMGateway, source: TicketSource, jobs: JobStore) -> str:
    """Aceita o pedido e gera o relatório em segundo plano. Devolve o identificador."""
    if period.start > period.end:
        raise HTTPException(status_code=422, detail="A data inicial é posterior à data final")
    job = jobs.create()
    task = asyncio.create_task(_run(job, period, gateway, source))
    _running.add(task)
    task.add_done_callback(_running.discard)
    return job.id


async def _run(job: ReportJob, period: PeriodInput, gateway: LLMGateway, source: TicketSource) -> None:
    try:
        job.result = await _topics(job, period, gateway, source)
        job.state = "done"
    except* LLMUnavailable:
        _fail(job, "Modelo indisponível no momento")
    except* Exception as errors:
        logger.error("relatório %s: erro inesperado: %r", job.id, errors.exceptions)
        _fail(job, "Erro interno ao gerar o relatório")


def _fail(job: ReportJob, reason: str) -> None:
    job.state, job.reason = "failed", reason


async def _topics(job: ReportJob, period: PeriodInput, gateway: LLMGateway,
                  source: TicketSource) -> TopicsReport:
    selected = await asyncio.to_thread(source.in_period, period.start, period.end)
    job.state, job.total = "running", len(selected)
    # O mês inteiro não cabe numa chamada: processa em lotes, alguns por vez.
    batches = [selected[first:first + TICKETS_PER_CALL]
               for first in range(0, len(selected), TICKETS_PER_CALL)]
    slots = asyncio.Semaphore(CONCURRENT_CALLS)

    async def process(batch: list[dict]) -> list[dict]:
        async with slots:
            content = "\n".join(f"[{t['id']}] {t['text']}" for t in batch)
            answer = json.loads(await gateway.complete(CAPABILITY, "topics", content))
            job.done += len(batch)
            return answer["topics"]

    # O primeiro lote que falhar cancela os demais: não se paga por um relatório perdido.
    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(process(batch)) for batch in batches]
    return _merge(period, len(selected), [task.result() for task in tasks])


def _merge(period: PeriodInput, total: int, answers: list[list[dict]]) -> TopicsReport:
    """Une os lotes na ordem em que aparecem no período, para os exemplos serem estáveis."""
    totals: dict[str, dict] = {}
    for item in (item for answer in answers for item in answer):
        current = totals.setdefault(item["topic"], {"count": 0, "examples": []})
        current["count"] += item["count"]
        current["examples"] = (current["examples"] + item["examples"])[:3]
    items = [Topic(topic=name, **data) for name, data in totals.items()]
    items.sort(key=lambda t: (-t.count, t.topic))
    return TopicsReport(start=period.start, end=period.end, total_tickets=total, topics=items)
