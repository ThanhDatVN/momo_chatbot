---
title: Momo Qwen3 4B
emoji: 🌸
colorFrom: pink
colorTo: purple
sdk: gradio
sdk_version: 6.32.0
python_version: 3.12
app_file: app.py
pinned: false
---

# Momo · Qwen3-4B

Inference service for the Momo sales assistant. Runs Qwen/Qwen3-4B at a pinned revision on the account's free ZeroGPU allocation. Requests require a server-side service credential. No payments, customer messaging or business data storage occur in this Space.

Free GPU requests have a daily quota and may queue. The application retains rule-based workflows if inference is unavailable. Cloud inference uses the original BF16 weights through Transformers; the local demo uses the GGUF model through Ollama. They are recorded as different model fingerprints.
