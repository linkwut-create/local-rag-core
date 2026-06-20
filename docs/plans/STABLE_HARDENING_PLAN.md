# STABLE_HARDENING_PLAN.md

# local-rag-core 稳定化、恢复与长期运维收口规划

## 1. 文档目的

本文定义 `local-rag-core` 在主体功能完成后，距离"个人长期稳定基础设施"仍需完成的工程工作。

本文不是单次任务书，也不是新功能路线图。其目标是系统性解决以下剩余问题：

1. 干净环境安装和测试不可完全复现；
2. optional dependencies、测试和 CI 配置不完全一致；
3. `rag health` 可能把"依赖已安装"误报为"真实模型可用"；
4. mock/simple_flat fallback 仍可能被误认为正式可用状态；
5. MCP dependency 检测与实际实现不一致（检测 `fastmcp`，实际用 `mcp.server.Server`）；
6. Python 3.13 下存在大量 UTC 时间 API 弃用警告（`datetime.utcnow()`）；
7. README、OPS_PLAN、REMAINING_WORK_PLAN 等文档存在历史残留；
8. 备份恢复只完整验证了数据层，没有验证完整神经检索栈；
9. 最新 stable 状态尚未生成新的自动化备份；
10. 没有完善的自动备份、checksum、manifest 和恢复验证工具；
11. Git tag 和历史没有可靠的远程或离线 mirror（当前无 git remote）；
12. source release、personal backup、shareable pack export 尚未自动化区分；
13. Claude Code、Codex、Gemini 的客户端级 runtime smoke test 仍需制度化；
14. 长期 eval、备份、恢复、pack 清理尚未形成定期运维流程。

---

# 2. 当前已知基线（HARD.0 审计冻结 — 2026-06-20）

以下信息来自 HARD.0 基线审计，非陈旧引用。
该段是 hardening 启动时的冻结基线，不代表后续知识入库后的实时库规模。

Post-stable live snapshot (2026-06-21):

```text
Current version:        0.4.0
Current tag:            v0.4.0-personal-stable
Current packs:          22 registered (20 enabled, 2 disabled)
Current indexed chunks: 69341
Current backends:       bge-m3 + Zvec + BGE-Reranker
Current strict ready:   true
Current integrity:      7/7 OK
Current git mirror:     D:\AIProjects\cache\local-rag-core.git
```

```text
Known latest commit:  fd82514
Known latest tag:     v0.3.13
Known phase:          Long-Term Maintenance — OPS complete
Known packs:          8
Known indexed chunks: 5193
Known working tree:   clean
Python version:       3.11.15
OS:                   Windows 11
Tests:                90 passed, 2 warnings (SwigPy*, third-party)
Ruff:                 all checks passed
Git remotes:          NONE — history only on this machine
```

### 审计确认的后端状态

| Backend    | configured_backend | dependency_available | model_loadable | active       |
|------------|--------------------|-----------------------|----------------|--------------|
| Embedding  | bge-m3             | yes                   | yes            | bge-m3       |
| Vector     | zvec               | yes                   | yes            | zvec         |
| Reranker   | bge-reranker       | yes                   | yes            | bge-reranker |

### 审计确认的 pack 结构

| pack_id | source_type | status |
|---------|-------------|--------|
| docs_test_pack | pack | enabled |
| sys6_pack | pack | enabled |
| translator_pack | pack | enabled |
| browser_saved | pack | enabled |
| local_rag_core_project | private_project | enabled |
| local_llm_pipeline_project | private_project | enabled |
| local_translator_agent_project | private_project | enabled |
| local_rag_core_source | source_code_index | enabled |

Chunk source_type distribution: pack=58, private_project=5084, source_code_index=51

### 审计确认的 12 项已知缺陷

| # | 缺陷 | 位置 | 严重度 |
|---|------|------|--------|
| 1 | `datetime.utcnow()` 废弃 API | sqlite.py:38, chunker.py:79, registry.py:20/108/128 (5处) | 🔴 |
| 2 | MCP 检测用 `fastmcp` 而非 `mcp.server` | diagnostics.py:136 vs mcp_server.py:12 | 🔴 |
| 3 | 无 git remote | 仅本机历史 | 🔴 |
| 4 | CHANGELOG v0.2.0 重复 8 次 | CHANGELOG.md | 🟡 |
| 5 | OPS.7/OPS.8 仍标 "In Progress" | OPS_PLAN.md | 🟡 |
| 6 | README 引 `FlagEmbedding` 而非 `CrossEncoder` | README.md §3 | 🟡 |
| 7 | pyproject.toml 缺 `all` extra | pyproject.toml | 🟡 |
| 8 | 备份仅验证数据层 (FTS5+chunk_id) | BACKUP_RESTORE.md / OPS.8 zero12 | 🔴 |
| 9 | 无 schema_version / migration framework | sqlite.py, manifest.py | 🔴 |
| 10 | 无并发控制 / lock 机制 | — | 🟡 |
| 11 | 无 `rag integrity check` 工具 | — | 🟡 |
| 12 | 备份手工 tar/cp，无 manifest/checksum | — | 🟡 |

