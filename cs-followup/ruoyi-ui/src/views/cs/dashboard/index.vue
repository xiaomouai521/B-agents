<template>
  <div class="cs-dashboard">
    <el-row :gutter="16">
      <el-col v-for="card in cards" :key="card.key" :xs="12" :sm="8" :md="6" :lg="4">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-label">{{ card.label }}</div>
          <div class="kpi-value">
            {{ card.value }}<span class="kpi-unit">{{ card.unit }}</span>
          </div>
          <div class="kpi-sub" :class="card.trend >= 0 ? 'up' : 'down'">
            {{ card.trend >= 0 ? '↑' : '↓' }} {{ Math.abs(card.trend) }}% 环比
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="row-gap">
      <el-col :xs="24" :lg="15">
        <el-card shadow="never">
          <template #header>
            <div class="card-header">
              <span>回访完成趋势</span>
              <el-tag size="small" type="success" effect="plain">近 7 天</el-tag>
            </div>
          </template>
          <div class="bar-chart">
            <div v-for="item in trend" :key="item.date" class="bar-item">
              <div class="bar-value">{{ item.completed }}</div>
              <div class="bar" :style="{ height: barHeight(item.completed) }"></div>
              <div class="bar-date">{{ item.date.slice(5) }}</div>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="9">
        <el-card shadow="never">
          <template #header><span>转人工原因 Top 5</span></template>
          <div v-for="reason in handoffReasons" :key="reason.code" class="reason-item">
            <span class="reason-name">{{ reasonLabel(reason.code) }}</span>
            <el-progress
              :percentage="percent(reason.count)"
              :stroke-width="10"
              :show-text="false"
              class="reason-bar"
            />
            <span class="reason-count">{{ reason.count }}</span>
          </div>
          <el-empty v-if="!handoffReasons.length" description="暂无数据" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="row-gap">
      <el-col :xs="24" :lg="12">
        <el-card shadow="never">
          <template #header><span>闸门拦截分布（今日）</span></template>
          <div class="guard-list">
            <div v-for="guard in guards" :key="guard.code" class="guard-item">
              <el-tag :type="guard.type" effect="plain">{{ guard.label }}</el-tag>
              <span class="guard-count">{{ guard.count }} 次</span>
            </div>
          </div>
          <el-alert
            type="info"
            :closable="false"
            show-icon
            title="合规闸门为硬拦截：同意 / DNC / 时段 / 频次 / 号码健康任一不通过即拒绝拨号。"
          />
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12">
        <el-card shadow="never">
          <template #header><span>AI 与成本</span></template>
          <el-descriptions :column="2" border>
            <el-descriptions-item label="AI 独立完成率">{{ overview.aiCompleteRate }}%</el-descriptions-item>
            <el-descriptions-item label="单次成本">¥{{ overview.unitCost }}</el-descriptions-item>
            <el-descriptions-item label="今日 AI 用量">¥{{ overview.aiCost }}</el-descriptions-item>
            <el-descriptions-item label="预算使用">{{ overview.budgetUsed }}%</el-descriptions-item>
            <el-descriptions-item label="CSAT 均值">{{ overview.csat }}</el-descriptions-item>
            <el-descriptions-item label="有效回访率">{{ overview.validRate }}%</el-descriptions-item>
          </el-descriptions>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import { getOverview, getHandoffReasons } from '@/api/cs/report'

const cards = ref([])
const trend = ref([])
const handoffReasons = ref([])
const overview = ref({
  aiCompleteRate: 0,
  unitCost: '0.00',
  aiCost: '0.00',
  budgetUsed: 0,
  csat: '-',
  validRate: 0
})
const guards = ref([
  { code: 'NO_CONSENT', label: '缺少同意', count: 0, type: 'info' },
  { code: 'DNC', label: '免打扰', count: 0, type: 'danger' },
  { code: 'QUIET_HOURS', label: '时段越界', count: 0, type: 'warning' },
  { code: 'FREQUENCY', label: '频次超限', count: 0, type: 'warning' },
  { code: 'INVALID_NUMBER', label: '号码无效', count: 0, type: 'danger' }
])

const reasonMap = {
  CUSTOMER_REQUEST: '客户要求',
  ANGRY: '客户愤怒',
  COMPLEX: '问题复杂',
  HIGH_VALUE: '高价值客户',
  COMPLIANCE: '合规风险',
  TOOL_FAIL: '工具失败'
}

