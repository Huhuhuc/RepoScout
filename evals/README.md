# 冻结资料评测

这是一组 12 个手工编写的合成案例，仓库和资料是虚构的，不用于证明真实 GitHub 项目存在。真实仓库检查另见 `docs/github-live-verification.json`。

覆盖明确支持、文档补充、资料缺失、云端限制、社区传闻、资料冲突、版本变化、提示注入、免费版限制、中文资料、资料读取失败和明确不支持。预期标签及依据片段留在评分器，模型只看到任务及工具返回的资料。冻结运行器禁止外部资料 HTTP 请求，真实模型 API 仍需要联网并计费。

```powershell
# 只校验数据，不调用模型
.\.venv\Scripts\python.exe -m evals.run
# 明确启用真实模型，会产生费用
.\.venv\Scripts\python.exe -m evals.run --live --max-cases 12 --output evals/results/new-run.json
```

2026-10-14，deepseek-flash，每个案例每种策略各运行一次。原始输出：[2026-10-14.json](results/2026-10-14.json)。

| 指标 | README 单次回答 | 调查 Agent |
|---|---:|---:|
| 判断正确 | 7/12 | 12/12 |
| 正确且满足固定依据规则 | 7/12 | 12/12 |
| 有效最终提交 | 12/12 | 12/12 |
| 引用原文匹配率 | 100% | 100% |
| 模型请求总数 | 12 | 79 |
| Token 总数 | 6,133 | 178,197 |
| 总耗时（秒） | 38.34 | 271.25 |

调查模式在 pdf-doc、conflict、version、restriction、chinese 五项取得额外正确判断；issue-only 和 conflict 实际执行了缺口补查。其他案例可能直接读文档或保留未知，并非每个案例都执行补查工具。

评分规则：状态必须与人工标签一致；确定性判断必须命中人工标注的原文依据；冲突必须覆盖两方依据；所有引用须出现在实际读取的资料中。结果文件的 citation_support 是固定依据片段命中率，不能视为通用语义判断指标。

限制：基线只能看 README，而调查模式可取得额外文档，因此比较的是“采集＋调查”整体收益，不是同资料条件下的纯推理提升。样本少、资料为合成、每项只跑一次，不能宣称真实任务准确率 100%。调查模式花费约 29 倍 Token、7 倍时间；当前尚未完成同资料消融、多次重复和更广泛真实仓库评测。Token 不等于账单金额，未估算账户实际收费。

## 后续同资料对照

另增真实仓库固定 README 的 3 个任务、每项两次重复，以及同资料单次回答/禁用补查/完整 Agent 对照。原始数据和局限见 [可靠性验收](../docs/reliability-results.md)。旧版 12 个合成案例结果保持不变，不能当作新版的重跑结果。


## 多仓库资料集与自动策略（2026-10-16）

`multi-repo-cases.json` 保存 HTTPX、Pydantic、FastAPI 三个仓库固定 commit 的 README 和官方仓库文档，共 12 个单条件任务。原文 URL、ref、采集时间及 SHA-256 均可检查，原项目许可证位于 `licenses/`。支持、明确限制、未知均有样例；未知只针对冻结资料。标签由编码助手依据原文整理，尚未由独立人员复核。没有 Release/Issue 冲突和多候选联合任务，不能视为完整真实场景基准。

```powershell
python -m evals.validate_dataset evals/multi-repo-cases.json
python -m evals.compare --dataset evals/multi-repo-cases.json
# 付费四策略对照，每题一次；显式执行才调用模型，另存结果
python -m evals.compare --dataset evals/multi-repo-cases.json --max-cases 12 --repeats 1 --live --output evals/results/multi-repo-comparison.json
```

新增 auto 策略与原有 same_sources / no_followup / agent 共享同一资料池。旧评测结果保持原样。本次修正 grounded_correct：部分完成报告不能计为有证据的成功回答。完整数据集通过完整性校验不等于模型评测通过；模型成绩只在实际生成的结果文件中报告。


## 收尾评测（2026-10-18）

