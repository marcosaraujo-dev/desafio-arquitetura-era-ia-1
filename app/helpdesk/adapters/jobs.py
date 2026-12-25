import uuid

from ..ports import JobStore
from ..schemas import ReportJob


class InMemoryJobStore(JobStore):
    """Pedidos de relatório em memória. Perdidos no reinício, o que o contrato permite."""

    def __init__(self) -> None:
        self._jobs: dict[str, ReportJob] = {}

    def create(self) -> ReportJob:
        job = ReportJob(id=uuid.uuid4().hex[:12])
        self._jobs[job.id] = job
        return job

    def get(self, job_id: str) -> ReportJob | None:
        return self._jobs.get(job_id)
