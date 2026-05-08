"""
台账统计模块 - 统计异常组的分布（按科室、按时间、按类型）
"""
from typing import Optional, Dict, List, Any
from collections import defaultdict

from ..db import get_connection


class LedgerStats:
    """台账统计器 - 统计异常组分布"""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path

    def _get_connection(self):
        """获取数据库连接"""
        from ..db import get_connection as gc
        return gc(self.db_path)

    def count_by_dept(self) -> Dict[str, int]:
        """
        按科室统计异常组数量

        Returns:
            Dict[str, int]: 科室名称 -> 异常组数量
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT COALESCE(dept_name, '未知科室') as dept,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY dept_name
                ORDER BY count DESC
            """)
            rows = cursor.fetchall()
            return {row["dept"]: row["count"] for row in rows}
        finally:
            conn.close()

    def count_by_time(self) -> Dict[str, int]:
        """
        按时间统计异常组数量

        Returns:
            Dict[str, int]: 时间窗口（年月） -> 异常组数量
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT time_window_start as time_period,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY time_window_start
                ORDER BY time_period DESC
            """)
            rows = cursor.fetchall()
            return {row["time_period"]: row["count"] for row in rows}
        finally:
            conn.close()

    def count_by_type(self) -> Dict[str, int]:
        """
        按异常组类型统计数量

        Returns:
            Dict[str, int]: 异常组类型 -> 数量
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT COALESCE(group_type, 'unknown') as type,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY group_type
                ORDER BY count DESC
            """)
            rows = cursor.fetchall()
            return {row["type"]: row["count"] for row in rows}
        finally:
            conn.close()

    def count_by_severity(self) -> Dict[str, int]:
        """
        按严重等级统计异常组数量

        Returns:
            Dict[str, int]: 严重等级 -> 数量
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT COALESCE(severity_level, '低') as severity,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY severity_level
                ORDER BY
                    CASE severity
                        WHEN '高' THEN 1
                        WHEN '中' THEN 2
                        WHEN '低' THEN 3
                        ELSE 4
                    END
            """)
            rows = cursor.fetchall()
            return {row["severity"]: row["count"] for row in rows}
        finally:
            conn.close()

    def count_by_dept_and_severity(self) -> List[Dict[str, Any]]:
        """
        按科室和严重等级交叉统计

        Returns:
            List[Dict]: 每个元素包含 dept_name, severity_level, count
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT COALESCE(dept_name, '未知科室') as dept_name,
                       COALESCE(severity_level, '低') as severity_level,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY dept_name, severity_level
                ORDER BY dept_name, count DESC
            """)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def count_by_dept_and_type(self) -> List[Dict[str, Any]]:
        """
        按科室和异常类型交叉统计

        Returns:
            List[Dict]: 每个元素包含 dept_name, group_type, count
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT COALESCE(dept_name, '未知科室') as dept_name,
                       COALESCE(group_type, 'unknown') as group_type,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY dept_name, group_type
                ORDER BY dept_name, count DESC
            """)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def count_by_time_and_severity(self) -> List[Dict[str, Any]]:
        """
        按时间和严重等级交叉统计

        Returns:
            List[Dict]: 每个元素包含 time_period, severity_level, count
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT time_window_start as time_period,
                       COALESCE(severity_level, '低') as severity_level,
                       COUNT(*) as count
                FROM anomaly_groups
                GROUP BY time_window_start, severity_level
                ORDER BY time_period DESC
            """)
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def get_summary(self) -> Dict[str, Any]:
        """
        获取台账统计摘要

        Returns:
            Dict: 包含各维度统计数据的摘要
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            # 总异常组数
            cursor.execute("SELECT COUNT(*) as total FROM anomaly_groups")
            total = cursor.fetchone()["total"]

            # 总异常事件数
            cursor.execute("SELECT COUNT(*) as total FROM anomaly_events")
            total_events = cursor.fetchone()["total"]

            # 各维度统计
            by_dept = self.count_by_dept()
            by_time = self.count_by_time()
            by_type = self.count_by_type()
            by_severity = self.count_by_severity()

            # 平均严重度分数
            cursor.execute("""
                SELECT AVG(severity_score) as avg_score
                FROM anomaly_groups
                WHERE severity_score IS NOT NULL
            """)
            avg_score_row = cursor.fetchone()
            avg_score = avg_score_row["avg_score"] if avg_score_row else 0

            return {
                "total_groups": total,
                "total_events": total_events,
                "by_department": by_dept,
                "by_time": by_time,
                "by_type": by_type,
                "by_severity": by_severity,
                "avg_severity_score": round(avg_score, 2) if avg_score else 0,
                "department_count": len(by_dept),
                "time_period_count": len(by_time),
            }
        finally:
            conn.close()

    def get_top_depts(self, limit: int = 10, by_severity: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        获取异常组数量最多的科室

        Args:
            limit: 返回数量限制
            by_severity: 可选，按特定严重等级筛选

        Returns:
            List[Dict]: 科室统计列表
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            if by_severity:
                cursor.execute("""
                    SELECT dept_name,
                           COUNT(*) as count,
                           AVG(severity_score) as avg_score
                    FROM anomaly_groups
                    WHERE severity_level = ?
                    GROUP BY dept_name
                    ORDER BY count DESC
                    LIMIT ?
                """, (by_severity, limit))
            else:
                cursor.execute("""
                    SELECT COALESCE(dept_name, '未知科室') as dept_name,
                           COUNT(*) as count,
                           AVG(severity_score) as avg_score
                    FROM anomaly_groups
                    GROUP BY dept_name
                    ORDER BY count DESC
                    LIMIT ?
                """, (limit,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()

    def get_trend_by_month(self, months: int = 6) -> List[Dict[str, Any]]:
        """
        获取最近几个月的异常组趋势

        Args:
            months: 统计月数

        Returns:
            List[Dict]: 每月统计数据
        """
        conn = self._get_connection()
        cursor = conn.cursor()

        try:
            cursor.execute("""
                SELECT time_window_start as month,
                       COUNT(*) as group_count,
                       COUNT(DISTINCT dept_name) as dept_count
                FROM anomaly_groups
                WHERE time_window_start IS NOT NULL
                GROUP BY time_window_start
                ORDER BY month DESC
                LIMIT ?
            """, (months,))
            rows = cursor.fetchall()
            return [dict(row) for row in rows]
        finally:
            conn.close()


if __name__ == "__main__":
    # 测试台账统计模块
    print("=== 测试台账统计模块 ===")

    from ..db import init_db
    import tempfile
    import os

    # 创建临时数据库
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        db_path = f.name

    try:
        # 初始化数据库
        init_db(db_path)

        # 添加一些测试数据
        from ..storages.anomaly_storage import AnomalyStorage
        storage = AnomalyStorage(db_path)

        # 创建测试异常组
        groups = [
            ("threshold", "高", "内科", "2024-01", "2024-01", 85.0),
            ("threshold", "中", "内科", "2024-02", "2024-02", 55.0),
            ("sequence", "高", "外科", "2024-01", "2024-03", 78.0),
            ("causality", "低", "儿科", "2024-02", "2024-02", 35.0),
            ("threshold", "高", "内科", "2024-03", "2024-03", 92.0),
        ]

        for group_type, severity, dept, start, end, score in groups:
            gid = storage.save_anomaly_group(
                group_type=group_type,
                severity_level=severity,
                dept_name=dept,
                time_window_start=start,
                time_window_end=end,
                severity_score=score,
            )
            # 添加测试事件
            storage.save_anomaly_event(
                group_id=gid,
                indicator_name="均次费用",
                dept_name=dept,
                time_period=start,
                actual_value=150.0,
                expected_value=100.0,
                deviation=50.0,
                deviation_ratio=0.5,
                event_type=group_type,
            )

        # 创建统计器
        stats = LedgerStats(db_path)

        # 测试各项统计
        print("\n--- 按科室统计 ---")
        by_dept = stats.count_by_dept()
        for dept, count in by_dept.items():
            print(f"  {dept}: {count}")

        print("\n--- 按时间统计 ---")
        by_time = stats.count_by_time()
        for period, count in by_time.items():
            print(f"  {period}: {count}")

        print("\n--- 按类型统计 ---")
        by_type = stats.count_by_type()
        for gtype, count in by_type.items():
            print(f"  {gtype}: {count}")

        print("\n--- 按严重等级统计 ---")
        by_severity = stats.count_by_severity()
        for level, count in by_severity.items():
            print(f"  {level}: {count}")

        print("\n--- 台账摘要 ---")
        summary = stats.get_summary()
        print(f"  总异常组: {summary['total_groups']}")
        print(f"  总异常事件: {summary['total_events']}")
        print(f"  平均严重度分数: {summary['avg_severity_score']}")

        print("\n--- 趋势分析 ---")
        trend = stats.get_trend_by_month(6)
        for item in trend:
            print(f"  {item['month']}: {item['group_count']}组, {item['dept_count']}科室")

    finally:
        if os.path.exists(db_path):
            os.unlink(db_path)