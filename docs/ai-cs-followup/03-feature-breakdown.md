# 03 · 功能拆解（WBS）

> 拆解原则：**按业务能力切模块，按 RuoYi 工程规范切代码**。每个功能点必须同时给出：页面、接口、数据表、权限标识、定时任务/事件、验收口径。没有落点的功能点不允许进入开发。
> 优先级：P0 = MVP（迭代 1–2）；P1 = 正式版（迭代 3）；P2 = 增强（迭代 4 及以后）。
> 工作量单位：人天（含自测，不含联调缓冲，整体缓冲按 20% 计）。

---

## 1. 模块全景（12 个一级模块 / 58 个功能点）

```mermaid
mindmap
  root((AI 智能客服回访系统))
    M1 客户与上下文
      客户360
      联系人
      标签体系
      时间线
      数据同步
    M2 回访策略
      策略中心
      触发条件
      命中预演
      冷却去重
    M3 任务与队列
      任务生成
      智能分配
      状态机
      SLA升级
      批量操作
    M4 话术与流程
      模板与版本
      变量契约
      流程编排
      合规话术
      多语言
    M5 AI 执行引擎
      外呼编排
      语音对话
      结果抽取
      自动小结
      转人工裁决
      知识问答
      多渠道
      预算熔断
    M6 质检与合规
      评分卡
      AI质检
      人工抽检
      五道闸门
      退订抑制
      审计留存
    M7 问卷与体验
      问卷设计
      多通道投放
      NPS/CSAT
      低分闭环
    M8 工单闭环
      自动建单
      流转SLA
      二次回访
    M9 坐席工作台
      我的回访
      客户侧栏
      软电话条
      通话中面板
      小结面板
    M10 报表与归因
      实时看板
      坐席绩效
      策略效果
      收入归因
    M11 系统与平台
      租户组织
      坐席技能组
      模型通道配置
      RuoYi基础能力
    M12 集成与开放
      OpenAPI
      Webhook
      导入导出
      外部工单同步
```

### 工作量总览

| 模块 | 功能点数 | 工作量（人天） | 占比 | 交付迭代 |
| --- | --- | --- | --- | --- |
| M1 客户与上下文 | 5 | 18 | 9.6% | 1 |
| M2 回访策略 | 4 | 14 | 7.4% | 2 |
| M3 任务与队列 | 5 | 16 | 8.5% | 1–2 |
| M4 话术与流程 | 5 | 16 | 8.5% | 2 |
| M5 AI 执行引擎 | 9 | 30 | 16.0% | 1–3 |
| M6 质检与合规 | 6 | 18 | 9.6% | 2–3 |
| M7 问卷与体验 | 4 | 10 | 5.3% | 2 |
| M8 工单闭环 | 3 | 10 | 5.3% | 2 |
| M9 坐席工作台 | 5 | 20 | 10.6% | 2–3 |
| M10 报表与归因 | 4 | 14 | 7.4% | 3 |
| M11 系统与平台 | 4 | 12 | 6.4% | 1 |
| M12 集成与开放 | 4 | 10 | 5.3% | 3–4 |
| **合计** | **58** | **188** | 100% | 含 20% 缓冲 → 226 |

---

## 2. M1 客户与上下文（CRM 基座）

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M1-01 | 客户 360 档案（聚合订单/合同/工单/会员/回访/健康分） | P0 | 客户列表、客户详情 | `GET /cs/customer/list`、`GET /cs/customer/{id}/360` | `cs_customer`、`cs_customer_contact`、`cs_customer_tag_rel` | `cs:customer:list`、`cs:customer:query` | 6 |
| M1-02 | 联系人管理（电话/邮箱/WhatsApp/时区/语言/同意状态） | P0 | 客户详情-联系人页签 | `POST /cs/contact`、`PUT /cs/contact` | `cs_customer_contact`、`cs_consent` | `cs:contact:edit` | 3 |
| M1-03 | 客户去重与合并 | P0 | 合并向导 | `POST /cs/customer/merge` | `cs_customer`、`cs_merge_log` | `cs:customer:merge` | 3 |
| M1-04 | 标签体系（手工/规则/AI 标签） | P1 | 标签管理 | `GET /cs/tag/list`、`POST /cs/tag/rule` | `cs_tag`、`cs_tag_rule`、`cs_customer_tag_rel` | `cs:tag:*` | 3 |
| M1-05 | 客户时间线（统一事件流） | P0 | 客户详情-时间线 | `GET /cs/customer/{id}/timeline` | `cs_customer_event` | `cs:customer:query` | 3 |

