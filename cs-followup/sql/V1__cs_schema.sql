-- =====================================================================
-- AI 智能客服回访系统 · 库表初始化脚本
-- 目标库：MySQL 8.0+ / utf8mb4 / InnoDB
-- 约定：无物理外键；逻辑删除 del_flag('0' 存在 '2' 删除)；枚举用 VARCHAR + 字典
-- 说明：所有业务表带 tenant_id，便于后续多租户；单租户部署时固定为 0
-- =====================================================================
SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- ---------------------------------------------------------------------
-- 一、客户域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_customer;
CREATE TABLE cs_customer (
  id                BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键',
  tenant_id         BIGINT       NOT NULL DEFAULT 0 COMMENT '租户ID',
  customer_no       VARCHAR(64)  NOT NULL COMMENT '客户编号',
  name              VARCHAR(200) NOT NULL COMMENT '客户名称',
  customer_type     VARCHAR(32)  NOT NULL DEFAULT 'ENTERPRISE' COMMENT '类型 PERSON/ENTERPRISE',
  level             VARCHAR(16)  DEFAULT 'B' COMMENT '等级 S/A/B/C',
  lifecycle_stage   VARCHAR(32)  DEFAULT 'ACTIVE' COMMENT '生命周期 LEAD/ACTIVE/RENEWAL/CHURN_RISK/CHURNED',
  owner_id          BIGINT       DEFAULT NULL COMMENT '归属坐席(system user id)',
  dept_id           BIGINT       DEFAULT NULL COMMENT '归属部门',
  phone_e164        VARCHAR(64)  DEFAULT NULL COMMENT '主号码(加密存储)',
  phone_hash        CHAR(64)     DEFAULT NULL COMMENT '号码哈希(检索用)',
  email             VARCHAR(200) DEFAULT NULL COMMENT '邮箱',
  country           VARCHAR(64)  DEFAULT NULL COMMENT '国家',
  region            VARCHAR(64)  DEFAULT NULL COMMENT '省/州',
  city              VARCHAR(64)  DEFAULT NULL COMMENT '城市',
  timezone          VARCHAR(64)  DEFAULT 'Asia/Shanghai' COMMENT 'IANA时区(合规时段)',
  language          VARCHAR(16)  DEFAULT 'zh-CN' COMMENT '语言',
  health_score      INT          DEFAULT 60 COMMENT '健康分 0-100',
  health_updated_at DATETIME(3)  DEFAULT NULL COMMENT '健康分更新时间',
  last_followup_at  DATETIME(3)  DEFAULT NULL COMMENT '最近回访时间',
  last_contact_result VARCHAR(32) DEFAULT NULL COMMENT '最近联系结果',
  source            VARCHAR(32)  DEFAULT 'CRM' COMMENT '来源 CRM/IMPORT/API/ORDER',
  ext_id            VARCHAR(128) DEFAULT NULL COMMENT '外部系统ID',
  status            VARCHAR(16)  DEFAULT 'NORMAL' COMMENT '状态 NORMAL/BLOCKED/CLOSED',
  remark            VARCHAR(500) DEFAULT NULL COMMENT '备注',
  create_by         VARCHAR(64)  DEFAULT '' COMMENT '创建者',
  create_time       DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) COMMENT '创建时间',
  update_by         VARCHAR(64)  DEFAULT '' COMMENT '更新者',
  update_time       DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3) COMMENT '更新时间',
  del_flag          CHAR(1)      DEFAULT '0' COMMENT '删除标志',
  PRIMARY KEY (id),
  UNIQUE KEY uk_customer_no (tenant_id, customer_no),
  KEY idx_customer_phone (tenant_id, phone_hash),
  KEY idx_customer_owner (tenant_id, owner_id),
  KEY idx_customer_health (tenant_id, health_score),
  KEY idx_customer_followup (tenant_id, last_followup_at),
  KEY idx_customer_ext (tenant_id, ext_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户/账户';

DROP TABLE IF EXISTS cs_customer_contact;
CREATE TABLE cs_customer_contact (
  id             BIGINT       NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT       NOT NULL DEFAULT 0,
  customer_id    BIGINT       NOT NULL COMMENT '客户ID',
  name           VARCHAR(100) NOT NULL COMMENT '姓名',
  contact_role   VARCHAR(32)  DEFAULT 'USER' COMMENT '角色 DECISION/USER/FINANCE/TECH',
  phone_e164     VARCHAR(64)  DEFAULT NULL COMMENT '号码(加密)',
  phone_hash     CHAR(64)     DEFAULT NULL COMMENT '号码哈希',
  email          VARCHAR(200) DEFAULT NULL,
  whatsapp       VARCHAR(64)  DEFAULT NULL,
  wechat         VARCHAR(64)  DEFAULT NULL,
  is_primary     TINYINT      DEFAULT 0 COMMENT '是否主联系人',
  timezone       VARCHAR(64)  DEFAULT NULL,
  language       VARCHAR(16)  DEFAULT NULL,
  consent_status VARCHAR(16)  DEFAULT 'UNKNOWN' COMMENT '同意状态 UNKNOWN/GRANTED/DENIED/REVOKED',
  consent_at     DATETIME(3)  DEFAULT NULL,
  remark         VARCHAR(500) DEFAULT NULL,
  create_by      VARCHAR(64)  DEFAULT '',
  create_time    DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3),
  update_by      VARCHAR(64)  DEFAULT '',
  update_time    DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag       CHAR(1)      DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_contact_customer (tenant_id, customer_id),
  KEY idx_contact_phone (tenant_id, phone_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='联系人';

DROP TABLE IF EXISTS cs_customer_tag;
CREATE TABLE cs_customer_tag (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  tag_name    VARCHAR(64) NOT NULL COMMENT '标签名',
  tag_category VARCHAR(32) DEFAULT 'BUSINESS' COMMENT '分类 BUSINESS/RISK/VALUE/BEHAVIOR',
  color       VARCHAR(16) DEFAULT NULL,
  source_type VARCHAR(16) DEFAULT 'MANUAL' COMMENT '来源 MANUAL/RULE/AI',
  is_system   TINYINT     DEFAULT 0,
  sort        INT         DEFAULT 0,
  status      CHAR(1)     DEFAULT '0' COMMENT '0正常 1停用',
  create_by   VARCHAR(64) DEFAULT '',
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by   VARCHAR(64) DEFAULT '',
  update_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag    CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_tag_name (tenant_id, tag_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户标签';

DROP TABLE IF EXISTS cs_customer_tag_rel;
CREATE TABLE cs_customer_tag_rel (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  customer_id BIGINT      NOT NULL,
  tag_id      BIGINT      NOT NULL,
  source_type VARCHAR(16) DEFAULT 'MANUAL' COMMENT 'MANUAL/RULE/AI',
  confidence  DECIMAL(5,4) DEFAULT NULL COMMENT 'AI标签置信度',
  expire_at   DATETIME(3) DEFAULT NULL COMMENT '规则标签过期时间',
  create_by   VARCHAR(64) DEFAULT '',
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by   VARCHAR(64) DEFAULT '',
  update_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag    CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_customer_tag (tenant_id, customer_id, tag_id),
  KEY idx_tag_rel_tag (tenant_id, tag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户标签关联';

DROP TABLE IF EXISTS cs_tag_rule;
CREATE TABLE cs_tag_rule (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  tag_id      BIGINT      NOT NULL,
  rule_name   VARCHAR(100) NOT NULL,
  rule_json   JSON        NOT NULL COMMENT '条件树',
  refresh_cron VARCHAR(64) DEFAULT NULL,
  last_run_at DATETIME(3) DEFAULT NULL,
  status      CHAR(1)     DEFAULT '0',
  create_by   VARCHAR(64) DEFAULT '',
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by   VARCHAR(64) DEFAULT '',
  update_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag    CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_tag_rule_tag (tenant_id, tag_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='标签规则';

DROP TABLE IF EXISTS cs_customer_event;
CREATE TABLE cs_customer_event (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  customer_id BIGINT      NOT NULL,
  event_type  VARCHAR(48) NOT NULL COMMENT 'ORDER_DELIVERED/TICKET_CLOSED/CALL_ENDED/SURVEY_SUBMITTED/NOTE...',
  biz_type    VARCHAR(32) DEFAULT NULL,
  biz_id      BIGINT      DEFAULT NULL,
  title       VARCHAR(200) DEFAULT NULL,
  content     VARCHAR(1000) DEFAULT NULL,
  occurred_at DATETIME(3) NOT NULL COMMENT '业务发生时间',
  payload_json JSON       DEFAULT NULL,
  operator_id BIGINT      DEFAULT NULL,
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_event_customer (tenant_id, customer_id, occurred_at),
  KEY idx_event_type (tenant_id, event_type, occurred_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户时间线事件';

DROP TABLE IF EXISTS cs_merge_log;
CREATE TABLE cs_merge_log (
  id                  BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id           BIGINT      NOT NULL DEFAULT 0,
  from_customer_id    BIGINT      NOT NULL,
  to_customer_id      BIGINT      NOT NULL,
  snapshot_json       JSON        NOT NULL COMMENT '合并前快照(支持回滚)',
  rollback_deadline   DATETIME(3) NOT NULL,
  rolled_back         TINYINT     DEFAULT 0,
  operator_id         BIGINT      DEFAULT NULL,
  create_time         DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_merge_to (tenant_id, to_customer_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='客户合并日志';

-- ---------------------------------------------------------------------
-- 二、策略域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_followup_policy;
CREATE TABLE cs_followup_policy (
  id              BIGINT       NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT       NOT NULL DEFAULT 0,
  policy_code     VARCHAR(64)  NOT NULL COMMENT '策略编码',
  policy_name     VARCHAR(200) NOT NULL,
  scene           VARCHAR(32)  NOT NULL COMMENT '场景 DELIVERY_CONFIRM/SERVICE_CSAT/RENEWAL/CHURN_RECOVERY/COMPLAINT/ACTIVITY',
  channel_set     JSON         DEFAULT NULL COMMENT '渠道集合 ["CALL","SMS"]',
  ai_first        TINYINT      DEFAULT 1 COMMENT '是否AI优先',
  priority        TINYINT      DEFAULT 3 COMMENT '优先级1-5',
  cooldown_days   INT          DEFAULT 30 COMMENT '同客户冷却天数',
  max_per_customer_7d INT      DEFAULT 2 COMMENT '7天内最多触达次数',
  script_version_id BIGINT     DEFAULT NULL COMMENT '固定话术版本',
  assign_rule_id  BIGINT       DEFAULT NULL COMMENT '分配规则',
  version         INT          DEFAULT 1 COMMENT '版本号',
  snapshot_json   JSON         DEFAULT NULL COMMENT '发布快照',
  status          VARCHAR(16)  DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/PAUSED/OFFLINE',
  published_at    DATETIME(3)  DEFAULT NULL,
  remark          VARCHAR(500) DEFAULT NULL,
  create_by       VARCHAR(64)  DEFAULT '',
  create_time     DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3),
  update_by       VARCHAR(64)  DEFAULT '',
  update_time     DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag        CHAR(1)      DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_policy_code (tenant_id, policy_code),
  KEY idx_policy_status (tenant_id, status, scene)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='回访策略';

DROP TABLE IF EXISTS cs_policy_trigger;
CREATE TABLE cs_policy_trigger (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  policy_id      BIGINT      NOT NULL,
  trigger_type   VARCHAR(16) NOT NULL COMMENT 'EVENT/RULE/CRON/HEALTH',
  event_code     VARCHAR(64) DEFAULT NULL COMMENT '事件编码 order.delivered',
  cron_expr      VARCHAR(64) DEFAULT NULL,
  delay_minutes  INT         DEFAULT 0 COMMENT '延迟执行(如签收后3天=4320)',
  config_json    JSON        DEFAULT NULL,
  status         CHAR(1)     DEFAULT '0',
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_trigger_policy (tenant_id, policy_id),
  KEY idx_trigger_event (tenant_id, event_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='策略触发器';

DROP TABLE IF EXISTS cs_policy_condition;
CREATE TABLE cs_policy_condition (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  policy_id    BIGINT      NOT NULL,
  parent_id    BIGINT      DEFAULT 0 COMMENT '父节点(0为根)',
  node_type    VARCHAR(8)  NOT NULL COMMENT 'AND/OR/LEAF',
  field_key    VARCHAR(64) DEFAULT NULL COMMENT '白名单字段',
  operator     VARCHAR(16) DEFAULT NULL COMMENT 'eq/ne/gt/gte/lt/lte/in/notIn/contains/between/inLastDays',
  value_json   JSON        DEFAULT NULL,
  sort         INT         DEFAULT 0,
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_cond_policy (tenant_id, policy_id, parent_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='策略条件树';

DROP TABLE IF EXISTS cs_policy_run;
CREATE TABLE cs_policy_run (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  policy_id      BIGINT      NOT NULL,
  run_type       VARCHAR(16) NOT NULL COMMENT 'PREVIEW/SCHEDULED/EVENT',
  matched_count  INT         DEFAULT 0,
  created_count  INT         DEFAULT 0,
  skipped_count  INT         DEFAULT 0,
  skip_detail_json JSON      DEFAULT NULL,
  status         VARCHAR(16) DEFAULT 'RUNNING' COMMENT 'RUNNING/SUCCESS/FAILED',
  error_msg      VARCHAR(1000) DEFAULT NULL,
  started_at     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  finished_at    DATETIME(3) DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_run_policy (tenant_id, policy_id, started_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='策略执行记录';

DROP TABLE IF EXISTS cs_assign_rule;
CREATE TABLE cs_assign_rule (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  rule_name       VARCHAR(100) NOT NULL,
  strategy        VARCHAR(24) NOT NULL COMMENT 'ROUND_ROBIN/LEAST_LOAD/SKILL_MATCH/FIXED/AI_FIRST',
  skill_group_id  BIGINT      DEFAULT NULL,
  max_daily_per_seat INT      DEFAULT 80,
  allow_off_hours TINYINT     DEFAULT 0,
  weight_json     JSON        DEFAULT NULL,
  status          CHAR(1)     DEFAULT '0',
  create_by       VARCHAR(64) DEFAULT '',
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by       VARCHAR(64) DEFAULT '',
  update_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag        CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_assign_status (tenant_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='分配规则';

-- ---------------------------------------------------------------------
-- 三、任务域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_followup_task;
CREATE TABLE cs_followup_task (
  id               BIGINT       NOT NULL AUTO_INCREMENT,
  tenant_id        BIGINT       NOT NULL DEFAULT 0,
  task_no          VARCHAR(64)  NOT NULL COMMENT '任务编号',
  policy_id        BIGINT       DEFAULT NULL,
  policy_run_id    BIGINT       DEFAULT NULL,
  customer_id      BIGINT       NOT NULL,
  contact_id       BIGINT       DEFAULT NULL,
  biz_type         VARCHAR(32)  DEFAULT NULL COMMENT 'ORDER/TICKET/CONTRACT/MEMBER',
  biz_id           BIGINT       DEFAULT NULL,
  scene            VARCHAR(32)  NOT NULL,
  channel          VARCHAR(16)  NOT NULL DEFAULT 'CALL',
  executor_type    VARCHAR(8)   DEFAULT 'AI' COMMENT 'AI/HUMAN',
  seat_id          BIGINT       DEFAULT NULL COMMENT '分配坐席',
  priority         TINYINT      DEFAULT 3,
  status           VARCHAR(24)  NOT NULL DEFAULT 'PENDING_ASSIGN',
  plan_at          DATETIME(3)  DEFAULT NULL COMMENT '计划执行时间(UTC)',
  expire_at        DATETIME(3)  DEFAULT NULL COMMENT 'SLA截止',
  attempt_count    INT          DEFAULT 0,
  script_version_id BIGINT      DEFAULT NULL,
  result_code      VARCHAR(32)  DEFAULT NULL,
  intent_level     VARCHAR(8)   DEFAULT NULL,
  satisfaction     INT          DEFAULT NULL,
  cost_amount      DECIMAL(18,4) DEFAULT 0,
  completed_at     DATETIME(3)  DEFAULT NULL,
  idempotent_key   VARCHAR(128) NOT NULL COMMENT '幂等键',
  remark           VARCHAR(500) DEFAULT NULL,
  create_by        VARCHAR(64)  DEFAULT '',
  create_time      DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3),
  update_by        VARCHAR(64)  DEFAULT '',
  update_time      DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag         CHAR(1)      DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_task_no (tenant_id, task_no),
  UNIQUE KEY uk_task_idem (idempotent_key),
  KEY idx_task_seat (tenant_id, seat_id, status, plan_at),
  KEY idx_task_status (tenant_id, status, expire_at),
  KEY idx_task_policy (tenant_id, policy_id, customer_id),
  KEY idx_task_customer (tenant_id, customer_id, create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='回访任务';

DROP TABLE IF EXISTS cs_task_log;
CREATE TABLE cs_task_log (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  task_id     BIGINT      NOT NULL,
  from_status VARCHAR(24) DEFAULT NULL,
  to_status   VARCHAR(24) DEFAULT NULL,
  action      VARCHAR(24) NOT NULL COMMENT 'ASSIGN/CLAIM/DIAL/RETRY/COMPLETE/SKIP/EXPIRE/CANCEL/REASSIGN',
  operator_id BIGINT      DEFAULT NULL,
  reason      VARCHAR(500) DEFAULT NULL,
  trace_id    VARCHAR(64) DEFAULT NULL,
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_tasklog_task (tenant_id, task_id, create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='任务流转日志';

DROP TABLE IF EXISTS cs_sla_config;
CREATE TABLE cs_sla_config (
  id                    BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id             BIGINT      NOT NULL DEFAULT 0,
  scene                 VARCHAR(32) NOT NULL,
  priority              TINYINT     NOT NULL DEFAULT 3,
  first_response_minutes INT        DEFAULT 60,
  complete_minutes      INT         DEFAULT 1440,
  escalate_to_role      VARCHAR(64) DEFAULT 'cs_supervisor',
  notify_channels       JSON        DEFAULT NULL,
  status                CHAR(1)     DEFAULT '0',
  create_time           DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time           DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_sla_scene (tenant_id, scene, priority)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='SLA配置';

-- ---------------------------------------------------------------------
-- 四、话术与流程域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_script_template;
CREATE TABLE cs_script_template (
  id                 BIGINT       NOT NULL AUTO_INCREMENT,
  tenant_id          BIGINT       NOT NULL DEFAULT 0,
  template_code      VARCHAR(64)  NOT NULL,
  template_name      VARCHAR(200) NOT NULL,
  scene              VARCHAR(32)  NOT NULL,
  channel            VARCHAR(16)  DEFAULT 'CALL',
  language           VARCHAR(16)  DEFAULT 'zh-CN',
  category           VARCHAR(64)  DEFAULT NULL,
  current_version_id BIGINT       DEFAULT NULL,
  status             VARCHAR(16)  DEFAULT 'DRAFT',
  description        VARCHAR(500) DEFAULT NULL,
  create_by          VARCHAR(64)  DEFAULT '',
  create_time        DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3),
  update_by          VARCHAR(64)  DEFAULT '',
  update_time        DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag           CHAR(1)      DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_template_code (tenant_id, template_code, language)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='话术模板';

DROP TABLE IF EXISTS cs_script_version;
CREATE TABLE cs_script_version (
  id                BIGINT       NOT NULL AUTO_INCREMENT,
  tenant_id         BIGINT       NOT NULL DEFAULT 0,
  template_id       BIGINT       NOT NULL,
  version_no        INT          NOT NULL COMMENT '版本号(自增)',
  content_json      JSON         NOT NULL COMMENT '分段话术 opening/verify/notice/qa/closing/optout',
  rendered_text     TEXT         DEFAULT NULL COMMENT '渲染预览文本',
  variables_json    JSON         DEFAULT NULL COMMENT '变量契约快照',
  compliance_checked TINYINT     DEFAULT 0,
  compliance_detail JSON        DEFAULT NULL,
  status            VARCHAR(16)  DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/OFFLINE',
  published_by      BIGINT       DEFAULT NULL,
  published_at      DATETIME(3)  DEFAULT NULL,
  changelog         VARCHAR(500) DEFAULT NULL,
  create_by         VARCHAR(64)  DEFAULT '',
  create_time       DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3),
  update_time       DATETIME(3)  DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_script_version (template_id, version_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='话术版本(不可变)';

DROP TABLE IF EXISTS cs_script_variable;
CREATE TABLE cs_script_variable (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  template_id     BIGINT      NOT NULL,
  var_key         VARCHAR(64) NOT NULL COMMENT '如 customer.name',
  var_type        VARCHAR(16) DEFAULT 'string' COMMENT 'string/number/date/url/boolean',
  required        TINYINT     DEFAULT 0,
  default_value   VARCHAR(500) DEFAULT NULL,
  fallback_policy VARCHAR(16) DEFAULT 'DEFAULT' COMMENT 'DEFAULT/SKIP/ABORT',
  description     VARCHAR(200) DEFAULT NULL,
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_var_key (template_id, var_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='话术变量契约';

DROP TABLE IF EXISTS cs_flow;
CREATE TABLE cs_flow (
  id                BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id         BIGINT      NOT NULL DEFAULT 0,
  flow_code         VARCHAR(64) NOT NULL,
  flow_name         VARCHAR(200) NOT NULL,
  script_version_id BIGINT      NOT NULL,
  graph_json        JSON        DEFAULT NULL COMMENT '画布快照',
  version           INT         DEFAULT 1,
  status            VARCHAR(16) DEFAULT 'DRAFT',
  create_by         VARCHAR(64) DEFAULT '',
  create_time       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by         VARCHAR(64) DEFAULT '',
  update_time       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag          CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_flow_code (tenant_id, flow_code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='回访流程';

DROP TABLE IF EXISTS cs_flow_node;
CREATE TABLE cs_flow_node (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  flow_id     BIGINT      NOT NULL,
  node_key    VARCHAR(64) NOT NULL,
  node_type   VARCHAR(16) NOT NULL COMMENT 'SAY/ASK/BRANCH/TOOL/HANDOFF/END',
  node_name   VARCHAR(100) DEFAULT NULL,
  config_json JSON        DEFAULT NULL,
  pos_x       INT         DEFAULT 0,
  pos_y       INT         DEFAULT 0,
  sort        INT         DEFAULT 0,
  PRIMARY KEY (id),
  UNIQUE KEY uk_node_key (flow_id, node_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='流程节点';

DROP TABLE IF EXISTS cs_flow_edge;
CREATE TABLE cs_flow_edge (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  flow_id        BIGINT      NOT NULL,
  from_node_key  VARCHAR(64) NOT NULL,
  to_node_key    VARCHAR(64) NOT NULL,
  cond_json      JSON        DEFAULT NULL,
  label          VARCHAR(100) DEFAULT NULL,
  sort           INT         DEFAULT 0,
  PRIMARY KEY (id),
  KEY idx_edge_flow (flow_id, from_node_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='流程连线';

-- ---------------------------------------------------------------------
-- 五、通话域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_call_campaign;
CREATE TABLE cs_call_campaign (
  id                BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id         BIGINT      NOT NULL DEFAULT 0,
  campaign_name     VARCHAR(200) NOT NULL,
  policy_id         BIGINT      DEFAULT NULL,
  channel_provider  VARCHAR(32) DEFAULT 'ALIYUN' COMMENT 'ALIYUN/TENCENT/TWILIO/RETELL/VONAGE',
  concurrency_limit INT         DEFAULT 20,
  calls_per_minute  INT         DEFAULT 10,
  time_window_json  JSON        DEFAULT NULL,
  daily_budget      DECIMAL(18,4) DEFAULT NULL,
  status            VARCHAR(16) DEFAULT 'DRAFT' COMMENT 'DRAFT/RUNNING/PAUSED/FINISHED',
  started_at        DATETIME(3) DEFAULT NULL,
  finished_at       DATETIME(3) DEFAULT NULL,
  create_by         VARCHAR(64) DEFAULT '',
  create_time       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by         VARCHAR(64) DEFAULT '',
  update_time       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag          CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_campaign_status (tenant_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='外呼活动';

DROP TABLE IF EXISTS cs_call_attempt;
CREATE TABLE cs_call_attempt (
  id               BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id        BIGINT      NOT NULL DEFAULT 0,
  task_id          BIGINT      NOT NULL,
  campaign_id      BIGINT      DEFAULT NULL,
  attempt_no       INT         NOT NULL DEFAULT 1,
  provider         VARCHAR(32) DEFAULT NULL,
  provider_call_id VARCHAR(128) DEFAULT NULL,
  from_number      VARCHAR(64) DEFAULT NULL,
  to_number_masked VARCHAR(64) DEFAULT NULL,
  dial_at          DATETIME(3) DEFAULT NULL,
  ring_at          DATETIME(3) DEFAULT NULL,
  answer_at        DATETIME(3) DEFAULT NULL,
  end_at           DATETIME(3) DEFAULT NULL,
  duration_sec     INT         DEFAULT 0,
  bill_sec         INT         DEFAULT 0,
  status           VARCHAR(24) DEFAULT 'INITIATED' COMMENT 'INITIATED/RINGING/ANSWERED/NO_ANSWER/BUSY/FAILED/UNKNOWN/COMPLETED',
  failure_code     VARCHAR(64) DEFAULT NULL,
  cost_amount      DECIMAL(18,4) DEFAULT 0,
  idempotent_key   VARCHAR(128) NOT NULL,
  create_time      DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time      DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_attempt_idem (idempotent_key),
  UNIQUE KEY uk_provider_call (provider, provider_call_id),
  KEY idx_attempt_task (tenant_id, task_id, attempt_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='呼叫尝试';

DROP TABLE IF EXISTS cs_call_session;
CREATE TABLE cs_call_session (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  attempt_id     BIGINT      NOT NULL,
  task_id        BIGINT      NOT NULL,
  direction      VARCHAR(16) DEFAULT 'OUTBOUND',
  ai_mode        VARCHAR(16) DEFAULT 'FULL' COMMENT 'FULL/ASSIST/HUMAN',
  agent_type     VARCHAR(16) DEFAULT 'AI' COMMENT 'AI/HUMAN',
  seat_id        BIGINT      DEFAULT NULL,
  handoff_at     DATETIME(3) DEFAULT NULL,
  handoff_reason VARCHAR(32) DEFAULT NULL,
  language       VARCHAR(16) DEFAULT 'zh-CN',
  voice_id       VARCHAR(64) DEFAULT NULL,
  model_code     VARCHAR(64) DEFAULT NULL,
  state          VARCHAR(16) DEFAULT 'CONNECTING' COMMENT 'CONNECTING/DIALOG/HANDOFF/ENDED',
  end_reason     VARCHAR(64) DEFAULT NULL,
  start_at       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  end_at         DATETIME(3) DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_session_task (tenant_id, task_id),
  KEY idx_session_attempt (attempt_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通话会话';

DROP TABLE IF EXISTS cs_call_turn;
CREATE TABLE cs_call_turn (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  session_id      BIGINT      NOT NULL,
  seq             INT         NOT NULL COMMENT '轮次序号',
  speaker         VARCHAR(16) NOT NULL COMMENT 'AI/CUSTOMER/AGENT',
  text            TEXT        DEFAULT NULL,
  audio_url       VARCHAR(500) DEFAULT NULL,
  start_ms        INT         DEFAULT 0,
  end_ms          INT         DEFAULT 0,
  asr_confidence  DECIMAL(5,4) DEFAULT NULL,
  intent          VARCHAR(64) DEFAULT NULL,
  sentiment       VARCHAR(16) DEFAULT NULL,
  is_interrupted  TINYINT     DEFAULT 0,
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_turn_seq (session_id, seq),
  KEY idx_turn_session (session_id, start_ms)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通话轮次/转写';

DROP TABLE IF EXISTS cs_call_result;
CREATE TABLE cs_call_result (
  id               BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id        BIGINT      NOT NULL DEFAULT 0,
  session_id       BIGINT      NOT NULL,
  task_id          BIGINT      NOT NULL,
  contact_result   VARCHAR(32) DEFAULT NULL COMMENT 'CONNECTED/NO_ANSWER/BUSY/INVALID/REJECTED/VOICEMAIL',
  intent_level     VARCHAR(8)  DEFAULT NULL COMMENT 'A/B/C/D',
  sentiment        VARCHAR(16) DEFAULT NULL,
  resolved         TINYINT     DEFAULT 0,
  csat_score       INT         DEFAULT NULL,
  nps_score        INT         DEFAULT NULL,
  commitments_json JSON        DEFAULT NULL,
  objections_json  JSON        DEFAULT NULL,
  next_action      VARCHAR(32) DEFAULT NULL COMMENT 'NONE/CALLBACK/TICKET/RENEWAL/UPSELL/OPT_OUT',
  callback_at      DATETIME(3) DEFAULT NULL,
  extracted_json   JSON        DEFAULT NULL,
  schema_version   VARCHAR(16) DEFAULT '1.0',
  extract_status   VARCHAR(16) DEFAULT 'PENDING' COMMENT 'PENDING/OK/FALLBACK/MANUAL_REQUIRED',
  confidence       DECIMAL(5,4) DEFAULT NULL,
  create_time      DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time      DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_result_session (session_id),
  KEY idx_result_task (tenant_id, task_id),
  KEY idx_result_intent (tenant_id, intent_level, create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通话结构化结果';

DROP TABLE IF EXISTS cs_call_summary;
CREATE TABLE cs_call_summary (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  session_id   BIGINT      NOT NULL,
  summary      VARCHAR(1000) DEFAULT NULL,
  bullets_json JSON        DEFAULT NULL,
  todos_json   JSON        DEFAULT NULL,
  generated_by VARCHAR(8)  DEFAULT 'AI',
  adopted      TINYINT     DEFAULT 0 COMMENT '坐席是否采纳',
  edited       TINYINT     DEFAULT 0,
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_summary_session (session_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通话小结';

DROP TABLE IF EXISTS cs_call_recording;
CREATE TABLE cs_call_recording (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  session_id     BIGINT      NOT NULL,
  bucket         VARCHAR(64) DEFAULT NULL,
  object_key     VARCHAR(500) NOT NULL,
  format         VARCHAR(16) DEFAULT 'mp3',
  duration_sec   INT         DEFAULT 0,
  size_bytes     BIGINT      DEFAULT 0,
  sha256         CHAR(64)    DEFAULT NULL,
  encrypted      TINYINT     DEFAULT 1,
  access_level   VARCHAR(16) DEFAULT 'RESTRICTED',
  retention_until DATETIME(3) DEFAULT NULL,
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_recording_session (session_id),
  KEY idx_recording_retention (retention_until)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='通话录音';

-- ---------------------------------------------------------------------
-- 六、AI 域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_ai_provider;
CREATE TABLE cs_ai_provider (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  provider_name  VARCHAR(100) NOT NULL,
  provider_type  VARCHAR(24) NOT NULL COMMENT 'OPENAI_COMPAT/ASR/TTS/VOICE',
  base_url       VARCHAR(300) DEFAULT NULL,
  secret_cipher  VARCHAR(1000) DEFAULT NULL COMMENT '加密后的密钥',
  extra_config   JSON        DEFAULT NULL,
  health_status  VARCHAR(16) DEFAULT 'UNKNOWN',
  last_probe_at  DATETIME(3) DEFAULT NULL,
  status         CHAR(1)     DEFAULT '0',
  create_by      VARCHAR(64) DEFAULT '',
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by      VARCHAR(64) DEFAULT '',
  update_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag       CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_provider_type (tenant_id, provider_type, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI/通道供应商';

DROP TABLE IF EXISTS cs_ai_model;
CREATE TABLE cs_ai_model (
  id                  BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id           BIGINT      NOT NULL DEFAULT 0,
  provider_id         BIGINT      NOT NULL,
  model_code          VARCHAR(100) NOT NULL,
  use_case            VARCHAR(24) NOT NULL COMMENT 'CHAT/SUMMARY/EXTRACT/QA/EMBED/TTS/ASR',
  context_window      INT         DEFAULT NULL,
  input_price_per_1k  DECIMAL(18,6) DEFAULT 0,
  output_price_per_1k DECIMAL(18,6) DEFAULT 0,
  enabled             TINYINT     DEFAULT 1,
  priority            INT         DEFAULT 100,
  create_time         DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time         DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_model_usecase (tenant_id, provider_id, model_code, use_case),
  KEY idx_model_pick (tenant_id, use_case, enabled, priority)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='模型配置';

DROP TABLE IF EXISTS cs_ai_prompt_version;
CREATE TABLE cs_ai_prompt_version (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  prompt_code    VARCHAR(64) NOT NULL COMMENT '如 followup.chat/qa.evaluate',
  version        VARCHAR(16) NOT NULL,
  content_hash   CHAR(64)    NOT NULL,
  content        MEDIUMTEXT  NOT NULL,
  variables_json JSON        DEFAULT NULL,
  status         VARCHAR(16) DEFAULT 'DRAFT',
  create_by      VARCHAR(64) DEFAULT '',
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_prompt_ver (prompt_code, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Prompt版本';

DROP TABLE IF EXISTS cs_ai_run;
CREATE TABLE cs_ai_run (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  run_no         VARCHAR(64) NOT NULL,
  use_case       VARCHAR(24) NOT NULL,
  session_id     BIGINT      DEFAULT NULL,
  task_id        BIGINT      DEFAULT NULL,
  prompt_code    VARCHAR(64) DEFAULT NULL,
  prompt_version VARCHAR(16) DEFAULT NULL,
  model_code     VARCHAR(100) DEFAULT NULL,
  input_tokens   INT         DEFAULT 0,
  output_tokens  INT         DEFAULT 0,
  latency_ms     INT         DEFAULT 0,
  status         VARCHAR(16) DEFAULT 'OK' COMMENT 'OK/ERROR/TIMEOUT',
  error_code     VARCHAR(64) DEFAULT NULL,
  cost_amount    DECIMAL(18,6) DEFAULT 0,
  trace_id       VARCHAR(64) DEFAULT NULL,
  request_hash   CHAR(64)    DEFAULT NULL,
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_run_no (run_no),
  KEY idx_run_session (tenant_id, session_id),
  KEY idx_run_usecase (tenant_id, use_case, create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI调用审计(不含原始Prompt)';

DROP TABLE IF EXISTS cs_ai_tool_call;
CREATE TABLE cs_ai_tool_call (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  run_id          BIGINT      NOT NULL,
  tool_name       VARCHAR(64) NOT NULL,
  arguments_json  JSON        DEFAULT NULL,
  decision        VARCHAR(16) DEFAULT 'ALLOW' COMMENT 'ALLOW/DENY/NEED_APPROVAL',
  decision_reason VARCHAR(300) DEFAULT NULL,
  result_json     JSON        DEFAULT NULL,
  error_code      VARCHAR(64) DEFAULT NULL,
  latency_ms      INT         DEFAULT 0,
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_tool_run (run_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工具调用审计';

DROP TABLE IF EXISTS cs_ai_usage;
CREATE TABLE cs_ai_usage (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  stat_date      DATE        NOT NULL,
  use_case       VARCHAR(24) NOT NULL,
  model_code     VARCHAR(100) DEFAULT NULL,
  requests       BIGINT      DEFAULT 0,
  input_tokens   BIGINT      DEFAULT 0,
  output_tokens  BIGINT      DEFAULT 0,
  call_minutes   BIGINT      DEFAULT 0,
  cost_amount    DECIMAL(18,4) DEFAULT 0,
  update_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_usage_day (tenant_id, stat_date, use_case, model_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI用量日聚合';

DROP TABLE IF EXISTS cs_ai_budget;
CREATE TABLE cs_ai_budget (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  scope_type      VARCHAR(16) NOT NULL COMMENT 'TENANT/CAMPAIGN/SEAT',
  scope_id        BIGINT      DEFAULT 0,
  budget_period   VARCHAR(8)  NOT NULL DEFAULT 'MONTH' COMMENT 'MONTH/DAY',
  amount_limit    DECIMAL(18,4) NOT NULL,
  amount_used     DECIMAL(18,4) DEFAULT 0,
  alert_threshold DECIMAL(5,2) DEFAULT 0.90,
  status          CHAR(1)     DEFAULT '0',
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_budget_scope (tenant_id, scope_type, scope_id, period)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='预算与熔断';

-- ---------------------------------------------------------------------
-- 七、质检域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_qa_scorecard;
CREATE TABLE cs_qa_scorecard (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  scorecard_name VARCHAR(200) NOT NULL,
  scene        VARCHAR(32) DEFAULT NULL,
  version      INT         DEFAULT 1,
  total_score  INT         DEFAULT 100,
  pass_score   INT         DEFAULT 80,
  status       VARCHAR(16) DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/OFFLINE',
  effective_at DATETIME(3) DEFAULT NULL,
  create_by    VARCHAR(64) DEFAULT '',
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by    VARCHAR(64) DEFAULT '',
  update_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag     CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_scorecard_scene (tenant_id, scene, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质检评分卡';

DROP TABLE IF EXISTS cs_qa_item_def;
CREATE TABLE cs_qa_item_def (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  scorecard_id BIGINT      NOT NULL,
  item_code    VARCHAR(64) NOT NULL,
  dimension    VARCHAR(64) NOT NULL COMMENT '服务态度/流程规范/信息准确/结果达成',
  item_name    VARCHAR(200) NOT NULL,
  weight       DECIMAL(6,2) DEFAULT 0 COMMENT '维度权重',
  max_deduct   DECIMAL(6,2) DEFAULT 0 COMMENT '最大扣分',
  is_redline   TINYINT     DEFAULT 0,
  rule_type    VARCHAR(16) DEFAULT 'LLM' COMMENT 'KEYWORD/LLM/RULE',
  rule_json    JSON        DEFAULT NULL,
  suggestion   VARCHAR(500) DEFAULT NULL,
  sort         INT         DEFAULT 0,
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_item_code (scorecard_id, item_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质检评分项定义';

DROP TABLE IF EXISTS cs_qa_result;
CREATE TABLE cs_qa_result (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  session_id    BIGINT      NOT NULL,
  task_id       BIGINT      DEFAULT NULL,
  seat_id       BIGINT      DEFAULT NULL,
  scorecard_id  BIGINT      NOT NULL,
  score         DECIMAL(6,2) DEFAULT NULL,
  level         VARCHAR(16) DEFAULT NULL COMMENT 'EXCELLENT/PASS/RISK/FAIL',
  redline_hit   TINYINT     DEFAULT 0,
  summary       VARCHAR(1000) DEFAULT NULL,
  evaluated_by  VARCHAR(8)  DEFAULT 'AI',
  evaluated_at  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  status        VARCHAR(16) DEFAULT 'AUTO' COMMENT 'AUTO/REVIEWED/APPEALED/FINAL',
  PRIMARY KEY (id),
  UNIQUE KEY uk_qa_session (session_id),
  KEY idx_qa_list (tenant_id, evaluated_at),
  KEY idx_qa_redline (tenant_id, redline_hit)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质检结果';

DROP TABLE IF EXISTS cs_qa_item_result;
CREATE TABLE cs_qa_item_result (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  qa_result_id   BIGINT      NOT NULL,
  item_def_id    BIGINT      NOT NULL,
  hit            TINYINT     DEFAULT 0,
  deduct_score   DECIMAL(6,2) DEFAULT 0,
  evidence_text  VARCHAR(500) DEFAULT NULL,
  start_ms       INT         DEFAULT NULL,
  end_ms         INT         DEFAULT NULL,
  suggestion     VARCHAR(500) DEFAULT NULL,
  confidence     DECIMAL(5,4) DEFAULT NULL,
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_qaitem_result (qa_result_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质检扣分项(带证据)';

DROP TABLE IF EXISTS cs_qa_review;
CREATE TABLE cs_qa_review (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  qa_result_id BIGINT      NOT NULL,
  reviewer_id  BIGINT      NOT NULL,
  review_result VARCHAR(16) NOT NULL COMMENT 'AGREE/ADJUST/REJECT',
  adjust_score DECIMAL(6,2) DEFAULT NULL,
  comment      VARCHAR(1000) DEFAULT NULL,
  reviewed_at  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_review_result (qa_result_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质检人工复核';

DROP TABLE IF EXISTS cs_qa_appeal;
CREATE TABLE cs_qa_appeal (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  qa_result_id BIGINT      NOT NULL,
  appellant_id BIGINT      NOT NULL,
  reason       VARCHAR(1000) NOT NULL,
  evidence_json JSON       DEFAULT NULL,
  status       VARCHAR(16) DEFAULT 'PENDING' COMMENT 'PENDING/ACCEPTED/REJECTED',
  arbiter_id   BIGINT      DEFAULT NULL,
  arbitrated_at DATETIME(3) DEFAULT NULL,
  arbiter_comment VARCHAR(1000) DEFAULT NULL,
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_appeal_status (tenant_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='质检申诉';

-- ---------------------------------------------------------------------
-- 八、合规域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_consent;
CREATE TABLE cs_consent (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  customer_id  BIGINT      NOT NULL,
  contact_id   BIGINT      DEFAULT NULL,
  channel      VARCHAR(16) NOT NULL DEFAULT 'CALL',
  consent_type VARCHAR(16) NOT NULL DEFAULT 'SERVICE' COMMENT 'SERVICE/MARKETING',
  status       VARCHAR(16) NOT NULL DEFAULT 'GRANTED',
  source       VARCHAR(32) DEFAULT NULL COMMENT 'WEB/CONTRACT/CALL/SMS/IMPORT',
  evidence_url VARCHAR(500) DEFAULT NULL,
  granted_at   DATETIME(3) DEFAULT NULL,
  revoked_at   DATETIME(3) DEFAULT NULL,
  expire_at    DATETIME(3) DEFAULT NULL,
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_consent_customer (tenant_id, customer_id, channel, consent_type),
  KEY idx_consent_status (tenant_id, status, expire_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='同意记录';

DROP TABLE IF EXISTS cs_dnc;
CREATE TABLE cs_dnc (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  scope        VARCHAR(16) NOT NULL DEFAULT 'TENANT' COMMENT 'GLOBAL/TENANT/CUSTOMER',
  phone_hash   CHAR(64)    NOT NULL,
  channel      VARCHAR(16) NOT NULL DEFAULT 'ALL',
  reason       VARCHAR(200) DEFAULT NULL,
  source       VARCHAR(32) DEFAULT NULL COMMENT 'CUSTOMER_REQUEST/COMPLAINT/IMPORT/SYSTEM',
  effective_at DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  operator_id  BIGINT      DEFAULT NULL,
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_dnc_phone (tenant_id, phone_hash, channel),
  KEY idx_dnc_scope (tenant_id, scope)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='免打扰/抑制名单';

DROP TABLE IF EXISTS cs_call_policy;
CREATE TABLE cs_call_policy (
  id                      BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id               BIGINT      NOT NULL DEFAULT 0,
  region                  VARCHAR(32) NOT NULL COMMENT 'CN/US/EU/US-TX...',
  channel                 VARCHAR(16) NOT NULL DEFAULT 'CALL',
  window_start            VARCHAR(8)  DEFAULT '09:00',
  window_end              VARCHAR(8)  DEFAULT '20:00',
  timezone_mode           VARCHAR(16) DEFAULT 'RECIPIENT' COMMENT 'RECIPIENT/SERVER',
  max_per_day             INT         DEFAULT 3,
  max_per_week            INT         DEFAULT 5,
  min_interval_hours      INT         DEFAULT 24,
  require_marketing_consent TINYINT   DEFAULT 1,
  recording_disclosure    TINYINT     DEFAULT 1,
  ai_disclosure           TINYINT     DEFAULT 1,
  effective_from          DATE        DEFAULT NULL,
  status                  CHAR(1)     DEFAULT '0',
  create_time             DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time             DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_call_policy_region (tenant_id, region, channel)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='地区呼叫策略(合规窗口)';

DROP TABLE IF EXISTS cs_compliance_log;
CREATE TABLE cs_compliance_log (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  task_id     BIGINT      DEFAULT NULL,
  attempt_id  BIGINT      DEFAULT NULL,
  check_type  VARCHAR(32) NOT NULL COMMENT 'CONSENT/DNC/QUIET_HOURS/FREQUENCY/NUMBER_HEALTH',
  result      VARCHAR(8)  NOT NULL COMMENT 'ALLOW/DENY',
  reason_code VARCHAR(64) DEFAULT NULL,
  detail_json JSON        DEFAULT NULL,
  checked_at  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_compliance_task (tenant_id, task_id),
  KEY idx_compliance_reason (tenant_id, reason_code, checked_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='合规校验留痕';

DROP TABLE IF EXISTS cs_audit_log;
CREATE TABLE cs_audit_log (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  action      VARCHAR(64) NOT NULL,
  biz_type    VARCHAR(32) DEFAULT NULL,
  biz_id      BIGINT      DEFAULT NULL,
  operator_id BIGINT      DEFAULT NULL,
  ip          VARCHAR(64) DEFAULT NULL,
  before_json JSON        DEFAULT NULL,
  after_json  JSON        DEFAULT NULL,
  trace_id    VARCHAR(64) DEFAULT NULL,
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_audit_time (tenant_id, create_time),
  KEY idx_audit_biz (tenant_id, biz_type, biz_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='业务审计日志';

-- ---------------------------------------------------------------------
-- 九、体验域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_survey;
CREATE TABLE cs_survey (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  survey_name VARCHAR(200) NOT NULL,
  survey_type VARCHAR(16) NOT NULL DEFAULT 'CSAT' COMMENT 'NPS/CSAT/CES/CUSTOM',
  scale_min   INT         DEFAULT 1,
  scale_max   INT         DEFAULT 5,
  version     INT         DEFAULT 1,
  status      VARCHAR(16) DEFAULT 'DRAFT',
  create_by   VARCHAR(64) DEFAULT '',
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by   VARCHAR(64) DEFAULT '',
  update_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag    CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_survey_status (tenant_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问卷';

DROP TABLE IF EXISTS cs_survey_question;
CREATE TABLE cs_survey_question (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  survey_id     BIGINT      NOT NULL,
  seq           INT         NOT NULL DEFAULT 1,
  question_type VARCHAR(16) NOT NULL COMMENT 'RATING/SINGLE/MULTI/TEXT',
  title         VARCHAR(500) NOT NULL,
  options_json  JSON        DEFAULT NULL,
  required      TINYINT     DEFAULT 1,
  logic_json    JSON        DEFAULT NULL,
  create_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_question_survey (survey_id, seq)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问卷题目';

DROP TABLE IF EXISTS cs_survey_invite;
CREATE TABLE cs_survey_invite (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  survey_id   BIGINT      NOT NULL,
  customer_id BIGINT      NOT NULL,
  task_id     BIGINT      DEFAULT NULL,
  channel     VARCHAR(16) DEFAULT 'SMS',
  token       VARCHAR(128) NOT NULL COMMENT 'H5一次性令牌',
  sent_at     DATETIME(3) DEFAULT NULL,
  expire_at   DATETIME(3) DEFAULT NULL,
  status      VARCHAR(16) DEFAULT 'SENT' COMMENT 'SENT/OPENED/SUBMITTED/EXPIRED',
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_invite_token (token),
  KEY idx_invite_customer (tenant_id, customer_id, survey_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问卷投放';

DROP TABLE IF EXISTS cs_survey_response;
CREATE TABLE cs_survey_response (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  invite_id    BIGINT      NOT NULL,
  survey_id    BIGINT      NOT NULL,
  customer_id  BIGINT      NOT NULL,
  score        INT         DEFAULT NULL,
  category     VARCHAR(16) DEFAULT NULL COMMENT 'PROMOTER/PASSIVE/DETRACTOR',
  source       VARCHAR(16) DEFAULT 'H5',
  ip           VARCHAR(64) DEFAULT NULL,
  submitted_at DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_response_invite (invite_id),
  KEY idx_response_survey (tenant_id, survey_id, submitted_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问卷答卷';

DROP TABLE IF EXISTS cs_survey_answer;
CREATE TABLE cs_survey_answer (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  response_id BIGINT      NOT NULL,
  question_id BIGINT      NOT NULL,
  answer_text VARCHAR(2000) DEFAULT NULL,
  answer_json JSON        DEFAULT NULL,
  score       INT         DEFAULT NULL,
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_answer_response (response_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='问卷答案';

-- ---------------------------------------------------------------------
-- 十、工单域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_ticket;
CREATE TABLE cs_ticket (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  ticket_no       VARCHAR(64) NOT NULL,
  customer_id     BIGINT      NOT NULL,
  source_type     VARCHAR(24) DEFAULT 'FOLLOWUP' COMMENT 'FOLLOWUP/SURVEY/CALL/MANUAL',
  source_id       BIGINT      DEFAULT NULL,
  category        VARCHAR(64) DEFAULT NULL,
  priority        TINYINT     DEFAULT 3,
  title           VARCHAR(300) NOT NULL,
  content         TEXT        DEFAULT NULL,
  assignee_id     BIGINT      DEFAULT NULL,
  status          VARCHAR(24) DEFAULT 'NEW' COMMENT 'NEW/ACCEPTED/PROCESSING/PENDING_CONFIRM/CLOSED/REOPENED',
  sla_due_at      DATETIME(3) DEFAULT NULL,
  closed_at       DATETIME(3) DEFAULT NULL,
  revisit_task_id BIGINT      DEFAULT NULL,
  root_cause      VARCHAR(500) DEFAULT NULL,
  solution        VARCHAR(1000) DEFAULT NULL,
  create_by       VARCHAR(64) DEFAULT '',
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by       VARCHAR(64) DEFAULT '',
  update_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag        CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_ticket_no (tenant_id, ticket_no),
  KEY idx_ticket_status (tenant_id, status, sla_due_at),
  KEY idx_ticket_customer (tenant_id, customer_id),
  KEY idx_ticket_source (tenant_id, source_type, source_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='回访工单';

DROP TABLE IF EXISTS cs_ticket_context;
CREATE TABLE cs_ticket_context (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  ticket_id     BIGINT      NOT NULL,
  snapshot_json JSON        NOT NULL COMMENT '客户/订单/通话摘要/录音/问卷快照',
  create_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_context_ticket (ticket_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单上下文快照';

DROP TABLE IF EXISTS cs_ticket_log;
CREATE TABLE cs_ticket_log (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  ticket_id   BIGINT      NOT NULL,
  action      VARCHAR(32) NOT NULL,
  from_status VARCHAR(24) DEFAULT NULL,
  to_status   VARCHAR(24) DEFAULT NULL,
  operator_id BIGINT      DEFAULT NULL,
  content     VARCHAR(1000) DEFAULT NULL,
  attachment_json JSON    DEFAULT NULL,
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_ticketlog_ticket (tenant_id, ticket_id, create_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='工单流转日志';

-- ---------------------------------------------------------------------
-- 十一、组织域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_skill_group;
CREATE TABLE cs_skill_group (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  group_name   VARCHAR(100) NOT NULL,
  scene_scope  JSON        DEFAULT NULL COMMENT '可处理场景',
  strategy     VARCHAR(24) DEFAULT 'SKILL_MATCH',
  status       CHAR(1)     DEFAULT '0',
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='技能组';

DROP TABLE IF EXISTS cs_seat;
CREATE TABLE cs_seat (
  id                BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id         BIGINT      NOT NULL DEFAULT 0,
  user_id           BIGINT      NOT NULL COMMENT 'system 用户ID',
  seat_no           VARCHAR(32) NOT NULL,
  seat_name         VARCHAR(64) DEFAULT NULL,
  skill_group_id    BIGINT      DEFAULT NULL,
  max_concurrent    INT         DEFAULT 1,
  daily_task_limit  INT         DEFAULT 80,
  status            VARCHAR(16) DEFAULT 'OFFLINE' COMMENT 'ONLINE/BUSY/OFFLINE',
  sip_extension     VARCHAR(32) DEFAULT NULL,
  ai_backup         TINYINT     DEFAULT 1 COMMENT '离线时是否AI代接',
  create_by         VARCHAR(64) DEFAULT '',
  create_time       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by         VARCHAR(64) DEFAULT '',
  update_time       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag          CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  UNIQUE KEY uk_seat_user (tenant_id, user_id),
  UNIQUE KEY uk_seat_no (tenant_id, seat_no),
  KEY idx_seat_group (tenant_id, skill_group_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='坐席';

DROP TABLE IF EXISTS cs_seat_skill;
CREATE TABLE cs_seat_skill (
  id         BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id  BIGINT      NOT NULL DEFAULT 0,
  seat_id    BIGINT      NOT NULL,
  skill_code VARCHAR(64) NOT NULL,
  level      INT         DEFAULT 1,
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_seat_skill (seat_id, skill_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='坐席技能';

DROP TABLE IF EXISTS cs_shift;
CREATE TABLE cs_shift (
  id         BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id  BIGINT      NOT NULL DEFAULT 0,
  seat_id    BIGINT      NOT NULL,
  weekday    TINYINT     NOT NULL COMMENT '1-7',
  start_time VARCHAR(8)  DEFAULT '09:00',
  end_time   VARCHAR(8)  DEFAULT '18:00',
  timezone   VARCHAR(64) DEFAULT 'Asia/Shanghai',
  PRIMARY KEY (id),
  KEY idx_shift_seat (tenant_id, seat_id, weekday)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='坐席排班';

-- ---------------------------------------------------------------------
-- 十二、知识域
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_kb_article;
CREATE TABLE cs_kb_article (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  category     VARCHAR(64) DEFAULT NULL,
  title        VARCHAR(300) NOT NULL,
  content      MEDIUMTEXT  DEFAULT NULL,
  keywords     VARCHAR(500) DEFAULT NULL,
  version      INT         DEFAULT 1,
  status       VARCHAR(16) DEFAULT 'DRAFT' COMMENT 'DRAFT/PUBLISHED/OFFLINE',
  effective_at DATETIME(3) DEFAULT NULL,
  expire_at    DATETIME(3) DEFAULT NULL,
  create_by    VARCHAR(64) DEFAULT '',
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by    VARCHAR(64) DEFAULT '',
  update_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag     CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id),
  KEY idx_kb_status (tenant_id, status, category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识文章';

DROP TABLE IF EXISTS cs_kb_chunk;
CREATE TABLE cs_kb_chunk (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  article_id  BIGINT      NOT NULL,
  seq         INT         NOT NULL DEFAULT 1,
  content     TEXT        NOT NULL,
  token_count INT         DEFAULT 0,
  embedding_id VARCHAR(128) DEFAULT NULL COMMENT '向量库主键',
  vector_status VARCHAR(16) DEFAULT 'PENDING' COMMENT 'PENDING/READY/FAILED',
  create_time DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_chunk_article (article_id, seq),
  KEY idx_chunk_vector (vector_status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识切片';

-- ---------------------------------------------------------------------
-- 十三、集成与开放
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_channel_message;
CREATE TABLE cs_channel_message (
  id              BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id       BIGINT      NOT NULL DEFAULT 0,
  task_id         BIGINT      DEFAULT NULL,
  customer_id     BIGINT      DEFAULT NULL,
  channel         VARCHAR(16) NOT NULL COMMENT 'SMS/EMAIL/WECHAT/WHATSAPP/INAPP',
  template_code   VARCHAR(64) DEFAULT NULL,
  content         TEXT        DEFAULT NULL,
  provider_msg_id VARCHAR(128) DEFAULT NULL,
  status          VARCHAR(16) DEFAULT 'PENDING' COMMENT 'PENDING/SENT/DELIVERED/FAILED/REPLIED',
  failure_reason  VARCHAR(300) DEFAULT NULL,
  sent_at         DATETIME(3) DEFAULT NULL,
  cost_amount     DECIMAL(18,4) DEFAULT 0,
  idempotent_key  VARCHAR(128) DEFAULT NULL,
  create_time     DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  KEY idx_msg_task (tenant_id, task_id),
  KEY idx_msg_status (tenant_id, status, sent_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='多渠道消息';

DROP TABLE IF EXISTS cs_webhook;
CREATE TABLE cs_webhook (
  id           BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id    BIGINT      NOT NULL DEFAULT 0,
  hook_name    VARCHAR(100) NOT NULL,
  url          VARCHAR(500) NOT NULL,
  events_json  JSON        NOT NULL,
  secret_cipher VARCHAR(1000) DEFAULT NULL,
  status       CHAR(1)     DEFAULT '0',
  create_by    VARCHAR(64) DEFAULT '',
  create_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_by    VARCHAR(64) DEFAULT '',
  update_time  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  del_flag     CHAR(1)     DEFAULT '0',
  PRIMARY KEY (id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Webhook订阅';

DROP TABLE IF EXISTS cs_webhook_delivery;
CREATE TABLE cs_webhook_delivery (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  webhook_id    BIGINT      NOT NULL,
  event_id      VARCHAR(64) NOT NULL,
  event_type    VARCHAR(64) NOT NULL,
  payload_json  JSON        NOT NULL,
  status        VARCHAR(16) DEFAULT 'PENDING' COMMENT 'PENDING/SUCCESS/FAILED/DEAD',
  attempt       INT         DEFAULT 0,
  response_code INT         DEFAULT NULL,
  response_body VARCHAR(1000) DEFAULT NULL,
  next_retry_at DATETIME(3) DEFAULT NULL,
  delivered_at  DATETIME(3) DEFAULT NULL,
  create_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_delivery (webhook_id, event_id),
  KEY idx_delivery_retry (status, next_retry_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='Webhook投递';

DROP TABLE IF EXISTS cs_sync_log;
CREATE TABLE cs_sync_log (
  id          BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id   BIGINT      NOT NULL DEFAULT 0,
  direction   VARCHAR(16) DEFAULT 'IN' COMMENT 'IN/OUT',
  ext_system  VARCHAR(64) NOT NULL,
  biz_type    VARCHAR(32) DEFAULT NULL,
  total       INT         DEFAULT 0,
  success     INT         DEFAULT 0,
  failed      INT         DEFAULT 0,
  error_json  JSON        DEFAULT NULL,
  status      VARCHAR(16) DEFAULT 'RUNNING',
  started_at  DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  finished_at DATETIME(3) DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_sync_time (tenant_id, started_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='外部同步日志';

DROP TABLE IF EXISTS cs_import_job;
CREATE TABLE cs_import_job (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  import_type    VARCHAR(32) NOT NULL COMMENT 'CUSTOMER/TASK/DNC',
  file_key       VARCHAR(500) DEFAULT NULL,
  total_rows     INT         DEFAULT 0,
  success_rows   INT         DEFAULT 0,
  failed_rows    INT         DEFAULT 0,
  error_file_key VARCHAR(500) DEFAULT NULL,
  status         VARCHAR(16) DEFAULT 'PENDING' COMMENT 'PENDING/RUNNING/SUCCESS/FAILED',
  error_msg      VARCHAR(1000) DEFAULT NULL,
  create_by      VARCHAR(64) DEFAULT '',
  create_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  finished_at    DATETIME(3) DEFAULT NULL,
  PRIMARY KEY (id),
  KEY idx_import_status (tenant_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='导入任务';

DROP TABLE IF EXISTS cs_outbox;
CREATE TABLE cs_outbox (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  event_id      VARCHAR(64) NOT NULL,
  event_type    VARCHAR(64) NOT NULL,
  aggregate_id  BIGINT      DEFAULT NULL,
  payload_json  JSON        NOT NULL,
  status        VARCHAR(16) DEFAULT 'NEW' COMMENT 'NEW/SENT/FAILED',
  retry_count   INT         DEFAULT 0,
  next_retry_at DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  create_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_outbox_event (event_id),
  KEY idx_outbox_scan (status, next_retry_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='事务Outbox';

DROP TABLE IF EXISTS cs_callback_inbox;
CREATE TABLE cs_callback_inbox (
  id                BIGINT      NOT NULL AUTO_INCREMENT,
  provider          VARCHAR(32) NOT NULL,
  provider_event_id VARCHAR(128) NOT NULL,
  event_type        VARCHAR(64) DEFAULT NULL,
  payload_json      JSON        NOT NULL,
  processed         TINYINT     DEFAULT 0,
  process_result    VARCHAR(300) DEFAULT NULL,
  received_at       DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_callback (provider, provider_event_id),
  KEY idx_callback_processed (processed, received_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='回调去重收件箱';

DROP TABLE IF EXISTS cs_open_app;
CREATE TABLE cs_open_app (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  app_name      VARCHAR(100) NOT NULL,
  app_key       VARCHAR(64) NOT NULL,
  secret_cipher VARCHAR(1000) NOT NULL,
  scopes_json   JSON        DEFAULT NULL,
  status        CHAR(1)     DEFAULT '0',
  create_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  update_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_app_key (app_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='开放平台应用';

-- ---------------------------------------------------------------------
-- 十四、统计与归因
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS cs_stat_daily;
CREATE TABLE cs_stat_daily (
  id               BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id        BIGINT      NOT NULL DEFAULT 0,
  stat_date        DATE        NOT NULL,
  tasks_created    INT         DEFAULT 0,
  tasks_completed  INT         DEFAULT 0,
  tasks_expired    INT         DEFAULT 0,
  calls_dialed     INT         DEFAULT 0,
  calls_connected  INT         DEFAULT 0,
  ai_calls         INT         DEFAULT 0,
  handoffs         INT         DEFAULT 0,
  avg_duration_sec INT         DEFAULT 0,
  csat_avg         DECIMAL(4,2) DEFAULT NULL,
  nps              DECIMAL(6,2) DEFAULT NULL,
  cost_amount      DECIMAL(18,4) DEFAULT 0,
  attributed_revenue DECIMAL(18,4) DEFAULT 0,
  update_time      DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_stat_day (tenant_id, stat_date)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='运营日统计';

DROP TABLE IF EXISTS cs_stat_agent_daily;
CREATE TABLE cs_stat_agent_daily (
  id             BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id      BIGINT      NOT NULL DEFAULT 0,
  stat_date      DATE        NOT NULL,
  seat_id        BIGINT      NOT NULL,
  completed      INT         DEFAULT 0,
  avg_handle_sec INT         DEFAULT 0,
  qa_avg         DECIMAL(6,2) DEFAULT NULL,
  csat_avg       DECIMAL(4,2) DEFAULT NULL,
  conversion     DECIMAL(6,4) DEFAULT NULL,
  update_time    DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_agent_day (tenant_id, stat_date, seat_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='坐席日绩效';

DROP TABLE IF EXISTS cs_attribution;
CREATE TABLE cs_attribution (
  id            BIGINT      NOT NULL AUTO_INCREMENT,
  tenant_id     BIGINT      NOT NULL DEFAULT 0,
  task_id       BIGINT      NOT NULL,
  customer_id   BIGINT      NOT NULL,
  revenue_type  VARCHAR(16) NOT NULL COMMENT 'RENEWAL/REPURCHASE/UPSELL',
  biz_id        BIGINT      DEFAULT NULL,
  amount        DECIMAL(18,4) NOT NULL DEFAULT 0,
  weight        DECIMAL(5,4) DEFAULT 1.0000,
  rule_code     VARCHAR(64) DEFAULT NULL,
  attributed_at DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  create_time   DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3),
  PRIMARY KEY (id),
  UNIQUE KEY uk_attr (task_id, revenue_type, biz_id),
  KEY idx_attr_customer (tenant_id, customer_id, attributed_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='收入归因';

SET FOREIGN_KEY_CHECKS = 1;
