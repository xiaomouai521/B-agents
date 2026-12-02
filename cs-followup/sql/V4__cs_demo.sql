-- =====================================================================
-- 演示数据（可选）：用于本地启动后直接看到看板/工作台/质检效果
-- 执行前请确认 sys_user 中存在 user_id = 1 / 103 / 104，否则请先调整
-- =====================================================================
SET @T := 0;

-- 技能组 & 坐席 -------------------------------------------------------
INSERT INTO cs_skill_group (id, tenant_id, group_name, scene_scope, strategy, status)
VALUES (1, 0, '售后服务一组', JSON_ARRAY('SERVICE_CSAT','DELIVERY_CONFIRM','COMPLAINT'), 'SKILL_MATCH', '0');

INSERT INTO cs_seat (id, tenant_id, user_id, seat_no, seat_name, skill_group_id, max_concurrent, daily_task_limit, status, ai_backup)
VALUES
(1, 0, 1,   'A001', '李晓', 1, 1, 80, 'ONLINE', 1),
(2, 0, 103, 'A002', '王敏', 1, 1, 80, 'ONLINE', 1),
(3, 0, 104, 'A003', '陈程', 1, 1, 60, 'BUSY',   0);

INSERT INTO cs_seat_skill (tenant_id, seat_id, skill_code, level) VALUES
(0, 1, 'COMPLAINT', 3), (0, 1, 'RENEWAL', 2),
(0, 2, 'DELIVERY_CONFIRM', 3), (0, 2, 'SERVICE_CSAT', 2),
(0, 3, 'TECH', 3);

INSERT INTO cs_shift (tenant_id, seat_id, weekday, start_time, end_time, timezone) VALUES
(0, 1, 1, '09:00', '18:00', 'Asia/Shanghai'), (0, 1, 2, '09:00', '18:00', 'Asia/Shanghai'),
(0, 2, 1, '09:00', '18:00', 'Asia/Shanghai'), (0, 2, 2, '09:00', '18:00', 'Asia/Shanghai');

-- 客户 ---------------------------------------------------------------
INSERT INTO cs_customer
(id, tenant_id, customer_no, name, customer_type, level, lifecycle_stage, owner_id, dept_id,
 phone_e164, phone_hash, email, country, region, city, timezone, language,
 health_score, health_updated_at, last_followup_at, last_contact_result, source, ext_id, status, remark)
VALUES
(1001, 0, 'C-2026-0091', '杭州云栖科技有限公司', 'ENTERPRISE', 'A', 'RENEWAL',     1, 100, '+8613800000091', SHA2('+8613800000091', 256), 'ops@yunqi.example.com', 'CN', '浙江', '杭州', 'Asia/Shanghai', 'zh-CN', 62, NOW(), DATE_SUB(NOW(), INTERVAL 14 DAY), 'CONNECTED', 'CRM', 'crm-0091', 'NORMAL', '续费期重点客户'),
(1002, 0, 'C-2026-0102', '上海恒晟贸易有限公司', 'ENTERPRISE', 'S', 'RENEWAL',     1, 100, '+8613800000102', SHA2('+8613800000102', 256), 'buyer@hengsheng.example.com', 'CN', '上海', '上海', 'Asia/Shanghai', 'zh-CN', 41, NOW(), DATE_SUB(NOW(), INTERVAL 30 DAY), 'NO_ANSWER', 'CRM', 'crm-0102', 'NORMAL', '合同 12 月到期，健康分下滑'),
(1003, 0, 'C-2026-0115', '深圳蓝湾教育科技',     'ENTERPRISE', 'B', 'ACTIVE',      2, 100, '+8613800000115', SHA2('+8613800000115', 256), 'admin@lanwan.example.com', 'CN', '广东', '深圳', 'Asia/Shanghai', 'zh-CN', 78, NOW(), DATE_SUB(NOW(), INTERVAL 3 DAY),  'CONNECTED', 'ORDER', 'ord-0115', 'NORMAL', ''),
(1004, 0, 'C-2026-0120', '广州南洋智造',         'ENTERPRISE', 'A', 'ACTIVE',      1, 100, '+8613800000120', SHA2('+8613800000120', 256), 'it@nanyang.example.com', 'CN', '广东', '广州', 'Asia/Shanghai', 'zh-CN', 85, NOW(), DATE_SUB(NOW(), INTERVAL 7 DAY),  'CONNECTED', 'CRM', 'crm-0120', 'NORMAL', '技术型客户'),
(1005, 0, 'C-2026-0133', '北京知行咨询',         'ENTERPRISE', 'B', 'CHURN_RISK',  2, 100, '+8613800000133', SHA2('+8613800000133', 256), 'contact@zhixing.example.com', 'CN', '北京', '北京', 'Asia/Shanghai', 'zh-CN', 28, NOW(), DATE_SUB(NOW(), INTERVAL 45 DAY), 'CONNECTED', 'CRM', 'crm-0133', 'NORMAL', '连续 14 天未活跃'),
(1006, 0, 'C-2026-0147', '苏州迈特精密',         'ENTERPRISE', 'C', 'ACTIVE',      3, 100, '+8613800000147', SHA2('+8613800000147', 256), 'purchase@maite.example.com', 'CN', '江苏', '苏州', 'Asia/Shanghai', 'zh-CN', 66, NOW(), DATE_SUB(NOW(), INTERVAL 60 DAY), 'BUSY', 'ORDER', 'ord-0147', 'NORMAL', ''),
(1007, 0, 'C-2026-0158', '成都锦里文旅',         'ENTERPRISE', 'B', 'ACTIVE',      1, 100, '+8613800000158', SHA2('+8613800000158', 256), 'service@jinli.example.com', 'CN', '四川', '成都', 'Asia/Shanghai', 'zh-CN', 72, NOW(), DATE_SUB(NOW(), INTERVAL 2 DAY),  'CONNECTED', 'ORDER', 'ord-0158', 'NORMAL', ''),
(1008, 0, 'C-2026-0164', 'Acme Supply Co.',      'ENTERPRISE', 'A', 'RENEWAL',     2, 100, '+14155550164',   SHA2('+14155550164', 256),   'ops@acme.example.com', 'US', 'CA', 'San Jose', 'America/Los_Angeles', 'en-US', 58, NOW(), DATE_SUB(NOW(), INTERVAL 21 DAY), 'CONNECTED', 'API', 'ext-0164', 'NORMAL', 'US 客户，注意 8-21 点时段');

