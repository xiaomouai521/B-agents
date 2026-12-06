# 05 · 技术架构与 API

---

## 1. 总体架构

```mermaid
flowchart TB
    subgraph CLIENT["客户端"]
        H5["H5 / PWA<br/>移动优先，无构建链"]
        RN["React Native (Expo)<br/>iOS / Android"]
    end

    subgraph API["FastAPI 应用（kids/backend）"]
        AUTH["鉴权<br/>HMAC 令牌 + 家长 PIN"]
        LEARN["学习服务<br/>组课 / 作答 / 复习"]
        GAME["成长服务<br/>XP / 连续 / 花园 / 徽章"]
        TUTOR["AI 导师<br/>离线引擎 + LLM 适配"]
        PARENT["家长服务<br/>总览 / 周报"]
    end

    subgraph CORE["教学内核（纯函数，可单测）"]
        CUR["课程库<br/>Level → Unit → Item"]
        SRS["FSRS 简化排程<br/>stability / difficulty"]
        GAMI["习惯与游戏化规则"]
    end

    subgraph DATA["数据"]
        SQL[("SQLite（默认）<br/>PostgreSQL（生产）")]
        SEED["curriculum.json<br/>内容即代码"]
    end

    subgraph EXT["外部"]
        LLM["OpenAI 兼容网关<br/>可选"]
        SPEECH["发音评测服务<br/>Phase 2"]
    end

    H5 -->|REST /api/v1| API
    RN -->|REST /api/v1| API
    AUTH --> LEARN --> CUR
    LEARN --> SRS --> SQL
    LEARN --> GAMI --> SQL
    GAME --> GAMI
    TUTOR -->|有密钥则调用<br/>失败自动回落| LLM
    TUTOR --> CUR
    PARENT --> SQL
    CUR --- SEED
    LEARN --> SPEECH
```

**为什么 H5 不引入框架/构建链**：评审与家长演示场景需要「一条命令就能跑」。教学逻辑 100% 在后端，前端只是渲染层，后续换成 Next.js / React Native 不迁移业务。

---

## 2. 代码地图

```
kids/
├── backend/
│   ├── app/
│   │   ├── main.py           # 应用装配、静态站点、健康检查
│   │   ├── api.py            # 路由与鉴权（薄层）
│   │   ├── services.py       # 教学决策：组课/作答/完成/报告
│   │   ├── curriculum.py     # 内容模型、选项生成、课节编排
│   │   ├── srs.py            # FSRS 简化排程（纯函数）
│   │   ├── gamification.py   # XP/连续/花园/徽章/任务（纯函数）
│   │   ├── tutor.py          # 离线导师、LLM 适配、发音评分、故事
│   │   ├── db.py             # SQLite schema 与查询助手
│   │   ├── security.py       # 令牌与 PIN
│   │   └── config.py         # 环境配置
│   ├── seed/curriculum.json  # 3 级 × 4 单元内容
│   ├── tests/                # 15 个测试
│   └── requirements.txt
├── h5/                       # index.html / app.js / styles.css / manifest
└── client/                   # Expo React Native
```

**分层原则**
- `api.py` 不写业务判断；
- 教学规则集中在纯函数模块（`srs` / `gamification` / `curriculum`），便于教研参与与 A/B；
- 换数据库只改 `db.py` 的仓储函数。

---

## 3. 数据模型

| 表 | 作用 | 关键字段 |
|---|---|---|
| `families` | 家庭账户 | `code`（6 位家庭码）、`pin_hash`、`plan` |
| `children` | 孩子档案 | `age`、`level_id`、`daily_goal`、`avatar`（无真实身份信息） |
| `child_state` | 成长状态 | `xp`、`coins`、`streak_current/best`、`freezes`、`garden_points` |
| `item_state` | 每个学习项的记忆状态 | `stability`、`difficulty`、`reps`、`lapses`、`due_at`、`last_grade` |
| `sessions` | 课节 | `kind`、`status`、`plan_json`、`minutes`、`xp`、`answered` |
| `practice_events` | 作答事件（唯一事实源） | `skill`、`correct`、`grade`、`latency_ms`、`hint_used`、`is_review` |
| `badges` | 徽章 | `badge_id`、`earned_at` |
| `intentions` | 习惯计划 | `cue`、`time_of_day`、`days_json` |
| `chat_messages` | 导师对话 | `role`、`content`（可配置保留期） |
| `stories` | 生成的故事 | `theme`、`content` |
| `reports` | 周报快照 | `week`、`payload` |

**事件溯源思路**：`practice_events` 是唯一事实源，`item_state` / `child_state` 都是它的投影。任何统计口径变化都可以从事件重算。

---

## 4. API 一览（`/api/v1`）

