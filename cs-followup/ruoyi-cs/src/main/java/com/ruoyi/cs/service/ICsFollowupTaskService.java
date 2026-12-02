package com.ruoyi.cs.service;

import java.util.List;
import java.util.Map;

import com.ruoyi.cs.domain.CsFollowupTask;

/**
 * 回访任务服务
 *
 * @author b-followup
 */
public interface ICsFollowupTaskService
{
    CsFollowupTask selectTaskById(Long id);

    List<CsFollowupTask> selectTaskList(CsFollowupTask query);

    List<CsFollowupTask> selectWorkbenchQueue(Long seatId, int limit);

    /** 创建任务（幂等：同 idempotentKey 重复调用返回已存在任务） */
    CsFollowupTask createTask(CsFollowupTask task);

    /**
     * 状态流转。
     *
     * @param action COMPLETE/SKIP/CLAIM/EXPIRE/CANCEL/REASSIGN/RETRY
     */
    void transit(Long id, String action, String reason, Long targetSeatId);

    /** 提交回访结果 */
    void complete(Long id, CsFollowupTask result);

    /** SLA 扫描，返回被置为过期的任务数 */
    int expireOverdueTasks(int limit);

    /** 今日看板 */
    Map<String, Object> todayOverview();

    List<Map<String, Object>> handoffReasonStats(int days);
}
