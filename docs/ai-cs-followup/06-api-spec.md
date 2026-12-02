# 06 · API 规范

> 基础路径：后台 `/cs/**`（需 JWT + 权限），开放平台 `/openapi/v1/**`（AppKey/AppSecret 签名）。
> 风格：REST + RuoYi 统一响应体 `AjaxResult` / `TableDataInfo`；分页参数 `pageNum`、`pageSize`、`orderByColumn`、`isAsc`。
> 时间：ISO-8601（`2026-12-02T10:15:30.000Z`），前端按客户时区展示。
> 所有写接口必须支持 `Idempotency-Key` 请求头（缺省时用业务幂等键）。

---

## 1. 统一响应

```json
{ "code": 200, "msg": "操作成功", "data": { } }
```

| code | 含义 |
| --- | --- |
| 200 | 成功 |
| 400 | 参数校验失败（含字段级 `errors`） |
| 401 | 未认证 / Token 失效 |
| 403 | 无权限 / 数据范围外 |
| 404 | 资源不存在 |
| 409 | 状态冲突（乐观锁、重复创建、非法流转） |
| 422 | 业务规则拒绝（如合规闸门拒绝、话术未发布） |
| 429 | 限流 |
| 500 | 系统异常 |

**错误体**

```json
{
  "code": 422,
  "msg": "拨号前置校验未通过",
  "data": { "reasonCode": "QUIET_HOURS", "detail": "被叫方当地时间 22:13，超出 09:00-20:00 窗口" }
}
```

---

## 2. 客户与上下文

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/customer/list` | 客户列表（支持标签/健康分/负责人/关键词） | `cs:customer:list` |
| GET | `/cs/customer/{id}` | 客户详情 | `cs:customer:query` |
| GET | `/cs/customer/{id}/360` | 360 聚合（订单/工单/回访/健康分/标签） | `cs:customer:query` |
| GET | `/cs/customer/{id}/timeline` | 时间线分页 | `cs:customer:query` |
| POST | `/cs/customer` | 新建 | `cs:customer:add` |
| PUT | `/cs/customer` | 修改 | `cs:customer:edit` |
| POST | `/cs/customer/merge` | 合并 | `cs:customer:merge` |
| POST | `/cs/customer/{id}/merge/rollback` | 撤销合并（7 天内） | `cs:customer:merge` |
| GET | `/cs/customer/phone/{id}/plain` | 查看号码原文（二次校验 + 审计） | `cs:customer:sensitive` |
| POST | `/cs/customer/import` | 导入（异步） | `cs:customer:import` |

**`GET /cs/customer/{id}/360` 响应（节选）**

```json
{
  "code": 200,
  "data": {
    "customer": { "id": 1001, "name": "杭州云栖科技", "level": "A", "healthScore": 62, "lifecycleStage": "RENEWAL" },
    "metrics": { "orderCount": 12, "orderAmount": 486000.00, "openTickets": 2, "lastFollowupAt": "2026-11-18T02:00:00.000Z" },
    "healthFactors": [
      { "code": "USAGE_DROP", "label": "近 30 天活跃下降 42%", "contribution": -18 },
      { "code": "TICKET_OPEN", "label": "2 个未闭环工单", "contribution": -9 },
      { "code": "PAYMENT_ON_TIME", "label": "付款准时", "contribution": 8 }
    ],
    "recentCalls": [
      { "id": 90012, "at": "2026-11-18T02:00:00.000Z", "summary": "客户确认收货，询问续费折扣", "sentiment": "POSITIVE" }
    ],
    "tags": ["高价值", "续费期", "技术型客户"]
  }
}
```

---

## 3. 策略

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/policy/list` | 列表 | `cs:policy:list` |
| GET | `/cs/policy/{id}` | 详情（含触发/条件树） | `cs:policy:query` |
| POST | `/cs/policy` | 新建（草稿） | `cs:policy:add` |
| PUT | `/cs/policy` | 修改（仅草稿/暂停态） | `cs:policy:edit` |
| POST | `/cs/policy/{id}/publish` | 发布（生成版本快照 + 合规校验） | `cs:policy:publish` |
| POST | `/cs/policy/{id}/pause` / `/resume` | 暂停/恢复 | `cs:policy:edit` |
| POST | `/cs/policy/preview` | 命中预演（返回条数 + 20 条样本 + 排除原因统计） | `cs:policy:preview` |
| GET | `/cs/policy/{id}/runs` | 执行记录 | `cs:policy:query` |