---

主体能力已经完成：

* SQLite registry
* FTS5 keyword search
* bge-m3 embedding
* Zvec vector index
* BGE-Reranker
* keyword / semantic / hybrid retrieval
* pack build / export / import
* pack enable / disable
* stable chunk_id
* stale chunk cleanup
* source_type / pack scoping
* read-only MCP (4 tools)
* HTTP API (token-gated writes)
* Claude Code / Codex / Gemini / OpenCode MCP 配置
* translator runtime integration
* browser extension integration
* source-code indexing
* eval query set (12 queries)
* data-layer backup and restore verification (zero12)

本规划不得重新设计上述已成立架构，除非发现明确缺陷。

---

# 3. 总体目标

完成本规划后，`local-rag-core` 应达到：

```text
可在干净环境安装
可明确判断真实后端是否可用
不可把 mock fallback 冒充 production-ready
可在另一台机器完整恢复真实检索栈
可自动生成、校验和轮换备份
可区分源代码发布包、个人备份包和可分享知识包
可从私有 remote 或离线 mirror 恢复 Git 历史和 tags
文档与实际代码状态一致
关键检索回归可周期运行
Claude Code / Codex / Gemini 接入可周期验收
```

最终定位：

> 一个可长期依赖、可恢复、可迁移、可回滚的个人本地知识基础设施。

---

# 4. 非目标

本阶段禁止因"顺便优化"而扩展产品范围。

不做：

* 多用户权限系统
* 云端 SaaS
* Web 管理后台
* 自动抓取整个浏览历史
* MCP 写工具
* agent 自动删除、导入、导出或重建知识库
* 新向量数据库迁移
* 新 embedding 模型竞赛
* 大规模 UI 重构
* 新的翻译器或浏览器业务功能
* 无明确收益的架构重写
* 为了测试而重新下载大型模型
* 将 private packs 放入公开发布制品

---

# 5. 执行原则

## 5.1 分阶段提交

每个 HARD 阶段必须：

1. 从 clean working tree 开始
2. 只解决该阶段问题
3. 运行阶段要求的测试
4. 更新项目状态文档
5. 独立 commit
6. 不把不同风险层级的改动混入一个 commit

## 5.2 事实优先

不得根据"依赖存在"推断"模型已加载"。
不得根据"配置文件存在"推断"客户端已调用成功"。
不得根据"备份文件存在"推断"恢复成功"。
不得根据"HTTP 返回错误码"推断"鉴权正确"，除非使用合法请求体验证。

## 5.3 不破坏真实资料

除专门恢复测试外，不应修改真实资料库中的 pack、chunk 和向量索引。

涉及数据操作时：
* 先创建备份
* 使用临时目录
* 不在主库上做破坏性测试
* 不删除用户实际知识数据
* 不把临时测试资料留在正式 registry

---

# 6. 阶段总览

```text
HARD.0  基线冻结与事实审计         [COMPLETE]
HARD.1  依赖、安装与 CI 可复现     [COMPLETE]
HARD.2  Health / Readiness 真实性   [COMPLETE]
HARD.3  安全接口与客户端运行时验收 [COMPLETE]
HARD.4  代码兼容性与文档收敛       [COMPLETE]
HARD.5  完整备份、恢复与跨机器迁移   [COMPLETE]
HARD.6  Git 远程、发布制品与隐私边界  [COMPLETE]
HARD.7  长期运维自动化               [COMPLETE]
HARD.8  最终稳定版验收与发布         [COMPLETE]
```

---

# 7. HARD.0 — 基线冻结与事实审计 [COMPLETE]

## 7.1 检查项目（2026-06-20 执行完毕）

```bash
git status --short          -> clean
git log --oneline -10       -> fd82514 at HEAD
git tag --sort=-creatordate -> v0.3.13 (latest)
git remote -v               -> NONE
python -m pytest tests/ -q  -> 90 passed, 2 warnings
python -m ruff check .      -> All checks passed
python -m local_rag_core.interfaces.cli health -> OK, all real backends
```

## 7.2 基线文档

本文件 `docs/plans/STABLE_HARDENING_PLAN.md` 即为基线文档，Section 2 包含完整审计事实。

## 7.3 HARD.0 Commit

```
docs: record stable hardening baseline and audit facts
```

---

# 8. HARD.1 — 依赖、安装与 CI 可复现

## 8.1 当前问题

* CI 使用 `pip install -e ".[dev]"`
* `dev` extra 包含 `fastmcp` 但项目实际使用 `mcp` SDK（非 fastmcp）
* 无 `all` extra — 需单独安装每个 extra
* 某些测试直接 import optional dependencies，干净环境可能 collection failure