**关键设计**

- 360 聚合采用 **CQRS 读模型**：`cs_customer_360_view`（或 Redis Hash 缓存，TTL 5 分钟），避免详情页 N 次跨库查询。
- 去重键：`phone_e164`、`email_lower`、`external_id`（三元组任一命中即候选），合并保留 `merge_log` 支持 7 天回滚。
- 时间线统一事件表 `cs_customer_event(event_type, biz_id, occurred_at, payload_json)`，按 `customer_id + occurred_at` 分区。

---

## 3. M2 回访策略（什么时候、给谁打）

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M2-01 | 策略列表与启停 | P0 | 策略中心 | `GET /cs/policy/list`、`PUT /cs/policy/status` | `cs_followup_policy` | `cs:policy:list` | 2 |
| M2-02 | 触发器配置（事件/规则/定时/健康分） | P0 | 策略编辑-触发 | `POST /cs/policy` | `cs_policy_trigger` | `cs:policy:edit` | 5 |
| M2-03 | 条件构建器（且/或嵌套 + 字段比较 + 时间窗） | P0 | 策略编辑-条件 | `POST /cs/policy/preview` | `cs_policy_condition` | `cs:policy:edit` | 4 |
| M2-04 | 命中预演 + 冷却期去重 | P0 | 策略编辑-预演 | `POST /cs/policy/preview`、`GET /cs/policy/{id}/runs` | `cs_policy_run`、`cs_followup_task` | `cs:policy:preview` | 3 |

**触发源清单（首期）**

| 触发类型 | 示例 | 实现 |
| --- | --- | --- |
| 事件触发 | 订单已签收、工单已关闭、退款完成 | 消费内部事件总线 / 外部 Webhook → 延迟队列（可配 N 小时） |
| 规则触发 | 健康分 < 50 且 30 天未联系 | 每日 02:00 扫描（RuoYi Quartz） |
| 定时批量 | 每月 1 日给到期客户发续费提醒 | Cron 表达式 + 批次 |
| 健康分触发 | 分数单日下降 ≥ 15 | 评分任务完成后发布事件 |

**冷却与去重规则**：`(customer_id, policy_id)` 冷却 N 天；`(customer_id)` 全策略 7 天内最多 2 次；命中黑名单/投诉中直接排除。

---

## 4. M3 任务与队列（回访的生产单元）

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M3-01 | 任务生成（批量/单个/API） | P0 | 任务列表 | `POST /cs/task/batch`、`POST /cs/task` | `cs_followup_task`、`cs_task_batch` | `cs:task:add` | 4 |
| M3-02 | 智能分配（轮询/最少负载/技能/固定/AI 优先） | P0 | 分配规则配置 | `POST /cs/task/assign` | `cs_assign_rule`、`cs_seat` | `cs:task:assign` | 4 |
| M3-03 | 状态机与流转校验 | P0 | 任务详情 | `PUT /cs/task/status` | `cs_followup_task`、`cs_task_log` | `cs:task:edit` | 3 |
| M3-04 | SLA 计时与升级 | P0 | 任务列表（红黄绿） | 定时任务 `csSlaScanTask` | `cs_sla_config`、`cs_task_log` | `cs:task:list` | 3 |
| M3-05 | 批量改派/延期/跳过/导出 | P1 | 任务列表-批量 | `POST /cs/task/batch-op` | `cs_task_log` | `cs:task:edit` | 2 |

**任务状态机**

```mermaid
stateDiagram-v2
    [*] --> PENDING_ASSIGN: 策略命中
    PENDING_ASSIGN --> PENDING_RUN: 分配成功
    PENDING_RUN --> RUNNING: 坐席领取/AI 拨号
    RUNNING --> DONE: 结果提交
    RUNNING --> PENDING_RUN: 未接通（按重试策略）
    PENDING_RUN --> EXPIRED: 超 SLA
    PENDING_RUN --> SKIPPED: 人工跳过（必填原因）
    PENDING_ASSIGN --> CANCELLED: 客户退订/工单撤销
    EXPIRED --> PENDING_ASSIGN: 主管重派
    DONE --> [*]
```

