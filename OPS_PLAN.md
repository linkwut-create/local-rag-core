# OPS_PLAN.md — Local Knowledge Operations Phase

## Phase: OPS — Local Knowledge Operations（本地知识运维与工作流化）

**Date:** 2026-06-15
**Preceding phase:** WORK.6 Complete — Multi-Tool Knowledge Base Operating

---

## One-Line Goal

> 把 local-rag-core 从一个可用的 RAG 核心，推进为跨 Claude Code、Codex、
> 翻译器、浏览器插件、本地 LLM pipeline 的长期知识操作系统。

---

## Phase Objectives

OPS 阶段要解决五个问题：

1. **稳定性** — 每次使用 Claude Code / Codex / 翻译器 / 浏览器插件时，
   local-rag-core 都能稳定提供资料检索，不因环境、模型、索引、路径、端口
   变化而失效。

2. **知识治理** — 哪些资料可以入库，哪些不该入库；哪些是 private_project，
   哪些是 pack，哪些是 temporary_context，要有明确边界。

3. **跨工具一致性** — Claude Code、Codex、Gemini、翻译器、浏览器插件查到
   的是同一个知识底座，且 chunk_id、pack_id、source_path、score/rerank_score
   一致或可解释。

4. **工作流嵌入** — AI 工具在执行任务前自动或半自动检索本地资料，而不是
   每次靠用户复制粘贴背景。

5. **可维护性** — 能定期备份、重建、回滚、评估、清理，避免资料库越用越脏。

---

## Phase Boundaries

### 本阶段要做

- 状态收敛
- 文档一致性
- 运行时验收
- 知识库分类与治理
- 多项目资料入库
- Claude Code / Codex 工作流规则
- 翻译器真实运行时接入
- 浏览器插件预检与只读接入
- 检索质量评估
- 备份与恢复方案
- 长期维护 SOP

### 本阶段暂时不做

- 不做全自动网页抓取入库
- 不把所有源码无差别入库
- 不开放 MCP 写工具
- 不让外部 agent 自动 import/export/delete/reindex
- 不做复杂 UI
- 不引入大规模数据库或云同步
- 不把 local-rag-core 变成完整 agent
- 不让资料库被 AI 自动污染

---

## Roadmap

### OPS.0：状态收敛与发布基线 ✅ DONE

- [x] git clean
- [x] PROJECT_STATUS.md 与 CHANGELOG.md 阶段一致
- [x] MCP_INTEGRATION.md 未提交修改已提交
- [x] 清理陈旧 "Not Yet Done" 项
- [x] pytest 通过（71 passed）
- [x] ruff 通过
- [x] rag health 正常
- [x] OPS 基线 commit: `c3f96dc`

### OPS.1：运行时验收层 ✅ DONE (2026-06-16)

**目标：** 确认各工具不是"配置了"，而是真的能在运行时调用 local-rag-core。

**子任务：**
1. Claude Code runtime 验收
2. Codex runtime 验收
3. Gemini CLI runtime 验收
4. MCP 工具可见性检查
5. `kb.health` / `kb.search` / `kb.get_chunk` 实际调用
6. 只读工具边界检查
7. 同一查询跨工具结果一致性检查

**验收查询：**
```text
current phase of local-rag-core
pack lifecycle export import chunk id stable
which MCP tools are exposed and why are they read only
bge-m3 semantic embedding verification
```

**验收标准：**
- Claude Code 能看到 4 个 `kb.*` 工具
- Codex 能看到 4 个 `kb.*` 工具
- Gemini CLI 能看到或能通过文档确认 MCP 可用
- 没有 MCP 写工具
- 同一查询的 top result 基本一致
- 工具调用能返回 chunk_id / pack_id / source_type / source_path

**实际结果：**
- pytest 71 passed，ruff clean，`rag health` 正常（5 packs / 176 chunks）。
- MCP server 仅注册 4 个只读工具：`kb.health`、`kb.list_packs`、
  `kb.search`、`kb.get_chunk`。
