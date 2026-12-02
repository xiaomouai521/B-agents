# 05 · 数据模型设计（71 张表）

> 数据库：MySQL 8.0 / utf8mb4 / InnoDB
> 约定：所有业务表含 `tenant_id`、`create_by`、`create_time`、`update_by`、`update_time`、`del_flag`（逻辑删除）；
> 金额用 `DECIMAL(18,4)`；时间用 `DATETIME(3)`；枚举用 `VARCHAR(32)` + 字典（便于扩展，不用 MySQL ENUM）；
> 大表（通话轮次、事件、审计）按 `created_at` 月分区或归档。

---

## 1. 分层总览

| 域 | 表 | 数量 |
| --- | --- | --- |
| 客户域 | `cs_customer`、`cs_customer_contact`、`cs_customer_tag`、`cs_customer_tag_rel`、`cs_tag_rule`、`cs_customer_event`、`cs_merge_log`、`cs_customer_360_view` | 8 |
| 策略域 | `cs_followup_policy`、`cs_policy_trigger`、`cs_policy_condition`、`cs_policy_run`、`cs_assign_rule` | 5 |
| 任务域 | `cs_followup_task`、`cs_task_log`、`cs_task_batch`、`cs_sla_config` | 4 |
| 话术域 | `cs_script_template`、`cs_script_version`、`cs_script_variable`、`cs_flow`、`cs_flow_node`、`cs_flow_edge`、`cs_ab_experiment` | 7 |
| 通话域 | `cs_call_campaign`、`cs_call_attempt`、`cs_call_session`、`cs_call_turn`、`cs_call_result`、`cs_call_summary`、`cs_call_recording` | 7 |
| AI 域 | `cs_ai_provider`、`cs_ai_model`、`cs_ai_run`、`cs_ai_tool_call`、`cs_ai_usage`、`cs_ai_budget`、`cs_ai_prompt_version` | 7 |
| 质检域 | `cs_qa_scorecard`、`cs_qa_item_def`、`cs_qa_result`、`cs_qa_item_result`、`cs_qa_review`、`cs_qa_appeal` | 6 |
| 合规域 | `cs_consent`、`cs_dnc`、`cs_call_policy`、`cs_compliance_log`、`cs_audit_log` | 5 |
| 体验域 | `cs_survey`、`cs_survey_question`、`cs_survey_invite`、`cs_survey_response`、`cs_survey_answer` | 5 |
| 工单域 | `cs_ticket`、`cs_ticket_context`、`cs_ticket_log` | 3 |
| 组织域 | `cs_seat`、`cs_skill_group`、`cs_seat_skill`、`cs_shift` | 4 |
| 知识域 | `cs_kb_article`、`cs_kb_chunk` | 2 |
| 集成域 | `cs_channel_message`、`cs_webhook`、`cs_webhook_delivery`、`cs_sync_log`、`cs_import_job`、`cs_outbox`、`cs_callback_inbox` | 7 |
| 统计域 | `cs_stat_daily`、`cs_stat_agent_daily`、`cs_attribution` | 3 |
| **合计** | | **71**（含 7 张技术/辅助表；核心业务表 64） |

> 说明：`V1__cs_schema.sql` 实际交付 71 张表（上表为按域统计，含 `cs_open_app`、`cs_callback_inbox` 等技术表）；`cs_customer_360_view` 以读模型/缓存实现，不建物理表。

---

## 2. 核心 ER 图

