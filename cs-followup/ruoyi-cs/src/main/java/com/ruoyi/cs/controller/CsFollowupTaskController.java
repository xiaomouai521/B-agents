package com.ruoyi.cs.controller;

import java.util.List;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.ruoyi.common.annotation.Log;
import com.ruoyi.common.core.controller.BaseController;
import com.ruoyi.common.core.domain.AjaxResult;
import com.ruoyi.common.core.page.TableDataInfo;
import com.ruoyi.common.enums.BusinessType;
import com.ruoyi.cs.domain.CsFollowupTask;
import com.ruoyi.cs.domain.dto.TaskAction;
import com.ruoyi.cs.service.ICsFollowupTaskService;

import jakarta.validation.Valid;

/**
 * 回访任务
 *
 * @author b-followup
 */
@RestController
@RequestMapping("/cs/task")
public class CsFollowupTaskController extends BaseController
{
    private final ICsFollowupTaskService taskService;

    public CsFollowupTaskController(ICsFollowupTaskService taskService)
    {
        this.taskService = taskService;
    }

    @PreAuthorize("@ss.hasPermi('cs:task:list')")
    @GetMapping("/list")
    public TableDataInfo list(CsFollowupTask query)
    {
        startPage();
        List<CsFollowupTask> list = taskService.selectTaskList(query);
        return getDataTable(list);
    }

    @PreAuthorize("@ss.hasPermi('cs:task:query')")
    @GetMapping("/{id}")
    public AjaxResult getInfo(@PathVariable Long id)
    {
        return success(taskService.selectTaskById(id));
    }

    @PreAuthorize("@ss.hasPermi('cs:task:add')")
    @Log(title = "回访任务", businessType = BusinessType.INSERT)
    @PostMapping
    public AjaxResult add(@Validated @RequestBody CsFollowupTask task)
    {
        CsFollowupTask created = taskService.createTask(task);
        if (created == null)
        {
            return AjaxResult.success("任务已存在（幂等命中）");
        }
        return success(created);
    }

    /**
     * 统一状态流转入口：前端只传 action，服务端裁决目标状态。
     */
    @PreAuthorize("@ss.hasPermi('cs:task:edit')")
    @Log(title = "回访任务", businessType = BusinessType.UPDATE)
    @PutMapping("/{id}/status")
    public AjaxResult transit(@PathVariable Long id, @Valid @RequestBody TaskAction action)
    {
        if ("COMPLETE".equals(action.getAction()))
        {
            CsFollowupTask result = new CsFollowupTask();
            result.setResultCode(action.getResultCode());
            result.setIntentLevel(action.getIntentLevel());
            result.setSatisfaction(action.getSatisfaction());
            result.setCostAmount(action.getCostAmount());
            result.setRemark(action.getReason());
            taskService.complete(id, result);
        }
        else
        {
            taskService.transit(id, action.getAction(), action.getReason(), action.getTargetSeatId());
        }
        return success();
    }

    @PreAuthorize("@ss.hasPermi('cs:task:edit')")
    @Log(title = "回访任务-跳过", businessType = BusinessType.UPDATE)
    @PostMapping("/{id}/skip")
    public AjaxResult skip(@PathVariable Long id, @RequestBody TaskAction action)
    {
        taskService.transit(id, "SKIP", action.getReason(), null);
        return success();
    }
}