INSERT INTO cs_customer_contact
(tenant_id, customer_id, name, contact_role, phone_e164, phone_hash, email, is_primary, timezone, language, consent_status, consent_at)
VALUES
(0, 1001, '张伟', 'DECISION', '+8613800000091', SHA2('+8613800000091', 256), 'zhangwei@yunqi.example.com', 1, 'Asia/Shanghai', 'zh-CN', 'GRANTED', DATE_SUB(NOW(), INTERVAL 20 DAY)),
(0, 1002, '刘敏', 'DECISION', '+8613800000102', SHA2('+8613800000102', 256), 'liumin@hengsheng.example.com', 1, 'Asia/Shanghai', 'zh-CN', 'GRANTED', DATE_SUB(NOW(), INTERVAL 40 DAY)),
(0, 1003, '周涛', 'TECH',     '+8613800000115', SHA2('+8613800000115', 256), 'zhoutao@lanwan.example.com', 1, 'Asia/Shanghai', 'zh-CN', 'GRANTED', DATE_SUB(NOW(), INTERVAL 10 DAY)),
(0, 1005, '孙悦', 'DECISION', '+8613800000133', SHA2('+8613800000133', 256), 'sunyue@zhixing.example.com', 1, 'Asia/Shanghai', 'zh-CN', 'GRANTED', DATE_SUB(NOW(), INTERVAL 60 DAY)),
(0, 1008, 'John Smith', 'DECISION', '+14155550164', SHA2('+14155550164', 256), 'john@acme.example.com', 1, 'America/Los_Angeles', 'en-US', 'GRANTED', DATE_SUB(NOW(), INTERVAL 15 DAY));

INSERT INTO cs_customer_tag (id, tenant_id, tag_name, tag_category, color, source_type, is_system) VALUES
(1, 0, '高价值',   'VALUE',    '#f56c6c', 'MANUAL', 0),
(2, 0, '续费期',   'BUSINESS', '#e6a23c', 'RULE',   0),
(3, 0, '流失风险', 'RISK',     '#f56c6c', 'RULE',   0),
(4, 0, '技术型',   'BEHAVIOR', '#409eff', 'AI',     0);

INSERT INTO cs_customer_tag_rel (tenant_id, customer_id, tag_id, source_type) VALUES
(0, 1001, 2, 'RULE'), (0, 1001, 1, 'MANUAL'),
(0, 1002, 1, 'MANUAL'), (0, 1002, 2, 'RULE'),
(0, 1005, 3, 'RULE'),
(0, 1004, 4, 'AI');

INSERT INTO cs_customer_event (tenant_id, customer_id, event_type, biz_type, biz_id, title, content, occurred_at, payload_json) VALUES
(0, 1001, 'ORDER_DELIVERED', 'ORDER', 900001, '订单已签收', '订单 SO20261118001 已签收', DATE_SUB(NOW(), INTERVAL 3 DAY), JSON_OBJECT('orderNo','SO20261118001','amount',48600.00)),
(0, 1001, 'TICKET_CLOSED',   'TICKET', 700001, '工单已关闭', '网络配置问题已解决', DATE_SUB(NOW(), INTERVAL 20 DAY), JSON_OBJECT('ticketNo','T20261110001')),
(0, 1002, 'HEALTH_DROP',     'HEALTH', NULL, '健康分下降', '近 30 天活跃下降 42%', DATE_SUB(NOW(), INTERVAL 2 DAY), JSON_OBJECT('from', 68, 'to', 41)),
(0, 1005, 'INACTIVE_14D',    'USER',   NULL, '14 天未活跃', '连续 14 天无登录', DATE_SUB(NOW(), INTERVAL 1 DAY), JSON_OBJECT('days', 14));