> 状态只能通过 `TaskStateMachine.transition()` 变更，Controller 不允许直接 set status。每次流转写 `cs_task_log`（from、to、operator、reason、trace_id）。

---

## 5. M4 话术与流程

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M4-01 | 模板管理（分类/场景/渠道/语言） | P0 | 话术模板列表 | `GET /cs/script/list` | `cs_script_template` | `cs:script:list` | 3 |
| M4-02 | 不可变版本 + 发布/下线/回滚 | P0 | 模板编辑-版本 | `POST /cs/script/{id}/version`、`POST /cs/script/version/{vid}/publish` | `cs_script_version` | `cs:script:publish` | 4 |
| M4-03 | 变量契约（类型/默认值/缺失策略） | P0 | 模板编辑-变量 | `POST /cs/script/{id}/variables` | `cs_script_variable` | `cs:script:edit` | 3 |
| M4-04 | 流程编排（节点+分支+工具调用） | P1 | 流程设计器 | `POST /cs/flow`、`POST /cs/flow/{id}/validate` | `cs_flow`、`cs_flow_node`、`cs_flow_edge` | `cs:flow:*` | 4 |
| M4-05 | 合规强制段校验 + 多语言版本 | P0 | 模板编辑-合规 | `POST /cs/script/{id}/compliance-check` | `cs_compliance_rule` | `cs:script:edit` | 2 |

**变量契约示例**

```json
{
  "customer.name":  { "type": "string", "required": true, "fallback": "您" },
  "order.no":       { "type": "string", "required": false, "fallback": "" },
  "delivery.date":  { "type": "date",   "required": false, "fallback": "近期" },
  "survey.url":     { "type": "url",    "required": false, "fallback": null }
}
```

**发布门禁**：必填段（身份披露/录音告知/事项/退订指引）齐全 + 变量全部有定义 + 合规禁语检查通过 + 流程无孤立节点/死循环。

---

## 6. M5 AI 执行引擎（核心）

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M5-01 | 外呼编排（批次/并发/节奏/重试） | P0 | 外呼活动 | `POST /cs/call/campaign/{id}/start`、`POST /cs/call/campaign/{id}/pause` | `cs_call_campaign`、`cs_call_attempt` | `cs:call:campaign` | 5 |
| M5-02 | 语音对话运行时（ASR/LLM/TTS/打断/静音） | P0 | 实时通话监控 | WebSocket `/ws/cs/call/{sessionId}` | `cs_call_session`、`cs_call_turn` | `cs:call:monitor` | 6 |
| M5-03 | 结构化结果抽取（JSON Schema 校验） | P0 | 通话详情-结果 | `POST /cs/call/{id}/extract` | `cs_call_result` | `cs:call:query` | 3 |
| M5-04 | 自动小结（摘要+要点+待办） | P0 | 通话详情/工作台 | `POST /cs/call/{id}/summary` | `cs_call_summary` | `cs:call:query` | 3 |
| M5-05 | 转人工裁决引擎 | P0 | 规则配置 | `POST /cs/handoff/rule` | `cs_handoff_rule`、`cs_handoff_log` | `cs:handoff:config` | 3 |
| M5-06 | 知识问答（RAG + 引用） | P1 | 知识库 | `POST /cs/kb/search` | `cs_kb_article`、`cs_kb_chunk` | `cs:kb:*` | 4 |
| M5-07 | 多渠道适配（短信/邮件/WhatsApp/企微） | P1 | 通道配置 | `POST /cs/channel/send` | `cs_channel_message` | `cs:channel:*` | 3 |
| M5-08 | 预算与用量账本 + 熔断 | P0 | 用量中心 | `GET /cs/usage/summary` | `cs_ai_usage`、`cs_ai_budget` | `cs:usage:query` | 2 |
| M5-09 | AI 运行审计（Prompt/模型/工具/证据） | P1 | 运行详情 | `GET /cs/ai/run/{id}` | `cs_ai_run`、`cs_ai_tool_call` | `cs:airun:query` | 4 |

**AI 运行链路（一次回访）**