```mermaid
erDiagram
    CS_CUSTOMER ||--o{ CS_CUSTOMER_CONTACT : has
    CS_CUSTOMER ||--o{ CS_CUSTOMER_TAG_REL : tagged
    CS_CUSTOMER ||--o{ CS_CUSTOMER_EVENT : timeline
    CS_CUSTOMER ||--o{ CS_FOLLOWUP_TASK : receives
    CS_CUSTOMER ||--o{ CS_TICKET : owns

    CS_FOLLOWUP_POLICY ||--o{ CS_POLICY_TRIGGER : has
    CS_FOLLOWUP_POLICY ||--o{ CS_POLICY_CONDITION : has
    CS_FOLLOWUP_POLICY ||--o{ CS_POLICY_RUN : produces
    CS_FOLLOWUP_POLICY ||--o{ CS_FOLLOWUP_TASK : generates

    CS_FOLLOWUP_TASK ||--o{ CS_TASK_LOG : logs
    CS_FOLLOWUP_TASK ||--o{ CS_CALL_ATTEMPT : attempts
    CS_FOLLOWUP_TASK ||--o{ CS_CHANNEL_MESSAGE : messages
    CS_FOLLOWUP_TASK }o--|| CS_SCRIPT_VERSION : uses
    CS_FOLLOWUP_TASK }o--o| CS_SEAT : assigned

    CS_SCRIPT_TEMPLATE ||--o{ CS_SCRIPT_VERSION : versions
    CS_SCRIPT_VERSION ||--o{ CS_SCRIPT_VARIABLE : declares
    CS_FLOW ||--o{ CS_FLOW_NODE : contains
    CS_FLOW ||--o{ CS_FLOW_EDGE : contains

    CS_CALL_ATTEMPT ||--o| CS_CALL_SESSION : creates
    CS_CALL_SESSION ||--o{ CS_CALL_TURN : turns
    CS_CALL_SESSION ||--o| CS_CALL_RESULT : yields
    CS_CALL_SESSION ||--o| CS_CALL_SUMMARY : summarizes
    CS_CALL_SESSION ||--o| CS_CALL_RECORDING : records
    CS_CALL_SESSION ||--o{ CS_AI_RUN : invokes
    CS_CALL_SESSION ||--o| CS_QA_RESULT : scored

    CS_QA_SCORECARD ||--o{ CS_QA_ITEM_DEF : defines
    CS_QA_RESULT ||--o{ CS_QA_ITEM_RESULT : items
    CS_QA_RESULT ||--o{ CS_QA_REVIEW : reviewed
    CS_QA_REVIEW ||--o{ CS_QA_APPEAL : appealed

    CS_SURVEY ||--o{ CS_SURVEY_QUESTION : questions
    CS_SURVEY ||--o{ CS_SURVEY_INVITE : invites
    CS_SURVEY_INVITE ||--o| CS_SURVEY_RESPONSE : response
    CS_SURVEY_RESPONSE ||--o{ CS_SURVEY_ANSWER : answers

    CS_TICKET ||--o{ CS_TICKET_LOG : logs
    CS_TICKET ||--o| CS_TICKET_CONTEXT : snapshot
    CS_SKILL_GROUP ||--o{ CS_SEAT : contains
    CS_SEAT ||--o{ CS_SEAT_SKILL : skills
    CS_AI_PROVIDER ||--o{ CS_AI_MODEL : models
    CS_AI_RUN ||--o{ CS_AI_TOOL_CALL : tools
    CS_AI_PROVIDER ||--o{ CS_AI_USAGE : usage
```

---

## 3. 关键表定义（字段级）

### 3.1 客户域

**cs_customer（客户/账户）**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | bigint PK | |
| tenant_id | bigint | 租户 |
| customer_no | varchar(64) | 业务编号，唯一（租户内） |
| name | varchar(200) | 客户名称 |
| customer_type | varchar(32) | PERSON/ENTERPRISE |
| level | varchar(16) | S/A/B/C |
| lifecycle_stage | varchar(32) | LEAD/ACTIVE/RENEWAL/CHURN_RISK/CHURNED |
| owner_id | bigint | 归属坐席（sys_user） |
| dept_id | bigint | 归属部门 |
| phone_e164 | varchar(32) | 主号码（加密+索引哈希 `phone_hash`） |
| email | varchar(200) | |
| country / region / city | varchar(64) | |
| timezone | varchar(64) | IANA 时区（合规时段用） |
| language | varchar(16) | zh-CN/en-US/es-ES |
| health_score | int | 0–100（冗余，便于排序） |
| health_updated_at | datetime(3) | |
| last_followup_at | datetime(3) | |
| last_contact_result | varchar(32) | |
| source | varchar(32) | CRM/IMPORT/API/ORDER |
| ext_id | varchar(128) | 外部系统 ID |
| status | varchar(16) | NORMAL/BLOCKED/CLOSED |
| remark | varchar(500) | |

