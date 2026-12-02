package com.ruoyi.cs.domain.dto;

import java.math.BigDecimal;

import jakarta.validation.constraints.NotBlank;

/**
 * 任务操作入参（状态流转 / 提交结果）。
 *
 * @author b-followup
 */
public class TaskAction
{
    /** COMPLETE/CLAIM/SKIP/CANCEL/EXPIRE/RETRY/ASSIGN */
    @NotBlank(message = "动作不能为空")
    private String action;

    private String reason;

    private Long targetSeatId;

    /** 以下为提交结果时使用 */
    private String resultCode;
    private String intentLevel;
    private Integer satisfaction;
    private BigDecimal costAmount;

    public String getAction()
    {
        return action;
    }

    public void setAction(String action)
    {
        this.action = action;
    }

    public String getReason()
    {
        return reason;
    }

    public void setReason(String reason)
    {
        this.reason = reason;
    }

    public Long getTargetSeatId()
    {
        return targetSeatId;
    }

    public void setTargetSeatId(Long targetSeatId)
    {
        this.targetSeatId = targetSeatId;
    }

    public String getResultCode()
    {
        return resultCode;
    }

    public void setResultCode(String resultCode)
    {
        this.resultCode = resultCode;
    }

    public String getIntentLevel()
    {
        return intentLevel;
    }

    public void setIntentLevel(String intentLevel)
    {
        this.intentLevel = intentLevel;
    }

    public Integer getSatisfaction()
    {
        return satisfaction;
    }

    public void setSatisfaction(Integer satisfaction)
    {
        this.satisfaction = satisfaction;
    }

    public BigDecimal getCostAmount()
    {
        return costAmount;
    }

    public void setCostAmount(BigDecimal costAmount)
    {
        this.costAmount = costAmount;
    }
}
