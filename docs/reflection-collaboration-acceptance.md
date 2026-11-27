# Reflection 与双角色离线验收

本说明记录 RepoScout 卷 A 的实现和本地验收。代码只分析已冻结的 24 份运行结果，不发起模型请求、不联网，也不改写原始报告。

## 新增文件

- `reposcout/reflection.py`：确定性结构自检。
- `reposcout/verifier.py`：规则复核、显式注入复核器及默认关闭的同模型提示复核包装。
- `reposcout/collaboration.py`：有界 Planner/Verifier 消息协议。
- `evals/reflection_ab.py`：冻结运行的三组离线对照。
- `tests/test_reflection.py`、`tests/test_collaboration.py`、`tests/test_reflection_ab.py`：新增单元与对照测试。
- `evals/results/reflection-ab-2026-11-26.json`、`evals/results/reflection-ab-2026-11-26.md`：本机实测结果。

## 数据流

```text
冻结运行报告 + 对应任务的无标签条件
                  |
          Rule-based Reflection
                  |
       Planner 生成有限检查任务
                  |
      Verifier 复核结构缺口与状态
                  |
     不自动编造/修订事实结论
                  |
      原报告 + gap / objection 记录
```

报告字段以 `results.json` 的实际结构为准。每份报告只检查其自身候选和条件；其余任务不会被算作当前报告缺失单元。`expected`、`accepted`、`label_note` 只进入最终评分器，Reflection、Planner 和 Verifier 不读取这些标签。无新证据时 `gaps_resolved=0`、`cells_revised=0` 是有效结果。

## 离线对照

输入文件：`evals/results/engines-2026-10-28-full/results.json`（24 次历史运行）和 `evals/multi-repo-cases.json`（12 个冻结任务）。每个历史运行按 `id + engine` 展开成 baseline、reflection、reflection+verifier 三组，共 72 行。只读复用本地 `evals/matrix_eval.py::score_task` 统计严格证据代理分数。

| 引擎 | 组别 | 运行数 | 检出缺口 | 已解决 | 修改单元 | unknown 前/后 | 严格证据单元 |
|---|---|---:|---:|---:|---:|---:|---:|
| langgraph | baseline | 12 | 未测量 | 0 | 0 | 3 / 3 | 10 / 12 |
| langgraph | reflection | 12 | 3 | 0 | 0 | 3 / 3 | 10 / 12 |
| langgraph | reflection+verifier | 12 | 3 | 0 | 0 | 3 / 3 | 10 / 12 |
| legacy | baseline | 12 | 未测量 | 0 | 0 | 4 / 4 | 10 / 12 |
| legacy | reflection | 12 | 4 | 0 | 0 | 4 / 4 | 10 / 12 |
| legacy | reflection+verifier | 12 | 4 | 0 | 0 | 4 / 4 | 10 / 12 |

Verifier 默认复核相同结构规则，因此结果不会独立证明缺口是语义误报；这次 `false_positive_gaps=0` 只表示没有经独立可验证规则确认的误报，不代表没有误报。逐任务数据和输入 SHA-256 在 JSON 报告内。

## 验收

```powershell
cd RepoScout
.\.venv\Scripts\python.exe -m unittest discover -s tests -q
.\.venv\Scripts\python.exe -m evals.reflection_ab --output evals/results/reflection-ab-local-recheck.json
.\.venv\Scripts\python.exe -c "import json;d=json.load(open('evals/results/reflection-ab-2026-11-26.json',encoding='utf-8'));print(d['scope'],len(d['rows']),d['summary'])"
```

本轮实测：

```text
Ran 116 tests
OK
Offline reuse of frozen 24-run results; no new model calls, not a statistical benchmark
rows=72; 12 tasks x 2 engines x 3 groups; model_requests=0; tokens=0
```

重复生成报告须使用新的 `--output` 路径；脚本拒绝覆盖已有报告。新增加的离线再运行耗时是本地处理，不是模型耗时；历史 Token 与模型请求只保存在各运行明细中。

## 诚实边界

1. **Reflection 是规则式自检，不是 LLM 自我批判生成**；它检测的是证据结构与覆盖完整性，不代表语义判断更准确。
2. **verifier 恒 `independent_model=False`**（同模型独立提示 / 规则复核），不是独立模型事实核验，不保证语义正确。
3. **A/B 对照是离线复用已有 24 行报告，没有产生新的真实模型运行**，不得写成「线上准确率提升」或「模型效果变好」；12 任务 / 24 运行是单轮小样本，不代表通用准确率。
4. **双 Agent 是最小角色协议**（planner + verifier），不是 AutoGen / CrewAI / MetaGPT 框架实际搭建，也不是生产级多智能体系统。
5. **多实例是本地 Docker Compose 演示**，不是 K8s、不是生产部署、不是真实高并发压测；冒烟数据是本地合成并发，不是线上流量或性能基准。
6. **仍无真实线上用户、无跨职能研发团队协作、无生产微服务、无顶会论文**；`evals` 里的盲审包仍无独立复核结果，矩阵标签未由独立标注者复核。
7. **简历与投递说明不在本任务范围内**，本任务只让项目具备可验证证据；怎么写进简历由后续单独处理。

## 简历口径

可以如实描述：实现规则式 Reflection 的证据结构检查、有界 planner/verifier 消息流程，并在 12 个冻结任务、24 份历史运行上输出 72 行离线分组对照和逐任务明细。需要说明模型请求为零、事实修订为零，且评分标签尚未独立复核。

仍不能描述为 AutoGen/CrewAI/MetaGPT 实际搭建、独立模型事实核验、线上准确率提升或生产级多智能体系统。

## 发布依赖

当前工作区中 `evals/matrix_eval.py` 和 `evals/matrix-cases.json` 是此前已有的未提交文件；A/B 脚本复用其中 `score_task`。如果以后要单独发布卷 A，必须先审查并一并纳入该评分器及数据文件，或在新的实现中消除依赖；不能把本轮新增文件称为脱离这些文件即可独立运行。