索引：`uk_tenant_customer_no(tenant_id, customer_no)`、`idx_tenant_phone(tenant_id, phone_hash)`、`idx_tenant_owner(tenant_id, owner_id)`、`idx_health(tenant_id, health_score)`、`idx_last_followup(tenant_id, last_followup_at)`。

**cs_customer_contact（联系人）**：`customer_id`、`name`、`role`（决策人/使用人/财务）、`phone_e164`+`phone_hash`、`email`、`whatsapp`、`wechat`、`is_primary`、`timezone`、`language`、`consent_status`（UNKNOWN/GRANTED/DENIED/REVOKED）、`consent_at`。

**cs_customer_event（时间线）**：`customer_id`、`event_type`（ORDER_DELIVERED/TICKET_CLOSED/CALL_ENDED/SURVEY_SUBMITTED/NOTE/…）、`biz_type`、`biz_id`、`title`、`content`、`occurred_at`、`payload_json`、`operator_id`。索引 `(tenant_id, customer_id, occurred_at desc)`。

**cs_customer_tag / cs_customer_tag_rel / cs_tag_rule**：标签定义（名称、颜色、分类、是否系统内置）、关联（含来源 MANUAL/RULE/AI 与置信度）、规则（JSON 条件 + 刷新周期）。

**cs_merge_log**：`from_customer_id`、`to_customer_id`、`operator_id`、`snapshot_json`、`rollback_deadline`。

**cs_customer_360_view（读模型，可由物化视图/定时任务维护）**：客户基础 + 订单数/金额、工单数/未闭环、最近回访、健康分因子、标签聚合。

### 3.2 策略域

**cs_followup_policy**：`policy_name`、`policy_code`（唯一）、`scene`（DELIVERY_CONFIRM/SERVICE_CSAT/RENEWAL/CHURN_RECOVERY/COMPLAINT/ACTIVITY/…）、`channel_set`（JSON：CALL/SMS/EMAIL/WECHAT）、`ai_first`（tinyint）、`priority`、`cooldown_days`、`max_per_customer_7d`、`script_version_id`、`status`（DRAFT/PUBLISHED/PAUSED/OFFLINE）、`published_at`、`version`。

**cs_policy_trigger**：`policy_id`、`trigger_type`（EVENT/RULE/CRON/HEALTH）、`event_code`、`cron_expr`、`delay_minutes`、`config_json`。

**cs_policy_condition**：`policy_id`、`parent_id`、`node_type`（AND/OR/LEAF）、`field`、`operator`、`value_json`、`sort`。

**cs_policy_run**：`policy_id`、`run_type`（PREVIEW/SCHEDULED/EVENT）、`matched_count`、`created_count`、`skipped_count`、`skip_detail_json`、`started_at`、`finished_at`、`status`。

**cs_assign_rule**：`name`、`strategy`、`skill_group_id`、`max_daily_per_seat`、`allow_off_hours`、`weight_json`、`status`。

### 3.3 任务域

**cs_followup_task**

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| id | bigint PK | |
| tenant_id / task_no | | 任务编号唯一 |
| policy_id / policy_run_id | bigint | 来源 |
| customer_id / contact_id | bigint | |
| biz_type / biz_id | varchar/bigint | 关联订单/工单/合同 |
| scene | varchar(32) | |
| channel | varchar(16) | CALL/SMS/EMAIL/WECHAT/INAPP |
| executor_type | varchar(8) | AI/HUMAN |
| seat_id | bigint | 分配坐席 |
| priority | tinyint | 1–5（5 最高） |
| status | varchar(32) | 状态机 |
| plan_at | datetime(3) | 计划执行时间（时区已换算 UTC） |
| expire_at | datetime(3) | SLA 截止 |
| attempt_count | int | 已尝试次数 |
| script_version_id | bigint | 固定话术版本 |
| result_code | varchar(32) | 结果码 |
| intent_level | varchar(8) | A/B/C/D |
| satisfaction | tinyint | 1–5 / 0–10 |
| cost_amount | decimal(18,4) | 本次成本 |
| completed_at | datetime(3) | |
| idempotent_key | varchar(128) | 唯一 |

