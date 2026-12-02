<template>
  <div class="workbench">
    <!-- 左：我的队列 -->
    <aside class="pane queue-pane">
      <div class="pane-head">
        <span>我的队列</span>
        <el-tag size="small" effect="plain">{{ tasks.length }}</el-tag>
      </div>
      <el-input v-model="keyword" size="small" placeholder="搜索客户/任务号" clearable class="queue-search" />
      <div class="queue-list">
        <div
          v-for="task in filteredTasks"
          :key="task.id"
          class="queue-item"
          :class="{ active: current && current.id === task.id }"
          @click="selectTask(task)"
        >
          <div class="queue-top">
            <span class="queue-name">{{ task.customerName || '未知客户' }}</span>
            <el-tag size="small" :type="priorityType(task.priority)">P{{ task.priority }}</el-tag>
          </div>
          <div class="queue-meta">
            <span>{{ sceneLabel(task.scene) }}</span>
            <span>·</span>
            <span>{{ task.channel === 'CALL' ? '电话' : '短信' }}</span>
            <span class="queue-sla" :class="slaClass(task)">{{ slaText(task) }}</span>
          </div>
          <div class="queue-sub">{{ task.remark || '等待回访' }}</div>
        </div>
        <el-empty v-if="!filteredTasks.length" description="暂无待办" :image-size="70" />
      </div>
    </aside>

    <!-- 中：客户 360 + 通话 -->
    <main class="pane main-pane">
      <div class="customer-head">
        <div>
          <div class="customer-name">
            {{ customer.name }}
            <el-tag size="small" type="danger" effect="plain">{{ customer.level }}</el-tag>
            <el-tag size="small" type="warning" effect="plain">{{ lifecycleLabel(customer.lifecycleStage) }}</el-tag>
          </div>
          <div class="customer-meta">
            {{ customer.customerNo }} · {{ customer.phone }} · 健康分
            <span :class="healthClass(customer.healthScore)">{{ customer.healthScore }}</span>
          </div>
        </div>
        <div class="customer-actions">
          <el-button v-if="!inCall" type="primary" size="small" @click="startCall">发起 AI 外呼</el-button>
          <template v-else>
            <el-button type="danger" size="small" plain @click="endCall">挂机</el-button>
            <el-button size="small" @click="handoff">转人工</el-button>
          </template>
        </div>
      </div>

      <el-row :gutter="12" class="metric-row">
        <el-col :span="6"><div class="metric"><div class="metric-label">累计订单</div><div class="metric-value">{{ customer.orderCount }}</div></div></el-col>
        <el-col :span="6"><div class="metric"><div class="metric-label">合同金额</div><div class="metric-value">¥{{ customer.amount }}</div></div></el-col>
        <el-col :span="6"><div class="metric"><div class="metric-label">未闭环工单</div><div class="metric-value">{{ customer.openTickets }}</div></div></el-col>
        <el-col :span="6"><div class="metric"><div class="metric-label">上次回访</div><div class="metric-value small">{{ customer.lastFollowupAt }}</div></div></el-col>
      </el-row>

      <el-tabs v-model="tab" class="main-tabs">
        <el-tab-pane label="通话实时" name="call">
          <div class="call-status">
            <span class="dot" :class="inCall ? 'live' : 'idle'"></span>
            {{ inCall ? '通话中 · 实时转写' : '未开始通话' }}
            <span v-if="inCall" class="call-timer">{{ callTimer }}</span>
          </div>
          <div class="transcript">
            <div v-for="(turn, index) in transcript" :key="index" class="turn" :class="turn.speaker.toLowerCase()">
              <div class="turn-role">{{ roleLabel(turn.speaker) }}</div>
              <div class="turn-text">{{ turn.text }}</div>
              <div class="turn-time">{{ turn.time }}</div>
            </div>
            <el-empty v-if="!transcript.length" description="尚未产生对话" :image-size="60" />
          </div>
        </el-tab-pane>
        <el-tab-pane label="最近通话" name="history">
          <div v-for="call in history" :key="call.id" class="history-item">
            <div class="history-head">
              <span>{{ call.at }}</span>
              <el-tag size="small" :type="call.sentiment === 'POSITIVE' ? 'success' : 'info'" effect="plain">
                {{ call.intent }}
              </el-tag>
            </div>
            <div class="history-summary">{{ call.summary }}</div>
          </div>
        </el-tab-pane>
        <el-tab-pane label="工单与订单" name="biz">
          <el-table :data="customer.bizList" size="small" border>
            <el-table-column prop="type" label="类型" width="80" />
            <el-table-column prop="no" label="单号" width="150" />
            <el-table-column prop="status" label="状态" width="100" />
            <el-table-column prop="amount" label="金额" width="100" />
            <el-table-column prop="at" label="时间" />
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </main>

    <!-- 右：AI 助手 -->
    <aside class="pane assist-pane">
      <div class="pane-head">
        <span>AI 实时助手</span>
        <el-tag size="small" type="success" effect="plain">在线</el-tag>
      </div>

      <div class="assist-block">
        <div class="assist-title">当前话术节点</div>
        <div class="script-node">
          <div class="script-step done">① 开场与身份披露</div>
          <div class="script-step done">② 身份/订单核验</div>
          <div class="script-step current">③ 交付确认</div>
          <div class="script-step">④ 满意度评分</div>
          <div class="script-step">⑤ 结束与退订提示</div>
        </div>
      </div>

      <div class="assist-block">
        <div class="assist-title">合规提示</div>
        <el-alert type="warning" :closable="false" show-icon title="检测到“优惠”相关提问，请勿直接承诺折扣，转客户经理确认。" />
      </div>

      <div class="assist-block">
        <div class="assist-title">推荐下一步</div>
        <div class="suggest-card">
          <div class="suggest-text">客户主动询问续费优惠，建议标记意向 B 并创建续费商机。</div>
          <div class="suggest-actions">
            <el-button size="small" type="primary" plain>采用</el-button>
            <el-button size="small" plain>忽略</el-button>
          </div>
        </div>
      </div>

      <div class="assist-block">
        <div class="assist-title">AI 小结草稿</div>
        <div class="summary-draft">
          客户确认订单完好签收，交付体验评分 4 分；主动询问续费优惠，需客户经理跟进。
        </div>
        <el-button size="small" type="primary" class="full-btn" :disabled="!inCall" @click="adoptSummary">
          采纳并结束
        </el-button>
      </div>

      <div class="assist-block">
        <div class="assist-title">快捷操作</div>
        <div class="quick-actions">
          <el-button size="small" plain @click="message('已创建工单 TK20261202001')">建工单</el-button>
          <el-button size="small" plain @click="message('已预约 2 小时后回呼')">预约回呼</el-button>
          <el-button size="small" plain @click="message('已发送短信')">发短信</el-button>
        </div>
      </div>
    </aside>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import { getQueue } from '@/api/cs/workbench'
