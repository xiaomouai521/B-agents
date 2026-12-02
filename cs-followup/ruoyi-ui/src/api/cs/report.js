import request from '@/utils/request'

// 运营看板
export function getOverview() {
  return request({
    url: '/cs/report/overview',
    method: 'get'
  })
}

// 转人工原因
export function getHandoffReasons(days) {
  return request({
    url: '/cs/report/handoff-reasons',
    method: 'get',
    params: { days: days }
  })
}
