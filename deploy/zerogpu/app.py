"""Authenticated structured inference on the owner's free ZeroGPU allocation."""
import hmac
import json
import os
import time

import gradio as gr
import outlines
from outlines.types import JsonSchema
import spaces
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen3-4B"
REVISION = "1cfa9a7208912126459214e8b04321603b3df60c"
API_VERSION = "momo-zero-gpu-1"
SECRET = os.environ.get("MOMO_SERVICE_TOKEN", "")
if len(SECRET) < 32:
    raise RuntimeError("service_credential_required")

tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION, trust_remote_code=False)
weights = AutoModelForCausalLM.from_pretrained(
    MODEL, revision=REVISION, trust_remote_code=False, use_safetensors=True,
    dtype=torch.bfloat16, device_map="cuda")
weights.eval()
model = outlines.from_transformers(weights, tokenizer)


def metadata():
    return {"ready": True, "model_repo": MODEL, "model_revision": REVISION,
            "api_version": API_VERSION, "quota_mode": "free_zero_gpu",
            "usage_method": "tokenized_visible_output"}


@spaces.GPU(duration=60)
def gpu_generate(messages, schema, maximum):
    started = time.monotonic()
    prompt = tokenizer.apply_chat_template(messages, tokenize=False, add_generation_prompt=True, enable_thinking=False)
    generator = outlines.Generator(model, JsonSchema(json.dumps(schema)))
    with torch.inference_mode():
        answer = generator(prompt, max_new_tokens=maximum, do_sample=False)
    # Validate complete JSON before presenting it as a complete generation.
    json.loads(answer)
    return {**metadata(), "text": answer, "input_tokens": len(tokenizer.encode(prompt, add_special_tokens=False)),
            "output_tokens": len(tokenizer.encode(answer, add_special_tokens=False)), "status": "complete",
            "generation_ms": int((time.monotonic() - started) * 1000)}


def infer(messages_json: str, schema_json: str, maximum: int, request: gr.Request):
    supplied = request.headers.get("x-momo-service-token", "") if request else ""
    if not hmac.compare_digest(supplied, SECRET):
        raise gr.Error("service_credential_required")
    if len(messages_json.encode()) + len(schema_json.encode()) > 40000:
        raise gr.Error("request_too_large")
    messages, schema = json.loads(messages_json), json.loads(schema_json)
    if (not isinstance(messages, list) or not 1 <= len(messages) <= 20 or
            any(not isinstance(m, dict) or m.get("role") not in ("system", "user", "assistant") or
                not isinstance(m.get("content"), str) for m in messages)):
        raise gr.Error("invalid_messages")
    if not isinstance(schema, dict) or not 1 <= maximum <= 1024:
        raise gr.Error("invalid_generation_request")
    return gpu_generate(messages, schema, int(maximum))


with gr.Blocks() as demo:
    gr.Markdown("# Momo · Qwen3-4B\nDịch vụ AI cho trợ lý bán hàng. Hạn mức ZeroGPU miễn phí áp dụng.")
    status_button = gr.Button("Trạng thái mô hình")
    status_button.click(metadata, outputs=gr.JSON(label="Mô hình"), api_name="metadata")
    with gr.Column(visible=False):
        trigger = gr.Button("infer")
        trigger.click(infer, inputs=[gr.Textbox(), gr.Textbox(), gr.Number(value=1024, precision=0)],
                      outputs=gr.JSON(), api_name="infer", concurrency_limit=1)

demo.queue(max_size=8).launch()
