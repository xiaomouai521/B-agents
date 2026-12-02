-- =====================================================================
-- 字典初始化（RuoYi sys_dict_type / sys_dict_data）
-- 说明：dict_id 从 300 起，避免与 RuoYi 内置字典冲突
-- =====================================================================
INSERT INTO sys_dict_type (dict_id, dict_name, dict_type, status, create_by, create_time, remark) VALUES
(300, '回访任务状态', 'cs_task_status',        '0', 'admin', NOW(), '回访任务状态机'),
(301, '回访场景',     'cs_task_scene',         '0', 'admin', NOW(), '回访业务场景'),
(302, '触达渠道',     'cs_channel',            '0', 'admin', NOW(), '回访渠道'),
(303, '接通结果',     'cs_contact_result',     '0', 'admin', NOW(), '呼叫结果'),
(304, '意向等级',     'cs_intent_level',       '0', 'admin', NOW(), '客户意向 A/B/C/D'),
(305, '客户情绪',     'cs_sentiment',          '0', 'admin', NOW(), '通话情绪'),
(306, '回访结果码',   'cs_result_code',        '0', 'admin', NOW(), '结构化结果码'),
(307, '工单状态',     'cs_ticket_status',      '0', 'admin', NOW(), '回访工单状态'),
(308, '问卷类型',     'cs_survey_type',        '0', 'admin', NOW(), 'NPS/CSAT/CES'),
(309, '闸门拒绝原因', 'cs_deny_reason',        '0', 'admin', NOW(), '拨号前置校验拒绝原因'),
(310, '转人工原因',   'cs_handoff_reason',     '0', 'admin', NOW(), 'AI转人工原因'),
(311, '优先级',       'cs_priority',           '0', 'admin', NOW(), '任务/工单优先级'),
(312, '质检等级',     'cs_qa_level',           '0', 'admin', NOW(), '质检结果等级'),
(313, '客户等级',     'cs_customer_level',     '0', 'admin', NOW(), 'S/A/B/C'),
(314, '生命周期',     'cs_lifecycle_stage',    '0', 'admin', NOW(), '客户生命周期'),
(315, 'AI用例',       'cs_ai_use_case',        '0', 'admin', NOW(), '模型调用用途');

-- 任务状态
INSERT INTO sys_dict_data (dict_code, dict_sort, dict_label, dict_value, dict_type, css_class, list_class, is_default, status, create_by, create_time, remark) VALUES
(3000, 1, '待分配', 'PENDING_ASSIGN', 'cs_task_status', '', 'info',    'Y', '0', 'admin', NOW(), ''),
(3001, 2, '待执行', 'PENDING_RUN',    'cs_task_status', '', 'primary', 'N', '0', 'admin', NOW(), ''),
(3002, 3, '进行中', 'RUNNING',        'cs_task_status', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3003, 4, '已完成', 'DONE',           'cs_task_status', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3004, 5, '已跳过', 'SKIPPED',        'cs_task_status', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3005, 6, '已过期', 'EXPIRED',        'cs_task_status', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3006, 7, '已取消', 'CANCELLED',      'cs_task_status', '', 'info',    'N', '0', 'admin', NOW(), ''),

-- 场景
(3010, 1, '交付确认', 'DELIVERY_CONFIRM', 'cs_task_scene', '', '', 'Y', '0', 'admin', NOW(), '订单签收后确认'),
(3011, 2, '服务满意度', 'SERVICE_CSAT',   'cs_task_scene', '', '', 'N', '0', 'admin', NOW(), '工单关闭后回访'),
(3012, 3, '续费提醒', 'RENEWAL',          'cs_task_scene', '', '', 'N', '0', 'admin', NOW(), '到期前分层回访'),
(3013, 4, '流失召回', 'CHURN_RECOVERY',   'cs_task_scene', '', '', 'N', '0', 'admin', NOW(), '健康分下降召回'),
(3014, 5, '投诉回访', 'COMPLAINT',        'cs_task_scene', '', '', 'N', '0', 'admin', NOW(), '禁止AI首呼'),
(3015, 6, '活动通知', 'ACTIVITY',         'cs_task_scene', '', '', 'N', '0', 'admin', NOW(), '营销类强合规'),

