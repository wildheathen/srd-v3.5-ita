#!/usr/bin/env bash
# Installazioni sulla VM Colab per la prova. Uso: bash /content/cb/setup_vm.sh
set -euo pipefail
nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
python -V
start=$(date +%s)
pip install -q -U vllm openai sacrebleu sentence-transformers pymupdf
pip install -q chandra-ocr mineru-vl-utils || echo "AVVISO: chandra-ocr o mineru-vl-utils non installati"
python - <<'PY'
import torch, vllm
print("torch", torch.__version__, "cuda", torch.version.cuda, "gpu ok", torch.cuda.is_available())
print("vllm", vllm.__version__)
PY
echo "installazioni: $(( $(date +%s) - start ))s"