import { transitTask } from '@/api/cs/task'

const keyword = ref('')
const tasks = ref([])
const current = ref(null)
const tab = ref('call')
const inCall = ref(false)
const callTimer = ref('00:00')
const transcript = ref([])
const timerHandle = ref(null)

const demoTasks = [
  { id: 10004, customerName: '北京知行咨询', scene: 'CHURN_RECOVERY', channel: 'CALL', priority: 5, status: 'RUNNING', expireAt: '2026-12-02 18:00:00', remark: '连续 14 天未活跃，高优先级挽留' },
  { id: 10003, customerName: '广州南洋智造', scene: 'SERVICE_CSAT', channel: 'CALL', priority: 4, status: 'PENDING_RUN', expireAt: '2026-12-02 16:00:00', remark: '工单关后满意度回访' },
  { id: 10009, customerName: '上海恒晟贸易有限公司', scene: 'RENEWAL', channel: 'CALL', priority: 5, status: 'PENDING_RUN', expireAt: '2026-12-03 12:00:00', remark: '合同 12 月到期' },
  { id: 10008, customerName: 'Acme Supply Co.', scene: 'DELIVERY_CONFIRM', channel: 'CALL', priority: 3, status: 'PENDING_RUN', expireAt: '2026-12-03 20:00:00', remark: 'US 客户，注意本地时段' },
  { id: 10006, customerName: '成都锦里文旅', scene: 'DELIVERY_CONFIRM', channel: 'SMS', priority: 2, status: 'PENDING_RUN', expireAt: '2026-12-03 10:00:00', remark: '短信先行' }
]

const customer = ref({
  name: '北京知行咨询',
  customerNo: 'C-2026-0133',
  level: 'B',
  lifecycleStage: 'CHURN_RISK',
  phone: '138****0133',
  healthScore: 28,
  orderCount: 6,
  amount: '86,400',
  openTickets: 1,
  lastFollowupAt: '2026-10-18',
  bizList: [
    { type: '订单', no: 'SO20260910012', status: '已签收', amount: '¥12,800', at: '2026-09-10' },
    { type: '工单', no: 'TK20261128003', status: '处理中', amount: '-', at: '2026-11-28' },
    { type: '合同', no: 'CT20241201007', status: '12-31 到期', amount: '¥86,400', at: '2024-12-01' }
  ]
})

