# BACKUP_RESTORE.md — local-rag-core 备份、恢复、迁移指南

## 目的

本文档定义 `local-rag-core` 知识库的完整备份、恢复和迁移流程，确保：

1. 知识库不会因磁盘故障、系统重装、误操作而丢失；
2. 能在另一台机器或干净目录中恢复出功能等价的知识库；
3. 恢复后的检索结果与恢复前一致（chunk_id、scores、top results）。

---

## 一、备份清单

### 1.1 必须备份

| 路径 | 说明 | 大小参考 |
|------|------|----------|
| `data/packs/` | 所有已注册 pack 的源文档和 chunk 数据 | ~5 MB |
| `storage/registry.sqlite` | 核心注册表（packs、chunks、FTS5 索引） | ~3 MB |
| `storage/zvec/` | Zvec 向量索引（语义搜索依赖） | ~60 MB |
| `PROJECT_STATUS.md` | 项目阶段和验证记录 | ~20 KB |
| `CHANGELOG.md` | 版本变更历史 | ~15 KB |
| `OPS_PLAN.md` | 运维阶段路线图 | ~15 KB |
| `MCP_INTEGRATION.md` | 多工具 MCP 配置参考 | ~8 KB |
| `BACKUP_RESTORE.md` | 本文档 | ~5 KB |
| `.env.example` | 环境变量配置模板 | ~1 KB |
| `KNOWLEDGE_GOVERNANCE.md` | 知识治理规则 | ~8 KB |
| `eval_queries.json` | 固定评估查询集 | ~5 KB |
| `eval/README.md` | 评估体系和指标定义 | ~5 KB |

### 1.2 建议备份（可选）

| 路径 | 说明 |
|------|------|
| `docs/plans/` | 项目规划和设计文档 |
| `scripts/` | 运维脚本（如 `run_eval.py`） |
| `MCP 配置` | `~/.claude/mcp.json`、`~/.codex/config.toml` 中的 local-rag-core 段落 |
| `模型缓存` | `E:\AI\huggingface\hub\` 或 `LOCAL_RAG_MODEL_CACHE` 指向的目录（很大，~2-4 GB/模型） |

### 1.3 明确不备份

| 路径/类型 | 原因 |
|-----------|------|
| `.venv/` | 可通过 `pip install -e .` 重建 |
| `__pycache__/`、`*.pyc` | 编译产物，自动生成 |
| `.local_llm_out/` | 本地 LLM 临时输出 |
| `.mcp_audit/` | MCP 审计日志 |
| `.pytest_cache/`、`.ruff_cache/` | 工具缓存 |
| `tmp_*` 目录 | 临时测试产物 |
| `.git/` | 通过 `git clone` 获取 |
| 大型模型缓存 | 可重新下载，不应混入知识库备份 |

---

## 二、备份操作

### 2.1 创建完整备份

```bash
# 在项目根目录执行
BACKUP_DIR="/path/to/backup/local-rag-core-$(date +%Y%m%d)"
mkdir -p "$BACKUP_DIR"

# 复制核心数据
cp -r data/packs "$BACKUP_DIR/data_packs"
cp storage/registry.sqlite "$BACKUP_DIR/"
cp -r storage/zvec "$BACKUP_DIR/zvec"

# 复制关键文档
cp PROJECT_STATUS.md CHANGELOG.md OPS_PLAN.md MCP_INTEGRATION.md "$BACKUP_DIR/"
cp BACKUP_RESTORE.md KNOWLEDGE_GOVERNANCE.md "$BACKUP_DIR/"
cp .env.example eval_queries.json "$BACKUP_DIR/"
cp -r eval "$BACKUP_DIR/eval"
cp -r docs/plans "$BACKUP_DIR/docs_plans"
cp -r scripts "$BACKUP_DIR/scripts"

# 打包
tar -czf "local-rag-core-backup-$(date +%Y%m%d).tar.gz" -C "$(dirname "$BACKUP_DIR")" "$(basename "$BACKUP_DIR")"

# 记录备份时的项目状态
git log --oneline -5 > "$BACKUP_DIR/git_log.txt"
git rev-parse HEAD > "$BACKUP_DIR/commit_hash.txt"
```

### 2.2 备份前自检

```bash
# 确保系统健康
rag health

# 记录 pack 列表和 chunk 数（用于恢复后比对）
rag pack list > backup_pack_list.txt
python -c "
from local_rag_core.diagnostics import get_system_status
s = get_system_status()
print(f'Packs: {s[\"registered_packs\"]}')
print(f'Chunks: {s[\"indexed_chunks\"]}')
" > backup_chunk_count.txt

