package com.ruoyi.cs.support;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

/**
 * 号码哈希工具：用于在不落明文的前提下做检索与 DNC 比对。
 *
 * <p>生产环境建议加入固定盐值（由 KMS 下发），避免彩虹表反查。</p>
 *
 * @author b-followup
 */
public final class PhoneHashUtil
{
    private PhoneHashUtil()
    {
    }

    public static String sha256Hex(String raw)
    {
        if (raw == null || raw.isBlank())
        {
            return null;
        }
        try
        {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(raw.trim().getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(hash.length * 2);
            for (byte b : hash)
            {
                sb.append(Character.forDigit((b >> 4) & 0xF, 16));
                sb.append(Character.forDigit(b & 0xF, 16));
            }
            return sb.toString();
        }
        catch (NoSuchAlgorithmException e)
        {
            throw new IllegalStateException("SHA-256 不可用", e);
        }
    }

    /** 手机号脱敏：138****0091 / +1 415***0164 */
    public static String mask(String phone)
    {
        if (phone == null || phone.length() < 7)
        {
            return phone;
        }
        int keepHead = phone.startsWith("+") ? 4 : 3;
        int keepTail = 4;
        String head = phone.substring(0, Math.min(keepHead, phone.length()));
        String tail = phone.substring(phone.length() - keepTail);
        return head + repeat('*', Math.max(4, phone.length() - keepHead - keepTail)) + tail;
    }

    private static String repeat(char c, int times)
    {
        StringBuilder sb = new StringBuilder(times);
        for (int i = 0; i < times; i++)
        {
            sb.append(c);
        }
        return sb.toString();
    }
}