-- 策略 ---------------------------------------------------------------
INSERT INTO cs_assign_rule (id, tenant_id, rule_name, strategy, skill_group_id, max_daily_per_seat, allow_off_hours, status)
VALUES (1, 0, '售后一组-最少负载', 'LEAST_LOAD', 1, 80, 0, '0');

INSERT INTO cs_script_template (id, tenant_id, template_code, template_name, scene, channel, language, category, current_version_id, status, description)
VALUES (1, 0, 'TPL_DELIVERY_CONFIRM_CN', '订单交付确认-中文', 'DELIVERY_CONFIRM', 'CALL', 'zh-CN', '售后', 1, 'PUBLISHED', '订单签收后 3 天确认收货与满意度');

INSERT INTO cs_script_version (id, tenant_id, template_id, version_no, content_json, rendered_text, variables_json, compliance_checked, status, published_by, published_at, changelog)
VALUES (1, 0, 1, 1,
 JSON_OBJECT(
   'opening', '您好，我是{{company.name}}的智能助理小回，想占用您一分钟确认一下订单情况。',
   'disclosure', '本次通话由 AI 助理进行，为提升服务质量会全程录音，您看方便吗？',
   'verify', '请问您是{{customer.name}}吗？方便提供订单尾号{{order.tail}}吗？',
   'notice', '您于{{order.deliverDate}}签收的订单{{order.no}}，想确认商品是否完好。',
   'survey', '如果 1 到 5 分，您对我们的交付体验打几分？',
   'closing', '感谢您的反馈，祝您生活愉快。如不想再接到此类电话，可以说“退订”。',
   'optout', '已为您登记退订，后续不会再打扰您。'
 ),
 '您好，我是XX科技的智能助理小回……',
 JSON_OBJECT('company.name','string','customer.name','string','order.no','string','order.tail','string','order.deliverDate','date'),
 1, 'PUBLISHED', 1, NOW(), '首版');

INSERT INTO cs_script_variable (tenant_id, template_id, var_key, var_type, required, default_value, fallback_policy) VALUES
(0, 1, 'company.name',   'string', 1, 'XX科技', 'DEFAULT'),
(0, 1, 'customer.name',  'string', 1, '您',     'DEFAULT'),
(0, 1, 'order.no',       'string', 0, '',       'SKIP'),
(0, 1, 'order.tail',     'string', 0, '',       'SKIP'),
(0, 1, 'order.deliverDate', 'date', 0, '近期',  'DEFAULT');

INSERT INTO cs_followup_policy
(id, tenant_id, policy_code, policy_name, scene, channel_set, ai_first, priority, cooldown_days, max_per_customer_7d,
 script_version_id, assign_rule_id, version, status, published_at, remark)
VALUES
(301, 0, 'POL_DELIVERY_3D', '签收后3天交付确认', 'DELIVERY_CONFIRM', JSON_ARRAY('CALL','SMS'), 1, 3, 30, 2, 1, 1, 1, 'PUBLISHED', NOW(), '订单签收后 3 天自动回访'),
(302, 0, 'POL_CSAT_CLOSED', '工单关闭满意度回访', 'SERVICE_CSAT', JSON_ARRAY('SMS','CALL'), 1, 4, 15, 1, 1, 1, 1, 'PUBLISHED', NOW(), '工单关闭 2 小时后回访'),
(303, 0, 'POL_CHURN_14D',   '14天未活跃流失召回', 'CHURN_RECOVERY', JSON_ARRAY('CALL'), 1, 5, 60, 1, 1, 1, 1, 'PUBLISHED', NOW(), '人工优先');

INSERT INTO cs_policy_trigger (tenant_id, policy_id, trigger_type, event_code, delay_minutes, config_json, status) VALUES
(0, 301, 'EVENT', 'order.delivered', 4320, JSON_OBJECT('excludeRefund', true), '0'),
(0, 302, 'EVENT', 'ticket.closed',   120,  JSON_OBJECT('ticketLevel', JSON_ARRAY('P1','P2')), '0'),
(0, 303, 'RULE',  NULL,              0,    JSON_OBJECT('cron', '0 0 2 * * ?'), '0');

INSERT INTO cs_policy_condition (tenant_id, policy_id, parent_id, node_type, field_key, operator, value_json, sort) VALUES
(0, 301, 0, 'AND',  NULL, NULL, NULL, 0),
(0, 301, 1, 'LEAF', 'order.deliveredDaysAgo', 'between', JSON_ARRAY(3, 5), 1),
(0, 301, 1, 'LEAF', 'customer.level',         'in',      JSON_ARRAY('S','A','B'), 2);

-- 问卷 ---------------------------------------------------------------
INSERT INTO cs_survey (id, tenant_id, survey_name, survey_type, scale_min, scale_max, version, status)
VALUES (1, 0, '交付体验 CSAT', 'CSAT', 1, 5, 1, 'PUBLISHED');

INSERT INTO cs_survey_question (id, tenant_id, survey_id, seq, question_type, title, options_json, required, logic_json) VALUES
(1, 0, 1, 1, 'RATING', '您对本次交付体验打几分？', JSON_OBJECT('labels', JSON_ARRAY('非常不满意','不满意','一般','满意','非常满意')), 1, JSON_OBJECT('lowScore', 2, 'trigger', 'TICKET')),
(2, 0, 1, 2, 'TEXT', '还有什么想告诉我们的？', NULL, 0, NULL);