| 方法 | 路径 | 权限 | 说明 |
|---|---|---|---|
| GET | `/health` | 公开 | 健康检查（含 LLM 在线/离线模式） |
| GET | `/content?age=` | 公开 | 级别、单元、Can-do 目标、教学理念 |
| POST | `/auth/family` | 公开 | 创建家庭，返回家庭码 + 家长令牌 |
| POST | `/auth/login` | 公开 | 家庭码 + PIN 登录 |
| GET | `/children` | 家长 | 孩子列表 |
| POST | `/children` | 家长 | 创建孩子档案 |
| POST | `/children/{id}/select` | 家长 | 换取孩子令牌（短时） |
| GET | `/me` | 孩子 | 今日状态聚合（含任务、徽章、花园） |
| GET | `/lesson/next` | 孩子 | 预览下一节 |
| POST | `/lesson/start` | 孩子 | 生成课节（`{"kind":"lesson"\|"review"}`；复习课额外返回 `steps[]` 三段式，`plan` 为 recognize/recall/produce） |
| POST | `/lesson/{sid}/answer` | 孩子 | 作答并返回反馈（含 SRS 更新；支持 `step_id`，可省 `item_id`；`client_event_id` 幂等重放） |
| POST | `/lesson/{sid}/complete` | 孩子 | 结算：XP、连续、徽章、复盘问题 |
| GET | `/review` | 孩子 | 到期复习队列（按遗忘风险排序） |
| POST | `/tutor/chat` | 孩子 | AI 导师（在线优先，失败回落离线） |
| POST | `/tutor/story` | 孩子 | 个性化故事 |
| GET | `/tutor/daily-card` | 孩子 | 每日一句 + 家长动作 |
| POST | `/tutor/pronounce` | 孩子 | 文本级发音评分与提示（离线可用） |
| GET | `/tutor/pronounce/status` | 公开 | 评测能力探测：`{provider, phoneme_level, accepted_mime, fallback}` |
| POST | `/tutor/pronounce-audio` | 孩子 | 音素级评测（需 Azure 密钥；否则 503；返回音素、词级分数与 tips） |
| GET | `/reader` | 孩子 | 当前级别的解码读物列表（含是否读过） |
| GET | `/reader/{unit_id}` | 孩子 | 读物正文 + 生词 + 理解题（不下发答案） |
| POST | `/reader/{unit_id}/answer` | 孩子 | 提交理解题答案；按天幂等，答对 +XP |
| GET | `/stories` | 孩子 | 故事书架：当前级别 4 篇 + 读过没有 + 主题 |
| GET | `/stories/{id}` | 孩子 | 故事正文（多段）+ 生词 + 理解题（不含答案） |
| POST | `/stories/{id}/answer` | 孩子 | 提交理解题答案，按天幂等 +XP |
| POST | `/redeem` | 家长 | 兑换码兑换订阅天数（叠加到现有到期时间） |
| GET | `/privacy` | 公开 | 结构化隐私政策（H5 / 客户端 / 邮件共用） |
| GET | `/parent/export/{child_id}` | 家长 | 导出孩子全部学习数据（JSON） |
| DELETE | `/parent/children/{child_id}` | 家长 | 彻底删除孩子档案及全部关联记录 |
| GET | `/metrics` | 公开 | 进程内指标：请求量、5xx、429、最慢路由 |
| POST | `/parent/children/{child_id}/age` | 家长 | 调整孩子年龄并切换级别（保留 XP / 连续 / 掌握记录） |
| GET | `/billing/plans` | 公开 | 三档定价与各自配额（H5/客户端/落地页共用） |
| GET | `/billing/me` | 家长 | 当前方案、到期天数、四项配额用量、订单记录 |
| POST | `/billing/checkout` | 家长 | 沙箱下单（`{plan, cycle}`），写入流水并立即生效 |
| POST | `/billing/cancel` | 家长 | 退订回免费版 |

