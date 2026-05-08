"""
异常事件存储模块 - 异常组和事件的持久化
"""
import json
import uuid
from datetime import datetime
from typing import List, Optional, Dict, Any

from ..db import get_connection, get_cursor


class AnomalyStorage:
    """异常事件存储器"""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path

    def _generate_group_id(self, dept_name: Optional[str], time_window_start: str) -> str:
        """生成异常组ID"""
        prefix = dept_name[:4] if dept_name else "DEPT"
        date_str = time_window_start.replace("-", "")[:8]
        unique_suffix = uuid.uuid4().hex[:6].upper()
        return f"AG-{prefix}-{date_str}-{unique_suffix}"

    def _generate_event_id(self, indicator_name: str, time_period: str) -> str:
        """生成事件ID"""
        indicator_prefix = indicator_name[:4].upper()
        time_str = time_period.replace("-", "").replace(":", "").replace(" ", "")[:10]
        unique_suffix = uuid.uuid4().hex[:4].upper()
        return f"EV-{indicator_prefix}-{time_str}-{unique_suffix}"

    def save_anomaly_group(
        self,
        group_type: str,
        severity_level: str,
        dept_name: Optional[str],
        time_window_start: str,
        time_window_end: str,
        description: Optional[str] = None,
        possible_causes: Optional[List[str]] = None,
        severity_score: Optional[float] = None,
    ) -> str:
        """
        保存异常组

        Args:
            group_type: 异常组类型（如 'threshold', 'sequence', 'causality'）
            severity_level: 严重等级（'high', 'medium', 'low'）
            dept_name: 科室名称
            time_window_start: 时间窗口起始
            time_window_end: 时间窗口结束
            description: 描述
            possible_causes: 可能原因列表
            severity_score: 严重度分数

        Returns:
            group_id: 异常组ID
        """
        group_id = self._generate_group_id(dept_name, time_window_start)

        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO anomaly_groups
                (group_id, group_type, severity_level, severity_score, dept_name,
                 time_window_start, time_window_end, description, possible_causes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    group_id,
                    group_type,
                    severity_level,
                    severity_score,
                    dept_name,
                    time_window_start,
                    time_window_end,
                    description,
                    json.dumps(possible_causes, ensure_ascii=False) if possible_causes else None,
                ),
            )
            conn.commit()
            return group_id
        finally:
            conn.close()

    def save_anomaly_event(
        self,
        group_id: str,
        indicator_name: str,
        dept_name: Optional[str],
        time_period: str,
        actual_value: float,
        expected_value: Optional[float] = None,
        deviation: Optional[float] = None,
        deviation_ratio: Optional[float] = None,
        threshold_value: Optional[float] = None,
        event_type: str = "threshold",
    ) -> str:
        """
        保存异常事件

        Args:
            group_id: 所属异常组ID
            indicator_name: 指标名称
            dept_name: 科室名称
            time_period: 时间周期
            actual_value: 实际值
            expected_value: 期望值
            deviation: 偏差值
            deviation_ratio: 偏差比例
            threshold_value: 阈值
            event_type: 事件类型（'threshold', 'sequence', 'causality'）

        Returns:
            event_id: 事件ID
        """
        event_id = self._generate_event_id(indicator_name, time_period)

        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                """
                INSERT INTO anomaly_events
                (event_id, group_id, indicator_name, dept_name, time_period,
                 actual_value, expected_value, deviation, deviation_ratio,
                 threshold_value, event_type)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    group_id,
                    indicator_name,
                    dept_name,
                    time_period,
                    actual_value,
                    expected_value,
                    deviation,
                    deviation_ratio,
                    threshold_value,
                    event_type,
                ),
            )
            conn.commit()
            return event_id
        finally:
            conn.close()

    def query_anomaly_groups(
        self,
        dept_name: Optional[str] = None,
        severity_level: Optional[str] = None,
        time_window_start: Optional[str] = None,
        time_window_end: Optional[str] = None,
        group_type: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """
        查询异常组

        Args:
            dept_name: 科室名称（模糊匹配）
            severity_level: 严重等级
            time_window_start: 时间窗口起始
            time_window_end: 时间窗口结束
            group_type: 异常组类型
            limit: 返回数量限制

        Returns:
            异常组列表
        """
        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        query = "SELECT * FROM anomaly_groups WHERE 1=1"
        params = []

        if dept_name:
            query += " AND dept_name LIKE ?"
            params.append(f"%{dept_name}%")

        if severity_level:
            query += " AND severity_level = ?"
            params.append(severity_level)

        if time_window_start:
            query += " AND time_window_start >= ?"
            params.append(time_window_start)

        if time_window_end:
            query += " AND time_window_end <= ?"
            params.append(time_window_end)

        if group_type:
            query += " AND group_type = ?"
            params.append(group_type)

        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)

        try:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            results = []
            for row in rows:
                result = dict(row)
                if result.get("possible_causes"):
                    result["possible_causes"] = json.loads(result["possible_causes"])
                results.append(result)
            return results
        finally:
            conn.close()

    def get_anomaly_events_by_group(self, group_id: str) -> List[Dict[str, Any]]:
        """获取指定异常组的所有事件"""
        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute(
                "SELECT * FROM anomaly_events WHERE group_id = ? ORDER BY time_period",
                (group_id,),
            )
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def get_anomaly_group_by_id(self, group_id: str) -> Optional[Dict[str, Any]]:
        """根据ID获取异常组"""
        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        try:
            cursor.execute("SELECT * FROM anomaly_groups WHERE group_id = ?", (group_id,))
            row = cursor.fetchone()
            if row:
                result = dict(row)
                if result.get("possible_causes"):
                    result["possible_causes"] = json.loads(result["possible_causes"])
                return result
            return None
        finally:
            conn.close()

    def count_anomaly_groups(
        self,
        dept_name: Optional[str] = None,
        severity_level: Optional[str] = None,
    ) -> int:
        """统计异常组数量"""
        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        query = "SELECT COUNT(*) FROM anomaly_groups WHERE 1=1"
        params = []

        if dept_name:
            query += " AND dept_name LIKE ?"
            params.append(f"%{dept_name}%")

        if severity_level:
            query += " AND severity_level = ?"
            params.append(severity_level)

        try:
            cursor.execute(query, params)
            return cursor.fetchone()[0]
        finally:
            conn.close()

    def delete_anomaly_group(self, group_id: str) -> bool:
        """删除异常组及其所有事件"""
        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        try:
            # 先删除该组的所有事件
            cursor.execute("DELETE FROM anomaly_events WHERE group_id = ?", (group_id,))
            # 再删除异常组
            cursor.execute("DELETE FROM anomaly_groups WHERE group_id = ?", (group_id,))
            conn.commit()
            return True
        except Exception:
            conn.rollback()
            return False
        finally:
            conn.close()
