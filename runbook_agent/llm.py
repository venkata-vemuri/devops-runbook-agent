"""Model backends. The agent talks to anything shaped like the Anthropic client
(`client.messages.create(...)`), so Amazon Bedrock is added as a thin adapter."""
import os
from types import SimpleNamespace


class BedrockClient:
    """Adapter that exposes the Anthropic-style `messages.create` on the Bedrock Converse API."""

    def __init__(self, model_id: str, region: str | None = None, runtime=None):
        if not model_id:
            raise ValueError("BEDROCK_MODEL_ID is required when LLM_PROVIDER=bedrock")
        if runtime is None:
            import boto3  # imported lazily so the Anthropic path and tests need no boto3

            runtime = boto3.client("bedrock-runtime", region_name=region)
        self._runtime = runtime
        self._model_id = model_id
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, *, messages, system="", max_tokens=600, **_ignored):
        # `model` from the caller is ignored: Bedrock uses its own model or inference-profile id.
        response = self._runtime.converse(
            modelId=self._model_id,
            system=[{"text": system}] if system else [],
            messages=[
                {"role": m["role"], "content": [{"text": m["content"]}]} for m in messages
            ],
            inferenceConfig={"maxTokens": max_tokens},
        )
        blocks = response["output"]["message"]["content"]
        usage = response.get("usage", {})
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=b["text"]) for b in blocks if "text" in b],
            usage=SimpleNamespace(
                input_tokens=usage.get("inputTokens", 0),
                output_tokens=usage.get("outputTokens", 0),
            ),
        )


def make_client(provider: str | None = None, api_key: str | None = None):
    """Return a model client for LLM_PROVIDER = 'anthropic' (default) or 'bedrock'."""
    provider = (provider or os.environ.get("LLM_PROVIDER", "anthropic")).lower()
    if provider == "bedrock":
        return BedrockClient(os.environ.get("BEDROCK_MODEL_ID", ""), os.environ.get("AWS_REGION"))
    if provider == "anthropic":
        import anthropic

        return anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
    raise ValueError(f"Unknown LLM_PROVIDER: {provider!r} (use 'anthropic' or 'bedrock')")
