package com.ruoyi.cs.enums;

import java.util.Collections;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

/**
 * 回访任务状态机。
 *
 * <p>状态只允许通过 {@link #canTransitTo(TaskStatus)} 校验后变更，
 * Controller / Service 不得直接 setStatus。</p>
 *
 * @author b-followup
 */
public enum TaskStatus
{
    /** 待分配 */
    PENDING_ASSIGN,
    /** 待执行 */
    PENDING_RUN,
    /** 进行中 */
    RUNNING,
    /** 已完成 */
    DONE,
    /** 已跳过（需原因） */
    SKIPPED,
    /** 已过期（SLA 超时） */
    EXPIRED,
    /** 已取消（退订/业务撤销） */
    CANCELLED;

    private static final Map<TaskStatus, Set<TaskStatus>> ALLOWED = Map.of(
            PENDING_ASSIGN, EnumSet.of(PENDING_RUN, CANCELLED),
            PENDING_RUN,    EnumSet.of(RUNNING, EXPIRED, SKIPPED, CANCELLED),
            RUNNING,        EnumSet.of(DONE, PENDING_RUN),
            EXPIRED,        EnumSet.of(PENDING_ASSIGN),
            SKIPPED,        EnumSet.of(PENDING_ASSIGN),
            DONE,           Collections.emptySet(),
            CANCELLED,      Collections.emptySet()
    );

    public boolean canTransitTo(TaskStatus target)
    {
        if (target == null)
        {
            return false;
        }
        return ALLOWED.getOrDefault(this, Collections.emptySet()).contains(target);
    }

    public Set<TaskStatus> allowedTargets()
    {
        return Collections.unmodifiableSet(ALLOWED.getOrDefault(this, Collections.emptySet()));
    }

    /** 是否为终态（终态不可再流转，也不可被定时任务回收） */
    public boolean isFinal()
    {
        return this == DONE || this == CANCELLED;
    }

    public static TaskStatus of(String value)
    {
        if (value == null || value.isBlank())
        {
            return null;
        }
        for (TaskStatus status : values())
        {
            if (status.name().equals(value))
            {
                return status;
            }
        }
        throw new IllegalArgumentException("未知任务状态: " + value);
    }
}
