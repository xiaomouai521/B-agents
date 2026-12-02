# B-回访 · AI 智能客服回访系统（RuoYi 版）

> 基于 **RuoYi-Vue 3.8.x**（Spring Boot 3 + JDK 17 + MyBatis + Vue3 + Element Plus）实现的 AI 回访业务模块。
> 需求与设计见 `../docs/ai-cs-followup/`，本文只讲**怎么落地**。

---

## 1. 目录

```text
cs-followup/
├── sql/
│   ├── V1__cs_schema.sql      # 71 张业务表
│   ├── V2__cs_dict.sql        # 字典（16 类，含任务状态/场景/结果码/拒绝原因…）
│   ├── V3__cs_menu.sql        # 菜单与按钮权限（3000-3099）
│   └── V4__cs_demo.sql        # 演示数据（客户/任务/通话/质检/问卷/工单）
├── ruoyi-cs/                  # 后端业务模块（新增 Maven module）
│   ├── pom.xml
│   └── src/main/
│       ├── java/com/ruoyi/cs/
│       │   ├── config/CsProperties.java          # cs.* 配置
│       │   ├── enums/TaskStatus.java             # 状态机（含合法流转表）
│       │   ├── domain/…                          # 实体（继承 BaseEntity）
│       │   ├── mapper/…                          # Mapper（XML + 注解）
│       │   ├── service/…                         # 任务服务（乐观锁流转）
│       │   ├── engine/                           # 条件求值、分配器
│       │   ├── compliance/PreDialGuard.java      # 五道拨号闸门
│       │   ├── ai/                               # AI 网关、Prompt 注册表、结果抽取
│       │   ├── controller/                       # /cs/task、/cs/workbench、/cs/report
│       │   └── job/CsSlaScanTask.java            # SLA 扫描
│       └── resources/
│           ├── mapper/cs/CsFollowupTaskMapper.xml
│           └── prompts/                          # 版本化 Prompt（extract/chat/qa）
├── ruoyi-ui/src/
│   ├── api/cs/{task,workbench,report}.js
│   └── views/cs/{dashboard,task,workbench}/
└── prototype/workbench.html   # 免构建高保真原型（浏览器直接打开）
```

---

## 2. 接入 RuoYi（5 步）

1. **拷贝模块**：把 `ruoyi-cs/` 放到 RuoYi 根目录，并在根 `pom.xml` 的 `<modules>` 中加入 `<module>ruoyi-cs</module>`。
2. **加依赖**：在 `ruoyi-admin/pom.xml` 增加：
   ```xml
   <dependency>
       <groupId>com.ruoyi</groupId>
       <artifactId>ruoyi-cs</artifactId>
       <version>${ruoyi.version}</version>
   </dependency>
   ```
3. **建表**：按顺序执行 `sql/V1` → `V2` → `V3`（`V4` 可选）。生产环境建议用 Flyway 管理。
4. **配置**：把 `application-cs.yml` 内容合并到 `ruoyi-admin/src/main/resources/application.yml`，密钥用环境变量注入。
5. **前端**：把 `ruoyi-ui/src/api/cs`、`views/cs` 拷贝到对应位置；菜单已在 `V3` 中插入，重新登录即可看到【AI回访】。

> 默认约定：`tenant_id = 0`（单租户）。所有 Mapper 由 RuoYi 的 `@MapperScan("com.ruoyi.**.mapper")` 自动扫描；
> XML 放在 `mapper/cs/` 下，被默认的 `classpath*:mapper/**/*Mapper.xml` 覆盖。

---

## 3. 配置样例

```yaml
cs:
  default-tenant-id: 0
  auto-dial-enabled: true          # 自动外呼总开关（出问题一键关）
  default-chat-model: qwen-plus
  compliance:
    require-consent: true          # 无同意记录一律拒绝拨号
    default-window-start: "09:00"
    default-window-end: "20:00"
    default-timezone: Asia/Shanghai
    max-per-day: 3
    max-per-week: 5
    min-interval-hours: 24
  ai:
    base-url: ${CS_AI_BASE_URL:https://dashscope.aliyuncs.com/compatible-mode/v1}
    api-key: ${CS_AI_API_KEY:}     # 禁止写明文到仓库
    timeout-seconds: 30
    max-retries: 2
```

---

## 4. 已实现 vs 待补

### 已实现（可直接编译运行）

