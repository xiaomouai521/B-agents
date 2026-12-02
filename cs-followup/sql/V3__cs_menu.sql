-- =====================================================================
-- 菜单与按钮权限（RuoYi sys_menu）
-- 菜单 ID 从 3000 起，避免与 RuoYi 内置菜单冲突
-- 说明：显式列出列名，兼容不同 RuoYi 3.8.x 小版本的列差异
--      component 路径对应 ruoyi-ui/src/views 下的实际文件
-- =====================================================================
DELETE FROM sys_menu WHERE menu_id BETWEEN 3000 AND 3099;

INSERT INTO sys_menu
(menu_id, menu_name, parent_id, order_num, path, component, query, is_frame, is_cache, menu_type, visible, status, perms, icon, create_by, create_time, update_by, update_time, remark)
VALUES
-- 一级目录
(3000, 'AI回访',   0,    5,  'cs',         NULL,                    '', 1, 0, 'M', '0', '0', '',                       'phone',        'admin', NOW(), '', NULL, 'AI智能客服回访系统'),
-- 直达页
(3001, '运营看板', 3000, 1,  'dashboard',  'cs/dashboard/index',    '', 1, 0, 'C', '0', '0', 'cs:report:overview',     'dashboard',    'admin', NOW(), '', NULL, ''),
(3002, '坐席工作台', 3000, 2, 'workbench', 'cs/workbench/index',    '', 1, 0, 'C', '0', '0', 'cs:workbench:view',      'peoples',      'admin', NOW(), '', NULL, ''),
-- 客户中心
(3010, '客户中心', 3000, 3,  'customer',   NULL,                    '', 1, 0, 'M', '0', '0', '',                       'user',         'admin', NOW(), '', NULL, ''),
(3011, '客户列表', 3010, 1,  'index',      'cs/customer/index',     '', 1, 0, 'C', '0', '0', 'cs:customer:list',       'user',         'admin', NOW(), '', NULL, ''),
(3012, '标签管理', 3010, 2,  'tag',        'cs/customer/tag',       '', 1, 0, 'C', '0', '0', 'cs:tag:list',            'star',         'admin', NOW(), '', NULL, ''),
-- 回访运营
(3020, '回访运营', 3000, 4,  'operation',  NULL,                    '', 1, 0, 'M', '0', '0', '',                       'form',         'admin', NOW(), '', NULL, ''),
(3021, '回访策略', 3020, 1,  'policy',     'cs/policy/index',       '', 1, 0, 'C', '0', '0', 'cs:policy:list',         'tree',         'admin', NOW(), '', NULL, ''),
(3022, '回访任务', 3020, 2,  'task',       'cs/task/index',         '', 1, 0, 'C', '0', '0', 'cs:task:list',           'list',         'admin', NOW(), '', NULL, ''),
(3023, '外呼活动', 3020, 3,  'campaign',   'cs/call/campaign',      '', 1, 0, 'C', '0', '0', 'cs:call:campaign',       'phone',        'admin', NOW(), '', NULL, ''),
(3024, '话术模板', 3020, 4,  'script',     'cs/script/index',       '', 1, 0, 'C', '0', '0', 'cs:script:list',         'documentation','admin', NOW(), '', NULL, ''),
-- 质检中心
(3030, '质检中心', 3000, 5,  'qa',         NULL,                    '', 1, 0, 'M', '0', '0', '',                       'validCode',    'admin', NOW(), '', NULL, ''),
(3031, '质检结果', 3030, 1,  'result',     'cs/qa/result',          '', 1, 0, 'C', '0', '0', 'cs:qa:list',             'check',        'admin', NOW(), '', NULL, ''),
(3032, '评分卡',   3030, 2,  'scorecard',  'cs/qa/scorecard',       '', 1, 0, 'C', '0', '0', 'cs:qa:config',           'edit',         'admin', NOW(), '', NULL, ''),
(3033, '申诉处理', 3030, 3,  'appeal',     'cs/qa/appeal',          '', 1, 0, 'C', '0', '0', 'cs:qa:appeal',           'message',      'admin', NOW(), '', NULL, ''),
-- 体验管理
(3040, '体验管理', 3000, 6,  'survey',     NULL,                    '', 1, 0, 'M', '0', '0', '',                       'tab',          'admin', NOW(), '', NULL, ''),
(3041, '问卷管理', 3040, 1,  'index',      'cs/survey/index',       '', 1, 0, 'C', '0', '0', 'cs:survey:list',         'form',         'admin', NOW(), '', NULL, ''),
(3042, '答卷分析', 3040, 2,  'stats',      'cs/survey/stats',       '', 1, 0, 'C', '0', '0', 'cs:survey:query',        'chart',        'admin', NOW(), '', NULL, ''),
-- 工单闭环
(3050, '工单闭环', 3000, 7,  'ticket',     'cs/ticket/index',       '', 1, 0, 'C', '0', '0', 'cs:ticket:list',         'clipboard',    'admin', NOW(), '', NULL, ''),
-- 合规中心
(3060, '合规中心', 3000, 8,  'compliance', NULL,                    '', 1, 0, 'M', '0', '0', '',                       'lock',         'admin', NOW(), '', NULL, ''),
(3061, '同意管理', 3060, 1,  'consent',    'cs/compliance/consent', '', 1, 0, 'C', '0', '0', 'cs:consent:list',        'checkbox',     'admin', NOW(), '', NULL, ''),
(3062, '抑制名单', 3060, 2,  'dnc',        'cs/compliance/dnc',     '', 1, 0, 'C', '0', '0', 'cs:dnc:list',            'lock',         'admin', NOW(), '', NULL, ''),
(3063, '地区策略', 3060, 3,  'policy',     'cs/compliance/policy',  '', 1, 0, 'C', '0', '0', 'cs:compliance:config',   'guide',        'admin', NOW(), '', NULL, ''),
(3064, '审计日志', 3060, 4,  'audit',      'cs/compliance/audit',   '', 1, 0, 'C', '0', '0', 'cs:audit:list',          'log',          'admin', NOW(), '', NULL, ''),
-- 报表分析
(3070, '报表分析', 3000, 9,  'report',     NULL,                    '', 1, 0, 'M', '0', '0', '',                       'chart',        'admin', NOW(), '', NULL, ''),
(3071, '坐席绩效', 3070, 1,  'agent',      'cs/report/agent',       '', 1, 0, 'C', '0', '0', 'cs:report:agent',        'peoples',      'admin', NOW(), '', NULL, ''),
(3072, '策略效果', 3070, 2,  'policy',     'cs/report/policy',      '', 1, 0, 'C', '0', '0', 'cs:report:policy',       'guide',        'admin', NOW(), '', NULL, ''),
(3073, '收入归因', 3070, 3,  'attribution','cs/report/attribution', '', 1, 0, 'C', '0', '0', 'cs:report:attribution',  'money',        'admin', NOW(), '', NULL, ''),
-- 回访配置
(3080, '回访配置', 3000, 10, 'config',     NULL,                    '', 1, 0, 'M', '0', '0', '',                       'tool',         'admin', NOW(), '', NULL, ''),
(3081, '坐席管理', 3080, 1,  'seat',       'cs/config/seat',        '', 1, 0, 'C', '0', '0', 'cs:seat:list',           'peoples',      'admin', NOW(), '', NULL, ''),
(3082, 'AI配置',   3080, 2,  'ai',         'cs/config/ai',          '', 1, 0, 'C', '0', '0', 'cs:ai:config',           'component',    'admin', NOW(), '', NULL, ''),
(3083, '开放平台', 3080, 3,  'open',       'cs/config/open',        '', 1, 0, 'C', '0', '0', 'cs:open:list',           'link',         'admin', NOW(), '', NULL, ''),
-- 按钮权限
(3090, '任务查询',     3022, 1, '', '', '', 1, 0, 'F', '0', '0', 'cs:task:query',           '#', 'admin', NOW(), '', NULL, ''),
(3091, '任务新增',     3022, 2, '', '', '', 1, 0, 'F', '0', '0', 'cs:task:add',             '#', 'admin', NOW(), '', NULL, ''),
(3092, '任务改派',     3022, 3, '', '', '', 1, 0, 'F', '0', '0', 'cs:task:assign',          '#', 'admin', NOW(), '', NULL, ''),
(3093, '任务导出',     3022, 4, '', '', '', 1, 0, 'F', '0', '0', 'cs:task:export',          '#', 'admin', NOW(), '', NULL, ''),
(3094, '任务编辑',     3022, 5, '', '', '', 1, 0, 'F', '0', '0', 'cs:task:edit',            '#', 'admin', NOW(), '', NULL, ''),
(3095, '敏感号码查看', 3011, 1, '', '', '', 1, 0, 'F', '0', '0', 'cs:customer:sensitive',   '#', 'admin', NOW(), '', NULL, ''),
(3096, '质检复核',     3031, 1, '', '', '', 1, 0, 'F', '0', '0', 'cs:qa:review',            '#', 'admin', NOW(), '', NULL, ''),
(3097, '手动拨号',     3002, 1, '', '', '', 1, 0, 'F', '0', '0', 'cs:call:dial',            '#', 'admin', NOW(), '', NULL, '');

-- 可选：给"客服主管"角色授权（role_id 需按实际环境调整，默认注释避免产生孤儿数据）
-- INSERT INTO sys_role_menu (role_id, menu_id)
-- SELECT 100, menu_id FROM sys_menu WHERE menu_id BETWEEN 3000 AND 3099;
