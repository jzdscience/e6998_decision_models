# 补回 ANLI learnability 所需的 StartLux-4B 缓存

2026-11-15，节点检查确认固定 StartLux-4B revision 的安装记录存在，但权重目录不存在。
两个 9B 的目录、config 和四个分片存在；这不是它们的完整内容验收。
此前 direct-matrix 恢复明确不含 StartLux-4B，新实验因而在模型路径检查停止，尚未初始化 allocation 或启动模型。

在公司 code-server 终端整段运行。只调用原 vLLM 环境和冻结下载器，下载同一 revision 到原缓存。
核对完整下载记录、snapshot blob 内容哈希、索引中的分片及旧元数据未变后，自动继续原实验。
无需换提交、重新 clone、清空输出或重建环境。下载收据保存在新目录；任何失败都会停止并保留现有文件。

```bash
(
set -euo pipefail
cd /home/zhanj289/e6998/decision-study-learnability-full
test "$(git rev-parse HEAD)" = c3c8b657285225225b4c81a177f1430ade3f7155
RUNTIME_ROOT=/home/zhanj289/e6998/decision-study
V1="$RUNTIME_ROOT/results/solo-v1"
REPAIR_DIR=$(mktemp -d "$RUNTIME_ROOT/results/startlux4b-cache-repair-XXXXXXXX")

unset PYTHONPATH PYTHONHOME PYTHONSTARTUP HF_ENDPOINT HF_HUB_OFFLINE TRANSFORMERS_OFFLINE
export HF_HOME="$V1/runtime/work/cache/huggingface"
export HF_HUB_CACHE="$HF_HOME/hub" HUGGINGFACE_HUB_CACHE="$HF_HOME/hub"
sha256sum "$V1/runtime/lock.json" "$V1/runtime/installations.json" > "$REPAIR_DIR/metadata.sha256"

"$V1/runtime/work/envs/vllm-0.31.0/bin/python" -I -B \
  scripts/model_probe.py download --model startlux --output-dir "$V1" \
  --result "$REPAIR_DIR/download-startlux.json"

"$RUNTIME_ROOT/.venv-controller/bin/python" -I -B - "$V1" "$REPAIR_DIR" <<'PY'
import json, runpy, sys
from pathlib import Path
v1, repair = map(Path, sys.argv[1:])
expected = json.loads((v1/'runtime/installations.json').read_text())['models']['startlux']
actual = json.loads((repair/'download-startlux.json').read_text())
if actual != expected or actual['revision'] != '416088f77cfce09633906a3675c7cd2e5dabcf10':
    raise SystemExit('BLOCKED: restored snapshot differs from the original installation record')
problems = []
verify = runpy.run_path('scripts/recover_node_runtime.py')['verify_snapshot']
checked = verify(actual['model_path'], 'startlux4b', problems)
if problems or checked == 0:
    raise SystemExit('BLOCKED: ' + '; '.join(problems or ['No verified snapshot files']))
(repair/'verification.json').write_text(json.dumps({
    'status': 'PASS', 'model': actual, 'verified_files': checked,
    'scope': 'Pinned snapshot content; no GPU inference performed by this repair'
}, indent=2) + '\n')
print(f'STARTLUX4B_CACHE_READY: {checked} files verified; receipt: {repair}', flush=True)
PY

sha256sum -c "$REPAIR_DIR/metadata.sha256"
bash scripts/run_learnability.sh "$RUNTIME_ROOT"
)
```

本次路径检查失败尚未创建模型失败尝试，不需要 `--retry-failed`。后续若有新的错误应按新诊断处理。
最终仍以 `STUDY_COMPLETE` 和结果包验收为准；正常换 allocation 续跑见[运行手册](RUN_ANLI_LEARNABILITY_FULL_ZH.md)。
本机只核对冻结实现、命令语法与合成文件验证，不下载真实模型，不宣称节点修复已完成。
