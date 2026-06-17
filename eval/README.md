# local-rag-core 检索质量评估集

本目录记录 local-rag-core 的固定检索评估集、运行方式、指标定义与 baseline。

## 目的

OPS.7 的目标是用一组**固定查询**判断检索质量是否在持续提升。每次重要改动后运行本评估，可以快速发现：

- 正确资料是否还在 top-1 / top-3
- 是否出现跨 pack 泄漏
- 响应延迟是否回归
- source_code_index、reranker 等新能力是否退化

## 文件说明

| 文件 | 说明 |
|---|---|
| `../eval_queries.json` | 固定查询集，每条查询含预期 top-1 / top-3 pack、检索模式、scope |
| `../scripts/run_eval.py` | 评估脚本，自动运行查询并输出 JSON / 控制台报告 |
| `.local_llm_out/eval_report_YYYY-MM-DD.json` | 每次运行的完整报告 |

## 运行方式

```bash
# 默认运行（排除 docs_test_pack / sys6_pack）
PYTHONIOENCODING=utf-8 python scripts/run_eval.py

# 保存报告
PYTHONIOENCODING=utf-8 python scripts/run_eval.py --output .local_llm_out/eval_report_$(date +%F).json

# reranker 对比实验（需模型已缓存，否则会回退到 mock reranking）
PYTHONIOENCODING=utf-8 python scripts/run_eval.py --rerank bge --output .local_llm_out/eval_report_$(date +%F)_rerank_bge.json
```

> Windows 终端若出现 `gbk` codec 错误，设置 `PYTHONIOENCODING=utf-8` 即可；该错误只影响输出渲染，不影响检索结果。

## 查询集与 OPS_PLAN.md 的 8 个固定问题映射

`eval_queries.json` 现有 12 条查询，覆盖 `OPS_PLAN.md` OPS.7 的 8 个固定问题：

| OPS.7 固定问题 | query id | 说明 |
|---|---|---|
| 1. 当前项目阶段是什么？ | `phase-status` | 应命中 `local_rag_core_project` |
| 2. MCP 暴露了哪些工具，为什么只读？ | `mcp-readonly` | 应命中 `local_rag_core_project` |
| 3. pack export/import 如何保证 chunk_id 稳定？ | `pack-lifecycle` | 应命中 `local_rag_core_project` |
| 4. bge-m3 和 mock embedding 有什么区别？ | `embedding-backend` | 主要命中 `local_rag_core_project`，允许 `docs_test_pack` 出现在 top-3 |
| 5. BGE-Reranker 解决了什么问题？ | `reranker-role` | 命中 `local_rag_core_project` |
| 6. 翻译器如何使用术语资料？ | `translator-memory`、`translator-terms` | 分别命中 `local_translator_agent_project` 和 `translator_pack` |
| 7. 浏览器插件为什么不能自动入库？ | `browser-rules` | 命中 `browser_saved`，允许 `local_rag_core_project` 出现在 top-3 |
| 8. local-llm-pipeline 和 local-rag-core 如何打通？ | `pipeline-architecture` | 命中 `local_llm_pipeline_project` |
| — | `scope-filter` | 显式 `--packs local_rag_core_project` 时不泄漏到其他 private_project |
| — | `knowledge-governance` | source_type 边界与治理规则 |
| — | `source-code-hybrid` | 显式 scope 到 `local_rag_core_source` 时返回源码实现 |

## 指标定义

| 指标 | 定义 |
|---|---|
| **top-1 accuracy** | top-1 结果的 pack_id 等于 `expected_top1_pack` 的查询比例 |
| **top-3 recall** | top-3 结果中至少包含一个 `expected_top3_packs` 的查询比例 |
| **source-type accuracy** | top-1 结果的 `source_type` 等于 `expected_top1_source_type` 的查询比例（仅对含该字段的查询计分） |
| **top-3 噪声 pack 数** | top-3 中不在 expected 集合内的不同 pack 数量 |
| **avg latency** | 单次查询平均耗时（ms），包含 embedding + vector + FTS + 合并 |

## Baseline

**日期：** 2026-06-17  
**提交：** `4dd300b`（OPS.6 source_code_index 全链路 + OPS.7 评估强化）  
**报告：** `.local_llm_out/eval_report_2026-06-17.json`

| 指标 | 数值 |
|---|---|
| 总查询数 | 12 |
| top-1 accuracy | **100%** |
| top-3 recall | **100%** |
| source-type accuracy | **100%** |
| 平均延迟 | **644.7 ms** |
| rerank 模式 | none |

详细结果：

| query id | top-1 pack | 延迟 | 噪声 |
|---|---|---|---|
| phase-status | local_rag_core_project | 3377.0 ms | 0 |
| mcp-readonly | local_rag_core_project | 446.4 ms | 1 |
| pack-lifecycle | local_rag_core_project | 464.1 ms | 0 |
| embedding-backend | local_rag_core_project | 440.9 ms | 1 |
| pipeline-architecture | local_llm_pipeline_project | 468.1 ms | 1 |
| translator-memory | local_translator_agent_project | 475.4 ms | 1 |
| translator-terms | translator_pack | 441.1 ms | 1 |
| browser-rules | browser_saved | 446.9 ms | 1 |
| scope-filter | local_rag_core_project | 141.0 ms | 0 |
| knowledge-governance | local_rag_core_project | 445.4 ms | 2 |
| reranker-role | local_rag_core_project | 454.6 ms | 0 |
| source-code-hybrid | local_rag_core_source | 135.2 ms | 0 |

> 注：`phase-status` 首次查询延迟较高，因为 bge-m3 / bge-reranker 模型需要加载；后续查询在缓存后约 400 ms。`source-code-hybrid` 因只查单个 pack，延迟最低。

## 如何解读回归

- **top-1 accuracy < 100%**：检索路由、排序或 scope 过滤出现明显退化，需优先修复。
- **top-3 recall < 100%**：相关资料被挤出前三，可能是 embedding 质量、chunk 分割或排序权重问题。
- **source-type accuracy < 100%**：top-1 命中了正确 pack 但 source_type 不符合预期，需检查 pack 注册或 ingestion 逻辑。
- **延迟显著上升**：检查模型加载、向量库查询、reranker 调用是否引入回归。
- **top-3 出现预期外 pack**：检查 scope 过滤或 source_type 排除逻辑。

## 后续增强（OPS.7 收尾）

- [x] 补充 BGE-Reranker 独立查询
- [x] 补充 `source_code_index` 查询，验证源码索引可用
- [x] 在 `run_eval.py` 中记录 source_type 正确性与 top-3 噪声 pack 数
- [x] 支持 `--rerank` 对比实验
- [ ] 建立跨工具一致性抽查流程（Claude Code / Codex / HTTP API 返回相同 chunk_id）

## reranker 对比说明

评估脚本支持 `--rerank bge` 进行对比。当前 baseline 使用 `rerank=none`，因为：

- 在离线环境下，`BgeReranker` 可能无法下载模型并回退到 mock reranking；
- mock reranking 会改变排序权重，导致 top-1 accuracy 下降（实测从 100% 降至 75%）。

因此默认评估保持 `none`，rerank 仅作为可选对比实验。在模型已缓存的真实环境中，`--rerank bge` 可用于观察 reranker 对排序的净提升。

## 相关文档

- `../OPS_PLAN.md` — OPS.7 目标与验收标准
- `../PROJECT_STATUS.md` — 当前阶段与系统健康快照
- `../KNOWLEDGE_GOVERNANCE.md` — source_type 边界与治理规则
