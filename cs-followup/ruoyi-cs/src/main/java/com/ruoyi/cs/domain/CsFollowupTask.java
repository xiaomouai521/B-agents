package com.ruoyi.cs.domain;

import java.math.BigDecimal;
import java.util.Date;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.ruoyi.common.core.domain.BaseEntity;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;
import lombok.EqualsAndHashCode;

/**
 * 回访任务 cs_followup_task
 *
 * @author b-followup
 */
@Data
@EqualsAndHashCode(callSuper = true)
public class CsFollowupTask extends BaseEntity
{
    private static final long serialVersionUID = 1L;

    /** 主键 */
    private Long id;
    /** 租户 */
    private Long tenantId;
    /** 任务编号 */
    private String taskNo;
    /** 来源策略 */
    private Long policyId;
    /** 策略执行批次 */
    private Long policyRunId;
    /** 客户 */
    private Long customerId;
    /** 联系人 */
    private Long contactId;
    /** 业务对象类型 ORDER/TICKET/CONTRACT/MEMBER */
    private String bizType;
    /** 业务对象 ID */
    private Long bizId;

    @NotBlank(message = "回访场景不能为空")
    @Size(max = 32, message = "回访场景长度不能超过32")
    private String scene;

    /** 渠道 CALL/SMS/EMAIL/WECHAT/WHATSAPP */
    private String channel;
    /** 执行方 AI/HUMAN */
    private String executorType;
    /** 分配坐席 */
    private Long seatId;
    /** 优先级 1-5 */
    private Integer priority;
    /** 状态 TaskStatus */
    private String status;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private Date planAt;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private Date expireAt;

    private Integer attemptCount;
    /** 固定话术版本 */
    private Long scriptVersionId;
    private String resultCode;
    private String intentLevel;
    private Integer satisfaction;
    private BigDecimal costAmount;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private Date completedAt;

    /** 幂等键，唯一索引 */
    private String idempotentKey;
    /** 专属备注（覆盖 BaseEntity.remark 语义即可，无需重复声明） */

    /* ---------- 以下为列表/详情展示字段（非表字段） ---------- */
    private String customerName;
    private String customerLevel;
    private Integer healthScore;
    private String phoneMasked;
    private String seatName;
    private String policyName;
    private String sceneLabel;
    /** SLA 剩余秒数，负数代表已超时 */
    private Long slaRemainSeconds;

    @Override
    public String toString()
    {
        return "CsFollowupTask{id=" + id + ", taskNo='" + taskNo + "', scene='" + scene
                + "', status='" + status + "', customerId=" + customerId + "}";
    }
}