-- 渠道
(3020, 1, '电话', 'CALL',     'cs_channel', '', '', 'Y', '0', 'admin', NOW(), ''),
(3021, 2, '短信', 'SMS',      'cs_channel', '', '', 'N', '0', 'admin', NOW(), ''),
(3022, 3, '邮件', 'EMAIL',    'cs_channel', '', '', 'N', '0', 'admin', NOW(), ''),
(3023, 4, '企微', 'WECHAT',   'cs_channel', '', '', 'N', '0', 'admin', NOW(), ''),
(3024, 5, 'WhatsApp', 'WHATSAPP', 'cs_channel', '', '', 'N', '0', 'admin', NOW(), ''),
(3025, 6, '站内', 'INAPP',    'cs_channel', '', '', 'N', '0', 'admin', NOW(), ''),

-- 接通结果
(3030, 1, '已接通', 'CONNECTED',  'cs_contact_result', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3031, 2, '未接听', 'NO_ANSWER',  'cs_contact_result', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3032, 3, '占线',   'BUSY',       'cs_contact_result', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3033, 4, '空号',   'INVALID',    'cs_contact_result', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3034, 5, '拒接',   'REJECTED',   'cs_contact_result', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3035, 6, '语音信箱', 'VOICEMAIL', 'cs_contact_result', '', 'info',   'N', '0', 'admin', NOW(), ''),

-- 意向
(3040, 1, 'A-明确意向', 'A', 'cs_intent_level', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3041, 2, 'B-需跟进',   'B', 'cs_intent_level', '', 'primary', 'N', '0', 'admin', NOW(), ''),
(3042, 3, 'C-中立',     'C', 'cs_intent_level', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3043, 4, 'D-拒绝',     'D', 'cs_intent_level', '', 'danger',  'N', '0', 'admin', NOW(), ''),

-- 情绪
(3050, 1, '正面', 'POSITIVE', 'cs_sentiment', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3051, 2, '中性', 'NEUTRAL',  'cs_sentiment', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3052, 3, '负面', 'NEGATIVE', 'cs_sentiment', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3053, 4, '愤怒', 'ANGRY',    'cs_sentiment', '', 'danger',  'N', '0', 'admin', NOW(), ''),

-- 结果码
(3060, 1, '已确认',   'CONFIRMED',   'cs_result_code', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3061, 2, '已解决',   'RESOLVED',    'cs_result_code', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3062, 3, '未解决',   'UNRESOLVED',  'cs_result_code', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3063, 4, '预约回呼', 'CALLBACK',    'cs_result_code', '', 'primary', 'N', '0', 'admin', NOW(), ''),
(3064, 5, '拒绝',     'REFUSED',     'cs_result_code', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3065, 6, '退订',     'OPT_OUT',     'cs_result_code', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3066, 7, '号码无效', 'INVALID_NUMBER', 'cs_result_code', '', 'danger', 'N', '0', 'admin', NOW(), ''),

-- 工单状态
(3070, 1, '新建',   'NEW',              'cs_ticket_status', '', 'info',    'Y', '0', 'admin', NOW(), ''),
(3071, 2, '已受理', 'ACCEPTED',         'cs_ticket_status', '', 'primary', 'N', '0', 'admin', NOW(), ''),
(3072, 3, '处理中', 'PROCESSING',       'cs_ticket_status', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3073, 4, '待确认', 'PENDING_CONFIRM',  'cs_ticket_status', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3074, 5, '已关闭', 'CLOSED',           'cs_ticket_status', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3075, 6, '重开',   'REOPENED',         'cs_ticket_status', '', 'danger',  'N', '0', 'admin', NOW(), ''),

-- 问卷类型
(3080, 1, 'NPS 净推荐值', 'NPS',    'cs_survey_type', '', '', 'N', '0', 'admin', NOW(), '0-10分'),
(3081, 2, 'CSAT 满意度',  'CSAT',   'cs_survey_type', '', '', 'Y', '0', 'admin', NOW(), '1-5分'),
(3082, 3, 'CES 费力指数', 'CES',    'cs_survey_type', '', '', 'N', '0', 'admin', NOW(), '1-7分'),
(3083, 4, '自定义',       'CUSTOM', 'cs_survey_type', '', '', 'N', '0', 'admin', NOW(), ''),