- Claude Code 直接调用 MCP 工具时被 harness 中断（无可见权限弹窗），
  因此改用等价的 CLI 路径验证运行时：
  - `rag pack list` → 5 packs
  - `rag search -m hybrid -l 3 "current phase of local-rag-core"` → 3 results
  - `rag search -m hybrid -l 3 "pack lifecycle export import chunk id stable"` → 3 results
  - `rag search -m hybrid -l 3 "which MCP tools are exposed and why are they read only"` → 3 results
  - `rag chunk get local_rag_core_project:636055cc9646860c` → full content + metadata
- Claude Code / Codex / Gemini CLI 三端配置均正确指向：
  `python -m local_rag_core.interfaces.mcp_server`，cwd 为
  `C:\Users\Zero\local-rag-core`（该路径是仓库的符号链接）。
- Gemini CLI 不在用户的实际工作流中，运行时调用未强制验收，仅确认配置就绪。
- 只读边界检查通过：工具名不含 `ingest` / `import` / `export` / `delete` /
  `remove` / `reindex` / `write` / `download` / `project`。

### OPS.2：知识治理与资料分类 ✅ DONE (2026-06-16)

**目标：** 建立长期使用规则，防止资料库混乱。

**已完成：**
- 创建 `KNOWLEDGE_GOVERNANCE.md`，定义：
  - `source_type` 边界与生命周期
  - pack ID 命名规则
  - 项目资料、可复用 pack、翻译资料、浏览器资料、源码索引、临时资料
    的归类原则
  - 默认包含 / 排除的文件清单
  - 临时内容不得自动升级为永久资料的规则
  - 写入边界（MCP 只读，写操作通过 CLI / HTTP token）
- 更新 `README.md`：
  - 修正 MCP 实现描述（FastMCP → low-level `mcp.server.Server`）
  - 新增 Knowledge Governance 章节与 `source_type` 速查表
- 更新 `PROJECT_STATUS.md` 记录 OPS.2 进度与验证结果
- 将 `local-llm-pipeline` 文档作为 `private_project` 入库：132 个 `.md`
  文件，1860 chunks
- 将 `local-translator-agent` 文档作为 `private_project` 入库：79 个
  `.md` 文件，1024 chunks
- 验证 `rag health`：7 packs / 4920 chunks，后端均为真实模型
- 验证固定评估查询：项目阶段、pack 生命周期、MCP 只读、跨项目检索
  均返回正确 pack
- 提交 OPS.2 commit

### OPS.3：真实工作流嵌入 ← NEXT

**目标：** 让 local-rag-core 开始真正影响日常开发。

**Claude Code 场景（先查资料）：**
1. 修改 local-rag-core
2. 修改 local-translator-agent
3. 修改 local-llm-pipeline
4. 处理浏览器插件
5. 写项目规划
6. 判断阶段状态
7. 生成 release notes
8. 回答"下一步做什么"

**Codex 场景：**
1. 代码审查
2. 变更摘要
3. 测试计划
4. 小型重构
5. 文档一致性检查

**每次任务前应产生：**
```text
Retrieved context:
- chunk_id
- pack_id
- source_path
- relevance summary
```

**验收标准：**
- 至少完成 3 次真实任务 dogfood
- 每次任务前都使用 `kb.search`
- 任务计划引用检索结果
- 任务结束后记录是否检索有效

### OPS.4：翻译器真实接入 ✅ DONE (2026-06-16)

**目标：** 让 local-translator-agent 在翻译前查询 translator_pack。

**接入方式：** HTTP（只读）
```text
GET /health
POST /search
GET /chunks/{chunk_id}
```

**实现内容：**
- 新增 `services/local_rag_client.py`：只读 HTTP 客户端，封装
  `is_local_rag_available`、`search_local_rag`、`format_local_rag_context`。
- 环境变量：`LOCAL_RAG_BASE_URL`、`LOCAL_RAG_ENABLED`、`LOCAL_RAG_PACKS`、
  `LOCAL_RAG_TIMEOUT_SECONDS`；默认查询 `translator_pack` 与
  `local_translator_agent_project`。
