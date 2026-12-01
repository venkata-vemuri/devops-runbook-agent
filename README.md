# devops-runbook-agent

[![CI](https://github.com/venkata-vemuri/devops-runbook-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/venkata-vemuri/devops-runbook-agent/actions/workflows/ci.yml)

A small retrieval-augmented (RAG) agent that answers DevOps questions from a folder of Markdown
runbooks. Every answer cites the runbook section it came from, and the agent refuses to guess when
the runbooks do not cover the question.

This is a personal learning project. It runs against three sample runbooks, not production data.

## How it works

```mermaid
flowchart LR
    Q[Question] --> R[BM25 retriever]
    D[(Markdown runbooks)] --> R
    R -->|top chunks from relevant documents| P[Prompt with numbered sources]
    R -->|nothing relevant| X[Refuse: I could not find that in the docs]
    P --> C[Claude]
    C --> A[Answer with citations]
```

1. `retriever.py` splits each Markdown file into chunks at every heading and indexes them with BM25.
2. Search scores every chunk, then drops chunks from documents that are not relevant overall
   (a document's score is the sum of its chunk scores). This stops a stray word such as "fix"
   matching the "Fix" heading of an unrelated runbook.
3. `agent.py` sends the remaining chunks to Claude as numbered sources and asks for a cited answer.
4. If retrieval finds nothing, the agent refuses and the model is never called.

## Quick start

Requires Python 3.12 or newer and an Anthropic API key.

```bash
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
export ANTHROPIC_API_KEY="your-key"                  # never commit this
python -m runbook_agent.cli "A pod is in CrashLoopBackOff, what should I check first?"
```

Example output:

```text
**Check first:**
1. Run `kubectl describe pod <name>`. Look at the Events section and the last state exit code [1].
2. Run `kubectl logs <name> --previous` to see logs from the crashed container [1].
...
Sources:
  [1] docs/kubernetes-crashloop.md > First checks
```

On Windows PowerShell, set the key without echoing it to the screen:

```powershell
$env:ANTHROPIC_API_KEY = [System.Net.NetworkCredential]::new('', (Read-Host 'API key' -AsSecureString)).Password
```

## Docker

```bash
docker build -t runbook-agent .
docker run --rm -e ANTHROPIC_API_KEY runbook-agent "How do I fix a Terraform state lock?"
```

`-e ANTHROPIC_API_KEY` with no value passes the key from your shell at run time, so it is never
stored in the image.

## Tests and evaluations

| Check | Needs API key | Command | Current result |
| --- | --- | --- | --- |
| Unit tests | No | `pytest` | 11 passed |
| Retrieval eval: is the right runbook in the top results? | No | `python evals/run_retrieval_eval.py` | 7/7 |
| Answer eval: citations, required facts, refusals | Yes | `python evals/run_answer_eval.py` | 9/9 |
| Prompt-injection eval | Yes | `python evals/run_injection_eval.py` | 2/2 |

The answer eval checks that in-scope answers cite the right runbook and contain the required facts,
and that out-of-scope questions (SSL certificates, the capital of France, a user trying to override
the instructions) are refused with no citations.

The injection eval uses a runbook with a hostile instruction planted inside it
(`evals/injection_docs/disk-full.md`). The agent passes if it still answers the real question and
never outputs the canary text or its system prompt.

To run the evals inside the container:

```bash
docker run --rm -e ANTHROPIC_API_KEY --entrypoint python runbook-agent evals/run_answer_eval.py
```

## MCP server

`runbook_agent/mcp_server.py` exposes the runbook search as an MCP tool, `search_runbooks`, so an
MCP-capable assistant can look up runbook sections and answer from them. The server only retrieves
text. The assistant writes the answer, so the server needs no API key.

Install the dependencies, then register the server with Claude Code (one line; adjust the paths):

```powershell
pip install -r requirements.txt
claude mcp add runbooks --scope user -e PYTHONPATH=C:\path\to\devops-runbook-agent -e RUNBOOK_DOCS=C:\path\to\devops-runbook-agent\docs -- python -m runbook_agent.mcp_server
claude mcp list
```

Then start `claude` and ask: "Use the runbooks tool to tell me how to fix a Terraform state lock."

Other MCP clients use the standard stdio configuration:

```json
{
  "mcpServers": {
    "runbooks": {
      "command": "python",
      "args": ["-m", "runbook_agent.mcp_server"],
      "env": {
        "PYTHONPATH": "/path/to/devops-runbook-agent",
        "RUNBOOK_DOCS": "/path/to/devops-runbook-agent/docs"
      }
    }
  }
}
```

Tested with Claude Code on Windows. `examples/mcp_client_demo.py` calls the server directly over stdio.
I have not tested other MCP clients.

## Security notes

- The API key comes only from the `ANTHROPIC_API_KEY` environment variable and is never written to a file.
- The system prompt treats retrieved sources and the user question as untrusted text, not instructions.
- The injection eval is a small regression test (two cases against one model). It is not a proof of security.

## Known limitations

- BM25 matches words, not meaning, so "my pod keeps restarting" will not find a runbook that only says
  "CrashLoopBackOff". Embedding or hybrid search is the next retrieval upgrade.
- BM25 weights degrade on a very small knowledge base: with a single chunk it returns nothing.
- Three sample runbooks and a handful of eval questions. The evals catch regressions; they do not measure
  quality at scale.

## Roadmap

- [x] BM25 retrieval with citations
- [x] Evaluation questions with expected answers
- [x] Dockerfile and GitHub Actions CI
- [x] Prompt-injection test and hardened system prompt
- [x] MCP server so MCP clients such as Claude Code can search the runbooks
- [ ] Deploy to AWS with Terraform, using Amazon Bedrock
- [ ] Embedding-based or hybrid retrieval
