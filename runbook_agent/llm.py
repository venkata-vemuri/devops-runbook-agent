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

    @staticmethod
    def _to_converse_block(block) -> dict:
        """Translate one Anthropic-style content block into a Bedrock Converse block."""
        kind = block.get("type", "text")
        if kind == "tool_use":
            return {"toolUse": {"toolUseId": block["id"], "name": block["name"], "input": block["input"]}}
        if kind == "tool_result":
            return {"toolResult": {"toolUseId": block["tool_use_id"], "content": [{"text": str(block["content"])}]}}
        return {"text": block.get("text", "")}

    def _create(self, *, messages, system="", max_tokens=600, tools=None, **_ignored):
        # `model` from the caller is ignored: Bedrock uses its own model or inference-profile id.
        converse_messages = []
        for m in messages:
            content = m["content"]
            blocks = [{"text": content}] if isinstance(content, str) else [
                self._to_converse_block(b) for b in content if b.get("type") != "text" or b.get("text", "").strip()
            ]
            converse_messages.append({"role": m["role"], "content": blocks})
        request = dict(
            modelId=self._model_id,
            system=[{"text": system}] if system else [],
            messages=converse_messages,
            inferenceConfig={"maxTokens": max_tokens},
        )
        if tools:
            request["toolConfig"] = {"tools": [
                {"toolSpec": {"name": t["name"], "description": t["description"],
                              "inputSchema": {"json": t["input_schema"]}}} for t in tools
            ]}
        response = self._runtime.converse(**request)
        blocks = response["output"]["message"]["content"]
        usage = response.get("usage", {})
        content = []
        for b in blocks:
            if "text" in b:
                content.append(SimpleNamespace(type="text", text=b["text"]))
            elif "toolUse" in b:
                tu = b["toolUse"]
                content.append(SimpleNamespace(type="tool_use", id=tu["toolUseId"], name=tu["name"], input=tu["input"]))
        return SimpleNamespace(
            content=content,
            stop_reason="tool_use" if response.get("stopReason") == "tool_use" else "end_turn",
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