### 运营后台（`/api/v1/admin`，`role=admin` 令牌）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/admin/login` | 后台密码换 admin 令牌（8 次/10 分钟限流） |
| GET | `/admin/overview` | 家庭/孩子/活跃/作答/收入/兑换码/引擎状态 |
| GET | `/admin/stats?days=14` | 按天的作答、活跃孩子、新增家庭、收入 |
| GET | `/admin/families?q=` | 家庭列表（家庭码或孩子小名搜索） |
| GET | `/admin/families/{id}` | 家庭详情：孩子、配额、订阅流水 |
| POST | `/admin/families/{id}/plan` | 人工开通/延长（写 `provider=admin` 的 0 元订单） |
| DELETE | `/admin/families/{id}` | 彻底删除家庭及全部关联数据 |
| GET | `/admin/orders` | 订单流水与有效金额 |
| GET | `/admin/redeem-codes` | 兑换码列表（未用/已用/归属家庭） |
| POST | `/admin/redeem-codes` | 批量生成（plan × days × count × 备注） |
| DELETE | `/admin/redeem-codes/{code}` | 撤销未使用的兑换码 |
| GET | `/admin/config` | 可配置项 + 当前值 + 模型状态（不返回 key） |
| PUT | `/admin/config` | 更新模型/开关/故事长度等（白名单键） |
| POST | `/admin/config/test` | 真的让模型写一段故事来验证连通 |
| GET | `/health/echo` | 公开 | 排障：服务端实际收到的请求头名称与布尔位 |
| POST | `/habits/intention` | 孩子 | 保存「如果…那么…」计划 |
| GET | `/parent/overview` | 家长 | 所有孩子的今日/本周/薄弱项 |
| GET | `/parent/report/{child_id}` | 家长 | 周报（亮点/观察/家庭活动） |
| POST | `/parent/children/{id}/goal` | 家长 | 设置每日目标 |

### 示例：作答

```http
POST /api/v1/lesson/{sid}/answer
{"item_id":"e-catsat","response":"the cat sat on a mat","mode":"speak","latency_ms":5200,"hint_used":false}
```

```json
{
  "correct": true, "expected": "The cat sat on a mat.", "zh": "猫坐在垫子上。",
  "xp": 14, "score": 92, "level": {"name_zh": "小芽", "progress": 0.42},
  "message": "基本能听懂。再慢一点，把词尾说完整。",
  "growth_tip": "你刚才是「想出来」的，不是猜的——这叫检索练习，最能让记忆变牢。",
  "tips": ["词尾 -ing 的鼻音要收住，不要吞掉 g。"],
  "new_badges": []
}
```

---

## 5. 教学算法

### 5.1 组课
```python
count = 5 | 8 | 10                      # 由每日目标决定
due   = 到期且 reps>0                    # 60%
weak  = last_grade==0 或 lapses>0        # 25%
fresh = 未学过的同级别内容                # 15%（至少 1 个）
target_difficulty = f(近 20 次正确率)     # 1-4 档
排序 = |difficulty - target| 升序         # 形成坡度
编排 = connect → input → notice → practice → produce → reflect
```

### 5.2 SRS（FSRS 简化）
- 输入：`grade ∈ {0,1,2,3}`，由「对错 + 反应时 + 是否用提示」共同决定（`grade_from_answer`）。
- 状态：`stability`（记忆稳定度，天）、`difficulty`（1-10）。
- 间隔：按目标回忆率 90% 换算 `interval = S × (R^(1/DECAY) − 1) / FACTOR`。
- 遗忘（grade=0）：`S := max(0.35, S × 0.28)`，不扣 XP。
- 队列排序：`priority = 逾期紧迫度 + 易忘程度`，新卡给中优先级以混合出现。

### 5.3 难度自适应
| 近 20 次正确率 | 目标难度 | 含义 |
|---|---|---|
| < 60% | 1 | 降低认知负荷，重建成功体验 |
| 60-78% | 2 | 保持 |
| 78-90% | 3 | 稳步上升 |
| ≥ 90% | 4 | 挑战 |

> 目标区间是 **65-80% 正确率**——太低挫败，太高无聊（desirable difficulty）。

---

## 6. AI 设计

### 6.1 双引擎
| | 离线引擎 | 在线 LLM |
|---|---|---|
| 触发 | 默认 / 无密钥 / LLM 失败 | 配置 `STARSPROUT_LLM_*` |
| 优点 | 零成本、可控、延迟低、隐私最好 | 语言更自然、能应对开放话题 |
| 缺点 | 表达有限 | 成本、延迟、安全风险 |
| 实现 | `tutor.offline_turn` | `tutor.llm_turn` + JSON 契约 |

**回落策略**：LLM 调用异常/超时/返回不符合契约 → 静默回落离线引擎，孩子无感。可用性优先于「一定要用大模型」。

### 6.2 Prompt 契约
```json
{"reply": "English reply, max 40-70 words",
 "reply_zh": "one short Chinese support line",
 "target_words": ["max", "3"],
 "question": "one open question"}
```
硬约束（`SYSTEM_PROMPT`）：不超过 2 个新词、必须以开放问题结尾、不索取个人信息、不自称人类、不安全话题重定向、表扬努力不表扬天赋。

### 6.3 发音评测路线
| 阶段 | 方案 | 精度 | 成本 |
|---|---|---|---|
| **现在（MVP）** | ASR 文本 + 编辑距离 + 汉语母语者难点提示 | 低（只能判断词是否被识别） | 0 |
| Phase 2 | Azure Pronunciation Assessment / 讯飞语音评测（音素级 GOP、流利度、韵律） | 中高 | ~¥0.01-0.03/次 |
| Phase 3 | 自建 Kaldi/Whisper + GOP 打分 + 儿童语音微调 | 高（需数据） | 固定成本 |

