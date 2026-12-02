package com.ruoyi.cs.compliance;

import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import com.ruoyi.cs.config.CsProperties;

/**
 * 拨号前置五道闸门：同意 → 免打扰 → 时段 → 频次 → 号码健康。
 *
 * <p><b>任何拨号必须经过本类。</b> 禁止 Controller / AI 运行时直接调用 CPaaS。
 * 校验失败会写 cs_compliance_log 并返回原因码（对应字典 cs_deny_reason）。</p>
 *
 * @author b-followup
 */
@Component
public class PreDialGuard
{
    private static final Logger log = LoggerFactory.getLogger(PreDialGuard.class);
    private static final DateTimeFormatter HH_MM = DateTimeFormatter.ofPattern("HH:mm");

    private final CsComplianceMapper complianceMapper;
    private final CsProperties properties;

    public PreDialGuard(CsComplianceMapper complianceMapper, CsProperties properties)
    {
        this.complianceMapper = complianceMapper;
        this.properties = properties;
    }

    /**
     * @param tenantId   租户
     * @param taskId     任务
     * @param customerId 客户
     * @param scene      场景（ACTIVITY 视为营销）
     * @param channel    CALL/SMS...
     * @param phoneE164  被叫号码（明文仅在本方法内使用，用于计算哈希，不落日志）
     * @param region     号码归属地区（CN/US/US-TX…）
     */
    public GuardResult check(Long tenantId, Long taskId, Long customerId, String scene,
                             String channel, String phoneE164, String region)
    {
        String phoneHash = com.ruoyi.cs.support.PhoneHashUtil.sha256Hex(phoneE164);
        String masked = com.ruoyi.cs.support.PhoneHashUtil.mask(phoneE164);
        boolean marketing = "ACTIVITY".equals(scene);

        // 1. 同意 ---------------------------------------------------------
        if (properties.getCompliance().isRequireConsent())
        {
            int consent = complianceMapper.countValidConsent(tenantId, customerId, channel,
                    marketing ? "MARKETING" : "SERVICE");
            if (consent <= 0)
            {
                return deny(tenantId, taskId, "CONSENT", "NO_CONSENT",
                        "客户在渠道 " + channel + " 上无有效" + (marketing ? "营销" : "服务") + "同意记录");
            }
        }

        // 2. 免打扰 -------------------------------------------------------
        if (phoneHash != null && complianceMapper.countDnc(tenantId, phoneHash, channel) > 0)
        {
            return deny(tenantId, taskId, "DNC", "DNC", "号码命中抑制名单");
        }
        if (complianceMapper.countRecentComplaint(tenantId, customerId) > 0)
        {
            return deny(tenantId, taskId, "DNC", "COMPLAINT_BLOCK", "客户近 7 天有投诉记录，进入保护期");
        }

        // 3. 时段（按被叫方时区） ------------------------------------------
        Map<String, Object> policy = complianceMapper.selectCallPolicy(tenantId, region, channel);
        String windowStart = policy == null ? properties.getCompliance().getDefaultWindowStart()
                : String.valueOf(policy.get("window_start"));
        String windowEnd = policy == null ? properties.getCompliance().getDefaultWindowEnd()
                : String.valueOf(policy.get("window_end"));
        String timezone = complianceMapper.selectTimezone(customerId);
        ZoneId zone = resolveZone(timezone, properties.getCompliance().getDefaultTimezone());
        LocalTime now = LocalTime.now(zone);
        if (!inWindow(now, windowStart, windowEnd))
        {
            return deny(tenantId, taskId, "QUIET_HOURS", "QUIET_HOURS",
                    String.format("被叫方当地时间 %s，超出 %s-%s 窗口（时区 %s）",
                            now.format(HH_MM), windowStart, windowEnd, zone));
        }

        // 4. 频次 ---------------------------------------------------------
        int maxPerDay = policy == null ? properties.getCompliance().getMaxPerDay()
                : toInt(policy.get("max_per_day"), properties.getCompliance().getMaxPerDay());
        int maxPerWeek = policy == null ? properties.getCompliance().getMaxPerWeek()
                : toInt(policy.get("max_per_week"), properties.getCompliance().getMaxPerWeek());
        int inDay = complianceMapper.countCallsSince(tenantId, customerId, LocalDateTime.now().minusDays(1));
        if (inDay >= maxPerDay)
        {
            return deny(tenantId, taskId, "FREQUENCY", "FREQUENCY",
                    "24 小时内已呼叫 " + inDay + " 次，上限 " + maxPerDay + " 次");
        }
        int inWeek = complianceMapper.countCallsSince(tenantId, customerId, LocalDateTime.now().minusDays(7));
        if (inWeek >= maxPerWeek)
        {
            return deny(tenantId, taskId, "FREQUENCY", "FREQUENCY",
                    "7 天内已呼叫 " + inWeek + " 次，上限 " + maxPerWeek + " 次");
        }
        LocalDateTime lastCallAt = complianceMapper.selectLastCallAt(tenantId, customerId);
        int minInterval = policy == null ? properties.getCompliance().getMinIntervalHours()
                : toInt(policy.get("min_interval_hours"), properties.getCompliance().getMinIntervalHours());
        if (lastCallAt != null && lastCallAt.plusHours(minInterval).isAfter(LocalDateTime.now()))
        {
            return deny(tenantId, taskId, "FREQUENCY", "FREQUENCY",
                    "距上次呼叫不足 " + minInterval + " 小时");
        }

        // 5. 号码健康 -----------------------------------------------------
        if (complianceMapper.countInvalidNumber(tenantId, masked) > 0)
        {
            return deny(tenantId, taskId, "NUMBER_HEALTH", "INVALID_NUMBER", "近 30 天该号码被判为空号");
        }

        insertLog(tenantId, taskId, "ALL", "ALLOW", null, "五道闸门全部通过");
        return GuardResult.allow();
    }

