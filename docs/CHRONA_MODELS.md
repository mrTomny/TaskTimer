# Chrona — local models / Хрона — локальные модели

The models are not included in the source archive or installer. TaskTimer downloads them directly from Hugging Face after user confirmation. The download URLs and expected SHA-256 values are defined in `tabs/services.py` (`ModelDownloadService.MODELS`). No build-time download is performed.

| Profile | File | Upstream model card | Declared license |
|---|---|---|---|
| lite | Qwen3-0.6B-Q4_0.gguf | https://huggingface.co/ggml-org/Qwen3-0.6B-GGUF | Apache-2.0 |
| full | Qwen3-1.7B-Q4_K_M.gguf | https://huggingface.co/ggml-org/Qwen3-1.7B-GGUF | Apache-2.0 |

Model cards checked 2026-11-27. License text: https://www.apache.org/licenses/LICENSE-2.0 ; upstream models: https://huggingface.co/Qwen/Qwen3-0.6B and https://huggingface.co/Qwen/Qwen3-1.7B .
The declared cards do not prove the identity of the exact downloaded artifacts; retain the model hashes and recheck the source if the catalog changes. The separately bundled native llama.cpp runtime has its own notices and provenance; the model license does not cover all DLLs.
