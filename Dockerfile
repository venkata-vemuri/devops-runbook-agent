FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY runbook_agent/ runbook_agent/
COPY docs/ docs/
COPY evals/ evals/
COPY tests/ tests/

RUN useradd --create-home appuser
USER appuser

ENTRYPOINT ["python", "-m", "runbook_agent.cli"]