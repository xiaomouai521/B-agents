package com.ruoyi.cs.compliance;

/**
 * 拨号前置校验结果。
 *
 * @author b-followup
 */
public class GuardResult
{
    private final boolean allowed;
    private final String reasonCode;
    private final String detail;

    private GuardResult(boolean allowed, String reasonCode, String detail)
    {
        this.allowed = allowed;
        this.reasonCode = reasonCode;
        this.detail = detail;
    }

    public static GuardResult allow()
    {
        return new GuardResult(true, null, null);
    }

    public static GuardResult deny(String reasonCode, String detail)
    {
        return new GuardResult(false, reasonCode, detail);
    }

    public boolean isAllowed()
    {
        return allowed;
    }

    public String getReasonCode()
    {
        return reasonCode;
    }

    public String getDetail()
    {
        return detail;
    }
}