    /* ------------------------------------------------------------------ */

    private GuardResult deny(Long tenantId, Long taskId, String checkType, String reasonCode, String detail)
    {
        insertLog(tenantId, taskId, checkType, "DENY", reasonCode, detail);
        log.warn("拨号被拒绝 taskId={}, type={}, reason={}, detail={}", taskId, checkType, reasonCode, detail);
        return GuardResult.deny(reasonCode, detail);
    }

    private void insertLog(Long tenantId, Long taskId, String type, String result, String reasonCode, String detail)
    {
        try
        {
            String safeDetail = detail == null ? "" : detail.replace("\"", "'");
            complianceMapper.insertComplianceLog(tenantId, taskId, type, result, reasonCode,
                    "{\"detail\":\"" + safeDetail + "\"}");
        }
        catch (Exception e)
        {
            log.error("写合规日志失败 taskId={}", taskId, e);
        }
    }

    private static boolean inWindow(LocalTime now, String start, String end)
    {
        try
        {
            LocalTime s = LocalTime.parse(start, HH_MM);
            LocalTime e = LocalTime.parse(end, HH_MM);
            if (s.equals(e))
            {
                return true;
            }
            if (s.isBefore(e))
            {
                return !now.isBefore(s) && !now.isAfter(e);
            }
            // 跨零点窗口，例如 22:00-06:00
            return !now.isBefore(s) || !now.isAfter(e);
        }
        catch (Exception ex)
        {
            return false;
        }
    }

    private static ZoneId resolveZone(String timezone, String fallback)
    {
        try
        {
            return timezone == null || timezone.isBlank() ? ZoneId.of(fallback) : ZoneId.of(timezone);
        }
        catch (Exception e)
        {
            return ZoneId.of(fallback);
        }
    }

    private static int toInt(Object value, int fallback)
    {
        if (value instanceof Number)
        {
            return ((Number) value).intValue();
        }
        try
        {
            return value == null ? fallback : Integer.parseInt(value.toString());
        }
        catch (NumberFormatException e)
        {
            return fallback;
        }
    }

    /** 供管理端"试算闸门"使用 */
    public List<String> checkpoints()
    {
        return List.of("CONSENT", "DNC", "QUIET_HOURS", "FREQUENCY", "NUMBER_HEALTH");
    }
}
