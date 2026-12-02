package com.ruoyi.cs.controller;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.ruoyi.common.core.controller.BaseController;
import com.ruoyi.common.core.domain.AjaxResult;
import com.ruoyi.common.utils.SecurityUtils;
import com.ruoyi.cs.config.CsProperties;
import com.ruoyi.cs.domain.CsFollowupTask;
import com.ruoyi.cs.mapper.CsSeatMapper;
import com.ruoyi.cs.service.ICsFollowupTaskService;

/**
 * 坐席工作台
 *
 * @author b-followup
 */
@RestController
@RequestMapping("/cs/workbench")
public class CsWorkbenchController extends BaseController
{
    private final ICsFollowupTaskService taskService;
    private final CsSeatMapper seatMapper;
    private final CsProperties properties;

    public CsWorkbenchController(ICsFollowupTaskService taskService, CsSeatMapper seatMapper,
                                 CsProperties properties)
    {
        this.taskService = taskService;
        this.seatMapper = seatMapper;
        this.properties = properties;
    }

    /**
     * 我的回访队列：未传 seatId 时按当前登录用户反查坐席。
     */
    @PreAuthorize("@ss.hasPermi('cs:workbench:view')")
    @GetMapping("/queue")
    public AjaxResult queue(@RequestParam(required = false) Long seatId,
                            @RequestParam(defaultValue = "50") int limit)
    {
        Long actualSeatId = seatId;
        if (actualSeatId == null)
        {
            actualSeatId = seatMapper.selectSeatIdByUser(properties.getDefaultTenantId(),
                    SecurityUtils.getUserId());
        }
        if (actualSeatId == null)
        {
            return AjaxResult.error("当前用户未绑定坐席，请联系管理员在【坐席管理】中配置");
        }
        List<CsFollowupTask> queue = taskService.selectWorkbenchQueue(actualSeatId, limit);

        Map<String, Object> data = new HashMap<>();
        data.put("seatId", actualSeatId);
        data.put("tasks", queue);
        data.put("count", queue.size());
        return success(data);
    }

    /**
     * 今日个人数据（示例：真实实现查 cs_stat_agent_daily 与实时表）
     */
    @PreAuthorize("@ss.hasPermi('cs:workbench:view')")
    @GetMapping("/stats/today")
    public AjaxResult todayStats(@RequestParam(required = false) Long seatId)
    {
        Map<String, Object> data = new HashMap<>();
        data.put("completed", 0);
        data.put("pending", 0);
        data.put("avgHandleSeconds", 0);
        data.put("qaAvg", null);
        return success(data);
    }
}