**预演请求/响应**

```json
// POST /cs/policy/preview
{ "policyId": 301, "conditions": { "nodeType": "AND", "children": [
  { "nodeType": "LEAF", "field": "customer.level", "operator": "in", "value": ["A","B"] },
  { "nodeType": "LEAF", "field": "order.deliveredDaysAgo", "operator": "between", "value": [3,5] }
]}, "limit": 20 }

// 响应
{ "code": 200, "data": {
  "matched": 1842,
  "samples": [{ "customerId": 1001, "name": "杭州云栖科技", "level": "A", "deliveredDaysAgo": 4 }],
  "excluded": [{ "reasonCode": "DNC", "count": 37 }, { "reasonCode": "COOLDOWN", "count": 112 }]
}}
```

---

## 4. 任务

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/task/list` | 任务列表（状态/场景/坐席/时间/优先级） | `cs:task:list` |
| GET | `/cs/task/{id}` | 详情（含流转日志） | `cs:task:query` |
| POST | `/cs/task` | 单条创建 | `cs:task:add` |
| POST | `/cs/task/batch` | 批量创建（≤5000，异步返回 `jobId`） | `cs:task:add` |
| POST | `/cs/task/{id}/assign` | 改派 | `cs:task:assign` |
| POST | `/cs/task/{id}/claim` | 领取 | `cs:task:claim` |
| POST | `/cs/task/{id}/status` | 状态流转（`action` + `reason`） | `cs:task:edit` |
| POST | `/cs/task/{id}/skip` | 跳过（必填原因） | `cs:task:edit` |
| POST | `/cs/task/batch-op` | 批量改派/延期/跳过 | `cs:task:edit` |
| GET | `/cs/task/export` | 导出（脱敏） | `cs:task:export` |

**状态流转请求**

```json
// POST /cs/task/10086/status
{ "action": "COMPLETE", "resultCode": "CONFIRMED", "remark": "客户确认收货，满意" }
```

> 非法流转返回 `409`，`data` 中带 `currentStatus` 与 `allowedActions`。

---

## 5. 话术与流程

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/script/list` | 模板列表 | `cs:script:list` |
| GET | `/cs/script/{id}/versions` | 版本列表 | `cs:script:query` |
| POST | `/cs/script` | 新建模板 | `cs:script:add` |
| POST | `/cs/script/{id}/version` | 新建草稿版本 | `cs:script:edit` |
| POST | `/cs/script/version/{vid}/publish` | 发布（合规校验） | `cs:script:publish` |
| POST | `/cs/script/version/{vid}/rollback` | 回滚（基于旧版生成新草稿） | `cs:script:publish` |
| POST | `/cs/script/version/{vid}/preview` | 变量渲染预览 | `cs:script:query` |
| POST | `/cs/flow` / `PUT /cs/flow` | 保存流程 | `cs:flow:edit` |
| POST | `/cs/flow/{id}/validate` | 校验（可达性/死循环/工具白名单） | `cs:flow:edit` |

**发布校验响应**

```json
{ "code": 422, "msg": "合规校验未通过",
  "data": { "errors": [
    { "code": "MISSING_AI_DISCLOSURE", "message": "开场白缺少 AI 身份披露" },
    { "code": "UNDEFINED_VARIABLE", "message": "变量 {{order.amount}} 未定义" }
  ]}}
```

---

## 6. 通话与 AI

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| POST | `/cs/call/dial` | 手动拨号（经五道闸门） | `cs:call:dial` |
| GET | `/cs/call/campaign/list` | 外呼活动列表 | `cs:call:campaign` |
| POST | `/cs/call/campaign/{id}/start` / `pause` | 启停 | `cs:call:campaign` |
| GET | `/cs/call/session/{id}` | 会话详情（含轮次） | `cs:call:query` |
| GET | `/cs/call/{id}/recording` | 获取录音临时 URL（签名 5 分钟） | `cs:call:recording` |
| POST | `/cs/call/{id}/summary` | 生成小结 | `cs:call:query` |
| POST | `/cs/call/{id}/wrapup` | 提交小结与结果 | `cs:call:wrapup` |
| POST | `/cs/call/{id}/handoff` | 转人工 | `cs:call:handoff` |
| GET | `/cs/usage/summary` | 用量与成本 | `cs:usage:query` |
| GET | `/cs/ai/run/{id}` | AI 运行审计详情 | `cs:airun:query` |