INSERT INTO cs_survey_invite (id, tenant_id, survey_id, customer_id, task_id, channel, token, sent_at, expire_at, status)
VALUES (1, 0, 1, 1001, NULL, 'SMS', 'tok_demo_1001_20261202', DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_ADD(NOW(), INTERVAL 5 DAY), 'SUBMITTED'),
       (2, 0, 1, 1003, NULL, 'SMS', 'tok_demo_1003_20261202', DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_ADD(NOW(), INTERVAL 6 DAY), 'SENT');

INSERT INTO cs_survey_response (id, tenant_id, invite_id, survey_id, customer_id, score, category, source, submitted_at)
VALUES (1, 0, 1, 1, 1001, 4, 'PROMOTER', 'H5', DATE_SUB(NOW(), INTERVAL 2 DAY));

INSERT INTO cs_survey_answer (tenant_id, response_id, question_id, answer_text, score) VALUES
(0, 1, 1, NULL, 4),
(0, 1, 2, '物流很快，希望能提前一天通知。', NULL);

-- AI 供应商 -------------------------------------------------------------
INSERT INTO cs_ai_provider (id, tenant_id, provider_name, provider_type, base_url, secret_cipher, health_status, last_probe_at, status)
VALUES
(1, 0, '通义千问（兼容模式）', 'OPENAI_COMPAT', 'https://dashscope.aliyuncs.com/compatible-mode/v1', 'ENC:demo-not-a-real-key', 'UP', NOW(), '0'),
(2, 0, '阿里云语音', 'VOICE', 'https://dyvmsapi.aliyuncs.com', 'ENC:demo-not-a-real-key', 'UP', NOW(), '0');

INSERT INTO cs_ai_model (tenant_id, provider_id, model_code, use_case, context_window, input_price_per_1k, output_price_per_1k, enabled, priority) VALUES
(0, 1, 'qwen-plus',  'CHAT',    131072, 0.0008, 0.0020, 1, 10),
(0, 1, 'qwen-plus',  'EXTRACT', 131072, 0.0008, 0.0020, 1, 10),
(0, 1, 'qwen-turbo', 'SUMMARY', 131072, 0.0003, 0.0006, 1, 20),
(0, 1, 'qwen-max',   'QA',      32768,  0.0024, 0.0096, 1, 10),
(0, 2, 'ali-tts',    'TTS',     NULL,   0,      0,      1, 10),
(0, 2, 'ali-asr',    'ASR',     NULL,   0,      0,      1, 10);

-- 任务 ---------------------------------------------------------------
INSERT INTO cs_followup_task
(id, tenant_id, task_no, policy_id, customer_id, contact_id, biz_type, biz_id, scene, channel, executor_type, seat_id,
 priority, status, plan_at, expire_at, attempt_count, script_version_id, result_code, intent_level, satisfaction, cost_amount, completed_at, idempotent_key, remark)