## 8.2 Extras 修正

修正 `pyproject.toml`：将 `mcp` extra 从 `"fastmcp>=0.1.0"` 改为 `"mcp>=1.0.0"`，新增 `all` extra 包含完整依赖。

## 8.3 测试分层

* **Core tests**: SQLite, FTS5, chunking, pack registry, CLI routing, mock embedding, mock reranker, simple vector fallback, source_type filters
* **Optional dependency tests**: 缺少 optional dependency 时 `pytest.skip()`，不 collection failure
* **Real backend tests**: `@pytest.mark.integration` + `@pytest.mark.real_model`

## 8.4 验收标准

* `pip install -e ".[dev]"` 后 core tests 可运行
* 缺少 optional package 时不发生 collection failure
* `pip install -e ".[all]"` 后完整非模型测试通过
* 测试 marker 清晰
* README 记录 minimal / full 安装方式

# 9. HARD.2 — Health / Readiness 真实性

## 9.1 当前问题

* `diagnostics.py:136` 检测 `import fastmcp`，但实际 MCP server 使用 `from mcp.server import Server`
* health 根据 import 成功推断 backend 可用，但不证明模型已加载/collection 可打开
* 无 strict 模式区分 "dependency installed" 和 "model loaded"

## 9.2 目标

区分每个 backend 的状态层：
```text
configured -> dependency_available -> model_cached -> model_loadable -> storage_openable -> active -> (fallback)
```

新增：
```bash
rag health --strict     # 要求所有真实 backend 可用，有 fallback 则失败
rag doctor --profile production
```

## 9.3 MCP dependency 检测修正

将 `diagnostics.py:136` 从 `import fastmcp` 改为 `from mcp.server import Server`。

## 9.4 验收标准

* health 不再把 package import 等同于 model loaded
* strict mode 存在，且 non-zero exit on fallback
* fallback reason 清晰
* MCP 检测与实际实现一致
* CLI 和 HTTP health schema 有测试覆盖

# 10. HARD.3

## MCP Tool Boundary
Verify exact 4-tool set.

## HTTP Write Auth
Use valid payloads to verify credential gate.

## Acceptance
- MCP = 4 tools only
- Unauthorized writes rejected
- Zero side effects

# 11. HARD.4

## UTC Time Fix
Replace datetime.utcnow() in sqlite.py, chunker.py, registry.py (5 places).

## Doc Fixes
- OPS_PLAN OPS.7/8 -> DONE
- CHANGELOG merge v0.2.0 duplicates
- README FlagEmbedding -> CrossEncoder
- PROJECT_STATUS reference HARDENING_PLAN

# 12. HARD.5

## Goals
- backup.py with manifest + checksums
- restore.py with dry-run
- integrity check / integrity check --deep
- Full neural stack restore verification
- Schema versioning

# 13. HARD.6

## Goals
- Git bundle for off-machine backup
- Source release script
- Three artifact types: source release, personal backup, shareable pack
- Privacy scan before release

# 14. HARD.7

## Goals
- Enhance ops_verify.py
- Eval history recording
- Backup rotation
- Pack growth monitoring

# 15. HARD.8

## 30-item Acceptance Matrix
Repository, Installation, Tests, Runtime, Retrieval, MCP/HTTP,
Backup/Restore, Documentation, Artifacts, Supplementary.

## Final State
Development: closed. Maintenance: active. MCP: read-only forever.
Final tag: v0.4.0-personal-stable

# 16. Priorities
P0 (blocks stable): 0->1->2->3+4
P1 (blocks reliability): 5->6
P2 (quality): 7->8

# 17. Report Format
Each phase: Stage, Commit, Files, Problem, Summary, Tests,
Ruff, Health, Eval, Data safety, Docs, Limitations, Status, Hash, Pass?

# 18. Risk Controls
No silent model downloads. Restore dry-run by default.
Overwrite requires --force. backup exists != restore passed.

# 19. Supplementary Index
Schema versioning -> HARD.5/8, Concurrency -> HARD.3/5,
Pack security -> HARD.3/5/6, Reproducibility -> HARD.1/5/8,
Integrity -> HARD.5/7/8, Network security -> HARD.3/8,
Data lifecycle -> HARD.6/7, Performance -> HARD.2/7/8,
RPO/RTO -> HARD.5/7/8, Extended checklist -> HARD.8.

# 20. Claude Execution Rules
1. Verify against repo facts
2. Fix factual fields only
3. Reference in PROJECT_STATUS.md
4. Point REMAINING_WORK_PLAN.md here
5. No code changes with plan doc
6. Each phase separate commit
7. Re-confirm baseline each phase
8. No skipped verification
9. No fallback = production
10. No final release before all passes