-- 拒绝原因
(3090, 1, '缺少有效同意', 'NO_CONSENT',    'cs_deny_reason', '', 'danger', 'N', '0', 'admin', NOW(), ''),
(3091, 2, '命中免打扰',   'DNC',           'cs_deny_reason', '', 'danger', 'N', '0', 'admin', NOW(), ''),
(3092, 3, '超出呼叫时段', 'QUIET_HOURS',   'cs_deny_reason', '', 'warning','N', '0', 'admin', NOW(), ''),
(3093, 4, '超出呼叫频次', 'FREQUENCY',     'cs_deny_reason', '', 'warning','N', '0', 'admin', NOW(), ''),
(3094, 5, '号码无效',     'INVALID_NUMBER','cs_deny_reason', '', 'danger', 'N', '0', 'admin', NOW(), ''),
(3095, 6, '投诉保护期',   'COMPLAINT_BLOCK','cs_deny_reason','', 'danger', 'N', '0', 'admin', NOW(), ''),
(3096, 7, '预算不足',     'BUDGET_LIMIT',  'cs_deny_reason', '', 'danger', 'N', '0', 'admin', NOW(), ''),

-- 转人工原因
(3100, 1, '客户要求',   'CUSTOMER_REQUEST', 'cs_handoff_reason', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3101, 2, '客户愤怒',   'ANGRY',            'cs_handoff_reason', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3102, 3, '问题复杂',   'COMPLEX',          'cs_handoff_reason', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3103, 4, '高价值客户', 'HIGH_VALUE',       'cs_handoff_reason', '', 'primary', 'N', '0', 'admin', NOW(), ''),
(3104, 5, '合规风险',   'COMPLIANCE',       'cs_handoff_reason', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3105, 6, '工具失败',   'TOOL_FAIL',        'cs_handoff_reason', '', 'info',    'N', '0', 'admin', NOW(), ''),

-- 优先级
(3110, 1, '紧急', '5', 'cs_priority', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3111, 2, '高',   '4', 'cs_priority', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3112, 3, '中',   '3', 'cs_priority', '', 'primary', 'Y', '0', 'admin', NOW(), ''),
(3113, 4, '低',   '2', 'cs_priority', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3114, 5, '最低', '1', 'cs_priority', '', 'info',    'N', '0', 'admin', NOW(), ''),

-- 质检等级
(3120, 1, '优秀', 'EXCELLENT', 'cs_qa_level', '', 'success', 'N', '0', 'admin', NOW(), ''),
(3121, 2, '合格', 'PASS',      'cs_qa_level', '', 'primary', 'N', '0', 'admin', NOW(), ''),
(3122, 3, '风险', 'RISK',      'cs_qa_level', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3123, 4, '不合格', 'FAIL',    'cs_qa_level', '', 'danger',  'N', '0', 'admin', NOW(), ''),

-- 客户等级
(3130, 1, 'S-战略', 'S', 'cs_customer_level', '', 'danger',  'N', '0', 'admin', NOW(), ''),
(3131, 2, 'A-重点', 'A', 'cs_customer_level', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3132, 3, 'B-普通', 'B', 'cs_customer_level', '', 'primary', 'Y', '0', 'admin', NOW(), ''),
(3133, 4, 'C-长尾', 'C', 'cs_customer_level', '', 'info',    'N', '0', 'admin', NOW(), ''),

-- 生命周期
(3140, 1, '潜客',   'LEAD',        'cs_lifecycle_stage', '', 'info',    'N', '0', 'admin', NOW(), ''),
(3141, 2, '活跃',   'ACTIVE',      'cs_lifecycle_stage', '', 'success', 'Y', '0', 'admin', NOW(), ''),
(3142, 3, '续费期', 'RENEWAL',     'cs_lifecycle_stage', '', 'warning', 'N', '0', 'admin', NOW(), ''),
(3143, 4, '流失预警', 'CHURN_RISK', 'cs_lifecycle_stage', '', 'danger', 'N', '0', 'admin', NOW(), ''),
(3144, 5, '已流失', 'CHURNED',     'cs_lifecycle_stage', '', 'info',    'N', '0', 'admin', NOW(), ''),

-- AI 用例
(3150, 1, '实时对话', 'CHAT',    'cs_ai_use_case', '', '', 'N', '0', 'admin', NOW(), ''),
(3151, 2, '自动小结', 'SUMMARY', 'cs_ai_use_case', '', '', 'N', '0', 'admin', NOW(), ''),
(3152, 3, '结果抽取', 'EXTRACT', 'cs_ai_use_case', '', '', 'N', '0', 'admin', NOW(), ''),
(3153, 4, '自动质检', 'QA',      'cs_ai_use_case', '', '', 'N', '0', 'admin', NOW(), ''),
(3154, 5, '向量化',   'EMBED',   'cs_ai_use_case', '', '', 'N', '0', 'admin', NOW(), '');
