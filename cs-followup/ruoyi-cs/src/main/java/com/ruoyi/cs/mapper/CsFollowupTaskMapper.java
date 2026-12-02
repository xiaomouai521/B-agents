package com.ruoyi.cs.mapper;

import java.util.Date;
import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Param;

import com.ruoyi.cs.domain.CsFollowupTask;

/**
 * 回访任务 Mapper
 *
 * @author b-followup
 */
public interface CsFollowupTaskMapper
{
    CsFollowupTask selectTaskById(@Param("id") Long id, @Param("tenantId") Long tenantId);

    List<CsFollowupTask> selectTaskList(CsFollowupTask query);

    /** 工作台队列：按 SLA / 优先级排序 */
    List<CsFollowupTask> selectWorkbenchQueue(@Param("tenantId") Long tenantId,
                                             @Param("seatId") Long seatId,
                                             @Param("statusList") List<String> statusList,
                                             @Param("limit") int limit);

    int insertTask(CsFollowupTask task);

    /**
     * 乐观锁状态流转：只有当前状态与期望状态一致时才更新。
     *
     * @return 影响行数，0 表示并发冲突
     */
    int updateStatusCas(@Param("id") Long id,
                        @Param("tenantId") Long tenantId,
                        @Param("expectStatus") String expectStatus,
                        @Param("targetStatus") String targetStatus,
                        @Param("seatId") Long seatId,
                        @Param("updateBy") String updateBy);

    int updateTaskResult(CsFollowupTask task);

    int incrementAttempt(@Param("id") Long id, @Param("tenantId") Long tenantId);

    /** SLA 扫描：取出已超时但仍未终态的任务 */
    List<CsFollowupTask> selectExpiredTasks(@Param("tenantId") Long tenantId,
                                            @Param("limit") int limit,
                                            @Param("now") Date now);

    int countBySeatAndStatus(@Param("tenantId") Long tenantId,
                             @Param("seatId") Long seatId,
                             @Param("statusList") List<String> statusList);

    int countTodayTasksByCustomer(@Param("tenantId") Long tenantId,
                                  @Param("customerId") Long customerId,
                                  @Param("since") Date since);

    /** 看板聚合（演示用：真实实现建议查 cs_stat_daily） */
    List<Map<String, Object>> selectTodayOverview(@Param("tenantId") Long tenantId);

    List<Map<String, Object>> selectHandoffReasonStats(@Param("tenantId") Long tenantId,
                                                       @Param("since") Date since);

    int insertTaskLog(@Param("tenantId") Long tenantId,
                      @Param("taskId") Long taskId,
                      @Param("fromStatus") String fromStatus,
                      @Param("toStatus") String toStatus,
                      @Param("action") String action,
                      @Param("operatorId") Long operatorId,
                      @Param("reason") String reason,
                      @Param("traceId") String traceId);
}