const history = ref([
  { id: 1, at: '2026-10-18 10:20', intent: 'B-需跟进', sentiment: 'POSITIVE', summary: '客户反馈使用正常，询问新功能上线时间' },
  { id: 2, at: '2026-09-12 15:05', intent: 'C-中立', sentiment: 'NEUTRAL', summary: '交付确认完成，满意度 4 分' }
])

const filteredTasks = computed(() => {
  const kw = keyword.value.trim()
  if (!kw) return tasks.value
  return tasks.value.filter((t) => (t.customerName + t.id).includes(kw))
})

function priorityType(value) {
  return value >= 5 ? 'danger' : value >= 4 ? 'warning' : 'primary'
}
function sceneLabel(value) {
  return {
    DELIVERY_CONFIRM: '交付确认',
    SERVICE_CSAT: '服务满意度',
    RENEWAL: '续费提醒',
    CHURN_RECOVERY: '流失召回',
    COMPLAINT: '投诉回访',
    ACTIVITY: '活动通知'
  }[value] || value
}
function lifecycleLabel(value) {
  return { LEAD: '潜客', ACTIVE: '活跃', RENEWAL: '续费期', CHURN_RISK: '流失预警', CHURNED: '已流失' }[value] || value
}
function healthClass(score) {
  return score >= 70 ? 'health-good' : score >= 40 ? 'health-mid' : 'health-bad'
}
function slaText(task) {
  if (task.status === 'DONE') return '-'
  const diff = new Date(task.expireAt.replace(/-/g, '/')).getTime() - Date.now()
  if (diff < 0) return '已超时'
  const m = Math.floor(diff / 60000)
  return m > 60 ? `${Math.floor(m / 60)}h 剩余` : `${m}m 剩余`
}
function slaClass(task) {
  return slaText(task) === '已超时' ? 'sla-bad' : 'sla-ok'
}
function roleLabel(speaker) {
  return { AI: 'AI 助理', CUSTOMER: '客户', AGENT: '坐席' }[speaker] || speaker
}

function selectTask(task) {
  current.value = task
  ElMessage.info(`已切换到 ${task.customerName}`)
}

function startCall() {
  inCall.value = true
  transcript.value = [
    { speaker: 'AI', text: '您好，我是知行咨询的智能助理小回，本次通话会全程录音，您看方便吗？', time: '00:02' },
    { speaker: 'CUSTOMER', text: '可以，你说。', time: '00:07' }
  ]
  let seconds = 8
  timerHandle.value = setInterval(() => {
    seconds += 1
    const mm = String(Math.floor(seconds / 60)).padStart(2, '0')
    const ss = String(seconds % 60).padStart(2, '0')
    callTimer.value = `${mm}:${ss}`
    if (seconds === 14) {
      transcript.value.push({
        speaker: 'CUSTOMER',
        text: '最近系统老是登录不上，老师们意见比较大。',
        time: '00:14'
      })
    }
    if (seconds === 22) {
      transcript.value.push({
        speaker: 'AI',
        text: '非常抱歉给您带来不便，我先帮您登记技术工单，稍后工程师联系您。',
        time: '00:22'
      })
    }
  }, 1000)
}

function endCall() {
  inCall.value = false
  clearInterval(timerHandle.value)
  ElMessage.success('通话已结束，AI 正在生成小结')
}

async function handoff() {
  await transitTask(10004, { action: 'CLAIM' }).catch(() => {})
  ElMessage.warning('已转人工，并已附结构化摘要卡')
}

function adoptSummary() {
  endCall()
  ElMessage.success('已采纳小结，任务完成')
}

function message(text) {
  ElMessage.success(text)
}

onMounted(async () => {
  try {
    const res = await getQueue({ limit: 50 })
    const data = res.data || {}
    tasks.value = data.tasks?.length ? data.tasks : demoTasks
  } catch (e) {
    tasks.value = demoTasks
  }
  current.value = tasks.value[0] || null
})
</script>