状态：`PENDING_ASSIGN / PENDING_RUN / RUNNING / DONE / SKIPPED / EXPIRED / CANCELLED`。

**cs_task_log**：`task_id`、`from_status`、`to_status`、`action`（ASSIGN/CLAIM/DIAL/RETRY/COMPLETE/SKIP/EXPIRE/CANCEL/REASSIGN）、`operator_id`、`reason`、`trace_id`、`created_at`。

**cs_sla_config**：`scene`、`priority`、`first_response_minutes`、`complete_minutes`、`escalate_to_role`、`notify_channels`（JSON）。

### 3.4 话术域

**cs_script_template**：`name`、`scene`、`channel`、`language`、`category`、`status`、`current_version_id`、`description`。
**cs_script_version**：`template_id`、`version_no`、`content_json`（分段：opening/verify/notice/qa/closing/optout）、`rendered_text`、`variables_json`、`compliance_checked`、`status`（DRAFT/PUBLISHED/OFFLINE）、`published_by`、`published_at`、`changelog`。**已发布不可修改**，回滚=新版本。
**cs_script_variable**：`template_id`、`var_key`、`var_type`、`required`、`default_value`、`fallback_policy`（DEFAULT/SKIP/ABORT）。
**cs_flow / cs_flow_node / cs_flow_edge**：流程（绑定模板版本）、节点（`node_type`：SAY/ASK/BRANCH/TOOL/HANDOFF/END；`config_json`；坐标 x/y）、边（`from_node`、`to_node`、`condition_json`、`label`）。

### 3.5 通话域

**cs_call_campaign**：`name`、`policy_id`、`channel_provider`、`concurrency_limit`、`calls_per_minute`、`time_window_json`、`daily_budget`、`status`（DRAFT/RUNNING/PAUSED/FINISHED）、`started_at`。

**cs_call_attempt**：`task_id`、`campaign_id`、`attempt_no`、`provider`、`provider_call_id`、`from_number`、`to_number_masked`、`dial_at`、`ring_at`、`answer_at`、`end_at`、`duration_sec`、`bill_sec`、`status`（INITIATED/RINGING/ANSWERED/NO_ANSWER/BUSY/FAILED/UNKNOWN/COMPLETED）、`failure_code`、`cost_amount`、`idempotent_key`（唯一）。

**cs_call_session**：`attempt_id`、`task_id`、`direction`、`ai_mode`（FULL/ASSIST/HUMAN）、`agent_type`、`handoff_at`、`handoff_reason`、`seat_id`、`language`、`voice_id`、`model_code`、`state`（CONNECTING/DIALOG/HANDOFF/ENDED）、`end_reason`。

**cs_call_turn**：`session_id`、`seq`、`speaker`（AI/CUSTOMER/AGENT）、`text`、`audio_url`、`start_ms`、`end_ms`、`asr_confidence`、`intent`、`sentiment`、`is_interrupted`。按 `session_id, seq` 唯一。