# 跑一次 eval 作为基准
PYTHONIOENCODING=utf-8 python scripts/run_eval.py --output backup_eval_baseline.json

# 将对比文件也加入备份
cp backup_pack_list.txt backup_chunk_count.txt backup_eval_baseline.json "$BACKUP_DIR/"
```

---

## 三、恢复流程

### 3.1 前提条件

- 目标机器已安装 Python 3.10+
- 已 clone 项目仓库到目标基线 commit
- 备份文件已解压到可访问路径

### 3.2 恢复步骤

```bash
# 1. Clone 项目并切换到备份时的 commit
git clone <repo-url> local-rag-core-restored
cd local-rag-core-restored
git checkout $(cat /path/to/backup/commit_hash.txt)

# 2. 安装依赖
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e ".[dev,mcp,api,embedding,rerank,vector]"

# 3. 复制环境配置
cp /path/to/backup/.env.example .env
# 编辑 .env，填入实际路径和 token

# 4. 恢复核心数据
cp /path/to/backup/registry.sqlite storage/
cp -r /path/to/backup/data_packs data/packs
cp -r /path/to/backup/zvec storage/

# 5. 验证恢复结果
rag health
```

### 3.3 Windows 路径注意事项

恢复时需要注意：

1. `storage/registry.sqlite` 中的 `source_path` 字段存储了绝对路径，恢复到不同机器时需要：
   - 将项目放在与原机器相同的路径下，或
   - 接受 `source_path` 指向旧路径（不影响检索功能，仅影响 `chunk get` 中的路径显示）

2. 模型缓存路径 `LOCAL_RAG_MODEL_CACHE` 在新机器上可能不同，需要重新配置。

3. Zvec 索引使用相对路径（基于 `storage/zvec/<pack_id>/`），跨机器兼容。

---

## 四、恢复验证

### 4.1 健康检查

```bash
rag health
```

预期输出应包含：
```
Database: OK
FTS5: OK
Embedding backend: bge-m3 (或 mock)
Vector backend: zvec (或 simple_flat)
Reranker backend: bge-reranker (或 mock)
Registered packs: <与备份前一致>
Indexed chunks: <与备份前一致>
```

### 4.2 Pack 一致性检查

```bash
# 对比恢复前后的 pack 列表
rag pack list > restored_pack_list.txt
diff backup_pack_list.txt restored_pack_list.txt
```

### 4.3 检索一致性检查

```bash
# 跑固定 eval
PYTHONIOENCODING=utf-8 python scripts/run_eval.py --output restored_eval.json

# 对比 top-1 / top-3 指标
python -c "
import json
baseline = json.load(open('backup_eval_baseline.json'))
restored = json.load(open('restored_eval.json'))
for b, r in zip(baseline['results'], restored['results']):
    match = 'OK' if b['top1_pack'] == r['top1_pack'] else 'MISMATCH'
    print(f'{match} {b[\"id\"]}: {b[\"top1_pack\"]} vs {r[\"top1_pack\"]}')
print(f'Top-1 baseline: {baseline[\"summary\"][\"top1_accuracy\"]}')
print(f'Top-1 restored:  {restored[\"summary\"][\"top1_accuracy\"]}')
"
```

### 4.4 MCP / HTTP 验证

```bash
# 确认 MCP 工具可用（启动 MCP server 后检查工具列表）
python -m local_rag_core.interfaces.mcp_server &
# 在 Claude Code 或其他 MCP 客户端中检查 kb.* 工具

# 确认 HTTP API 可用
uvicorn local_rag_core.interfaces.api:app --host 127.0.0.1 --port 8000 &
curl http://127.0.0.1:8000/health
```

---

## 五、迁移场景

### 5.1 同机器迁移（换目录）

```bash
# 在新目录 clone 项目，按 §3 恢复流程操作
# 注意更新 MCP 配置中的 cwd 路径
```

### 5.2 跨机器迁移

1. 在旧机器执行完整备份（§2）；
2. 将备份文件传输到新机器；
3. 按 §3 恢复流程操作；
4. 重新配置模型缓存路径（`LOCAL_RAG_MODEL_CACHE`）；
5. 重新配置 Claude Code / Codex / Gemini CLI 的 MCP 连接；
6. 执行完整恢复验证（§4）。

### 5.3 仅迁移知识库（不迁移代码）

如果新机器上已有代码但无知识库数据：

```bash
# 只复制 data/ 和 storage/ 目录
scp -r old-machine:/path/to/local-rag-core/data/packs data/
scp old-machine:/path/to/local-rag-core/storage/registry.sqlite storage/
scp -r old-machine:/path/to/local-rag-core/storage/zvec storage/

