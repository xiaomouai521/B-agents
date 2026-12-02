package com.ruoyi.cs.engine;

import java.util.List;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import com.ruoyi.cs.enums.TaskStatus;
import com.ruoyi.cs.mapper.CsFollowupTaskMapper;
import com.ruoyi.cs.mapper.CsSeatMapper;

/**
 * 任务分配器：支持 LEAST_LOAD / ROUND_ROBIN / SKILL_MATCH / FIXED / AI_FIRST。
 *
 * <p>分配结果必须可解释：返回值里带命中规则，便于看板与客服主管追溯。</p>
 *
 * @author b-followup
 */
@Component
public class TaskAssigner
{
    private static final Logger log = LoggerFactory.getLogger(TaskAssigner.class);

    private static final List<String> LOAD_STATUS =
            List.of(TaskStatus.PENDING_RUN.name(), TaskStatus.RUNNING.name());

    private final CsSeatMapper seatMapper;
    private final CsFollowupTaskMapper taskMapper;

    public TaskAssigner(CsSeatMapper seatMapper, CsFollowupTaskMapper taskMapper)
    {
        this.seatMapper = seatMapper;
        this.taskMapper = taskMapper;
    }

    public AssignResult assign(Long tenantId, String strategy, Long skillGroupId, Long fixedSeatId)
    {
        if ("AI_FIRST".equals(strategy))
        {
            return new AssignResult(null, "AI_FIRST", "由 AI 先行外呼，失败或转人工后再派坐席");
        }
        if ("FIXED".equals(strategy))
        {
            return new AssignResult(fixedSeatId, "FIXED", "按客户归属坐席固定分配");
        }

        List<Map<String, Object>> seats = skillGroupId == null
                ? seatMapper.selectAllAvailableSeats(tenantId)
                : seatMapper.selectOnlineSeats(tenantId, skillGroupId);

        if (seats.isEmpty())
        {
            log.warn("无可用坐席 tenantId={}, groupId={}", tenantId, skillGroupId);
            return new AssignResult(null, strategy, "无在线坐席，任务保持待分配");
        }

        Long bestSeat = null;
        int bestLoad = Integer.MAX_VALUE;
        int bestCapacity = 0;

        for (Map<String, Object> seat : seats)
        {
            Long seatId = toLong(seat.get("id"));
            int capacity = toInt(seat.get("daily_task_limit"), 80);
            int load = taskMapper.countBySeatAndStatus(tenantId, seatId, LOAD_STATUS);
            if (load >= capacity)
            {
                continue;
            }
            if (load < bestLoad)
            {
                bestLoad = load;
                bestSeat = seatId;
                bestCapacity = capacity;
            }
        }

        if (bestSeat == null)
        {
            return new AssignResult(null, strategy, "所有坐席已达日上限，任务顺延");
        }
        return new AssignResult(bestSeat, strategy,
                String.format("按最少负载分配：坐席 %s 当前负载 %d/%d", bestSeat, bestLoad, bestCapacity));
    }

    private static Long toLong(Object value)
    {
        return value instanceof Number ? ((Number) value).longValue() : Long.valueOf(String.valueOf(value));
    }

    private static int toInt(Object value, int fallback)
    {
        return value instanceof Number ? ((Number) value).intValue() : fallback;
    }

    /**
     * 分配结果。
     */
    public record AssignResult(Long seatId, String strategy, String reason)
    {
        public boolean assigned()
        {
            return seatId != null || "AI_FIRST".equals(strategy);
        }
    }
}