VALUES
(10001, 0, 'T202612020001', 301, 1001, 1, 'ORDER',  900001, 'DELIVERY_CONFIRM', 'CALL', 'AI',    1, 3, 'DONE',           DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY), 2, 1, 'CONFIRMED',  'B', 4, 0.7200, DATE_SUB(NOW(), INTERVAL 2 DAY), '301:1001:900001:20261130', '客户询问续费折扣'),
(10002, 0, 'T202612020002', 301, 1003, 3, 'ORDER',  900003, 'DELIVERY_CONFIRM', 'CALL', 'AI',    2, 3, 'DONE',           DATE_SUB(NOW(), INTERVAL 1 DAY), NOW(),                          1, 1, 'CONFIRMED',  'C', 5, 0.5400, DATE_SUB(NOW(), INTERVAL 1 DAY), '301:1003:900003:20261201', ''),
(10003, 0, 'T202612020003', 302, 1004, NULL, 'TICKET', 700003, 'SERVICE_CSAT',  'CALL', 'AI',    1, 4, 'PENDING_RUN',    NOW(),                            DATE_ADD(NOW(), INTERVAL 2 HOUR), 0, 1, NULL, NULL, NULL, 0, NULL, NULL, '302:1004:700003:20261202', ''),
(10004, 0, 'T202612020004', 303, 1005, 4, 'MEMBER', NULL,   'CHURN_RECOVERY','CALL', 'HUMAN', 1, 5, 'RUNNING',        NOW(),                            DATE_ADD(NOW(), INTERVAL 1 HOUR), 1, 1, NULL, NULL, NULL, 0, NULL, NULL, '303:1005:0:20261202', '高优先级挽留'),
(10005, 0, 'T202612020005', 301, 1006, NULL, 'ORDER', 900005, 'DELIVERY_CONFIRM','CALL','AI',    2, 2, 'PENDING_ASSIGN', DATE_ADD(NOW(), INTERVAL 30 MINUTE), DATE_ADD(NOW(), INTERVAL 1 DAY), 0, 1, NULL, NULL, NULL, 0, NULL, NULL, '301:1006:900005:20261202', ''),
(10006, 0, 'T202612020006', 301, 1007, NULL, 'ORDER', 900006, 'DELIVERY_CONFIRM','SMS', 'AI',    NULL, 2, 'PENDING_RUN',    DATE_ADD(NOW(), INTERVAL 1 HOUR), DATE_ADD(NOW(), INTERVAL 1 DAY), 0, 1, NULL, NULL, NULL, 0, NULL, NULL, '301:1007:900006:20261202', '短信先行'),
(10007, 0, 'T202612020007', 302, 1002, 2, 'TICKET', 700002, 'SERVICE_CSAT',  'CALL', 'HUMAN', 1, 4, 'EXPIRED',        DATE_SUB(NOW(), INTERVAL 3 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 3, 1, NULL, NULL, NULL, 1.2000, NULL, '302:1002:700002:20261129', '多次未接通'),
(10008, 0, 'T202612020008', 301, 1008, 5, 'ORDER',  900008, 'DELIVERY_CONFIRM','CALL','AI',    2, 3, 'PENDING_RUN',    DATE_ADD(NOW(), INTERVAL 4 HOUR), DATE_ADD(NOW(), INTERVAL 1 DAY), 0, 1, NULL, NULL, NULL, 0, NULL, NULL, '301:1008:900008:20261202', 'US 客户，需在本地时间 8-21 点'),
(10009, 0, 'T202612020009', 303, 1002, 2, 'CONTRACT', 880001, 'RENEWAL',      'CALL', 'HUMAN', 1, 5, 'PENDING_RUN',    DATE_ADD(NOW(), INTERVAL 2 HOUR), DATE_ADD(NOW(), INTERVAL 1 DAY), 0, 1, NULL, NULL, NULL, 0, NULL, NULL, '303:1002:880001:20261202', '12 月合同到期'),
(10010, 0, 'T202612020010', 302, 1001, 1, 'TICKET', 700009, 'SERVICE_CSAT',  'CALL', 'HUMAN', 2, 4, 'DONE',           DATE_SUB(NOW(), INTERVAL 5 DAY), DATE_SUB(NOW(), INTERVAL 4 DAY), 1, 1, 'RESOLVED', 'A', 5, 0.3600, DATE_SUB(NOW(), INTERVAL 5 DAY), '302:1001:700009:20261127', '客户提出增购');

INSERT INTO cs_task_log (tenant_id, task_id, from_status, to_status, action, operator_id, reason, trace_id) VALUES
(0, 10001, 'RUNNING',   'DONE',    'COMPLETE', NULL, 'AI完成回访', 'trace-demo-1'),
(0, 10003, NULL,        'PENDING_RUN', 'ASSIGN', 1, '最少负载分配', 'trace-demo-2'),
(0, 10004, 'PENDING_RUN','RUNNING','CLAIM',    1, '坐席领取',   'trace-demo-3'),
(0, 10007, 'PENDING_RUN','EXPIRED','EXPIRE',   NULL, 'SLA超时',   'trace-demo-4');

-- 通话 ---------------------------------------------------------------
INSERT INTO cs_call_campaign (id, tenant_id, campaign_name, policy_id, channel_provider, concurrency_limit, calls_per_minute, daily_budget, status, started_at)
VALUES (1, 0, '12月交付确认批量外呼', 301, 'ALIYUN', 20, 10, 500.0000, 'RUNNING', DATE_SUB(NOW(), INTERVAL 2 DAY));

INSERT INTO cs_call_attempt
(id, tenant_id, task_id, campaign_id, attempt_no, provider, provider_call_id, from_number, to_number_masked,
 dial_at, answer_at, end_at, duration_sec, bill_sec, status, cost_amount, idempotent_key)
VALUES
(77121, 0, 10001, 1, 1, 'ALIYUN', 'CA_demo_0001', '057188880000', '138****0091', DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 168, 180, 'COMPLETED', 0.3600, 'task-10001-attempt-1'),
(77122, 0, 10001, 1, 2, 'ALIYUN', 'CA_demo_0002', '057188880000', '138****0091', DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY), 145, 150, 'COMPLETED', 0.3000, 'task-10001-attempt-2'),
(77123, 0, 10002, 1, 1, 'ALIYUN', 'CA_demo_0003', '057188880000', '138****0115', DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY), 132, 150, 'COMPLETED', 0.3000, 'task-10002-attempt-1');

INSERT INTO cs_call_session (id, tenant_id, attempt_id, task_id, direction, ai_mode, agent_type, seat_id, handoff_reason, language, voice_id, model_code, state, end_reason, start_at, end_at)
VALUES
(90001, 0, 77122, 10001, 'OUTBOUND', 'FULL', 'AI', NULL, NULL, 'zh-CN', 'zh_female_01', 'qwen-plus', 'ENDED', 'NORMAL', DATE_SUB(NOW(), INTERVAL 2 DAY), DATE_SUB(NOW(), INTERVAL 2 DAY)),
(90002, 0, 77123, 10002, 'OUTBOUND', 'FULL', 'AI', NULL, 'COMPLEX', 'zh-CN', 'zh_female_01', 'qwen-plus', 'ENDED', 'HANDOFF', DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY));

