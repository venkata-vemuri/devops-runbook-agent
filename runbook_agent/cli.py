"""Command-line entry point: python -m runbook_agent.cli "your question" """
import argparse

from .agent import ask
from .agentloop import run_agent, triage
from .llm import make_client
from .retriever import Retriever


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask the runbook agent a question.")
    parser.add_argument("question", nargs="+", help="your question")
    parser.add_argument("--docs", default="docs", help="folder of Markdown docs (default: docs)")
    parser.add_argument("-k", type=int, default=4, help="number of chunks to retrieve")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--agent", action="store_true", help="let the model search the runbooks with a tool")
    mode.add_argument("--triage", action="store_true", help="treat the text as a monitoring alert and triage it")
    parser.add_argument("--provider", choices=["anthropic", "bedrock"],
                        help="model backend (default: LLM_PROVIDER env var, else anthropic)")
    args = parser.parse_args()

    retriever = Retriever.from_dir(args.docs)
    client = make_client(args.provider)
    text = " ".join(args.question)
    if args.triage:
        answer = triage(text, retriever, client=client)
    elif args.agent:
        answer = run_agent(text, retriever, client=client)
    else:
        answer = ask(text, retriever, client=client, k=args.k)

    print(answer.text)
    if answer.sources:
        print("\nSources:")
        for i, c in enumerate(answer.sources, start=1):
            print(f"  [{i}] {c.source} > {c.heading}")
        print(f"\n[tokens: in={answer.input_tokens}, out={answer.output_tokens}]")


if __name__ == "__main__":
    main()
