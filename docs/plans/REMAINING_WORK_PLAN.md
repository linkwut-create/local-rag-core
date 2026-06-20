# REMAINING_WORK_PLAN.md — local-rag-core 剩余缺口总规划

> **NOTE (2026-06-20):** This document is superseded by
> [STABLE_HARDENING_PLAN.md](./STABLE_HARDENING_PLAN.md) for all active
> stabilization work. The hardening plan consolidates the remaining gaps
> documented here into 9 concrete, sequenced stages (HARD.0 through HARD.8).
> This file is retained as a historical gap map and reference.

---

## 文档目的

本文记录 `local-rag-core` 在当前高完成度状态下仍然存在的缺口、风险点与待完成事项。

本文不是"下一步执行清单"，也不是单阶段任务书，而是用于项目文档中的长期缺口地图。它的作用是：

1. 明确项目距离长期稳定版还缺什么；
2. 防止后续开发只堆功能而忽略基础可靠性；
3. 给 Claude Code、Codex、Gemini 等工具提供统一的项目判断依据；
4. 区分"已经可用""工程完成""长期可维护""可迁移发布"四种状态。

---

## 一、当前完成度判断

截至当前状态，`local-rag-core` 已经完成了主体建设：

- 本地 RAG 核心链路已经成立；
- CLI、MCP、HTTP 接口已经存在；
- 多工具只读接入已经推进；
- 项目文档、翻译资料、浏览器保存资料、其他本地项目资料、源码索引已经进入知识库；
- 检索评估集已经建立；
- 项目已经从"验证能否实现"进入"验证能否长期稳定运行"的 OPS 阶段。

当前总体判断：

```text
作为个人本地 RAG 知识底座：90%—95% 完成
作为长期稳定运维系统：95% 完成 (HARD.0-HARD.8 done)
作为可迁移、可恢复、可发布的正式版本：95% 完成 (v0.4.0-personal-stable released)
```

这说明项目主体已经可用，OPS 阶段也已经完成；剩余工作集中在长期维护、发布边界和持续回归验证，而不是继续推进 OPS 子阶段。当前剩余缺口集中在：

1. 多工具运行时验收需要在工具升级后持续确认；
2. 知识治理规则需要长期执行并定期复查；
3. 翻译器、浏览器插件接入需要继续做真实工作流 smoke test；
4. 评估体系需要常态化；
5. 文档状态需要保持一致；
6. 发布与回滚边界需要明确。

---

## 二、长期可靠性缺口

### 2.1 Backup / Restore / Migration 已完成，仍需长期演练

当前系统已经具备大量本地数据：

- packs；
- chunks；
- SQLite registry；
- Zvec index；
- 项目文档知识库；
- 翻译资料包；
- 浏览器保存资料；
- 其他本地项目资料；
- 源码索引；
- eval queries。

OPS.8 已在 zero12 干净目录中完成恢复验证，并证明：

```text
能否在另一台机器或干净目录中恢复出同样可用的知识库。
```

这意味着备份、恢复、迁移已经不再是 OPS 阻塞项。它仍是长期维护中的关键演练项：每次稳定发布、依赖升级或跨机器迁移后，都应重新执行恢复验证。

#### 已完成内容

已经补齐：

1. 创建 `BACKUP_RESTORE.md`；
2. 明确备份清单（`PROJECT_STATUS.md`、`CHANGELOG.md`、`MCP_INTEGRATION.md`、`OPS_PLAN.md`、`data/packs/`、`storage/registry.sqlite`、`storage/zvec/`、配置模板）；
3. 明确不备份项（`.venv/`、`__pycache__/`、`.local_llm_out/`、临时文件、大型模型缓存）；
4. 文档化恢复流程（clone → 安装依赖 → 恢复 data/ / storage/ → `rag health` → 跑固定 eval → 验证 MCP / HTTP）；
5. 在 zero12 干净目录验证恢复流程；
6. 记录恢复前后 pack/chunk 数量一致性；
7. 记录固定查询 top result 一致性；
8. 文档化模型缓存恢复策略；
9. 文档化 Windows 路径迁移策略；
10. 文档化新机器重新配置 Claude Code / Codex / Gemini 的流程。

