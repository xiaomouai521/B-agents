package com.ruoyi.cs.domain;

import java.util.Date;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.ruoyi.common.core.domain.BaseEntity;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import lombok.Data;
import lombok.EqualsAndHashCode;

/**
 * 客户 cs_customer
 *
 * @author b-followup
 */
@Data
@EqualsAndHashCode(callSuper = true)
public class CsCustomer extends BaseEntity
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long tenantId;

    @NotBlank(message = "客户编号不能为空")
    @Size(max = 64, message = "客户编号长度不能超过64")
    private String customerNo;

    @NotBlank(message = "客户名称不能为空")
    @Size(max = 200, message = "客户名称长度不能超过200")
    private String name;

    private String customerType;
    private String level;
    private String lifecycleStage;
    private Long ownerId;
    private Long deptId;
    /** 加密存储的号码，列表不返回明文 */
    private String phoneE164;
    private String phoneHash;
    private String email;
    private String country;
    private String region;
    private String city;
    private String timezone;
    private String language;
    private Integer healthScore;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private Date healthUpdatedAt;

    @JsonFormat(pattern = "yyyy-MM-dd HH:mm:ss")
    private Date lastFollowupAt;

    private String lastContactResult;
    private String source;
    private String extId;
    private String status;

    /** 展示用脱敏号码 */
    private String phoneMasked;
}
