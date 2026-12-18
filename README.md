# devops-runbook-agent

A small command-line agent that answers DevOps questions from a folder of Markdown runbooks and
cites its sources. It retrieves the most relevant sections with BM25 keyword search, then asks
Claude to answer using only those sections.

## How it works
1. `retriever.py` splits each Markdown file into chunks at every heading and indexes them with BM25.
2. `agent.py` sends the top chunks to Claude as numbered sources and asks for cited answers.
3. If nothing relevant is found, the agent says so and does not call the model.

## Run it
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"
python -m runbook_agent.cli "Why is my pod in CrashLoopBackOff?"
```

## Test it (no API key needed)
```bash
pytest
```

## Agent and triage modes
```bash
# the model decides when to search the runbooks, up to 4 searches, then answers with citations
python -m runbook_agent.cli --agent "Pod keeps restarting after a deploy"

# paste a monitoring alert; get likely cause, evidence, next steps, and "needs human approval: yes"
python -m runbook_agent.cli --triage "ALERT: CPU 95% on web-01 for 10 minutes"
```
The agent can only call `search_runbooks`. It never runs commands or changes anything, treats tool
results and alerts as untrusted text, and stops after a fixed number of steps. Works with both the
Anthropic API and Bedrock backends (tool calls are translated to the Bedrock Converse format).

## Evals
| Eval | Needs a key? | What it checks |
|---|---|---|
| `python evals/run_retrieval_eval.py` | no | the expected runbook is in the top results |
| `python evals/run_answer_eval.py` | yes | cited answers, required facts, refusals, a prompt-injection case |
| `python evals/run_triage_eval.py` | yes | 12 alerts: right runbook cited, required facts, ends with "Needs human approval: yes", out-of-scope alerts refused |

The retrieval eval runs in CI on every push. The two model evals cost a few pence per run and are run by hand.

## Model backends
The agent works with the Anthropic API (default) or Amazon Bedrock through the Converse API.
Choose with an environment variable:
```bash
export LLM_PROVIDER=bedrock             # or anthropic
export BEDROCK_MODEL_ID="<model or inference-profile id from the Bedrock console>"
python -m runbook_agent.cli --provider bedrock "Why is my pod in CrashLoopBackOff?"
```
In Terraform set `llm_provider`, `bedrock_model_id` and `bedrock_resource_arns`; the Lambda role then gets
only `bedrock:InvokeModel` on those ARNs. Bedrock needs model access enabled in the AWS console and an
account plan that allows it (it was blocked on the AWS Free plan when this was first deployed, so the
live deployment used the Anthropic API first).

## Architecture
```mermaid
flowchart LR
    C[Client] -->|POST /ask + x-access-token| G[API Gateway HTTP API]
    G --> L[Lambda container image]
    L -->|read token and API key| S[Secrets Manager]
    L -->|BM25 over bundled runbooks| R[(Markdown runbooks)]
    L -->|cited answer| M[Claude API or Bedrock]
    L --> CW[CloudWatch logs and error alarm]
    CW --> N[SNS email alert]
    E[ECR immutable image tags] --> L
```

## Deployed and tested
The agent runs as a Lambda container image behind an API Gateway HTTP API, all defined in Terraform.
- **Auth:** every request needs an `x-access-token` header, compared in constant time against a value in Secrets Manager. A missing or wrong token returns 401 (tested live).
- **Input limits:** the body must be JSON like `{"question": "..."}`, up to 500 characters.
- **Immutable image tags:** the ECR repository refuses to overwrite a tag, so each deployment has its own tag. Rolling back means pointing the Lambda at the previous tag.
- **Safe change process:** `terraform plan -var "image_tag=v2"` showed one in-place change and nothing destroyed before it was applied.
- **Honest answers:** a question the runbooks do not cover gets "I could not find that in the docs" and related leads, not an invented answer. A question they do cover (for example CrashLoopBackOff) gets a cited answer with the first checks and common causes.
- **Alerting:** a CloudWatch alarm on Lambda errors sends email through SNS.

Build and push the Lambda image (it must be linux/amd64, and without attestation manifests, which Lambda rejects):
```bash
docker build -f Dockerfile.lambda --platform linux/amd64 --provenance=false --sbom=false -t runbook-agent:v2 .
```
The CLI `Dockerfile` is a separate image used by the CI smoke test.

## Cost and token use
Measured on live calls: a plain question used about 500 input and 250 output tokens. A triage run used about 2,350 input and 540 output tokens because the tool-use loop searches more than once. The loop stops after 4 searches, and questions are capped at 500 characters, so a single request cannot run away.
## Roadmap
- [x] BM25 retrieval with citations
- [x] MCP server for doc search
- [x] Evaluation questions: retrieval, answer quality and prompt-injection checks
- [x] Dockerfile (Lambda container image)
- [x] Deploy to AWS with Terraform (Lambda, API Gateway, Secrets Manager, CloudWatch alarm, SNS)
- [x] Bedrock backend behind a provider switch (code and tests; live Bedrock test pending model access)
- [x] GitHub Actions CI (pytest, retrieval eval, terraform fmt and validate)
- [x] Tool-use loop (the model decides when to search) and alert-triage mode
- [ ] Cost, token and latency metrics in CloudWatch
- [ ] Hybrid retrieval (BM25 plus embeddings) measured against the evals


## Retrieval evaluation
28 questions over 12 runbooks: 12 written with the runbook's own words and 16 in plain language. Scored on whether the right runbook comes first.

| Retriever | Keyword (12) | Paraphrase (16) | Right runbook first | In top 3 |
|---|---|---|---|---|
| BM25 | 12 | 12 | 24/28 | 27/28 |
| Embeddings (bge-small, local) | 12 | 13 | 25/28 | 27/28 |
| Hybrid (BM25 + embeddings, rank fusion) | 12 | 15 | 27/28 | 28/28 |

Limits: a small set, and the runbooks and questions were written by the same person, so a few questions separate the rows. Hybrid is not in the deployed Lambda: it would add the embedding model and onnxruntime to the image for a gain of 3 questions.

Run it: Python 3.12 or 3.13, then `pip install rank-bm25 numpy fastembed` and `python evals/run_retrieval_compare.py --embeddings --show-misses`.

## Monitoring
Each request writes one structured log line with numbers only (never the question, the answer or the token). CloudWatch turns it into metrics: requests, input and output tokens, request time, unanswered questions, wrong-token and bad-request counts, and model failures. Terraform adds a dashboard and three alarms (p95 request time, wrong-token spikes, hourly token spend) that notify the existing alert topic.