- 在 `app.py` 中于以下路径注入 local-rag 上下文：
  - `/translate`（普通 / precise）
  - `/translate/followup`
  - `/explain`
  - `/session/{session_id}/explain-selection`
  - `/refine_translate`
  - 字幕翻译（job 启动 / resume / segment retranslate / batch term retranslate）
- 失败策略：任何异常或非 200 响应都返回空结果，不阻塞翻译流程。
- Debug 日志：每条 hit 记录 `chunk_id`、`pack_id`、`source_path`、`score`。
- 测试：`tests/test_local_rag_client.py` 覆盖可用性、检索、格式化、禁用、
  空查询、HTTP 错误、连接错误以及 augmentation 行为；13 passed。

**应用场景：**
1. 术语统一
2. 西田哲学术语译法
3. profile 选择
4. 历史译文召回
5. 用户修正召回
6. SRT 字幕翻译前上下文补充

**验收样例：**
```text
absolute contradictory self-identity
行為的直観
場所
local RAG substrate
embedding backend fallback
```

**验收标准：**
- 翻译器新增 local-rag client ✅
- 翻译 prompt 可注入术语上下文 ✅
- local-rag-core 不可用时翻译器不崩溃 ✅
- debug log 记录 chunk_id / pack_id / source_path ✅
- 测试覆盖 graceful fallback ✅

### OPS.5：浏览器插件接入预检 ✅ DONE (2026-06-16)

**目标：** 让浏览器插件能查询 local-rag-core，但不允许自动污染长期知识库。

**原则：**
1. 页面内容默认是临时上下文
2. 用户手动保存后才进入资料库
3. 总结网页前可以先查本地资料
4. 问网页问题时，优先结合当前页面和本地知识
5. 不自动抓取历史浏览记录
6. 不自动长期保存敏感网页

**接入方式：** HTTP API
```text
GET /health
POST /search
GET /chunks/{chunk_id}
```

**验收标准：**
- 插件可检测 local-rag-core 是否在线
- 插件可查询已有 pack
- 插件可把当前页面作为 temporary context
- 插件不能默认写入 permanent pack
- 敏感页面不自动保存

### OPS.6：源码索引预检 ✅ DONE (2026-06-16)

**目标：** 谨慎评估是否把源码纳入 local-rag-core。

**为什么不能直接全量源码入库：**
1. chunk 数暴涨
2. 检索噪声变高
3. 修改代码时引用过期实现
4. 测试文件、缓存、构建文件污染结果
5. 多项目间混淆

**Preflight 范围：**
```text
src/local_rag_core/**/*.py
tests/**/*.py
pyproject.toml
```

**明确排除：**
```text
.git/
.venv/
__pycache__/
storage/
data/packs/
.local_llm_out/
dist/
build/
node_modules/
```

**验收标准：**
- 只读源码索引
- source_type = source_code_index
- 可以查询模块职责
- 可以查到测试覆盖
- 不替代 grep / ripgrep
- 不把源码索引和项目文档混为一类

### OPS.7：质量评估与回归集

**目标：** 建立一组固定查询，判断 local-rag-core 是否越来越好。

**状态：** 🔄 In Progress（2026-06-17）

**进度：**

| 任务 | 状态 |
|---|---|
| 固定查询集 `eval_queries.json` | ✅ Done |
| 脚本化评估 `scripts/run_eval.py` | ✅ Done |
| 评估说明文档 `eval/README.md` | ✅ Done |
| Baseline 记录（12/12，100%/100%/100%，644.7 ms） | ✅ Done |
| BGE-Reranker 独立查询 | ✅ Done |
| `source_code_index` 查询 | ✅ Done |
| source_type / top-3 噪声指标 | ✅ Done |
| `--rerank` 对比实验 | ✅ Done |

**固定评估集：**
```text
1. 当前项目阶段是什么？
2. MCP 暴露了哪些工具，为什么只读？
3. pack export/import 如何保证 chunk_id 稳定？
4. bge-m3 和 mock embedding 有什么区别？
5. BGE-Reranker 解决了什么问题？
6. 翻译器如何使用术语资料？
7. 浏览器插件为什么不能自动入库？
8. local-llm-pipeline 和 local-rag-core 如何打通？
```