**诚实标注**：当前实现是「文本级比对」，用于验证交互与反馈链路，不能作为发音好坏的科学结论。UI 与文档均已标注。

### 6.4 成本控制
- 每轮对话限制 tokens（`max_tokens=320`），历史只带最近 6 轮；
- 自由对话每日 20 轮上限；
- 相同问题命中缓存（Phase 2）；
- 轻量模型做日常对话，复杂任务（故事）可用更强模型；
- 预估：日常用户 ¥0.5-3/月，重度用户 ¥8-15/月。

---

## 7. 安全与隐私

| 面 | 现状 | 生产要求 |
|---|---|---|
| 鉴权 | HMAC 签名令牌（12h）+ 家长 PIN | 换 Argon2 + HttpOnly Cookie + 刷新令牌 + 设备绑定 |
| PIN 存储 | PBKDF2-SHA256（12 万次） | 同上，加盐随机化 + 登录限速锁定 |
| 越权 | 所有孩子资源按 `child_id` 过滤；家长资源校验 `family_id` | 增加组织级租户隔离与审计日志 |
| 内容安全 | 话题白名单、长度限制、个人信息索取拦截 | 接入内容审核 API（文本+图片）+ 人工抽检 |
| 数据保留 | 对话可按需清除 | 提供导出/删除 API，保留期默认 90 天 |
| 传输 | HTTPS（部署层） | HSTS、CSP、证书固定（客户端） |
| 儿童标识 | 不采集真实身份 | 监护人同意记录（版本化） |
| 限流 | 进程内滑窗（登录 10/10min、注册 60/h、对话 40/h、作答 150/min） | 换 Redis 分布式计数 + IP 信誉 |
| 会话完整性 | 只能作答本节计划内的题，单题上限 2 次 | 保留审计，异常行为告警 |
| 数据可信 | 客户端上报时长按 `1.5×题数+1` 分钟夹紧 | 由服务端记录的真实时间取代 |

**反滥用守卫（已实现，见 `ratelimit.py` 与 `services.answer/complete_session`）**
1. 登录/注册/对话/作答四类限流，拒绝时返回 `Retry-After`；
2. 作答必须属于本节计划，单题最多 2 次——既保留「改错」机会，又阻断刷 XP；
3. 结算时长由服务端夹紧，客户端无法通过 `minutes` 虚报屏幕时间；
4. 对话日限额收敛到唯一判定点（`_assert_chat_allowed`），离线/在线两条路径一致。

**已知演示局限（必须在生产前修）**
1. `SECRET` 默认值仅用于开发；
2. CORS 目前 `*`；
3. SQLite 单文件，不适合并发写；
4. 无速率限制（登录/聊天需限流）；
5. 令牌无法主动吊销。

---

## 8. 扩展到生产

| 维度 | 动作 |
|---|---|
| 数据库 | SQLite → PostgreSQL；`item_state` 加 `(child_id, due_at)` 索引；`practice_events` 按月分区 |
| 缓存/队列 | Redis 做会话、限流、排行榜（若有）；Celery 做周报生成、推送、内容审核 |
| 水平扩展 | API 无状态（令牌自包含），直接多副本 |
| 媒体 | 预生成音频放对象存储 + CDN（避免依赖系统 TTS 音色） |
| 观测 | OpenTelemetry：请求时延、LLM 时延/成本、错误率；业务指标用事件表出 |
| 灰度 | 课程内容带 `version`，支持按家庭灰度 |
| 容灾 | 每日备份 + 恢复演练；LLM 多供应商自动切换 |

---

## 9. 测试与评测

**自动化（当前）**
```bash
cd kids/backend && pytest -q      # 15 passed
```
覆盖：鉴权与越权、课节流程、错答仍计分、复习队列、导师支架与提问、发音阈值、故事个性化、家长报告、意图保存、SRS 间隔增长/遗忘收缩、等级映射。

**教学效果评测（待建）**
1. **离线回放**：用历史事件重跑组课算法，比较不同参数对「掌握率」的影响。
2. **A/B**：按家庭哈希分组，指标见 `03` 第 7 节。
3. **外部效度**：与剑桥 Starters/Movers 口语任务做前后测（n≥60，含对照组）。

---

## 10. 部署

```bash
# 本地 / 演示
cd kids/backend
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
# H5: http://localhost:8080   API 文档: http://localhost:8080/docs
```

```dockerfile
# 建议的生产镜像（多阶段）
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
ENV STARSPROUT_DATA_DIR=/data
EXPOSE 8080
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8080","--workers","2"]
```

环境变量见 `kids/backend/.env.example`（含 LLM 与数据目录配置）。