#### 持续维护定义

后续发布或迁移时应继续满足：

```text
能在干净目录 clone 项目
能恢复 data/packs/
能恢复 storage/registry.sqlite
能恢复 storage/zvec/
能恢复 MCP / HTTP 可用状态
恢复後 pack list 一致
恢复後 chunk count 一致
恢复後 eval query top results 基本一致
文档说明哪些文件必须备份，哪些不应备份
发布前重新跑 `rag health`、固定 eval、MCP/HTTP smoke test
```

---

## 三、多工具运行时验收缺口

### 3.1 配置完成不等于运行时可用

项目已经配置过：

- Claude Code；
- Codex；
- Gemini CLI；
- OpenCode / Codex 共享配置；
- MCP；
- HTTP。

但长期运维中，仍必须区分两类状态：

```text
配置文件已写入
```

和：

```text
工具重启后实际能看到并调用 kb.* 工具
```

这二者不是同一件事。

#### 仍需长期确认的内容

1. Claude Code 是否能看到 `kb.health`、`kb.list_packs`、`kb.search`、`kb.get_chunk`；
2. Codex 是否能看到同样工具；
3. Gemini CLI 是否能看到同样工具，或至少配置路径正确且有人工验收步骤；
4. 同一查询在不同工具中是否得到一致结果；
5. 工具重启、Python 环境切换、项目路径变化后 MCP 是否仍然可用；
6. MCP 启动超时是否足够应对 bge-m3 / reranker 冷启动；
7. 各工具是否仍然只暴露只读 MCP 工具。

#### 完成定义

该缺口完成时应满足：

```text
Claude Code runtime 可调用 kb.health / kb.search / kb.get_chunk
Codex runtime 可调用 kb.health / kb.search / kb.get_chunk
Gemini CLI runtime 状态有明确记录
同一查询 top result 一致或差异可解释
所有结果包含 chunk_id / pack_id / source_type / source_path
MCP 无 ingest/import/export/delete/reindex/write/download/project 等写工具
```

---

## 四、知识治理缺口

### 4.1 资料已经很多，但治理规则还需要固定

当前知识库已经包含多个 pack 和 source_type。随着资料增加，最大风险不是"不够用"，而是：

```text
资料库逐渐被污染，检索噪声上升，source_type 混乱，AI 难以判断资料边界。
```

#### 需要固定的知识分类

建议长期固定以下分类：

```text
private_project       当前项目文档
pack                  可移植资料包
translator_pack       翻译术语、profile、历史译法、用户修正
browser_saved         用户主动保存的网页资料
browser_context       临时网页上下文，不默认永久保存
source_code_index     源码索引
scratch               临时实验资料
eval                  检索评估资料
```

#### 需要明确的治理规则

1. 什么资料可以长期入库；
2. 什么资料只能临时使用；
3. 浏览器页面是否允许自动保存；
4. 翻译历史是否默认保存；
5. 源码索引是否默认参与普通搜索；
6. 旧 pack 是删除、disable，还是 version bump；
7. pack_id 命名规范；
8. source_type 命名规范；
9. chunk_id 稳定性预期；
10. private_project 是否默认包含在 MCP 查询中；
11. 如何防止 AI 自动写入知识库。

#### 完成定义

该缺口完成时应满足：

```text
存在 KNOWLEDGE_GOVERNANCE.md 且规则明确
每种 source_type 有用途说明
每类资料有默认 pack_id 规则
浏览器、翻译器、源码索引有明确边界
MCP 写入仍然禁止
CLI/HTTP 写操作需要人工或 token 控制
```

---

## 五、翻译器真实运行时接入缺口

### 5.1 translator_pack 已存在，但不等于翻译器完整接入

当前已经有 `translator_pack`，内容包括：

- 技术术语；
- 西田哲学术语；
- 翻译 profile；
- 示例翻译历史；
- 用户修正样例。

这证明 `local-rag-core` 可以保存翻译知识，但仍需区分：

```text
翻译知识包存在
```

