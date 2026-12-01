"""Explicit TEST DOUBLE. Structured text parsing here is NOT an LLM or model result."""
import json

from app.extraction.providers import Completion
from app.verification.models import content_hash


def source_text(spec):
    return "Synthetic integration fixture; not a public MoMo campaign.\n" + "\n".join(
        path + " = " + json.dumps(value, ensure_ascii=False) for path, value in spec.items() if path != "schema_version")


def proposal(messages):
    source = json.loads(messages[1]["content"])["source"]
    fields = []
    start = 0
    for line in source["text"].splitlines(keepends=True):
        quote = line.rstrip("\r\n")
        if " = " in quote:
            path, value = quote.split(" = ", 1)
            parsed = json.loads(value)
            fields.append({"path": path, "value": parsed,
                           "semantic_status": "not_applicable" if parsed is None else "stated",
                           "evidence": [{"source_id": source["id"], "start": start, "end": start+len(quote), "quote": quote}]})
        start += len(line)
    return {"fields": fields, "unresolved": [], "unsupported": []}


class ScriptedBackend:
    provider = "test_double"
    model = "scripted-integration-fixture"
    model_result = False

    def __init__(self, transform=None, failures=None, paid=False):
        self.transform, self.failures, self.paid = transform, list(failures or []), paid
        self.prompts = []

    def fingerprint(self):
        return {"provider": self.provider, "model": self.model, "model_result": False,
                "variant": content_hash({"transform": self.transform.__name__ if self.transform else "none", "paid": self.paid})}

    def price(self, inputs, outputs):
        return inputs + outputs if self.paid else 0

    async def complete(self, messages, **kwargs):
        self.prompts.append(messages)
        if self.failures:
            raise self.failures.pop(0)
        data = proposal(messages)
        if self.transform:
            data = self.transform(data, len(self.prompts))
        return Completion(json.dumps(data, ensure_ascii=False), 50, 100)