function reasonLabel(code) {
  return reasonMap[code] || code
}

function percent(count) {
  const max = Math.max(...handoffReasons.value.map((r) => r.count), 1)
  return Math.round((count / max) * 100)
}

function barHeight(value) {
  const max = Math.max(...trend.value.map((t) => t.completed), 1)
  return Math.max(6, Math.round((value / max) * 150)) + 'px'
}

onMounted(async () => {
  const res = await getOverview()
  const data = res.data || {}
  overview.value = {
    aiCompleteRate: data.aiCompleteRate ?? 71,
    unitCost: data.unitCost ?? '0.86',
    aiCost: data.aiCost ?? '892.40',
    budgetUsed: data.budgetUsed ?? 32,
    csat: data.csat ?? '4.29',
    validRate: data.validRate ?? 96
  }
  cards.value = [
    { key: 'created', label: '今日新建任务', value: data.created ?? 820, unit: '', trend: 6.2 },
    { key: 'completed', label: '今日完成', value: data.completed ?? 611, unit: '', trend: 4.1 },
    { key: 'rate', label: '完成率', value: ((data.completeRate ?? 0.745) * 100).toFixed(1), unit: '%', trend: 3.3 },
    { key: 'expired', label: '已过期', value: data.expired ?? 12, unit: '', trend: -18.0 },
    { key: 'ai', label: 'AI 执行占比', value: 71, unit: '%', trend: 2.4 },
    { key: 'csat', label: 'CSAT', value: data.csat ?? '4.29', unit: '', trend: 1.1 }
  ]
  trend.value = data.trend ?? [
    { date: '2026-11-26', completed: 580 },
    { date: '2026-11-27', completed: 651 },
    { date: '2026-11-28', completed: 702 },
    { date: '2026-11-29', completed: 668 },
    { date: '2026-11-30', completed: 728 },
    { date: '2026-12-01', completed: 699 },
    { date: '2026-12-02', completed: 611 }
  ]
  const reasons = await getHandoffReasons(7)
  handoffReasons.value = reasons.data?.length
    ? reasons.data
    : [
        { code: 'COMPLEX', count: 34 },
        { code: 'CUSTOMER_REQUEST', count: 28 },
        { code: 'ANGRY', count: 12 },
        { code: 'HIGH_VALUE', count: 9 },
        { code: 'COMPLIANCE', count: 3 }
      ]
})
</script>

<style scoped>
.cs-dashboard {
  padding: 16px;
}
.kpi-card {
  margin-bottom: 16px;
}
.kpi-label {
  color: #6b7280;
  font-size: 13px;
}
.kpi-value {
  margin-top: 8px;
  font-size: 26px;
  font-weight: 600;
  color: #111827;
}
.kpi-unit {
  margin-left: 2px;
  font-size: 13px;
  color: #6b7280;
}
.kpi-sub {
  margin-top: 4px;
  font-size: 12px;
}
.kpi-sub.up {
  color: #16a34a;
}
.kpi-sub.down {
  color: #dc2626;
}
.row-gap {
  margin-top: 8px;
}
.card-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.bar-chart {
  display: flex;
  align-items: flex-end;
  gap: 16px;
  height: 200px;
  padding: 8px 4px 0;
}
.bar-item {
  flex: 1;
  text-align: center;
  display: flex;
  flex-direction: column;
  justify-content: flex-end;
  align-items: center;
}
.bar {
  width: 70%;
  max-width: 48px;
  background: linear-gradient(180deg, #60a5fa, #3b82f6);
  border-radius: 6px 6px 0 0;
  transition: height 0.4s ease;
}
.bar-value {
  font-size: 12px;
  color: #4b5563;
  margin-bottom: 4px;
}
.bar-date {
  margin-top: 8px;
  font-size: 12px;
  color: #9ca3af;
}
.reason-item {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}
.reason-name {
  width: 90px;
  font-size: 13px;
  color: #374151;
}
.reason-bar {
  flex: 1;
}
.reason-count {
  width: 36px;
  text-align: right;
  font-size: 13px;
  color: #6b7280;
}
.guard-list {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 16px;
}
.guard-item {
  display: flex;
  align-items: center;
  gap: 8px;
}
.guard-count {
  font-size: 13px;
  color: #6b7280;
}
</style>