```mermaid
sequenceDiagram
    participant S as 调度器
    participant G as PreDialGuard
    participant P as 语音通道(CPaaS)
    participant R as Realtime Orchestrator
    participant L as LLM Gateway
    participant D as 结果管道
    S->>G: 拨号请求(taskId)
    G-->>S: 允许 / 拒绝(原因)
    S->>P: 创建呼叫(幂等键)
    P-->>R: 媒体流 + 事件
    R->>L: 逐轮对话(含知识/工具)
    L-->>R: 回复 + 工具调用
    R->>R: 转人工裁决(代码)
    P-->>D: 挂机事件 + 录音
    D->>L: 转写/摘要/结果抽取/质检
    D->>D: Schema 校验 → 落库 → 触发闭环
```

---

## 7. M6 质检与合规

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M6-01 | 评分卡管理（维度/权重/扣分项/红线） | P0 | 质检规则 | `GET /cs/qa/scorecard` | `cs_qa_scorecard`、`cs_qa_item_def` | `cs:qa:config` | 4 |
| M6-02 | AI 自动质检（100% + 证据时间戳） | P0 | 质检列表/详情 | `POST /cs/qa/{callId}/evaluate` | `cs_qa_result`、`cs_qa_item_result` | `cs:qa:list` | 5 |
| M6-03 | 人工抽检 + 申诉裁定 | P0 | 质检详情 | `POST /cs/qa/{id}/review`、`POST /cs/qa/appeal` | `cs_qa_review`、`cs_qa_appeal` | `cs:qa:review` | 3 |
| M6-04 | 五道拨号闸门（同意/DNC/时段/频次/号码） | P0 | 合规中心 | `POST /cs/compliance/check` | `cs_consent`、`cs_dnc`、`cs_call_policy`、`cs_dnc_scrub_log` | `cs:compliance:*` | 4 |
| M6-05 | 实时退订识别与全渠道抑制 | P0 | 抑制名单 | `POST /cs/dnc` | `cs_dnc`、`cs_optout_log` | `cs:dnc:*` | 1 |
| M6-06 | 审计与留存（录音/同意/操作） | P0 | 审计日志 | `GET /cs/audit/list` | `cs_audit_log`（或复用 `sys_oper_log`） | `cs:audit:list` | 1 |

**评分卡示例**

| 维度 | 权重 | 扣分项示例 |
| --- | --- | --- |
| 服务态度 | 30 | 打断客户、语气生硬、未使用礼貌用语 |
| 流程规范 | 30 | 未核验身份、未告知录音、未确认事项 |
| 信息准确 | 25 | 与订单/工单信息不一致、超范围承诺 |
| 结果达成 | 15 | 未获取满意度、未确认下一步、未留联系方式 |

**红线（命中即 0 分并告警）**：未披露 AI 身份、未告知录音、承诺赔付/价格、索要验证码/密码、辱骂、泄露他人信息、未响应退订。

---

## 8. M7 问卷与体验

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M7-01 | 问卷设计与预览 | P0 | 问卷管理 | `POST /cs/survey` | `cs_survey`、`cs_survey_question` | `cs:survey:edit` | 3 |
| M7-02 | 多通道投放（通话口播/短信 H5/邮件/企微） | P0 | 投放配置 | `POST /cs/survey/{id}/publish` | `cs_survey_invite`、`cs_channel_message` | `cs:survey:publish` | 3 |
| M7-03 | 答卷与统计（NPS/CSAT/CES/回收率） | P0 | 结果分析 | `GET /cs/survey/{id}/stats` | `cs_survey_response`、`cs_survey_answer` | `cs:survey;query` | 3 |
| M7-04 | 低分闭环触发 | P0 | 结果分析-低分 | 内部事件 | `cs_ticket`、`cs_followup_task` | `cs:survey:edit` | 1 |

**H5 答卷页**：无登录，一次性 `token`（JWT，24h，绑定 `invite_id`），防重放；提交后展示"感谢 + 如需人工请联系"。

---