和：

```text
local-translator-agent 翻译前实际查询 local-rag-core
```

#### 仍需完成的能力

1. `local-translator-agent` 中有只读 local-rag client；
2. 翻译前查询 `translator_pack`；
3. 查询结果进入 prompt/context；
4. prompt 中包含术语、profile、历史修正；
5. 结果保留 attribution（chunk_id、pack_id、source_path、score / rerank_score）；
6. local-rag-core 不可用时，翻译器不崩溃；
7. SRT / subtitle 流程如存在，也能使用术语上下文；
8. 测试覆盖 mocked HTTP 与 graceful fallback。

#### 完成定义

该缺口完成时应满足：

```text
local-translator-agent 能通过 HTTP 查询 local-rag-core
翻译 prompt 能注入 translator_pack 上下文
术语召回可见
profile 规则可见
历史修正可见
失败时 graceful fallback
测试不依赖 live local-rag-core server
有至少一个真实 smoke test
```

---

## 六、浏览器插件接入缺口

### 6.1 browser_saved 已存在，但浏览器侧边界仍需治理

当前已有浏览器保存资料方向，说明浏览器插件路线已经推进。但浏览器是高风险入口，因为网页内容复杂、隐私敏感、噪声高。

#### 仍需明确的边界

1. 当前页面内容默认是否只作为 temporary context；
2. 用户手动保存后才进入 `browser_saved`；
3. 自动保存是否完全禁止；
4. 敏感页面如何识别或排除；
5. 网页总结前是否先查询本地资料；
6. 网页翻译前是否查询 translator_pack；
7. 页面上下文与长期知识库如何分离；
8. 浏览器插件是否只读调用 local-rag-core；
9. 写入 API 是否必须 token + 用户确认。

#### 完成定义

该缺口完成时应满足：

```text
浏览器插件能检测 local-rag-core /health
浏览器插件能调用 /search
浏览器插件能读取 /chunks/{id}
当前页面默认不永久入库
用户手动保存才写入 browser_saved
敏感页面不自动保存
写入需要 token 或显式确认
文档说明 temporary context 与 permanent pack 的区别
```

---

## 七、源码索引缺口

### 7.1 源码索引已建立，但仍需长期维护规则

当前已有 `source_code_index` 与 `local_rag_core_source`。这说明源码索引预检已经推进。但源码索引容易造成噪声，因此仍需治理。

#### 需要补齐的规则

1. 哪些源码目录允许入库；
2. 哪些目录必须排除；
3. 测试文件是否入库；
4. 构建产物是否排除；
5. 源码索引是否默认参与普通搜索；
6. 如何重新索引源码；
7. 源码变更后旧 chunk 如何处理；
8. 源码索引与 grep/ripgrep 的关系；
9. AI 修改代码前如何使用源码索引；
10. 源码索引是否跨项目混合查询。

#### 完成定义

该缺口完成时应满足：

```text
source_code_index 默认不污染普通项目文档查询
源码检索需要显式 pack 或 source_type
排除规则固定
reindex 流程明确
源码索引用于辅助理解，不替代静态分析
```

---

## 八、检索质量评估缺口

### 8.1 OPS.7 已建立评估集，但需要常态化

固定 eval queries 已经建立，这是良好进展。但评估集必须进入常规维护，否则它只是一次性文档。

#### 仍需补齐

1. 每次重要变更后是否必须跑 eval；
2. eval 结果如何记录；
3. top-1 / top-3 / source_type / latency 指标如何判定；
4. bge-m3 与 mock 模式如何分别评估；
5. reranker 开启与关闭如何比较；
6. source_code_index 是否造成噪声；
7. browser_saved 是否污染普通查询；
8. translator_pack 是否只在翻译查询中优先出现；
9. 跨工具一致性是否纳入 eval；
10. 退化时如何回滚。

#### 完成定义

该缺口完成时应满足：

```text
scripts/run_eval.py 可稳定运行
eval/README.md 或等价文件存在
重要变更后必须记录 eval 结果
评估结果区分 mock 与真实模型
评估结果区分 rerank 与 no-rerank
跨工具一致性有抽样检查
```