**cs_call_result**（结构化结果，核心表）

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| session_id / task_id | bigint | |
| contact_result | varchar(32) | CONNECTED/NO_ANSWER/BUSY/INVALID/REJECTED/VOICEMAIL |
| intent_level | varchar(8) | A/B/C/D |
| sentiment | varchar(16) | POSITIVE/NEUTRAL/NEGATIVE/ANGRY |
| resolved | tinyint | 是否解决 |
| csat_score | int | |
| nps_score | int | |
| commitments_json | json | 承诺事项（内容/时间/责任人） |
| objections_json | json | 异议（类型/原文） |
| next_action | varchar(32) | NONE/CALLBACK/TICKET/RENEWAL/UPSELL/OPT_OUT |
| callback_at | datetime(3) | |
| extracted_json | json | 全量抽取结果（Schema 校验后） |
| schema_version | varchar(16) | |
| extract_status | varchar(16) | OK/FALLBACK/MANUAL_REQUIRED |
| confidence | decimal(5,4) | |

**cs_call_summary**：`session_id`、`summary`（≤500 字）、`bullets_json`（3 条）、`todos_json`、`generated_by`（AI/HUMAN）、`adopted`（坐席是否采纳）、`edited`。

**cs_call_recording**：`session_id`、`object_key`、`bucket`、`format`、`duration_sec`、`size_bytes`、`sha256`、`encrypted`、`retention_until`、`access_level`。

### 3.6 AI 域

**cs_ai_provider**：`name`、`provider_type`（OPENAI_COMPAT/ASR/TTS/VOICE）、`base_url`、`secret_cipher`、`status`、`health_status`、`last_probe_at`。
**cs_ai_model**：`provider_id`、`model_code`、`use_case`（CHAT/SUMMARY/EXTRACT/QA/EMBED/TTS/ASR）、`context_window`、`input_price_per_1k`、`output_price_per_1k`、`enabled`、`priority`。
**cs_ai_run**：`run_no`、`use_case`、`session_id`、`task_id`、`prompt_code`、`prompt_version`、`model_code`、`input_tokens`、`output_tokens`、`latency_ms`、`status`（OK/ERROR/TIMEOUT）、`error_code`、`cost_amount`、`trace_id`、`request_hash`。
**cs_ai_tool_call**：`run_id`、`tool_name`、`arguments_json`、`decision`（ALLOW/DENY/NEED_APPROVAL）、`decision_reason`、`result_json`、`error_code`、`latency_ms`。
**cs_ai_usage**：按 `tenant_id + stat_date + use_case + model_code` 聚合：`requests`、`input_tokens`、`output_tokens`、`call_minutes`、`cost_amount`。
**cs_ai_budget**：`scope_type`（TENANT/CAMPAIGN/SEAT）、`scope_id`、`period`（MONTH/DAY）、`amount_limit`、`amount_used`、`alert_threshold`、`status`。
**cs_ai_prompt_version**：`prompt_code`、`version`、`content_hash`、`content`、`variables_json`、`status`、`created_by`。

### 3.7 质检域

**cs_qa_scorecard**：`name`、`scene`、`version`、`total_score`、`pass_score`、`status`、`effective_at`。
**cs_qa_item_def**：`scorecard_id`、`dimension`、`item_name`、`weight`、`max_deduct`、`is_redline`、`rule_type`（KEYWORD/LLM/RULE）、`rule_json`、`suggestion`。
**cs_qa_result**：`session_id`、`scorecard_id`、`score`、`level`、`redline_hit`、`summary`、`evaluated_by`（AI/HUMAN）、`evaluated_at`、`status`（AUTO/REVIEWED/APPEALED/FINAL）。
**cs_qa_item_result**：`qa_result_id`、`item_def_id`、`hit`、`deduct_score`、`evidence_text`、`start_ms`、`end_ms`、`suggestion`、`confidence`。
**cs_qa_review**：`qa_result_id`、`reviewer_id`、`result`（AGREE/ADJUST/REJECT）、`adjust_score`、`comment`、`reviewed_at`。
**cs_qa_appeal**：`qa_result_id`、`appellant_id`、`reason`、`evidence_json`、`status`（PENDING/ACCEPTED/REJECTED）、`arbiter_id`、`arbitrated_at`。

### 3.8 合规域

