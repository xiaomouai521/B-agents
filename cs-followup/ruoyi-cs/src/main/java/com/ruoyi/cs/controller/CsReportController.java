package com.ruoyi.cs.controller;

import java.util.List;
import java.util.Map;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.ruoyi.common.core.controller.BaseController;
import com.ruoyi.common.core.domain.AjaxResult;
import com.ruoyi.cs.service.ICsFollowupTaskService;

/**
 * 运营看板接口。
 *
 * <p>演示实现直接查实时表；生产环境应改为查询 cs_stat_daily / cs_stat_agent_daily，
 * 避免大表聚合拖慢首屏。</p>
 *
 * @author b-followup
 */
@RestController
@RequestMapping("/cs/report")
public class CsReportController extends BaseController
{
    private final ICsFollowupTaskService taskService;

    public CsReportController(ICsFollowupTaskService taskService)
    {
        this.taskService = taskService;
    }

    @PreAuthorize("@ss.hasPermi('cs:report:overview')")
    @GetMapping("/overview")
    public AjaxResult overview()
    {
        Map<String, Object> data = taskService.todayOverview();
        return success(data);
    }

    @PreAuthorize("@ss.hasPermi('cs:report:overview')")
    @GetMapping("/handoff-reasons")
    public AjaxResult handoffReasons(@RequestParam(defaultValue = "7") int days)
    {
        List<Map<String, Object>> list = taskService.handoffReasonStats(days);
        return success(list);
    }
}
