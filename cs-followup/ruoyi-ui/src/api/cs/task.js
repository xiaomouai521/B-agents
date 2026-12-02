import request from '@/utils/request'

// 回访任务列表
export function listTask(query) {
  return request({
    url: '/cs/task/list',
    method: 'get',
    params: query
  })
}

// 任务详情
export function getTask(id) {
  return request({
    url: '/cs/task/' + id,
    method: 'get'
  })
}

// 新建任务
export function addTask(data) {
  return request({
    url: '/cs/task',
    method: 'post',
    data: data
  })
}

// 状态流转 / 提交结果
export function transitTask(id, data) {
  return request({
    url: '/cs/task/' + id + '/status',
    method: 'put',
    data: data
  })
}

// 跳过任务
export function skipTask(id, data) {
  return request({
    url: '/cs/task/' + id + '/skip',
    method: 'post',
    data: data
  })
}
