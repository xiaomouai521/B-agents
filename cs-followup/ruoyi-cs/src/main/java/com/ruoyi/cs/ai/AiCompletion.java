package com.ruoyi.cs.ai;

/**
 * 一次模型调用的结果（不含原始 Prompt，便于审计与计费）。
 *
 * @author b-followup
 */
public class AiCompletion
{
    private final String content;
    private final String model;
    private final int inputTokens;
    private final int outputTokens;
    private final long latencyMs;
    private final boolean success;
    private final String errorCode;

    private AiCompletion(String content, String model, int inputTokens, int outputTokens,
                         long latencyMs, boolean success, String errorCode)
    {
        this.content = content;
        this.model = model;
        this.inputTokens = inputTokens;
        this.outputTokens = outputTokens;
        this.latencyMs = latencyMs;
        this.success = success;
        this.errorCode = errorCode;
    }

    public static AiCompletion ok(String content, String model, int inputTokens, int outputTokens, long latencyMs)
    {
        return new AiCompletion(content, model, inputTokens, outputTokens, latencyMs, true, null);
    }

    public static AiCompletion fail(String errorCode, long latencyMs)
    {
        return new AiCompletion(null, null, 0, 0, latencyMs, false, errorCode);
    }

    public String getContent()
    {
        return content;
    }

    public String getModel()
    {
        return model;
    }

    public int getInputTokens()
    {
        return inputTokens;
    }

    public int getOutputTokens()
    {
        return outputTokens;
    }

    public long getLatencyMs()
    {
        return latencyMs;
    }

    public boolean isSuccess()
    {
        return success;
    }

    public String getErrorCode()
    {
        return errorCode;
    }
}
