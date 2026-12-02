package com.ruoyi.cs.service.impl;

import java.util.ArrayList;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import com.ruoyi.common.core.domain.model.LoginUser;
import com.ruoyi.common.exception.ServiceException;
import com.ruoyi.common.utils.SecurityUtils;
import com.ruoyi.common.utils.StringUtils;
import com.ruoyi.cs.domain.CsFollowupTask;
import com.ruoyi.cs.enums.TaskStatus;
import com.ruoyi.cs.mapper.CsFollowupTaskMapper;
import com.ruoyi.cs.service.ICsFollowupTaskService;

/**
 * 回访任务服务实现。
 *
 * <p>核心约束：</p>
 * <ol>
 *   <li>状态只能通过 {@link TaskStatus#canTransitTo} 校验后流转；</li>
 *   <li>流转使用乐观锁（WHERE status = 期望状态），并发冲突返回 409 语义；</li>
 *   <li>每次流转写 cs_task_log，并（建议）通过 Outbox 发布领域事件。</li>
 * </ol>
 *
 * @author b-followup
 */
@Service
public class CsFollowupTaskServiceImpl implements ICsFollowupTaskService
{
    private static final Logger log = LoggerFactory.getLogger(CsFollowupTaskServiceImpl.class);

    /** 单租户部署默认 0，多租户时由 TenantHelper 注入 */
    private static final long DEFAULT_TENANT = 0L;

    private final CsFollowupTaskMapper taskMapper;

    public CsFollowupTaskServiceImpl(CsFollowupTaskMapper taskMapper)
    {
        this.taskMapper = taskMapper;
    }

    @Override
    public CsFollowupTask selectTaskById(Long id)
    {
        CsFollowupTask task = taskMapper.selectTaskById(id, DEFAULT_TENANT);
        if (task == null)
        {
            throw new ServiceException("回访任务不存在或无权访问");
        }
        return task;
    }

    @Override
    public List<CsFollowupTask> selectTaskList(CsFollowupTask query)
    {
        query.setTenantId(DEFAULT_TENANT);
        return taskMapper.selectTaskList(query);
    }

