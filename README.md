# devops-runbook-agent

[![CI](https://github.com/venkata-vemuri/devops-runbook-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/venkata-vemuri/devops-runbook-agent/actions/workflows/ci.yml)

A small command-line agent that answers DevOps questions from a folder of Markdown runbooks and cites its sources. It retrieves the most relevant sections with BM25 keyword search, then asks Claude to answer using only those sections.

This is a personal learning project. It uses three small example runbooks, not real company documents.

## How it works

- `retriever.py` splits each Markdown file into chunks at every heading and indexes them with BM25 (with a stopword list and heading/title indexing).
- `agent.py` sends the top chunks to Claude as numbered sources and asks for cited answers.
- If nothing relevant is found, the agent says so and does not call the model.

## Run it (Windows PowerShell)

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:ANTHROPIC_API_KEY = "your-key"
python -m runbook_agent.cli "Why is my pod in CrashLoopBackOff?"
~~~

## Run it (Linux / macOS)

~~~bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"
python -m runbook_agent.cli "Why is my pod in CrashLoopBackOff?"
~~~

Never commit your API key.

## Test it (no API key needed)

~~~
python -m pytest -q
python evals/run_retrieval_eval.py
~~~

The retrieval evaluation asks 7 questions and checks that the expected runbook is in the top 4 results. One question is deliberately outside the runbooks, and the check passes only when nothing is retrieved (the agent refuses). Current result: 7/7. This is a small evaluation and does not measure answer quality yet.

## Docker

~~~
docker build -t runbook-agent .
docker run --rm runbook-agent "How do I renew an SSL certificate?"
docker run --rm -e ANTHROPIC_API_KEY runbook-agent "Why is my pod in CrashLoopBackOff?"
~~~

## CI

GitHub Actions runs the unit tests, the retrieval evaluation, and a Docker build and smoke test on every push.

## Roadmap

- [x] BM25 retrieval with citations
- [x] Retrieval evaluation (7 questions)
- [x] Dockerfile and GitHub Actions CI
- [ ] Answer-quality evaluation
- [ ] Prompt-injection test
- [ ] Tool use and an MCP server for doc search
- [ ] Deploy to AWS with Terraform