---

## 九、安全与只读边界缺口

### 9.1 MCP 只读边界必须长期保持

MCP 当前暴露只读工具，这是正确设计。后续最大风险是为了方便而开放写工具。

#### 禁止通过 MCP 暴露的能力

```text
ingest
import
export
delete
remove
reindex
write
download
project_ingest
pack_build
pack_disable
pack_enable
```

这些操作如果需要，应继续通过：

```text
CLI
HTTP token-gated endpoint
人工确认
本地维护脚本
```

而不是 MCP 自动执行。

#### HTTP 写接口仍需严格验证

需要确认：

1. 无 token 的合法写请求会被拒绝；
2. 不是因为请求体错误而返回 422；
3. 认证检查发生在副作用之前；
4. 未授权请求不会改变 pack 状态；
5. token 配置缺失时默认安全失败。

#### 完成定义

该缺口完成时应满足：

```text
MCP 工具列表只有 4 个只读工具
HTTP 写接口有 token gate
valid write request without token 被拒绝
unauthorized write causes zero side effects
相关测试覆盖存在
```

---

## 十、文档一致性缺口

### 10.1 项目阶段文档必须持续收敛

项目长期推进中，容易出现：

- `PROJECT_STATUS.md` 顶部阶段与底部 Next Phase 不一致；
- `CHANGELOG.md` 说完成，但 `PROJECT_STATUS.md` 仍说 pending；
- `OPS_PLAN.md` 与实际状态脱节；
- `README.md` 能力描述滞后；
- MCP 配置文档与真实配置不一致；
- `.claude/` 本地文件误提交。

#### 需要保持一致的文件

```text
PROJECT_STATUS.md
CHANGELOG.md
README.md
OPS_PLAN.md
MCP_INTEGRATION.md
BACKUP_RESTORE.md
.env.example
pyproject.toml
```

#### 完成定义

该缺口完成时应满足：

```text
只有一个 Current Phase
Completed / Pending 状态一致
CHANGELOG 不提前声明未验证功能完成
README 不夸大能力
OPS_PLAN 反映长期路线
MCP_INTEGRATION 反映真实配置
本地 Claude settings 不误提交
```

---

## 十一、发布、版本、回滚缺口

### 11.1 项目需要正式版本边界

当前项目已有较多提交，但长期使用需要明确版本边界。

#### 仍需补齐

1. 明确 `v0.3.x` 或 `v0.4.0` 稳定标签；
2. 标明哪个 commit 是 OPS baseline；
3. 标明哪个 commit 是备份恢复完成版；
4. 有 rollback 指令；
5. 有 disable MCP 指令；
6. 有 fallback to mock 指令；
7. 有恢复 HuggingFace-only 或 ModelScope-only 行为的配置说明。

#### 完成定义

该缺口完成时应满足：

```text
存在稳定 tag
PROJECT_STATUS 记录稳定 baseline
CHANGELOG 记录版本边界
出现问题时可回滚到上一个稳定 commit
MCP 可快速禁用
模型后端可切回 mock
模型源可切回 huggingface
```

---

## 十二、打包与分享边界缺口

### 12.1 项目快照、备份包、发布包必须区分

#### 需要区分三类包

```text
1. Source release
   只包含代码、文档、测试，不包含本地知识库数据。

2. Personal backup
   包含 data/packs、storage、registry、zvec index、本地配置模板。

3. Shareable pack export
   只包含某个可分享 pack，不包含 private_project、browser_saved、source_code_index。
```

#### 完成定义

该缺口完成时应满足：

```text
文档明确三类包的区别
发布包不包含私有知识库
备份包只供个人恢复
pack export 不泄漏 private_project
.git / storage / data/packs 不被误当作公开发布内容
```

---

## 十三、可观测性与运维缺口

### 13.1 需要更清晰的日常 health 与诊断

当前已有 `rag health`，但长期使用还需要更细粒度诊断。