# 验证
rag health
```

---

## 六、备份频率建议

| 场景 | 频率 | 保留份数 |
|------|------|----------|
| 每次重要变更后 | 按需 | 最近 3 份 |
| 每日自动 | 每天 | 最近 7 份 |
| 模型缓存 | 每月或按需 | 1 份 |
| OPS 阶段完成后 | 立即 | 永久保留 |

---

## 七、已知限制

1. **source_path 包含绝对路径**：恢复后 `source_path` 可能指向不存在的旧路径，不影响检索但影响路径显示。
2. **模型缓存路径**：不同机器上需要重新配置 `LOCAL_RAG_MODEL_CACHE`。
3. **Zvec 版本兼容性**：Zvec 索引格式可能在不同版本间不兼容，建议记录 Zvec 版本。
4. **编码问题**：Windows 上 CLI 输出可能有 GBK 编码错误，备份验证脚本应设置 `PYTHONIOENCODING=utf-8`。

---

## 八、回滚

如果恢复失败或恢复后发现问题：

```bash
# 1. 停止当前服务
# 2. 清空当前 data/ 和 storage/
rm -rf data/packs/* storage/registry.sqlite storage/zvec/*

# 3. 从上一个有效备份恢复
# 按 §3 恢复流程操作

# 4. 切换到上一个稳定 commit
git checkout <上一个稳定 commit>

# 5. 重新安装依赖
pip install -e ".[dev,mcp,api,embedding,rerank,vector]"

# 6. 验证
rag health
pytest
```

---



## 九、三类制品区分

项目产生三类不同的制品：

### A. Source Release（源码发布包）
只含代码、测试、文档，不含任何私人知识库数据。
- 生成: 使用 `git archive` 或从 clean checkout 打包源码
- 包含: src/, tests/, scripts/, docs/, eval/, *.md, *.toml
- 排除: .git/, storage/, data/, private config

### B. Personal Backup（个人备份包）
完整知识库数据，仅供个人恢复。不应公开发布。
- 生成: 按本文档第 2 节备份流程创建
- 包含: 源码 + data/packs/, data/private_kb/, storage/, git bundle

### C. Shareable Pack Export（可分享资料包）
单个 pack 导出，可分享。
- 生成: rag pack export <pack_id>
- 排除: private_project, 其他 pack, registry

### Git 历史保护
主仓库已配置本地 bare mirror remote：

```text
origin  D:\AIProjects\cache\local-rag-core.git
```

日常收口时运行：

```bash
git push --mirror origin
```

The bundle contains these 10 refs:
898044a1ca90f7e9efe7d4e155833924e48fb722 refs/codex/turn-diffs/captures/1781971481791/b4148a4e-7295-4cb3-965a-fd3cb8578cfe/base
4a1b71257872c3e8aac3a72597f55b7878315406 refs/heads/master
9070912eff58a9774ab6654bb849ae6fb8cf1231 refs/tags/v0.3.10
576c12cc7970123851d24f9b981395073c4d0d30 refs/tags/v0.3.11
b193d1604a62d3f82df75ae6e9391589e67174c6 refs/tags/v0.3.12
fd82514c1d2ff79ae030a7de8d18e9a4afd48df3 refs/tags/v0.3.13
8e8822ec9650750243034e6d333d1aa62b12c825 refs/tags/v0.3.8
ea2bf740d6b64481f7f17882a626e2fe9b47a042 refs/tags/v0.3.9
a6d65e9715c0fc7e4a3926af31534e8379fe50bd refs/tags/v0.4.0-personal-stable
4a1b71257872c3e8aac3a72597f55b7878315406 HEAD
The bundle records a complete history.
The bundle uses this hash algorithm: sha1

---

## 十、快速参考

```bash
# 备份
tar -czf local-rag-core-backup-$(date +%Y%m%d).tar.gz \
  data/packs storage/registry.sqlite storage/zvec \
  PROJECT_STATUS.md CHANGELOG.md OPS_PLAN.md MCP_INTEGRATION.md \
  BACKUP_RESTORE.md KNOWLEDGE_GOVERNANCE.md .env.example \
  eval_queries.json eval/ docs/plans/ scripts/

# 恢复
tar -xzf local-rag-core-backup-YYYYMMDD.tar.gz
cp -r <extracted>/data_packs data/packs
cp <extracted>/registry.sqlite storage/
cp -r <extracted>/zvec storage/

# 验证
rag health
rag pack list
PYTHONIOENCODING=utf-8 python scripts/run_eval.py
```