| 能力 | 位置 | 说明 |
| --- | --- | --- |
| 状态机 | `TaskStatus` + `CsFollowupTaskServiceImpl` | 合法流转表 + 乐观锁 CAS + 流转日志 |
| 幂等创建 | `createTask` | `idempotent_key` 唯一索引，冲突即返回 |
| 任务列表/详情/领取/完成/跳过 | `CsFollowupTaskController` | 权限 `cs:task:*` |
| SLA 自动回收 | `CsSlaScanTask` | RuoYi `sys_job` 调用 `csSlaScanTask.expireOverdueTasks()` |
| 工作台队列 | `CsWorkbenchController` | 按登录用户反查坐席；SLA/优先级排序 |
| 运营看板 | `CsReportController` | 任务概览 + 转人工原因 |
| 策略条件求值 | `PolicyConditionEvaluator` | 字段白名单 + 9 种操作符，不拼 SQL |
| 智能分配 | `TaskAssigner` | 最少负载/固定/AI 优先，返回可解释原因 |
| **五道拨号闸门** | `PreDialGuard` | 同意/DNC/时段（被叫方时区）/频次/号码健康，全部留痕 |
| AI 网关 | `AiGatewayClient` | OpenAI 兼容、超时、重试、token 计量 |
| Prompt 版本 | `PromptRegistry` | `prompts/{code}.{version}.md` + SHA-256 |
| 结果抽取 | `ResultExtractionService` | JSON 解析 + Schema/枚举校验 + 事实出处校验，失败标 `MANUAL_REQUIRED` |
| 看板/任务/工作台页面 | `ruoyi-ui/src/views/cs` | Vue3 + Element Plus |

### 待补（按 `03-feature-breakdown.md` 迭代）

- 策略中心 UI 与条件树编辑器（后端求值器已就绪，缺 `PolicyService` 与页面）
- 话术版本发布/合规校验、流程画布
- 实时语音运行时（WebSocket 会话、ASR/TTS 编排、打断）
- CPaaS 适配器（阿里云/腾讯云/Twilio）与回调收件箱
- 质检评分卡执行器（Prompt 已就绪）、人工复核/申诉
- 问卷 H5、工单闭环、归因报表
- Outbox 投递器、Webhook、多租户拦截器

> 这些不是"设计漏项"，而是明确排在迭代 2–6；接口与表结构已预留。

---

## 5. 关键实现约束（评审必看）

1. **禁止绕过 `PreDialGuard`**：任何拨打必须走 `DialService`（待补）→ `PreDialGuard.check()`。建议加 ArchUnit 规则禁止 controller 直接依赖 `channel` 包。
2. **禁止直接改 `status`**：只能 `transit()` / `complete()`；SQL 层用 `WHERE status = 期望值` 防并发。
3. **禁止静默兜底**：抽取失败、模型超时、无知识证据时，一律转人工或标记待补录，不允许编造结果。
4. **禁止把客户输入拼进 System Prompt**：所有外部内容包在 `<untrusted>` 中，且不进入系统段。
5. **敏感字段**：`phone_e164` 建议 AES-GCM 加密存储，检索用 `phone_hash`；列表只返回脱敏值。
6. **数据权限**：当前任务列表 SQL 预留 `${params.dataScope}`；如需按部门隔离，请把 `cs_customer` 关联 `sys_dept` 后再加 `@DataScope`。

---

## 6. 快速自测

```bash
# 1. 建库
mysql -uroot -p ai_cs < sql/V1__cs_schema.sql
mysql -uroot -p ai_cs < sql/V2__cs_dict.sql
mysql -uroot -p ai_cs < sql/V3__cs_menu.sql
mysql -uroot -p ai_cs < sql/V4__cs_demo.sql

# 2. 启动 RuoYi（示例）
mvn clean package -DskipTests
java -jar ruoyi-admin/target/ruoyi-admin.jar --spring.profiles.active=druid

# 3. 打开原型（无需后端）
open prototype/workbench.html
```

预期：登录后可见【AI回访】菜单；演示库中有 10 条任务（含 AI 完成、待分配、已过期）、2 通通话与 2 条质检结果。

---

## 7. 与 B-agent（Python/FastAPI）的关系

本模块是独立的 Java 侧回访系统，不修改仓库现有 Python 服务。两者通过 API 对接：

- B-agent → 回访：客户/联系人/触达记录（`/openapi/v1/customers/sync`）
- 回访 → B-agent：`followup.completed`、`result.extracted`（Webhook）

知识库复用 B-agent 的检索能力（只读、带 ACL），不复制其数据。
