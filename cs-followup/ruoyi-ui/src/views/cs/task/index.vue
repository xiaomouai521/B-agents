<template>
  <div class="app-container">
    <el-form :model="query" :inline="true" size="small" class="query-form">
      <el-form-item label="任务编号">
        <el-input v-model="query.taskNo" placeholder="T2026..." clearable style="width: 180px" @keyup.enter="handleQuery" />
      </el-form-item>
      <el-form-item label="状态">
        <el-select v-model="query.status" placeholder="全部" clearable style="width: 140px">
          <el-option v-for="d in statusOptions" :key="d.value" :label="d.label" :value="d.value" />
        </el-select>
      </el-form-item>
      <el-form-item label="场景">
        <el-select v-model="query.scene" placeholder="全部" clearable style="width: 160px">
          <el-option v-for="d in sceneOptions" :key="d.value" :label="d.label" :value="d.value" />
        </el-select>
      </el-form-item>
      <el-form-item>
        <el-button type="primary" icon="Search" @click="handleQuery">搜索</el-button>
        <el-button icon="Refresh" @click="resetQuery">重置</el-button>
      </el-form-item>
    </el-form>

    <el-table v-loading="loading" :data="list" border size="small">
      <el-table-column prop="taskNo" label="任务编号" width="150" />
      <el-table-column prop="customerName" label="客户" min-width="160" show-overflow-tooltip />
      <el-table-column label="场景" width="110">
        <template #default="{ row }">
          {{ sceneLabel(row.scene) }}
        </template>
      </el-table-column>
      <el-table-column label="渠道" width="80">
        <template #default="{ row }">{{ channelLabel(row.channel) }}</template>
      </el-table-column>
      <el-table-column label="执行方" width="80">
        <template #default="{ row }">
          <el-tag size="small" :type="row.executorType === 'AI' ? 'success' : 'info'" effect="plain">
            {{ row.executorType === 'AI' ? 'AI' : '人工' }}
          </el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="seatName" label="坐席" width="90" />
      <el-table-column label="优先级" width="80">
        <template #default="{ row }">
          <el-tag size="small" :type="priorityType(row.priority)">P{{ row.priority }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column label="状态" width="100">
        <template #default="{ row }">
          <el-tag size="small" :type="statusType(row.status)">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="planAt" label="计划时间" width="150" />
      <el-table-column label="SLA" width="110">
        <template #default="{ row }">
          <span :class="slaClass(row)">{{ slaText(row) }}</span>
        </template>
      </el-table-column>
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button link type="primary" size="small" @click="openDetail(row)">详情</el-button>
          <el-button
            v-if="row.status === 'PENDING_RUN'"
            link
            type="primary"
            size="small"
            @click="handleClaim(row)"
          >领取</el-button>
          <el-button
            v-if="['PENDING_RUN', 'RUNNING'].includes(row.status)"
            link
            type="success"
            size="small"
            @click="openComplete(row)"
          >完成</el-button>
          <el-button
            v-if="['PENDING_RUN', 'RUNNING'].includes(row.status)"
            link
            type="warning"
            size="small"
            @click="openSkip(row)"
          >跳过</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-pagination
      v-model:current-page="query.pageNum"
      v-model:page-size="query.pageSize"
      :total="total"
      :page-sizes="[10, 20, 50]"
      layout="total, sizes, prev, pager, next"
      class="pagination"
      @size-change="getList"
      @current-change="getList"
    />

    <!-- 完成回访 -->
    <el-dialog v-model="completeVisible" title="提交回访结果" width="520px">
      <el-form :model="completeForm" label-width="96px">
        <el-form-item label="结果码" required>
          <el-select v-model="completeForm.resultCode" placeholder="请选择" style="width: 100%">
            <el-option label="已确认" value="CONFIRMED" />
            <el-option label="已解决" value="RESOLVED" />
            <el-option label="未解决" value="UNRESOLVED" />
            <el-option label="预约回呼" value="CALLBACK" />
            <el-option label="拒绝" value="REFUSED" />
            <el-option label="退订" value="OPT_OUT" />
          </el-select>
        </el-form-item>
        <el-form-item label="意向等级">
          <el-radio-group v-model="completeForm.intentLevel">
            <el-radio-button label="A">A</el-radio-button>
            <el-radio-button label="B">B</el-radio-button>
            <el-radio-button label="C">C</el-radio-button>
            <el-radio-button label="D">D</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="满意度">
          <el-rate v-model="completeForm.satisfaction" :max="5" show-score />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="completeForm.reason" type="textarea" :rows="3" placeholder="小结 / 下一步" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="completeVisible = false">取消</el-button>
        <el-button type="primary" @click="submitComplete">提交</el-button>
      </template>
    </el-dialog>

    <!-- 详情 -->
    <el-drawer v-model="detailVisible" title="任务详情" size="480px">
      <el-descriptions v-if="current" :column="1" border size="small">
        <el-descriptions-item label="任务编号">{{ current.taskNo }}</el-descriptions-item>
        <el-descriptions-item label="客户">{{ current.customerName }}</el-descriptions-item>
        <el-descriptions-item label="场景">{{ sceneLabel(current.scene) }}</el-descriptions-item>
        <el-descriptions-item label="状态">{{ statusLabel(current.status) }}</el-descriptions-item>
        <el-descriptions-item label="结果码">{{ current.resultCode || '-' }}</el-descriptions-item>
        <el-descriptions-item label="意向">{{ current.intentLevel || '-' }}</el-descriptions-item>
        <el-descriptions-item label="满意度">{{ current.satisfaction || '-' }}</el-descriptions-item>
        <el-descriptions-item label="备注">{{ current.remark || '-' }}</el-descriptions-item>
      </el-descriptions>
    </el-drawer>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { listTask, transitTask, skipTask, getTask } from '@/api/cs/task'

const loading = ref(false)
const list = ref([])
const total = ref(0)
const query = reactive({ pageNum: 1, pageSize: 10, taskNo: '', status: '', scene: '' })

const statusOptions = [
  { label: '待分配', value: 'PENDING_ASSIGN' },
  { label: '待执行', value: 'PENDING_RUN' },
  { label: '进行中', value: 'RUNNING' },
  { label: '已完成', value: 'DONE' },
  { label: '已跳过', value: 'SKIPPED' },
  { label: '已过期', value: 'EXPIRED' },
  { label: '已取消', value: 'CANCELLED' }
]
const sceneOptions = [
  { label: '交付确认', value: 'DELIVERY_CONFIRM' },
  { label: '服务满意度', value: 'SERVICE_CSAT' },
  { label: '续费提醒', value: 'RENEWAL' },
  { label: '流失召回', value: 'CHURN_RECOVERY' },
  { label: '投诉回访', value: 'COMPLAINT' },
  { label: '活动通知', value: 'ACTIVITY' }
]

function statusLabel(value) {
  return statusOptions.find((s) => s.value === value)?.label || value
}
function sceneLabel(value) {
  return sceneOptions.find((s) => s.value === value)?.label || value
}
function channelLabel(value) {
  return { CALL: '电话', SMS: '短信', EMAIL: '邮件', WECHAT: '企微', WHATSAPP: 'WhatsApp' }[value] || value
}
function statusType(value) {
  return {
    PENDING_ASSIGN: 'info',
    PENDING_RUN: 'primary',
    RUNNING: 'warning',
    DONE: 'success',
    SKIPPED: 'info',
    EXPIRED: 'danger',
    CANCELLED: 'info'
  }[value]
}
function priorityType(value) {
  return value >= 5 ? 'danger' : value >= 4 ? 'warning' : value >= 3 ? 'primary' : 'info'
}
function slaText(row) {
  if (!row.expireAt || row.status === 'DONE') return '-'
  const left = new Date(row.expireAt.replace(/-/g, '/')).getTime() - Date.now()
  if (left < 0) return '已超时'
  const hours = Math.floor(left / 3600000)
  return hours > 0 ? `${hours}h 剩余` : `${Math.floor(left / 60000)}m 剩余`
}
function slaClass(row) {
  return slaText(row) === '已超时' ? 'sla-danger' : 'sla-normal'
}

async function getList() {
  loading.value = true
  try {
    const res = await listTask(query)
    list.value = res.rows || []
    total.value = res.total || 0
  } finally {
    loading.value = false
  }
}
function handleQuery() {
  query.pageNum = 1
  getList()
}
function resetQuery() {
  query.taskNo = ''
  query.status = ''
  query.scene = ''
  handleQuery()
}

async function handleClaim(row) {
  await transitTask(row.id, { action: 'CLAIM' })
  ElMessage.success('已领取')
  getList()
}

const completeVisible = ref(false)
const completeForm = reactive({ id: null, resultCode: '', intentLevel: 'C', satisfaction: 0, reason: '' })
function openComplete(row) {
  Object.assign(completeForm, { id: row.id, resultCode: '', intentLevel: 'C', satisfaction: 0, reason: '' })
  completeVisible.value = true
}
async function submitComplete() {
  if (!completeForm.resultCode) {
    ElMessage.warning('请选择结果码')
    return
  }
  await transitTask(completeForm.id, {
    action: 'COMPLETE',
    resultCode: completeForm.resultCode,
    intentLevel: completeForm.intentLevel,
    satisfaction: completeForm.satisfaction,
    reason: completeForm.reason
  })
  ElMessage.success('已提交')
  completeVisible.value = false
  getList()
}

async function openSkip(row) {
  const { value } = await ElMessageBox.prompt('请填写跳过原因（必填）', '跳过任务', {
    inputValidator: (v) => (v && v.trim().length >= 2 ? true : '原因至少 2 个字')
  })
  await skipTask(row.id, { action: 'SKIP', reason: value })
  ElMessage.success('已跳过')
  getList()
}

const detailVisible = ref(false)
const current = ref(null)
async function openDetail(row) {
  const res = await getTask(row.id)
  current.value = res.data
  detailVisible.value = true
}

onMounted(getList)
</script>

<style scoped>
.query-form {
  margin-bottom: 12px;
}
.pagination {
  margin-top: 12px;
  justify-content: flex-end;
}
.sla-danger {
  color: #dc2626;
  font-weight: 600;
}
.sla-normal {
  color: #16a34a;
}
</style>
