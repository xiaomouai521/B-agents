package com.ruoyi.cs.job;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import com.ruoyi.cs.service.ICsFollowupTaskService;

/**
 * SLA 扫描任务（RuoYi sys_job 调用目标：csSlaScanTask.expireOverdueTasks()）。
 *
 * <p>Cron 建议：0 *&#47;5 * * * ?，5 分钟一次。任务使用 run 方法本身的幂等性
 * （乐观锁）保证多实例部署下不会重复计数。</p>
 *
 * @author b-followup
 */
@Component("csSlaScanTask")
public class CsSlaScanTask
{
    private static final Logger log = LoggerFactory.getLogger(CsSlaScanTask.class);

    private final ICsFollowupTaskService taskService;

    public CsSlaScanTask(ICsFollowupTaskService taskService)
    {
        this.taskService = taskService;
    }

    public void expireOverdueTasks()
    {
        int count = taskService.expireOverdueTasks(500);
        if (count > 0)
        {
            log.info("SLA 扫描完成，本次回收过期任务 {} 条", count);
        }
    }
}
