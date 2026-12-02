package com.ruoyi.cs.config;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

/**
 * 回访系统配置项（application.yml 中 cs.* 前缀）。
 *
 * @author b-followup
 */
@Component
@ConfigurationProperties(prefix = "cs")
public class CsProperties
{
    /** 默认租户（单租户部署为 0） */
    private Long defaultTenantId = 0L;

    /** 是否允许自动外呼（总开关，出问题时一键关闭） */
    private boolean autoDialEnabled = true;

    /** AI 默认模型 */
    private String defaultChatModel = "qwen-plus";

    private final Compliance compliance = new Compliance();
    private final Ai ai = new Ai();

    public Long getDefaultTenantId()
    {
        return defaultTenantId;
    }

    public void setDefaultTenantId(Long defaultTenantId)
    {
        this.defaultTenantId = defaultTenantId;
    }

    public boolean isAutoDialEnabled()
    {
        return autoDialEnabled;
    }

    public void setAutoDialEnabled(boolean autoDialEnabled)
    {
        this.autoDialEnabled = autoDialEnabled;
    }

    public String getDefaultChatModel()
    {
        return defaultChatModel;
    }

    public void setDefaultChatModel(String defaultChatModel)
    {
        this.defaultChatModel = defaultChatModel;
    }

    public Compliance getCompliance()
    {
        return compliance;
    }

    public Ai getAi()
    {
        return ai;
    }

    public static class Compliance
    {
        private boolean requireConsent = true;
        private String defaultWindowStart = "09:00";
        private String defaultWindowEnd = "20:00";
        private String defaultTimezone = "Asia/Shanghai";
        private int maxPerDay = 3;
        private int maxPerWeek = 5;
        private int minIntervalHours = 24;

        public boolean isRequireConsent()
        {
            return requireConsent;
        }

        public void setRequireConsent(boolean requireConsent)
        {
            this.requireConsent = requireConsent;
        }

        public String getDefaultWindowStart()
        {
            return defaultWindowStart;
        }

        public void setDefaultWindowStart(String defaultWindowStart)
        {
            this.defaultWindowStart = defaultWindowStart;
        }

        public String getDefaultWindowEnd()
        {
            return defaultWindowEnd;
        }

        public void setDefaultWindowEnd(String defaultWindowEnd)
        {
            this.defaultWindowEnd = defaultWindowEnd;
        }

        public String getDefaultTimezone()
        {
            return defaultTimezone;
        }

        public void setDefaultTimezone(String defaultTimezone)
        {
            this.defaultTimezone = defaultTimezone;
        }

        public int getMaxPerDay()
        {
            return maxPerDay;
        }

        public void setMaxPerDay(int maxPerDay)
        {
            this.maxPerDay = maxPerDay;
        }

        public int getMaxPerWeek()
        {
            return maxPerWeek;
        }

        public void setMaxPerWeek(int maxPerWeek)
        {
            this.maxPerWeek = maxPerWeek;
        }

        public int getMinIntervalHours()
        {
            return minIntervalHours;
        }

        public void setMinIntervalHours(int minIntervalHours)
        {
            this.minIntervalHours = minIntervalHours;
        }
    }

    public static class Ai
    {
        /** OpenAI 兼容网关地址，例如 https://dashscope.aliyuncs.com/compatible-mode/v1 */
        private String baseUrl = "";
        /** 由环境变量注入，禁止写进配置文件明文 */
        private String apiKey = "";
        private int timeoutSeconds = 30;
        private int maxRetries = 2;

        public String getBaseUrl()
        {
            return baseUrl;
        }

        public void setBaseUrl(String baseUrl)
        {
            this.baseUrl = baseUrl;
        }

        public String getApiKey()
        {
            return apiKey;
        }

        public void setApiKey(String apiKey)
        {
            this.apiKey = apiKey;
        }

        public int getTimeoutSeconds()
        {
            return timeoutSeconds;
        }

        public void setTimeoutSeconds(int timeoutSeconds)
        {
            this.timeoutSeconds = timeoutSeconds;
        }

        public int getMaxRetries()
        {
            return maxRetries;
        }

        public void setMaxRetries(int maxRetries)
        {
            this.maxRetries = maxRetries;
        }
    }
}