**cs_consent**：`customer_id`、`contact_id`、`channel`、`consent_type`（SERVICE/MARKETING）、`status`、`source`（WEB/CONTRACT/CALL/SMS）、`evidence_url`、`granted_at`、`revoked_at`、`expire_at`。
**cs_dnc**：`scope`（GLOBAL/TENANT/CUSTOMER）、`phone_hash`、`channel`、`reason`、`source`、`effective_at`、`operator_id`；唯一 `(tenant_id, phone_hash, channel)`。
**cs_call_policy**：`region`（CN/US/EU/STATE_CODE）、`channel`、`window_start`、`window_end`、`timezone_mode`（RECIPIENT/SERVER）、`max_per_day`、`max_per_week`、`min_interval_hours`、`require_marketing_consent`、`recording_disclosure`、`effective_from`。
**cs_compliance_log**：`task_id`、`check_type`、`result`（ALLOW/DENY）、`reason_code`、`detail_json`、`checked_at`。
**cs_audit_log**：`action`、`biz_type`、`biz_id`、`operator_id`、`ip`、`before_json`、`after_json`、`trace_id`。

### 3.9 体验域

**cs_survey**：`name`、`survey_type`（NPS/CSAT/CES/CUSTOM）、`scale_min`、`scale_max`、`status`、`version`。
**cs_survey_question**：`survey_id`、`seq`、`question_type`（RATING/SINGLE/MULTI/TEXT）、`title`、`options_json`、`required`、`logic_json`。
**cs_survey_invite**：`survey_id`、`customer_id`、`task_id`、`channel`、`token`（唯一）、`sent_at`、`expire_at`、`status`（SENT/OPENED/SUBMITTED/EXPIRED）。
**cs_survey_response**：`invite_id`、`survey_id`、`customer_id`、`score`、`category`（PROMOTER/PASSIVE/DETRACTOR）、`submitted_at`、`source`、`ip`。
**cs_survey_answer**：`response_id`、`question_id`、`answer_text`、`answer_json`、`score`。

### 3.10 工单域

**cs_ticket**：`ticket_no`、`customer_id`、`source_type`（FOLLOWUP/SURVEY/CALL/MANUAL）、`source_id`、`category`、`priority`、`title`、`content`、`assignee_id`、`status`（NEW/ACCEPTED/PROCESSING/PENDING_CONFIRM/CLOSED/REOPENED）、`sla_due_at`、`closed_at`、`revisit_task_id`、`root_cause`、`solution`。
**cs_ticket_context**：`ticket_id`、`snapshot_json`（客户/订单/通话摘要/录音链接/问卷答案）。
**cs_ticket_log**：`ticket_id`、`action`、`from_status`、`to_status`、`operator_id`、`content`、`attachment_json`。

### 3.11 组织域

**cs_seat**：`user_id`（sys_user）、`seat_no`、`skill_group_id`、`max_concurrent`、`daily_task_limit`、`status`（ONLINE/BUSY/OFFLINE）、`sip_extension`、`ai_backup`（离线时是否 AI 代接）。
**cs_skill_group**：`name`、`scene_scope`（JSON）、`strategy`。
**cs_seat_skill**：`seat_id`、`skill_code`、`level`。
**cs_shift**：`seat_id`、`weekday`、`start_time`、`end_time`、`timezone`。

### 3.12 集成与统计

**cs_channel_message**：`task_id`、`channel`、`template_code`、`content`、`provider_msg_id`、`status`（SENT/DELIVERED/FAILED/REPLIED）、`sent_at`、`cost_amount`。
**cs_webhook** / **cs_webhook_delivery**：订阅（url、events_json、secret_cipher、status）；投递（event_id、status、attempt、response_code、next_retry_at）。
**cs_sync_log**：`direction`、`system`、`biz_type`、`total`、`success`、`failed`、`error_json`、`started_at`、`finished_at`。
**cs_import_job**：`type`、`file_key`、`total`、`success`、`failed`、`error_file_key`、`status`。
**cs_outbox**：`event_id`、`event_type`、`aggregate_id`、`payload_json`、`status`（NEW/SENT/FAILED）、`retry_count`、`next_retry_at`。
**cs_callback_inbox**：`provider`、`provider_event_id`、`event_type`、`payload_json`、`processed`、`received_at`；唯一 `(provider, provider_event_id)`。

