package com.ruoyi.cs.ai;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.ruoyi.cs.config.CsProperties;

/**
 * OpenAI 兼容协议的 AI 网关客户端。
 *
 * <p>职责：超时、重试、Token 计量、错误码归一化。<b>不负责</b>业务裁决：
 * 是否允许调用、是否可承诺、是否转人工，全部由业务代码决定。</p>
 *
 * @author b-followup
 */
@Component
public class AiGatewayClient
{
    private static final Logger log = LoggerFactory.getLogger(AiGatewayClient.class);
    private static final ObjectMapper MAPPER = new ObjectMapper();

    private final CsProperties properties;
    private final HttpClient httpClient;

    public AiGatewayClient(CsProperties properties)
    {
        this.properties = properties;
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .build();
    }

    /**
     * @param model        模型编码，null 时使用默认
     * @param systemPrompt 分层 Prompt 组装后的系统段（含安全基线）
     * @param userPrompt   任务合同 + 不可信上下文
     * @param jsonMode     是否要求 JSON 输出
     * @param temperature  温度
     */
    public AiCompletion complete(String model, String systemPrompt, String userPrompt,
                                 boolean jsonMode, double temperature)
    {
        long start = System.currentTimeMillis();
        String actualModel = (model == null || model.isBlank()) ? properties.getDefaultChatModel() : model;

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("model", actualModel);
        body.put("temperature", temperature);
        body.put("messages", List.of(
                Map.of("role", "system", "content", systemPrompt),
                Map.of("role", "user", "content", userPrompt)
        ));
        if (jsonMode)
        {
            body.put("response_format", Map.of("type", "json_object"));
        }

        String payload;
        try
        {
            payload = MAPPER.writeValueAsString(body);
        }
        catch (Exception e)
        {
            return AiCompletion.fail("SERIALIZE_ERROR", System.currentTimeMillis() - start);
        }

        int attempts = Math.max(1, properties.getAi().getMaxRetries() + 1);
        for (int i = 1; i <= attempts; i++)
        {
            try
            {
                HttpRequest request = HttpRequest.newBuilder()
                        .uri(URI.create(trimEnd(properties.getAi().getBaseUrl()) + "/chat/completions"))
                        .timeout(Duration.ofSeconds(properties.getAi().getTimeoutSeconds()))
                        .header("Content-Type", "application/json")
                        .header("Authorization", "Bearer " + properties.getAi().getApiKey())
                        .POST(HttpRequest.BodyPublishers.ofString(payload, StandardCharsets.UTF_8))
                        .build();

                HttpResponse<String> response = httpClient.send(request,
                        HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

                if (response.statusCode() >= 500 || response.statusCode() == 429)
                {
                    log.warn("AI 网关暂时不可用, status={}, attempt={}", response.statusCode(), i);
                    backoff(i);
                    continue;
                }
                if (response.statusCode() != 200)
                {
                    log.error("AI 网关调用失败, status={}, body={}", response.statusCode(),
                            abbreviate(response.body()));
                    return AiCompletion.fail("HTTP_" + response.statusCode(), System.currentTimeMillis() - start);
                }

                JsonNode root = MAPPER.readTree(response.body());
                String content = root.path("choices").path(0).path("message").path("content").asText("");
                int inputTokens = root.path("usage").path("prompt_tokens").asInt(0);
                int outputTokens = root.path("usage").path("completion_tokens").asInt(0);
                String returnedModel = root.path("model").asText(actualModel);

                return AiCompletion.ok(content, returnedModel, inputTokens, outputTokens,
                        System.currentTimeMillis() - start);
            }
            catch (InterruptedException e)
            {
                Thread.currentThread().interrupt();
                return AiCompletion.fail("INTERRUPTED", System.currentTimeMillis() - start);
            }
            catch (Exception e)
            {
                log.warn("AI 网关异常, attempt={}, msg={}", i, e.getMessage());
                backoff(i);
            }
        }
        return AiCompletion.fail("UPSTREAM_UNAVAILABLE", System.currentTimeMillis() - start);
    }

    private void backoff(int attempt)
    {
        try
        {
            Thread.sleep(Math.min(2000L, 200L * (1L << attempt)));
        }
        catch (InterruptedException e)
        {
            Thread.currentThread().interrupt();
        }
    }

    private static String trimEnd(String url)
    {
        if (url == null)
        {
            return "";
        }
        return url.endsWith("/") ? url.substring(0, url.length() - 1) : url;
    }

    private static String abbreviate(String text)
    {
        if (text == null)
        {
            return "";
        }
        return text.length() <= 300 ? text : text.substring(0, 300);
    }
}
