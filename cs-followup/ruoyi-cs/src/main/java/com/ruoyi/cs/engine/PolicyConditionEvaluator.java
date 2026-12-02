package com.ruoyi.cs.engine;

import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Collection;
import java.util.Map;
import java.util.Set;

import org.springframework.stereotype.Component;

/**
 * 策略条件树求值器。
 *
 * <p>安全约束：字段必须命中白名单，<b>永远不拼接 SQL</b>；条件树由
 * {@code cs_policy_condition} 加载后在内存中求值。</p>
 *
 * @author b-followup
 */
@Component
public class PolicyConditionEvaluator
{
    /** 允许参与条件的字段：新增字段必须同时登记在这里与前端选择器 */
    public static final Set<String> ALLOWED_FIELDS = Set.of(
            "customer.level", "customer.lifecycleStage", "customer.healthScore", "customer.status",
            "customer.lastFollowupDaysAgo", "customer.country", "customer.language",
            "order.amount", "order.deliveredDaysAgo", "order.status",
            "ticket.priority", "ticket.closedHoursAgo", "ticket.category",
            "call.lastResult", "call.connectCount30d",
            "member.expireDaysAgo"
    );

    /**
     * @param node    条件节点，形如 {"nodeType":"AND","children":[...]}
     * @param context 扁平上下文，key 为白名单字段
     */
    public boolean evaluate(Map<String, Object> node, Map<String, Object> context)
    {
        if (node == null || node.isEmpty())
        {
            return false;
        }
        String type = String.valueOf(node.getOrDefault("nodeType", "LEAF"));
        if ("AND".equals(type) || "OR".equals(type))
        {
            Collection<Map<String, Object>> children = children(node);
            if (children.isEmpty())
            {
                return false;
            }
            for (Map<String, Object> child : children)
            {
                boolean result = evaluate(child, context);
                if ("AND".equals(type) && !result)
                {
                    return false;
                }
                if ("OR".equals(type) && result)
                {
                    return true;
                }
            }
            return "AND".equals(type);
        }
        return evaluateLeaf(node, context);
    }

    @SuppressWarnings("unchecked")
    private Collection<Map<String, Object>> children(Map<String, Object> node)
    {
        Object raw = node.get("children");
        if (raw instanceof Collection<?> collection)
        {
            return (Collection<Map<String, Object>>) collection;
        }
        return java.util.List.of();
    }

    private boolean evaluateLeaf(Map<String, Object> node, Map<String, Object> context)
    {
        String field = String.valueOf(node.get("field"));
        if (!ALLOWED_FIELDS.contains(field))
        {
            throw new IllegalArgumentException("条件字段不在白名单: " + field);
        }
        String operator = String.valueOf(node.getOrDefault("operator", "eq"));
        Object expected = node.get("value");
        Object actual = context.get(field);

        if (actual == null)
        {
            return "ne".equals(operator);
        }

        return switch (operator)
        {
            case "eq" -> equalsValue(actual, expected);
            case "ne" -> !equalsValue(actual, expected);
            case "gt" -> compare(actual, expected) > 0;
            case "gte" -> compare(actual, expected) >= 0;
            case "lt" -> compare(actual, expected) < 0;
            case "lte" -> compare(actual, expected) <= 0;
            case "in" -> asList(expected).stream().anyMatch(v -> equalsValue(actual, v));
            case "notIn" -> asList(expected).stream().noneMatch(v -> equalsValue(actual, v));
            case "contains" -> String.valueOf(actual).contains(String.valueOf(expected));
            case "between" -> {
                var range = asList(expected);
                yield range.size() == 2 && compare(actual, range.get(0)) >= 0 && compare(actual, range.get(1)) <= 0;
            }
            case "inLastDays" -> withinDays(actual, expected);
            default -> throw new IllegalArgumentException("不支持的操作符: " + operator);
        };
    }

    private boolean equalsValue(Object actual, Object expected)
    {
        if (actual instanceof Number a && expected instanceof Number e)
        {
            return new BigDecimal(a.toString()).compareTo(new BigDecimal(e.toString())) == 0;
        }
        return String.valueOf(actual).equals(String.valueOf(expected));
    }

    private int compare(Object actual, Object expected)
    {
        if (actual instanceof Number a && expected instanceof Number e)
        {
            return new BigDecimal(a.toString()).compareTo(new BigDecimal(e.toString()));
        }
        return String.valueOf(actual).compareTo(String.valueOf(expected));
    }

    private java.util.List<Object> asList(Object value)
    {
        if (value instanceof java.util.List<?> list)
        {
            return new java.util.ArrayList<>(list);
        }
        return java.util.List.of(value);
    }

    private boolean withinDays(Object actual, Object expected)
    {
        long days = expected instanceof Number n ? n.longValue() : Long.parseLong(String.valueOf(expected));
        LocalDateTime time;
        if (actual instanceof LocalDateTime ldt)
        {
            time = ldt;
        }
        else if (actual instanceof LocalDate ld)
        {
            time = ld.atStartOfDay();
        }
        else
        {
            return false;
        }
        return !time.isBefore(LocalDateTime.now().minusDays(days));
    }
}
