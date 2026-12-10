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