INSERT INTO cs_call_turn (tenant_id, session_id, seq, speaker, text, start_ms, end_ms, asr_confidence, intent, sentiment, is_interrupted) VALUES
(0, 90001, 1, 'AI',       '您好，我是XX科技的智能助理小回，本次通话会全程录音，您看方便吗？', 0, 6500, NULL, 'GREETING', 'NEUTRAL', 0),
(0, 90001, 2, 'CUSTOMER', '方便的，你说。', 6800, 8200, 0.9600, 'ACK', 'POSITIVE', 0),
(0, 90001, 3, 'AI',       '您于 11 月 30 日签收的订单 SO20261118001，想确认商品是否完好？', 8500, 15200, NULL, 'DELIVERY_CHECK', 'NEUTRAL', 0),
(0, 90001, 4, 'CUSTOMER', '收到了，包装挺好的，就是我本来想问问续费有没有优惠。', 15500, 21000, 0.9300, 'RENEWAL_ASK', 'POSITIVE', 0),
(0, 90001, 5, 'AI',       '感谢反馈，续费优惠需要客户经理为您确认，我这边帮您登记。1 到 5 分您对交付体验打几分？', 21300, 28500, NULL, 'SURVEY', 'NEUTRAL', 0),
(0, 90001, 6, 'CUSTOMER', '四分吧，都挺好的。', 28800, 31200, 0.9700, 'SURVEY_ANSWER', 'POSITIVE', 0),
(0, 90001, 7, 'AI',       '感谢您的反馈，已为您登记续费咨询，祝您生活愉快。', 31500, 35000, NULL, 'CLOSING', 'POSITIVE', 0),
(0, 90002, 1, 'AI',       '您好，我是XX科技的智能助理小回……', 0, 5200, NULL, 'GREETING', 'NEUTRAL', 0),
(0, 90002, 2, 'CUSTOMER', '你们这个系统最近老是卡，我这边老师都抱怨了。', 5400, 12000, 0.9100, 'COMPLAINT', 'NEGATIVE', 0);

INSERT INTO cs_call_result
(tenant_id, session_id, task_id, contact_result, intent_level, sentiment, resolved, csat_score, commitments_json, objections_json,
 next_action, extracted_json, schema_version, extract_status, confidence)
VALUES
(0, 90001, 10001, 'CONNECTED', 'B', 'POSITIVE', 1, 4,
 JSON_ARRAY(JSON_OBJECT('content','客户经理确认续费优惠','owner','客户成功经理')),
 JSON_ARRAY(JSON_OBJECT('type','PRICE','quote','想问问续费有没有优惠')),
 'RENEWAL',
 JSON_OBJECT('contactResult','CONNECTED','intentLevel','B','sentiment','POSITIVE','resolved',true,'csat',4,'nextAction','RENEWAL','facts', JSON_OBJECT('orderNo','SO20261118001')),
 '1.0', 'OK', 0.9200),
(0, 90002, 10002, 'CONNECTED', 'C', 'NEGATIVE', 0, NULL,
 JSON_ARRAY(),
 JSON_ARRAY(JSON_OBJECT('type','SERVICE','quote','系统最近老是卡')),
 'TICKET', JSON_OBJECT('contactResult','CONNECTED','intentLevel','C','sentiment','NEGATIVE','resolved',false,'nextAction','TICKET'), '1.0', 'OK', 0.8800);

INSERT INTO cs_call_summary (tenant_id, session_id, summary, bullets_json, todos_json, generated_by, adopted, edited) VALUES
(0, 90001, '客户确认订单 SO20261118001 完好签收，交付体验评分 4 分；客户主动询问续费优惠，需客户经理跟进。',
 JSON_ARRAY('商品完好，包装满意', 'CSAT 4 分', '客户询问续费优惠'),
 JSON_ARRAY(JSON_OBJECT('content','联系客户告知续费方案','dueAt','2026-12-04','owner','客户成功经理')),
 'AI', 1, 0),
(0, 90002, '客户反馈系统卡顿，情绪负面，已转人工并建议建单排查。',
 JSON_ARRAY('系统卡顿', '老师抱怨', '已转人工'),
 JSON_ARRAY(JSON_OBJECT('content','技术排查卡顿并回电','dueAt','2026-12-03','owner','技术支持')),
 'AI', 1, 1);

-- 质检 ---------------------------------------------------------------
INSERT INTO cs_qa_scorecard (id, tenant_id, scorecard_name, scene, version, total_score, pass_score, status, effective_at)
VALUES (1, 0, '售后回访标准评分卡', 'SERVICE_CSAT', 1, 100, 80, 'PUBLISHED', NOW());

