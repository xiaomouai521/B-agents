package com.ruoyi.cs.ai;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Component;

/**
 * Prompt 版本注册表。
 *
 * <p>约定：classpath:prompts/{code}.{version}.md，例如 prompts/followup.extract.v1.md。
 * 运行时只允许加载 {@code status=PUBLISHED} 的版本（生产环境应将版本清单落
 * cs_ai_prompt_version 并做启动校验，本类提供 hash 便于对账）。</p>
 *
 * @author b-followup
 */
@Component
public class PromptRegistry
{
    private static final Logger log = LoggerFactory.getLogger(PromptRegistry.class);
    private static final Map<String, PromptTemplate> CACHE = new ConcurrentHashMap<>();

    /**
     * 加载指定版本；version 为空时加载 v1。
     */
    public PromptTemplate load(String code, String version)
    {
        String actualVersion = (version == null || version.isBlank()) ? "v1" : version;
        String key = code + "." + actualVersion;
        return CACHE.computeIfAbsent(key, k -> read(code, actualVersion));
    }

    private PromptTemplate read(String code, String version)
    {
        String path = "prompts/" + code + "." + version + ".md";
        try
        {
            ClassPathResource resource = new ClassPathResource(path);
            String content = new String(resource.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
            String hash = sha256(content);
            log.info("加载 Prompt {} version={} hash={}", code, version, hash.substring(0, 8));
            return new PromptTemplate(code, version, hash, content);
        }
        catch (IOException e)
        {
            throw new IllegalStateException("Prompt 缺失: " + path + "，禁止在无 Prompt 的情况下调用模型", e);
        }
    }

    private static String sha256(String text)
    {
        try
        {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(text.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(hash.length * 2);
            for (byte b : hash)
            {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        }
        catch (Exception e)
        {
            throw new IllegalStateException(e);
        }
    }

    public record PromptTemplate(String code, String version, String contentHash, String content)
    {
    }
}