**拨号请求/响应**

```json
// POST /cs/call/dial
{ "taskId": 10086, "channel": "CALL", "idempotencyKey": "task-10086-attempt-1" }

// 允许
{ "code": 200, "data": { "attemptId": 77123, "providerCallId": "CA_9f2...", "status": "INITIATED" } }

// 拒绝
{ "code": 422, "msg": "拨号前置校验未通过",
  "data": { "reasonCode": "FREQUENCY", "detail": "该号码 7 天内已呼叫 2 次，上限 2 次" } }
```

**实时通信**：`wss://host/ws/cs/call?token={jwt}&sessionId={id}`

| 事件 | 方向 | 载荷 |
| --- | --- | --- |
| `call.state` | S→C | `{state, at}` |
| `turn.partial` | S→C | `{speaker, text, startMs}` |
| `turn.final` | S→C | `{seq, speaker, text, intent, sentiment, startMs, endMs}` |
| `qa.warning` | S→C | `{itemCode, message, severity}` |
| `kb.suggest` | S→C | `{title, snippet, score}` |
| `handoff.required` | S→C | `{reasonCode, summaryCard}` |
| `agent.command` | C→S | `{command: MUTE|HOLD|TRANSFER|HANGUP|TAKE_OVER}` |

---

## 7. 质检

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/qa/scorecard/list` | 评分卡 | `cs:qa:config` |
| POST | `/cs/qa/scorecard` | 新建/新版本 | `cs:qa:config` |
| POST | `/cs/qa/{callId}/evaluate` | 触发 AI 质检 | `cs:qa:evaluate` |
| GET | `/cs/qa/list` | 质检结果列表（红线/低分/待复核） | `cs:qa:list` |
| GET | `/cs/qa/{id}` | 详情（扣分项 + 证据时间戳） | `cs:qa:query` |
| POST | `/cs/qa/{id}/review` | 人工复核 | `cs:qa:review` |
| POST | `/cs/qa/{id}/appeal` | 申诉 | `cs:qa:appeal` |
| POST | `/cs/qa/appeal/{id}/arbitrate` | 裁定 | `cs:qa:arbitrate` |

---

## 8. 合规

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| POST | `/cs/compliance/check` | 试算闸门（不拨号） | `cs:compliance:query` |
| GET | `/cs/dnc/list` / `POST /cs/dnc` / `DELETE /cs/dnc/{id}` | 抑制名单 | `cs:dnc:*` |
| GET | `/cs/consent/list` / `POST /cs/consent` | 同意记录 | `cs:consent:*` |
| GET | `/cs/call-policy/list` / `PUT /cs/call-policy` | 地区策略 | `cs:compliance:config` |
| GET | `/cs/audit/list` | 审计日志 | `cs:audit:list` |

---

## 9. 问卷

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/survey/list` | 问卷列表 | `cs:survey:list` |
| POST | `/cs/survey` | 新建（含题目） | `cs:survey:add` |
| POST | `/cs/survey/{id}/publish` | 发布 | `cs:survey:publish` |
| POST | `/cs/survey/{id}/invite` | 投放（渠道 + 人群） | `cs:survey:publish` |
| GET | `/cs/survey/{id}/stats` | 统计（NPS/CSAT/回收率/分布） | `cs:survey:query` |
| GET | `/cs/survey/invite/{token}` | H5 获取问卷（免登录） | 公开 |
| POST | `/cs/survey/invite/{token}/submit` | 提交答卷（防重放） | 公开 |

**提交答卷**

```json
{ "answers": [
  { "questionId": 1, "score": 9 },
  { "questionId": 2, "text": "希望续费折扣能再灵活一些" }
] }
```

---

## 10. 工单

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/ticket/list` | 列表 | `cs:ticket:list` |
| GET | `/cs/ticket/{id}` | 详情（含上下文快照） | `cs:ticket:query` |
| POST | `/cs/ticket` | 建单（可带 `sourceType/sourceId`） | `cs:ticket:add` |
| PUT | `/cs/ticket` | 修改 | `cs:ticket:edit` |
| POST | `/cs/ticket/{id}/status` | 流转 | `cs:ticket:edit` |
| POST | `/cs/ticket/{id}/revisit` | 触发二次回访 | `cs:ticket:edit` |

---

## 11. 坐席工作台

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/workbench/tasks` | 我的队列（按 SLA/优先级排序） | `cs:workbench:view` |
| GET | `/cs/workbench/customer/{id}` | 右栏 360（精简） | `cs:workbench:view` |
| GET | `/cs/workbench/stats/today` | 今日个人数据 | `cs:workbench:view` |
| POST | `/cs/workbench/task/{id}/claim` | 领取 | `cs:task:claim` |