**cs_stat_daily**：`stat_date`、`tenant_id`、`tasks_created`、`tasks_completed`、`tasks_expired`、`calls_dialed`、`calls_connected`、`ai_calls`、`handoffs`、`avg_duration_sec`、`csat_avg`、`nps`、`cost_amount`、`attributed_revenue`。
**cs_stat_agent_daily**：`stat_date`、`seat_id`、`completed`、`avg_handle_sec`、`qa_avg`、`csat_avg`、`conversion`。
**cs_attribution**：`task_id`、`customer_id`、`revenue_type`（RENEWAL/REPURCHASE/UPSELL）、`biz_id`、`amount`、`weight`、`attributed_at`、`rule_code`。

---

## 4. 索引与性能

| 场景 | 索引 |
| --- | --- |
| 工作台队列 | `idx_task_seat_status_plan(tenant_id, seat_id, status, plan_at)` |
| 策略扫描 | `idx_task_policy_customer(tenant_id, policy_id, customer_id)`、`idx_task_idempotent(idempotent_key)` 唯一 |
| 通话查询 | `idx_attempt_task(task_id, attempt_no)`、`idx_session_call(provider_call_id)` |
| 轮次回放 | `uk_turn(session_id, seq)` |
| 质检列表 | `idx_qa_time(tenant_id, evaluated_at)`、`idx_qa_redline(tenant_id, redline_hit)` |
| 统计 | `uk_stat(stat_date, tenant_id)` |
| 事件时间线 | `idx_event(tenant_id, customer_id, occurred_at desc)` |

**大表策略**

- `cs_call_turn`、`cs_customer_event`、`cs_ai_run`：按月分区（`PARTITION BY RANGE (TO_DAYS(created_at))`），保留 12 个月热数据，历史归档到 `*_history`。
- `cs_audit_log`、`cs_compliance_log`：独立库/冷存储，保留 5 年。
- 列表页禁止 `SELECT *`，VO 显式列；超过 100 万行的导出走异步任务。

---

## 5. 字典清单（`sys_dict_type`）

| dict_type | 含义 | 值示例 |
| --- | --- | --- |
| `cs_task_status` | 任务状态 | PENDING_ASSIGN… |
| `cs_task_scene` | 回访场景 | DELIVERY_CONFIRM/SERVICE_CSAT/RENEWAL/CHURN_RECOVERY/COMPLAINT/ACTIVITY |
| `cs_channel` | 渠道 | CALL/SMS/EMAIL/WECHAT/WHATSAPP/INAPP |
| `cs_contact_result` | 接通结果 | CONNECTED/NO_ANSWER/BUSY/INVALID/REJECTED/VOICEMAIL |
| `cs_intent_level` | 意向 | A/B/C/D |
| `cs_sentiment` | 情绪 | POSITIVE/NEUTRAL/NEGATIVE/ANGRY |
| `cs_result_code` | 结果码 | CONFIRMED/RESOLVED/UNRESOLVED/CALLBACK/REFUSED/OPT_OUT/INVALID_NUMBER |
| `cs_ticket_status` | 工单状态 | NEW/ACCEPTED/PROCESSING/PENDING_CONFIRM/CLOSED/REOPENED |
| `cs_survey_type` | 问卷类型 | NPS/CSAT/CES/CUSTOM |
| `cs_deny_reason` | 闸门拒绝原因 | NO_CONSENT/DNC/QUIET_HOURS/FREQUENCY/INVALID_NUMBER/COMPLAINT_BLOCK |
| `cs_handoff_reason` | 转人工原因 | CUSTOMER_REQUEST/ANGRY/COMPLEX/HIGH_VALUE/COMPLIANCE/TOOL_FAIL |
| `cs_priority` | 优先级 | 1–5 |