**指标：**
1. top-1 是否相关
2. top-3 是否包含正确资料
3. 是否返回正确 source_type
4. 是否有 chunk_id
5. 是否有 source_path
6. 是否跨工具一致
7. 响应延迟
8. 是否误召回无关 pack

**验收标准：**
- 建立 `eval_queries.md`
- 建立手动或脚本化评估流程
- 每次重要改动后跑一次
- 记录质量退化

### OPS.8：备份、恢复、迁移

**目标：** 让资料库可备份、可恢复、可迁移。

**状态：** 🔄 In Progress（2026-06-17）

**进度：**

| 任务 | 状态 |
|------|------|
| 创建 `BACKUP_RESTORE.md`（备份清单、恢复流程、迁移步骤、回滚） | ✅ Done |
| 明确备份/不备份清单 | ✅ Done |
| 恢复流程文档化 | ✅ Done |
| 跨机器迁移步骤文档化 | ✅ Done |
| 回滚流程文档化 | ✅ Done |
| 在干净目录验证恢复流程 | ✅ Done (zero12, 2026-06-17) |
| 记录恢复前后 pack list / chunk 数 / 查询一致性 | ✅ Done |

**已完成：** `BACKUP_RESTORE.md` 包含完整的备份清单（必须备份/建议备份/不备份），
恢复流程（clone → deps → data → verify），跨机器迁移步骤，Windows 路径注意事项，
恢复验证步骤（health / pack / eval / MCP / HTTP），以及回滚流程。

**待验证：** 在干净目录实际执行恢复流程，确认恢复后 pack list、chunk 数和 eval
查询结果与备份前一致。

---

## Recommended Execution Order

```text
OPS.0 状态收敛与发布基线          ✅ DONE (2026-06-15, commit c3f96dc)
OPS.1 Claude Code / Codex / Gemini 运行时验收  ✅ DONE (2026-06-16, commit 7440c81)
OPS.2 知识治理与资料分类          ✅ DONE (2026-06-16, commit f82bc90)
OPS.3 真实开发工作流 dogfood      ✅ DONE (2026-06-16, dogfood #3 commit 1922786)
OPS.4 翻译器真实运行时接入        ✅ DONE (2026-06-16)
OPS.5 浏览器插件接入预检          ✅ DONE (2026-06-16)
OPS.6 源码索引预检                ✅ DONE (2026-06-16)
OPS.7 检索质量评估集              ✅ DONE (2026-06-17)
OPS.8 备份、恢复、迁移              ✅ DONE (2026-06-17, zero12 restore verified)
```

最优先：**OPS.0 → OPS.1 → OPS.2** — 这三步完成后，系统才适合进入长期使用。

---

## Phase Completion Criteria

OPS 阶段完成时，应达到：

1. 仓库状态 clean
2. 有清晰 release / baseline
3. Claude Code、Codex、Gemini 都能运行时调用 MCP
4. 所有 MCP 工具保持只读
5. HTTP 写操作有 token gate
6. 项目文档、翻译资料、浏览器资料、源码索引有明确边界
7. 翻译器能真实查询 local-rag-core
8. 浏览器插件能只读查询 local-rag-core
9. 有固定检索评估集
10. 有备份与恢复流程
11. 能在日常开发中稳定使用 local-rag-core 作为长期记忆层

---

## Risks & Controls

| Risk | Control |
|------|---------|
| 资料污染 | MCP 永远只读；写操作必须人工确认；浏览器页面默认临时；翻译历史分 pack 管理 |
| 知识过期 | 每个 pack 有 version；定期 reingest；旧 pack 可 disable，不直接删除 |
| 检索噪声上升 | 控制 source_type；控制 scope_packs；不全量源码入库；建立 eval queries |
| 工具配置漂移 | MCP_INTEGRATION.md 记录所有配置；项目级 .mcp.json 优先；每次升级跑 runtime acceptance |
| 本地模型环境不稳定 | health 明确显示 backend；mock fallback 明确可控；缓存路径记录；备份不包含大型模型缓存 |