---

## 12. 报表

| 方法 | 路径 | 说明 | 权限 |
| --- | --- | --- | --- |
| GET | `/cs/report/overview` | 运营看板 | `cs:report:overview` |
| GET | `/cs/report/agent` | 坐席绩效 | `cs:report:agent` |
| GET | `/cs/report/policy` | 策略效果 | `cs:report:policy` |
| GET | `/cs/report/attribution` | 收入归因 | `cs:report:attribution` |
| POST | `/cs/report/export` | 异步导出 | `cs:report:export` |

**看板响应（节选）**

```json
{ "data": {
  "today": { "created": 820, "completed": 611, "expired": 12, "connectRate": 0.63, "aiShare": 0.71, "csat": 4.32, "cost": 892.40 },
  "trend": [{ "date": "2026-11-26", "completed": 580, "csat": 4.21 }],
  "handoffReasons": [{ "code": "COMPLEX", "count": 34 }],
  "guardDenied": [{ "code": "QUIET_HOURS", "count": 21 }]
}}
```

---

## 13. 开放平台

**认证**：`X-Cs-AppKey` + `X-Cs-Timestamp` + `X-Cs-Nonce` + `X-Cs-Sign`
`sign = HMAC-SHA256(appSecret, appKey + timestamp + nonce + sha256(body))`，时间戳偏差 > 5 分钟拒绝，nonce 5 分钟内不可重放。

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/openapi/v1/tasks` | 创建回访任务（幂等键必填） |
| GET | `/openapi/v1/tasks/{taskNo}` | 查询任务与结果 |
| POST | `/openapi/v1/customers/sync` | 客户增量同步（≤1000/次） |
| GET | `/openapi/v1/calls/{callId}/result` | 结构化结果 |
| POST | `/openapi/v1/surveys/{id}/invite` | 触发问卷投放 |

**创建任务**

```json
{ "customerNo": "C-2026-0091", "scene": "SERVICE_CSAT", "bizType": "ORDER", "bizId": "SO20261201001",
  "channel": "CALL", "planAt": "2026-12-03T02:00:00.000Z", "priority": 4,
  "idempotencyKey": "ext-2f9a-0001" }
```

**Webhook（回访系统 → 外部）**

事件：`task.created`、`task.completed`、`call.ended`、`result.extracted`、`survey.submitted`、`ticket.created`、`dnc.added`

```http
POST /your-endpoint
X-Cs-Event: result.extracted
X-Cs-Delivery: 7f3c...
X-Cs-Timestamp: 1764712800
X-Cs-Signature: sha256=...
```
`signature = HMAC-SHA256(secret, timestamp + "." + rawBody)`
重试：1m / 5m / 30m / 2h / 6h，共 5 次，之后进死信并提供手动重放。

---

## 14. 错误码表（业务）

| 码 | 含义 | 处理建议 |
| --- | --- | --- |
| `CS-1001` | 策略未发布 | 发布后重试 |
| `CS-1002` | 命中冷却期 | 调整策略或忽略 |
| `CS-1003` | 任务状态非法流转 | 刷新后重试 |
| `CS-2001` | 话术强制段缺失 | 补全话术 |
| `CS-2002` | 变量未定义 | 定义变量或改文案 |
| `CS-3001` | 无有效同意记录 | 采集同意 |
| `CS-3002` | 命中 DNC | 不得拨打 |
| `CS-3003` | 超出呼叫时段 | 改期 |
| `CS-3004` | 超出频次 | 改期 |
| `CS-3005` | 号码无效/空号 | 更新号码 |
| `CS-4001` | AI 通道不可用 | 降级人工 |
| `CS-4002` | 超出预算 | 提额或等待下周期 |
| `CS-4003` | 结果 Schema 校验失败 | 转人工补录 |
| `CS-5001` | 转人工失败（无可用坐席） | 进入回呼队列 |