## 9. M8 工单与闭环

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M8-01 | 从回访/低分自动或手动建单（带上下文快照） | P0 | 工单列表/新建 | `POST /cs/ticket` | `cs_ticket`、`cs_ticket_context` | `cs:ticket:add` | 4 |
| M8-02 | 工单流转 + SLA + 超时升级 | P0 | 工单详情 | `PUT /cs/ticket/status` | `cs_ticket`、`cs_ticket_log`、`cs_sla_config` | `cs:ticket:edit` | 4 |
| M8-03 | 二次回访（关闭后自动触发并回写） | P1 | 工单详情 | `POST /cs/ticket/{id}/revisit` | `cs_ticket`、`cs_followup_task` | `cs:ticket:edit` | 2 |

---

## 10. M9 坐席工作台

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M9-01 | 我的回访队列（排序/筛选/领取） | P0 | 工作台 | `GET /cs/workbench/tasks` | `cs_followup_task` | `cs:workbench:view` | 4 |
| M9-02 | 客户 360 侧栏 + 上次摘要 + 推荐话术 | P0 | 工作台-右栏 | `GET /cs/workbench/customer/{id}` | 多表读模型 | `cs:workbench:view` | 5 |
| M9-03 | 软电话条（拨号/静音/保持/转接/挂机） | P0 | 工作台-底部 | WebSocket + `POST /cs/call/dial` | `cs_call_session` | `cs:call:dial` | 5 |
| M9-04 | 通话中面板（实时转写/合规提示/知识搜索） | P1 | 工作台-通话中 | WS + `POST /cs/kb/search` | `cs_call_turn`、`cs_qa_result` | `cs:call:monitor` | 4 |
| M9-05 | 小结面板（AI 草稿/结果码/标签/跟进） | P0 | 工作台-挂机后 | `POST /cs/call/{id}/wrapup` | `cs_call_result`、`cs_followup_task` | `cs:call:wrapup` | 2 |

---

## 11. M10 报表与归因

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M10-01 | 实时运营看板 | P0 | 首页看板 | `GET /cs/report/overview` | 汇总表 `cs_stat_daily` | `cs:report:overview` | 4 |
| M10-02 | 坐席绩效报表 | P0 | 绩效报表 | `GET /cs/report/agent` | `cs_stat_agent_daily` | `cs:report:agent` | 3 |
| M10-03 | 策略与话术效果对比 | P1 | 策略分析 | `GET /cs/report/policy` | `cs_stat_policy_daily` | `cs:report:policy` | 3 |
| M10-04 | 收入归因（续费/复购/商机） | P1 | 归因分析 | `GET /cs/report/attribution` | `cs_attribution` | `cs:report:attribution` | 4 |

**汇总策略**：明细表按天预聚合到 `cs_stat_*_daily`（Quartz 01:10 执行），看板查汇总表；下钻回明细。避免实时大表聚合。

---

## 12. M11 系统与平台

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M11-01 | 租户管理（P1）+ 数据隔离 | P1 | 租户管理 | 复用 RuoYi + `TenantHelper` | `sys_tenant`（扩展） | `cs:tenant:*` | 3 |
| M11-02 | 坐席/技能组/排班 | P0 | 坐席管理 | `GET /cs/seat/list` | `cs_seat`、`cs_skill_group`、`cs_seat_skill`、`cs_shift` | `cs:seat:*` | 4 |
| M11-03 | AI 供应商/模型/通道配置（密钥加密） | P0 | AI 配置 | `GET /cs/ai/provider` | `cs_ai_provider`、`cs_ai_model` | `cs:ai:config` | 3 |
| M11-04 | RuoYi 原生能力复用（用户/角色/菜单/字典/参数/定时任务/日志/文件） | P0 | 系统管理 | 原生 | `sys_*` | 原生 | 2 |

---

## 13. M12 集成与开放

| ID | 功能点 | 优先级 | 页面 | 主要接口 | 数据表 | 权限标识 | 工作量 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| M12-01 | OpenAPI（任务创建/查询/结果回推） | P1 | 开放平台 | `/openapi/v1/*` | `cs_open_app`、`cs_open_app_secret` | `cs:open:*` | 3 |
| M12-02 | Webhook 订阅（签名/重试/死信） | P1 | 开放平台-订阅 | `POST /cs/webhook` | `cs_webhook`、`cs_webhook_delivery` | `cs:webhook:*` | 3 |
| M12-03 | 数据导入导出（模板/校验/错误行） | P0 | 导入向导 | `POST /cs/import/{type}` | `cs_import_job` | `cs:import:*` | 2 |
| M12-04 | 外部工单/CRM 双向同步 | P2 | 集成配置 | `POST /cs/integration/sync` | `cs_ext_mapping`、`cs_sync_log` | `cs:integration:*` | 2 |