<style scoped>
.workbench {
  display: grid;
  grid-template-columns: 280px minmax(0, 1fr) 320px;
  gap: 12px;
  padding: 12px;
  height: calc(100vh - 100px);
  background: #f5f7fa;
  box-sizing: border-box;
}
.pane {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 10px;
  padding: 12px;
  overflow: auto;
}
.pane-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-weight: 600;
  font-size: 14px;
  margin-bottom: 10px;
}
.queue-search {
  margin-bottom: 8px;
}
.queue-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.queue-item {
  border: 1px solid #eef0f3;
  border-radius: 8px;
  padding: 10px;
  cursor: pointer;
  transition: all 0.2s;
}
.queue-item:hover {
  border-color: #bfdbfe;
  background: #f8fbff;
}
.queue-item.active {
  border-color: #3b82f6;
  background: #eff6ff;
}
.queue-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.queue-name {
  font-size: 14px;
  font-weight: 600;
  color: #111827;
}
.queue-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 6px;
  font-size: 12px;
  color: #6b7280;
}
.queue-sla {
  margin-left: auto;
}
.sla-bad {
  color: #dc2626;
  font-weight: 600;
}
.sla-ok {
  color: #16a34a;
}
.queue-sub {
  margin-top: 6px;
  font-size: 12px;
  color: #9ca3af;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.customer-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
}
.customer-name {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 18px;
  font-weight: 600;
}
.customer-meta {
  margin-top: 6px;
  font-size: 12px;
  color: #6b7280;
}
.health-good {
  color: #16a34a;
}
.health-mid {
  color: #d97706;
}
.health-bad {
  color: #dc2626;
  font-weight: 600;
}
.metric-row {
  margin-top: 12px;
}
.metric {
  background: #f9fafb;
  border-radius: 8px;
  padding: 10px;
}
.metric-label {
  font-size: 12px;
  color: #6b7280;
}
.metric-value {
  margin-top: 4px;
  font-size: 18px;
  font-weight: 600;
}
.metric-value.small {
  font-size: 13px;
}
.main-tabs {
  margin-top: 10px;
}
.call-status {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #374151;
  margin-bottom: 10px;
}
.dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  display: inline-block;
}
.dot.live {
  background: #22c55e;
  box-shadow: 0 0 0 4px rgba(34, 197, 94, 0.15);
}
.dot.idle {
  background: #9ca3af;
}
.call-timer {
  margin-left: auto;
  font-family: ui-monospace, monospace;
  color: #4b5563;
}
.transcript {
  max-height: 380px;
  overflow: auto;
  padding-right: 4px;
}
.turn {
  margin-bottom: 12px;
  padding: 8px 10px;
  border-radius: 8px;
  background: #f9fafb;
}
.turn.customer {
  background: #eff6ff;
}
.turn.ai {
  background: #f3f4f6;
}
.turn-role {
  font-size: 11px;
  color: #6b7280;
  margin-bottom: 4px;
}
.turn-text {
  font-size: 13px;
  color: #111827;
  line-height: 1.6;
}
.turn-time {
  margin-top: 4px;
  font-size: 11px;
  color: #9ca3af;
  text-align: right;
}
.history-item {
  border-bottom: 1px dashed #e5e7eb;
  padding: 10px 0;
}
.history-head {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: #6b7280;
}
.history-summary {
  margin-top: 6px;
  font-size: 13px;
  color: #374151;
}
.assist-block {
  margin-bottom: 16px;
}
.assist-title {
  font-size: 13px;
  font-weight: 600;
  color: #111827;
  margin-bottom: 8px;
}
.script-node {
  border-left: 2px solid #e5e7eb;
  padding-left: 10px;
}
.script-step {
  font-size: 12px;
  color: #9ca3af;
  padding: 5px 0;
}
.script-step.done {
  color: #16a34a;
}
.script-step.current {
  color: #2563eb;
  font-weight: 600;
}
.suggest-card {
  background: #f0f9ff;
  border: 1px solid #bae6fd;
  border-radius: 8px;
  padding: 10px;
}
.suggest-text {
  font-size: 13px;
  color: #0c4a6e;
  line-height: 1.6;
}
.suggest-actions {
  margin-top: 8px;
  display: flex;
  gap: 8px;
}
.summary-draft {
  background: #f9fafb;
  border-radius: 8px;
  padding: 10px;
  font-size: 13px;
  color: #374151;
  line-height: 1.6;
}
.full-btn {
  width: 100%;
  margin-top: 8px;
}
.quick-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
@media (max-width: 1280px) {
  .workbench {
    grid-template-columns: 240px minmax(0, 1fr);
  }
  .assist-pane {
    display: none;
  }
}
</style>