INSERT INTO cs_qa_item_def (id, tenant_id, scorecard_id, item_code, dimension, item_name, weight, max_deduct, is_redline, rule_type, rule_json, suggestion, sort) VALUES
(1, 0, 1, 'AI_DISCLOSURE', '流程规范', '开场披露 AI 身份',        30, 30, 1, 'KEYWORD', JSON_OBJECT('anyOf', JSON_ARRAY('智能助理','AI助理','智能助手')), '开场必须说明 AI 身份', 1),
(2, 0, 1, 'RECORD_NOTICE',  '流程规范', '告知通话录音',            30, 20, 1, 'KEYWORD', JSON_OBJECT('anyOf', JSON_ARRAY('录音')), '需告知录音', 2),
(3, 0, 1, 'IDENTITY_CHECK','流程规范', '身份/订单核验',           30, 15, 0, 'LLM', NULL, '应先核验身份再说明事项', 3),
(4, 0, 1, 'ATTITUDE',       '服务态度', '礼貌用语与不打断',        30, 20, 0, 'LLM', NULL, '使用礼貌用语，避免打断客户', 4),
(5, 0, 1, 'INFO_ACCURACY',  '信息准确', '信息与订单一致',          25, 25, 1, 'LLM', NULL, '订单号/金额/日期须与系统一致', 5),
(6, 0, 1, 'RESULT',         '结果达成', '获取满意度并确认下一步',  15, 15, 0, 'LLM', NULL, '需获取评分并确认后续动作', 6);

INSERT INTO cs_qa_result (id, tenant_id, session_id, task_id, seat_id, scorecard_id, score, level, redline_hit, summary, evaluated_by, status)
VALUES
(1, 0, 90001, 10001, 1, 1, 92.00, 'EXCELLENT', 0, '流程完整，披露与录音告知齐全，结果达成良好。', 'AI', 'AUTO'),
(2, 0, 90002, 10002, 1, 1, 58.00, 'FAIL', 1, '未完成满意度获取且客户情绪负面，已转人工。', 'AI', 'REVIEWED');

INSERT INTO cs_qa_item_result (tenant_id, qa_result_id, item_def_id, hit, deduct_score, evidence_text, start_ms, end_ms, suggestion, confidence) VALUES
(0, 1, 1, 0, 0, '您好，我是XX科技的智能助理小回', 0, 6500, NULL, 0.96),
(0, 1, 2, 0, 0, '本次通话会全程录音', 3000, 6500, NULL, 0.94),
(0, 1, 3, 0, 0, '您于 11 月 30 日签收的订单 SO20261118001', 8500, 15200, NULL, 0.88),
(0, 1, 4, 0, 0, '感谢您的反馈', 28800, 35000, NULL, 0.81),
(0, 1, 5, 0, 0, 'SO20261118001', 8500, 15200, NULL, 0.90),
(0, 1, 6, 0, 0, '四分吧，都挺好的', 28800, 31200, NULL, 0.87),
(0, 2, 6, 1, 15, '（未获取满意度）', NULL, NULL, '应在结束前获取评分', 0.80),
(0, 2, 4, 1, 12, '你们这个系统最近老是卡', 5400, 12000, '先共情再处理', 0.72);

-- 工单 ---------------------------------------------------------------
INSERT INTO cs_ticket (id, tenant_id, ticket_no, customer_id, source_type, source_id, category, priority, title, content, assignee_id, status, sla_due_at, closed_at, root_cause, solution)
VALUES
(700002, 0, 'TK20261129001', 1002, 'CALL',   90002, '系统故障', 5, '系统卡顿导致老师投诉', '客户反馈近期系统响应慢', 3, 'PROCESSING', DATE_ADD(NOW(), INTERVAL 1 DAY), NULL, NULL, NULL),
(700003, 0, 'TK20261201002', 1004, 'FOLLOWUP', 10003, '配置问题', 4, '网络配置优化', '回访中发现配置可优化', 2, 'CLOSED', DATE_SUB(NOW(), INTERVAL 1 DAY), DATE_SUB(NOW(), INTERVAL 1 DAY), '配置不当', '已调整并验证');

INSERT INTO cs_ticket_context (tenant_id, ticket_id, snapshot_json) VALUES
(0, 700002, JSON_OBJECT('customer', JSON_OBJECT('id',1002,'name','上海恒晟贸易有限公司','level','S'), 'callSummary','客户反馈系统卡顿，情绪负面', 'recording','/cs/call/90002/recording'));

INSERT INTO cs_ticket_log (tenant_id, ticket_id, action, from_status, to_status, operator_id, content) VALUES
(0, 700002, 'CREATE', NULL, 'NEW', NULL, 'AI 转人工后自动建单'),
(0, 700002, 'ACCEPT', 'NEW', 'PROCESSING', 3, '技术已受理');

-- 合规 ---------------------------------------------------------------
INSERT INTO cs_call_policy (tenant_id, region, channel, window_start, window_end, timezone_mode, max_per_day, max_per_week, min_interval_hours, require_marketing_consent, recording_disclosure, ai_disclosure, effective_from, status) VALUES
(0, 'CN',    'CALL', '09:00', '20:00', 'RECIPIENT', 3, 5, 24, 1, 1, 1, '2026-01-01', '0'),
(0, 'US',    'CALL', '08:00', '21:00', 'RECIPIENT', 2, 4, 48, 1, 1, 1, '2026-01-01', '0'),
(0, 'US-TX', 'CALL', '09:00', '20:00', 'RECIPIENT', 2, 3, 48, 1, 1, 1, '2026-01-01', '0');

