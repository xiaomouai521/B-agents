package com.ruoyi.cs.compliance;

import java.time.LocalDateTime;
import java.util.Map;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

/**
 * 合规校验所需的只读查询（注解方式，避免为一个闸门增加过多 XML）。
 *
 * @author b-followup
 */
public interface CsComplianceMapper
{
    /** 有效同意数量：未撤销、未过期 */
    @Select("""
            select count(1) from cs_consent
            where tenant_id = #{tenantId} and customer_id = #{customerId}
              and channel in (#{channel}, 'ALL')
              and status = 'GRANTED'
              and (expire_at is null or expire_at > now(3))
              and (revoked_at is null)
              and (#{consentType} = 'SERVICE' or consent_type = 'MARKETING')
            """)
    int countValidConsent(@Param("tenantId") Long tenantId,
                          @Param("customerId") Long customerId,
                          @Param("channel") String channel,
                          @Param("consentType") String consentType);

    @Select("""
            select count(1) from cs_dnc
            where tenant_id = #{tenantId} and phone_hash = #{phoneHash}
              and channel in (#{channel}, 'ALL')
            """)
    int countDnc(@Param("tenantId") Long tenantId,
                 @Param("phoneHash") String phoneHash,
                 @Param("channel") String channel);

    /** 取客户所在地区的呼叫策略；无则返回 null，由调用方使用默认值 */
    @Select("""
            select region, window_start, window_end, timezone_mode, max_per_day, max_per_week,
                   min_interval_hours, require_marketing_consent, recording_disclosure, ai_disclosure
            from cs_call_policy
            where tenant_id = #{tenantId} and region = #{region} and channel = #{channel} and status = '0'
            limit 1
            """)
    Map<String, Object> selectCallPolicy(@Param("tenantId") Long tenantId,
                                         @Param("region") String region,
                                         @Param("channel") String channel);

    /** 近 N 天成功/发起过的呼叫次数（按客户维度） */
    @Select("""
            select count(1) from cs_call_attempt a
            join cs_followup_task t on t.id = a.task_id
            where a.tenant_id = #{tenantId} and t.customer_id = #{customerId}
              and a.dial_at >= #{since}
            """)
    int countCallsSince(@Param("tenantId") Long tenantId,
                        @Param("customerId") Long customerId,
                        @Param("since") LocalDateTime since);

    /** 最近一次通话时间 */
    @Select("""
            select max(a.dial_at) from cs_call_attempt a
            join cs_followup_task t on t.id = a.task_id
            where a.tenant_id = #{tenantId} and t.customer_id = #{customerId}
            """)
    LocalDateTime selectLastCallAt(@Param("tenantId") Long tenantId,
                                   @Param("customerId") Long customerId);

    /** 号码健康：近 30 天是否被判为空号 */
    @Select("""
            select count(1) from cs_call_attempt
            where tenant_id = #{tenantId} and to_number_masked = #{phoneMasked}
              and status = 'FAILED' and failure_code = 'INVALID_NUMBER'
              and create_time >= date_sub(now(3), interval 30 day)
            """)
    int countInvalidNumber(@Param("tenantId") Long tenantId,
                           @Param("phoneMasked") String phoneMasked);

    /** 投诉保护：近 7 天该客户是否有投诉记录 */
    @Select("""
            select count(1) from cs_ticket
            where tenant_id = #{tenantId} and customer_id = #{customerId}
              and category = '投诉' and create_time >= date_sub(now(3), interval 7 day)
            """)
    int countRecentComplaint(@Param("tenantId") Long tenantId,
                             @Param("customerId") Long customerId);

    /** 客户时区 */
    @Select("select timezone from cs_customer where id = #{customerId} and del_flag = '0'")
    String selectTimezone(@Param("customerId") Long customerId);

    @Insert("""
            insert into cs_compliance_log
            (tenant_id, task_id, check_type, result, reason_code, detail_json, checked_at)
            values (#{tenantId}, #{taskId}, #{checkType}, #{result}, #{reasonCode}, #{detail}, now(3))
            """)
    int insertComplianceLog(@Param("tenantId") Long tenantId,
                            @Param("taskId") Long taskId,
                            @Param("checkType") String checkType,
                            @Param("result") String result,
                            @Param("reasonCode") String reasonCode,
                            @Param("detail") String detail);
}