---

## 14. 事件与定时任务清单

### 14.1 领域事件（内部事件总线 / Redis Stream）

| 事件 | 生产者 | 消费者 |
| --- | --- | --- |
| `customer.created` / `customer.merged` | M1 | 健康分、标签 |
| `order.delivered` / `ticket.closed` / `refund.completed` | 外部同步 | 策略引擎 |
| `policy.hit` | M2 | 任务生成 |
| `task.assigned` / `task.expired` / `task.completed` | M3 | SLA、看板、Webhook |
| `call.connected` / `call.ended` / `call.failed` | M5 | 结果管道、质检、计费 |
| `call.result.extracted` | M5 | 自动小结、低分闭环、归因 |
| `survey.submitted` / `survey.detractor` | M7 | 工单、二次回访 |
| `qa.redline.hit` | M6 | 告警、主管通知 |
| `dnc.added` | M6 | 全渠道抑制 |

### 14.2 Quartz 任务（RuoYi `sys_job`）

| Bean 名 | Cron | 作用 |
| --- | --- | --- |
| `csPolicyScanTask` | `0 0 2 * * ?` | 规则型策略每日扫描 |
| `csHealthScoreTask` | `0 30 1 * * ?` | 健康分重算 |
| `csSlaScanTask` | `0 */5 * * * ?` | 任务/工单 SLA 超时升级 |
| `csRetryDispatchTask` | `0 */10 * * * ?` | 失败通话按策略重试 |
| `csCallReconcileTask` | `0 */5 * * * ?` | 通话结果对账（CPaaS 回调丢失补偿） |
| `csStatAggregateTask` | `0 10 1 * * ?` | 日报预聚合 |
| `csDncScrubTask` | `0 0 3 * * ?` | DNC 名单清洗 |
| `csBudgetGuardTask` | `0 */5 * * * ?` | 预算熔断检查 |
| `csArchiveTask` | `0 0 4 1 * ?` | 录音/明细归档 |

---

## 15. 迭代排期（按 2 周迭代）

| 迭代 | 主题 | 交付功能 | 出口标准 |
| --- | --- | --- | --- |
| 迭代 0（1 周） | 工程底座 | RuoYi 工程 + `ruoyi-cs` 模块 + 全部 DDL + 代码生成器模板 + CI | 本地一键启动，菜单可见 |
| 迭代 1（2 周） | 数据与任务地基 | M1、M3、M11-02/03、M12-03 | 客户可导入、任务可生成/分配/流转 |
| 迭代 2（2 周） | 策略 + AI 通知型回访 | M2、M4-01/02/03/05、M5-01、M5-08、M6-04/05 | 订单签收后自动 AI 外呼并结构化落库 |
| 迭代 3（2 周） | 对话 AI + 坐席工作台 | M5-02/03/04/05、M9、M7-01/02 | AI 对话可转人工，坐席可完成全流程 |
| 迭代 4（2 周） | 质检 + 闭环 + 看板 | M6-01/02/03、M8、M7-03/04、M10-01/02 | 质检 100% 覆盖，低分 48h 闭环可追踪 |
| 迭代 5（2 周） | 增强与开放 | M4-04、M5-06/07/09、M10-03/04、M12-01/02、M1-04 | 可对外集成，策略 ROI 可算 |
| 迭代 6（1 周） | 加固与灰度 | 压测、渗透、合规材料、灰度 | Go/No-Go 清单通过 |

---

## 16. 拆解自检清单

- [ ] 每个 P0 功能点都有页面、接口、表、权限四要素
- [ ] 每个状态机都有非法流转防护与日志
- [ ] 每个外部副作用（拨号/发短信/建单/发 Webhook）都有幂等键
- [ ] 每个"自动"动作都能被人工关闭（策略/活动/规则三级开关）
- [ ] 每个指标都能下钻到明细
- [ ] 每个 AI 判定都能回溯到模型版本、Prompt 版本与证据
- [ ] 每个合规闸门都有拒绝原因与审计记录
