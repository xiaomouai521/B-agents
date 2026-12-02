import request from '@/utils/request'

// 我的回访队列
export function getQueue(params) {
  return request({
    url: '/cs/workbench/queue',
    method: 'get',
    params: params
  })
}

// 今日个人数据
export function getTodayStats(params) {
  return request({
    url: '/cs/workbench/stats/today',
    method: 'get',
    params: params
  })
}