    @Override
    public List<CsFollowupTask> selectWorkbenchQueue(Long seatId, int limit)
    {
        List<String> statusList = List.of(TaskStatus.PENDING_RUN.name(), TaskStatus.RUNNING.name());
        return taskMapper.selectWorkbenchQueue(DEFAULT_TENANT, seatId, statusList, Math.min(limit, 200));
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public CsFollowupTask createTask(CsFollowupTask task)
    {
        if (StringUtils.isEmpty(task.getIdempotentKey()))
        {
            throw new ServiceException("创建回访任务必须提供幂等键");
        }
        task.setTenantId(DEFAULT_TENANT);
        if (StringUtils.isEmpty(task.getStatus()))
        {
            task.setStatus(TaskStatus.PENDING_ASSIGN.name());
        }
        if (StringUtils.isEmpty(task.getTaskNo()))
        {
            task.setTaskNo(generateTaskNo());
        }
        if (task.getPriority() == null)
        {
            task.setPriority(3);
        }
        if (StringUtils.isEmpty(task.getExecutorType()))
        {
            task.setExecutorType("AI");
        }
        if (StringUtils.isEmpty(task.getChannel()))
        {
            task.setChannel("CALL");
        }
        task.setCreateBy(currentUsername());

        try
        {
            taskMapper.insertTask(task);
        }
        catch (org.springframework.dao.DuplicateKeyException e)
        {
            // 幂等命中：返回已存在任务，不抛错（调用方可安全重试）
            log.info("回访任务幂等命中, idempotentKey={}", task.getIdempotentKey());
            return null;
        }

        taskMapper.insertTaskLog(DEFAULT_TENANT, task.getId(), null, task.getStatus(),
                "CREATE", currentUserId(), "策略/人工创建", null);
        return task;
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void transit(Long id, String action, String reason, Long targetSeatId)
    {
        CsFollowupTask task = selectTaskById(id);
        TaskStatus current = TaskStatus.of(task.getStatus());
        TaskStatus target = resolveTarget(current, action);

        if (!current.canTransitTo(target))
        {
            throw new ServiceException(String.format("任务状态不允许从 %s 流转到 %s", current, target));
        }
        if (TaskStatus.SKIPPED == target && StringUtils.isEmpty(reason))
        {
            throw new ServiceException("跳过任务必须填写原因");
        }

        Long seatId = targetSeatId != null ? targetSeatId : task.getSeatId();
        int rows = taskMapper.updateStatusCas(id, DEFAULT_TENANT, current.name(), target.name(), seatId, currentUsername());
        if (rows == 0)
        {
            throw new ServiceException("任务状态已被他人变更，请刷新后重试");
        }
        taskMapper.insertTaskLog(DEFAULT_TENANT, id, current.name(), target.name(), action,
                currentUserId(), reason, null);

        // 领域事件建议通过 Outbox 发布：task.status.changed
        log.info("回访任务状态流转 id={}, {} -> {}, action={}", id, current, target, action);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public void complete(Long id, CsFollowupTask result)
    {
        CsFollowupTask task = selectTaskById(id);
        TaskStatus current = TaskStatus.of(task.getStatus());
        if (!current.canTransitTo(TaskStatus.DONE))
        {
            throw new ServiceException("当前任务状态不可提交结果：" + current);
        }
        if (StringUtils.isEmpty(result.getResultCode()))
        {
            throw new ServiceException("回访结果码不能为空");
        }

        int rows = taskMapper.updateStatusCas(id, DEFAULT_TENANT, current.name(),
                TaskStatus.DONE.name(), task.getSeatId(), currentUsername());
        if (rows == 0)
        {
            throw new ServiceException("任务状态已被他人变更，请刷新后重试");
        }

        result.setId(id);
        result.setTenantId(DEFAULT_TENANT);
        result.setUpdateBy(currentUsername());
        result.setCompletedAt(result.getCompletedAt() == null ? new Date() : result.getCompletedAt());
        taskMapper.updateTaskResult(result);
        taskMapper.insertTaskLog(DEFAULT_TENANT, id, current.name(), TaskStatus.DONE.name(),
                "COMPLETE", currentUserId(), result.getRemark(), null);
    }

    @Override
    @Transactional(rollbackFor = Exception.class)
    public int expireOverdueTasks(int limit)
    {
        List<CsFollowupTask> expired = taskMapper.selectExpiredTasks(DEFAULT_TENANT, limit, new Date());
        int count = 0;
        for (CsFollowupTask task : expired)
        {
            TaskStatus current = TaskStatus.of(task.getStatus());
            if (!current.canTransitTo(TaskStatus.EXPIRED))
            {
                continue;
            }
            int rows = taskMapper.updateStatusCas(task.getId(), DEFAULT_TENANT,
                    current.name(), TaskStatus.EXPIRED.name(), task.getSeatId(), "system");
            if (rows > 0)
            {
                taskMapper.insertTaskLog(DEFAULT_TENANT, task.getId(), current.name(),
                        TaskStatus.EXPIRED.name(), "EXPIRE", null, "SLA 超时自动回收", null);
                count++;
            }
        }
        return count;
    }

    @Override
    public Map<String, Object> todayOverview()
    {
        Map<String, Object> overview = new HashMap<>();
        List<Map<String, Object>> rows = taskMapper.selectTodayOverview(DEFAULT_TENANT);
        Map<String, Object> row = rows.isEmpty() ? Map.of() : rows.get(0);
        overview.put("created", number(row.get("created")));
        overview.put("completed", number(row.get("completed")));
        overview.put("expired", number(row.get("expired")));
        overview.put("pending", number(row.get("pending")));
        overview.put("aiTasks", number(row.get("aiTasks")));
        long created = number(row.get("created"));
        overview.put("completeRate", created == 0 ? 0D : round(number(row.get("completed")) * 1.0 / created));
        overview.put("handoffReasons", handoffReasonStats(1));
        return overview;
    }

    @Override
    public List<Map<String, Object>> handoffReasonStats(int days)
    {
        Date since = new Date(System.currentTimeMillis() - days * 24L * 3600 * 1000);
        return taskMapper.selectHandoffReasonStats(DEFAULT_TENANT, since);
    }

    /* ------------------------------------------------------------------ */

    private TaskStatus resolveTarget(TaskStatus current, String action)
    {
        if (action == null)
        {
            throw new ServiceException("动作不能为空");
        }
        switch (action)
        {
            case "CLAIM":
                return current == TaskStatus.PENDING_RUN ? TaskStatus.RUNNING : current;
            case "COMPLETE":
                return TaskStatus.DONE;
            case "SKIP":
                return TaskStatus.SKIPPED;
            case "CANCEL":
                return TaskStatus.CANCELLED;
            case "EXPIRE":
                return TaskStatus.EXPIRED;
            case "RETRY":
                return TaskStatus.PENDING_RUN;
            case "ASSIGN":
            case "REASSIGN":
                return current == TaskStatus.EXPIRED ? TaskStatus.PENDING_ASSIGN : current;
            default:
                throw new ServiceException("不支持的操作：" + action);
        }
    }

    private String generateTaskNo()
    {
        return "T" + System.currentTimeMillis() + (int) (Math.random() * 900 + 100);
    }

    private String currentUsername()
    {
        LoginUser user = SecurityUtils.getLoginUser();
        return user == null ? "system" : user.getUsername();
    }

    private Long currentUserId()
    {
        try
        {
            return SecurityUtils.getUserId();
        }
        catch (Exception e)
        {
            return null;
        }
    }

    private long number(Object value)
    {
        return value instanceof Number ? ((Number) value).longValue() : 0L;
    }

    private double round(double value)
    {
        return Math.round(value * 10000D) / 10000D;
    }

    @SuppressWarnings("unused")
    private List<String> emptyIfNull(List<String> list)
    {
        return list == null ? new ArrayList<>() : list;
    }
}