INSERT INTO cs_consent (tenant_id, customer_id, contact_id, channel, consent_type, status, source, granted_at, expire_at) VALUES
(0, 1001, 1, 'CALL', 'SERVICE',   'GRANTED', 'CONTRACT', DATE_SUB(NOW(), INTERVAL 20 DAY), DATE_ADD(NOW(), INTERVAL 345 DAY)),
(0, 1002, 2, 'CALL', 'SERVICE',   'GRANTED', 'CONTRACT', DATE_SUB(NOW(), INTERVAL 40 DAY), DATE_ADD(NOW(), INTERVAL 325 DAY)),
(0, 1003, 3, 'CALL', 'MARKETING', 'GRANTED', 'WEB',      DATE_SUB(NOW(), INTERVAL 10 DAY), DATE_ADD(NOW(), INTERVAL 355 DAY)),
(0, 1005, 4, 'CALL', 'SERVICE',   'GRANTED', 'CONTRACT', DATE_SUB(NOW(), INTERVAL 60 DAY), DATE_ADD(NOW(), INTERVAL 305 DAY)),
(0, 1008, 5, 'CALL', 'SERVICE',   'GRANTED', 'CONTRACT', DATE_SUB(NOW(), INTERVAL 15 DAY), DATE_ADD(NOW(), INTERVAL 350 DAY));

INSERT INTO cs_dnc (tenant_id, scope, phone_hash, channel, reason, source, effective_at)
VALUES (0, 'TENANT', SHA2('+8613800000999', 256), 'ALL', '客户明确要求停止联系', 'CUSTOMER_REQUEST', DATE_SUB(NOW(), INTERVAL 5 DAY));

-- 归因 & 统计 ----------------------------------------------------------
INSERT INTO cs_attribution (tenant_id, task_id, customer_id, revenue_type, biz_id, amount, weight, rule_code)
VALUES (0, 10001, 1001, 'RENEWAL', 880001, 48600.0000, 0.5000, 'FIRST_TOUCH_50');

INSERT INTO cs_stat_daily (tenant_id, stat_date, tasks_created, tasks_completed, tasks_expired, calls_dialed, calls_connected, ai_calls, handoffs, avg_duration_sec, csat_avg, nps, cost_amount, attributed_revenue) VALUES
(0, DATE_SUB(CURDATE(), INTERVAL 6 DAY), 780, 612, 9,  720, 468, 520, 21, 142, 4.21, 41.00, 812.4000, 18600.0000),
(0, DATE_SUB(CURDATE(), INTERVAL 5 DAY), 820, 651, 11, 760, 486, 548, 24, 138, 4.18, 39.00, 846.2000, 21400.0000),
(0, DATE_SUB(CURDATE(), INTERVAL 4 DAY), 910, 702, 8,  840, 546, 602, 19, 145, 4.30, 44.00, 921.8000, 26800.0000),
(0, DATE_SUB(CURDATE(), INTERVAL 3 DAY), 860, 668, 12, 800, 512, 574, 26, 140, 4.26, 42.00, 878.6000, 23100.0000),
(0, DATE_SUB(CURDATE(), INTERVAL 2 DAY), 940, 728, 10, 870, 566, 630, 22, 136, 4.34, 46.00, 952.4000, 29400.0000),
(0, DATE_SUB(CURDATE(), INTERVAL 1 DAY), 900, 699, 7,  830, 542, 596, 18, 141, 4.32, 45.00, 912.0000, 27600.0000),
(0, CURDATE(),                           820, 611, 12, 760, 486, 548, 24, 143, 4.29, 43.00, 892.4000, 24800.0000);

INSERT INTO cs_stat_agent_daily (tenant_id, stat_date, seat_id, completed, avg_handle_sec, qa_avg, csat_avg, conversion) VALUES
(0, CURDATE(), 1, 42, 168, 92.50, 4.60, 0.1800),
(0, CURDATE(), 2, 38, 152, 88.00, 4.35, 0.1200),
(0, CURDATE(), 3, 26, 210, 84.20, 4.10, 0.0800);

-- 用量 ---------------------------------------------------------------
INSERT INTO cs_ai_usage (tenant_id, stat_date, use_case, model_code, requests, input_tokens, output_tokens, call_minutes, cost_amount) VALUES
(0, CURDATE(), 'CHAT',    'qwen-plus', 548, 3280000, 546000, 1640, 412.6000),
(0, CURDATE(), 'EXTRACT', 'qwen-plus', 486, 972000,  146000, 0,    92.4000),
(0, CURDATE(), 'SUMMARY', 'qwen-turbo',486, 486000,  73000,  0,    8.6000),
(0, CURDATE(), 'QA',      'qwen-max',  486, 1458000, 243000, 0,    528.6000);

INSERT INTO cs_ai_budget (tenant_id, scope_type, scope_id, budget_period, amount_limit, amount_used, alert_threshold, status)
VALUES (0, 'TENANT', 0, 'MONTH', 20000.0000, 6432.4000, 0.90, '0');