原文支持通过 `span_id` 精确选择。完整首轮发现 FastAPI README 中的非标准链接会使 URL 解析异常，失败结果保留于 `results/closeout-2026-10-18.json`。修复链接解析，并统一全资料基线的工具描述后，全部 12 题四策略另行运行，结果位于 `results/closeout-final-2026-10-18.json`；汇总与局限见 [收尾验收](../docs/closeout-results.md)。本轮每策略每题一次，未启用额外语义复核；`max_tools=16`、`max_tokens=60000`，每个 Agent 最多 12 次模型请求。

评测结果每个策略完成即落盘。`--resume` 只补未完成策略，并校验资料、代码哈希、模型与参数；不覆盖既有成绩。状态正确率只看判断标签，严格证据通过率还要求有效最终提交、原文精确匹配和预设证据片段命中。预设片段集合不穷尽所有合理证据，严格分数可能低估语义正确性；`citation_support` 字段只是预设片段命中代理指标，不是人工语义支持率。

基线直接接收所有冻结正文，Agent 从同一资料池按需检索。基线仍生成 quote 文本，Agent 可以选择 span_id，引用精确性对比包含程序约束的作用，不是纯模型能力对比。单次冻结实验不能证明稳定收益、全网搜索质量或生产可用性。

## 多候选、多条件矩阵评测 v1

`matrix-cases.json` 提供两个冻结任务，共 18 个候选 × 条件单元，覆盖完整矩阵、`unknown` 保留、错误候选证据、证据引用和执行成本。资料复用上面的 12 个固定 commit 案例，通过源数据哈希与 ID 引用，不复制资料，也不改写旧评测分数。

```powershell
# 离线校验数据集，不调用模型
python -m evals.matrix_eval
# 导出不含标签的 RepoScout TaskRequest
python -m evals.matrix_eval --export-requests evals/results/matrix-requests.json
# 将 RepoScout 生成的报告按 task_id 汇总为 {"tasks": [...]} 后评分
python -m evals.matrix_eval --submission evals/results/matrix-submission.json --output evals/results/matrix-score.json
```

提交报告需保留 RepoScout 的 `assessments`、`evidence`、`sources` 和 `metrics`，并在每份报告上加入对应 `task_id`。评分逐项统计状态正确率、严格证据通过率、候选覆盖、条件覆盖、缺失/多余/重复单元、错误目标证据与无效引用；Token、请求数和耗时缺失时保留 `null`，不会补成零。导出的请求不含预期标签。

当前标签仍为 `assistant_provisional`，未经过独立标注者复核；`unknown` 仅表示冻结资料不能确认，不代表项目不具备该能力。精确片段匹配是证据支持的严格代理指标，不等同于语义裁决。该工具负责离线评分，真实模型运行和报告采集仍需单独执行；真实 API 调用可能产生费用。

### 标签盲审

矩阵标签必须先经独立复核，再用于模型能力结论。盲审包包含候选、条件和固定原文，但不包含预期标签或评分引用映射；每位复核者单独填写完整矩阵和精确原文证据。

```powershell
python -m evals.review_matrix --export evals/reviews/reviewer-a.json --reviewer-id reviewer-a
# 第二位复核者使用不同 reviewer-id，拿到未填写的盲审包后独立完成
python -m evals.review_matrix --export evals/reviews/reviewer-b.json --reviewer-id reviewer-b
# 复核者填写 status、evidence、rationale、reviewed_at 后分别验证
python -m evals.review_matrix --validate evals/reviews/reviewer-a.json
python -m evals.review_matrix --validate evals/reviews/reviewer-b.json
# 查看逐格分歧；不会自动更新 benchmark 标签
python -m evals.review_matrix --compare evals/reviews/reviewer-a.json evals/reviews/reviewer-b.json --output evals/reviews/agreement.json
```

校验会检查完整 18 格、不同复核者、时区时间戳、来源快照未改动，以及每条引文确属对应候选的冻结原文。状态一致率仅作描述；有分歧时需人工裁定，再显式更新数据集和版本哈希。不要将盲审输入和预期标签放在同一份发给复核者的文件中。