**MAINT.5 update (2026-06-19):** `rag health` / `get_system_status()` now report
disabled pack count, pack status/source-type counts, chunk source-type counts,
latest pack update, latest chunk timestamp, and latest audit action/target/time.
This closes the core pack/chunk/source_type visibility gap; remaining future
work is to record and compare eval history over time.

#### 仍可补齐

1. 当前 embedding backend；
2. 当前 vector backend；
3. 当前 reranker backend；
4. 当前 model source；
5. ModelScope 是否可用；
6. HuggingFace cache 路径；
7. ModelScope cache 路径；
8. pack 数量；
9. chunk 数量；
10. disabled pack 数量；
11. source_type 分布；
12. 最近一次 ingest 时间；
13. 最近一次 eval 时间；
14. MCP dependency 状态；
15. API dependency 状态。

#### 完成定义

该缺口完成时应满足：

```text
health 能解释系统为什么处于当前状态
mock fallback 不被误认为真实模型
模型源与缓存路径可见
pack/chunk/source_type 分布可见
诊断信息足够支持排错
```

---

## 十四、总体剩余事项地图

可以将剩余事项归纳为以下 12 类：

```text
A. 备份恢复迁移
   - BACKUP_RESTORE.md 已完成
   - 干净目录恢复验证已完成
   - pack/chunk/eval 一致性验证已完成
   - 后续作为发布和迁移 smoke test 保持

B. 多工具运行时验收
   - Claude Code
   - Codex
   - Gemini CLI
   - 跨工具一致性

C. 知识治理
   - source_type 规则
   - pack_id 规则
   - 临时/永久资料边界

D. 翻译器真实运行时接入
   - translator HTTP client
   - prompt context injection
   - graceful fallback

E. 浏览器插件边界
   - temporary context
   - manual save
   - sensitive page policy

F. 源码索引治理
   - 默认排除
   - 显式 scope
   - reindex 规则

G. 检索质量常态评估
   - eval queries
   - run_eval
   - regression record

H. 安全与只读边界
   - MCP 只读
   - HTTP token gate
   - unauthorized write zero side effects

I. 文档一致性
   - PROJECT_STATUS
   - CHANGELOG
   - README
   - OPS_PLAN
   - MCP_INTEGRATION

J. 发布与回滚
   - stable tag
   - rollback baseline
   - disable MCP
   - backend fallback

K. 打包与分享边界
   - source release
   - personal backup
   - shareable pack export

L. 可观测性
   - health 诊断细粒度
   - 模型源可见
   - pack/chunk 分布可见
```

---

## 十五、最终完成定义

`local-rag-core` 可被判定为长期稳定版时，应满足以下条件：

```text
1. 工作树 clean
2. pytest pass
3. ruff clean
4. rag health 能明确显示真实后端或明确 fallback
5. ModelScope / HuggingFace 模型源行为明确
6. ALLOW_MODEL_DOWNLOAD=false 行为安全
7. MCP 只暴露只读工具
8. HTTP 写接口 token gate 经过合法请求验证
9. Claude Code / Codex / Gemini 运行时验收完成
10. 知识治理文档存在
11. 翻译器真实运行时查询完成
12. 浏览器插件临时/永久资料边界明确
13. source_code_index 不污染普通查询
14. eval queries 可运行并有记录
15. BACKUP_RESTORE.md 存在
16. 干净目录恢复验证通过
17. PROJECT_STATUS / CHANGELOG / README / OPS_PLAN 一致
18. 有稳定 tag
19. 有 rollback 与 disable MCP 说明
```

达到上述状态后，项目可以被视为：

```text
个人长期可用的本地知识底座
```

而不是仍处于连续验证阶段的开发项目。

---

## 十六、不要混淆的完成状态

### 已经成立

```text
local-rag-core 的核心技术路线已经成立。
```

### 已经可用

```text
它已经可以作为个人本地 RAG 知识底座使用。
```

### 已完成 (2026-06-20)

```text
备份恢复、发布边界、长期运维工作已通过 HARD.0-HARD.8 完成。
```

### 最终目标

```text
从"可用项目"变成"可长期依赖、可迁移、可恢复、可回滚的本地知识基础设施"。
```
