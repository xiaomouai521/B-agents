package com.ruoyi.cs.mapper;

import java.util.List;
import java.util.Map;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

/**
 * 坐席查询（分配器使用）。
 *
 * @author b-followup
 */
public interface CsSeatMapper
{
    @Select("""
            select id, seat_no, seat_name, daily_task_limit
            from cs_seat
            where tenant_id = #{tenantId}
              and skill_group_id = #{groupId}
              and status = 'ONLINE'
              and del_flag = '0'
            """)
    List<Map<String, Object>> selectOnlineSeats(@Param("tenantId") Long tenantId,
                                                @Param("groupId") Long groupId);

    @Select("""
            select id, seat_no, seat_name, daily_task_limit
            from cs_seat
            where tenant_id = #{tenantId} and del_flag = '0' and status <> 'OFFLINE'
            """)
    List<Map<String, Object>> selectAllAvailableSeats(@Param("tenantId") Long tenantId);

    @Select("select id from cs_seat where tenant_id = #{tenantId} and user_id = #{userId} and del_flag = '0' limit 1")
    Long selectSeatIdByUser(@Param("tenantId") Long tenantId, @Param("userId") Long userId);
}
