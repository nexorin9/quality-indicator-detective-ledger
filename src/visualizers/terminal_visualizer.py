"""
终端可视化模块
使用ANSI颜色代码在终端输出彩色可视化内容
"""
import os
import sys
from typing import Optional, Dict, List, Any

# ANSI颜色代码
RESET = "\033[0m"
RED = "\033[91m"
YELLOW = "\033[93m"
GREEN = "\033[92m"
BLUE = "\033[94m"
CYAN = "\033[96m"
MAGENTA = "\033[95m"
BOLD = "\033[1m"
DIM = "\033[2m"
UNDERLINE = "\033[4m"
REVERSE = "\033[7m"


class TerminalVisualizer:
    """终端彩色可视化输出器"""

    def __init__(self, use_color: bool = True):
        """
        初始化终端可视化器

        Args:
            use_color: 是否使用彩色输出（Windows默认关闭）
        """
        # Windows下默认禁用彩色输出，除非设置了WT_SESSION（Windows Terminal）
        if sys.platform == "win32" and not os.environ.get("WT_SESSION"):
            self.use_color = False
        else:
            self.use_color = use_color

    def _color(self, text: str, color: str) -> str:
        """为文本添加颜色"""
        if not self.use_color:
            return text
        return f"{color}{text}{RESET}"

    def _bold(self, text: str) -> str:
        """加粗文本"""
        if not self.use_color:
            return text
        return f"{BOLD}{text}{RESET}"

    def _dim(self, text: str) -> str:
        """暗淡文本"""
        if not self.use_color:
            return text
        return f"{DIM}{text}{RESET}"

    def print_correlation_matrix(
        self,
        correlation_pairs: List[Dict[str, Any]],
        top_n: int = 10
    ) -> None:
        """
        彩色打印相关系数矩阵（简化版）

        Args:
            correlation_pairs: 相关性对列表，每项包含 indicator_1, indicator_2, correlation, direction
            top_n: 只显示前N个最强相关对
        """
        if not correlation_pairs:
            print(self._dim("  暂无相关性数据"))
            return

        print(f"\n{self._bold('│ 相关系数矩阵 (Top ' + str(top_n) + ')')} ")
        print(f"{'─' * 66}")

        # 表头
        header = f"  {'指标A':<14} {'指标B':<14} {'相关系数':>10} {'方向':>8} {'强度':>8}"
        print(self._color(header, CYAN))
        print(f"{'─' * 66}")

        # 显示top_n个相关对
        for i, corr in enumerate(correlation_pairs[:top_n]):
            ind_a = corr.get("indicator_1", "")[:12]
            ind_b = corr.get("indicator_2", "")[:12]
            r = corr.get("correlation", 0)
            direction = corr.get("direction", "")
            strength = corr.get("strength", "")

            # 根据相关性选择颜色
            if abs(r) >= 0.9:
                r_color = RED
            elif abs(r) >= 0.8:
                r_color = YELLOW
            else:
                r_color = GREEN

            # 根据方向选择方向文本颜色
            if direction == "positive":
                dir_color = GREEN
                dir_text = "正相关"
            else:
                dir_color = RED
                dir_text = "负相关"

            # 强度标签
            strength_text = "强" if strength == "strong" else "中"

            row = f"  {ind_a:<14} {ind_b:<14} {self._color(f'{r:>10.4f}', r_color)} {self._color(f'{dir_text:^8}', dir_color)} {self._color(f'{strength_text:^8}', CYAN)}"
            print(row)

        print(f"{'─' * 66}")

    def print_anomaly_timeline(
        self,
        anomaly_groups: List[Dict[str, Any]]
    ) -> None:
        """
        时间轴可视化：按时间顺序展示异常组

        Args:
            anomaly_groups: 异常组列表
        """
        if not anomaly_groups:
            print(self._dim("  暂无异常组数据"))
            return

        print(f"\n{self._bold('│ 异常组时间线')} ")
        print(f"{'─' * 66}")

        # 按时间排序
        sorted_groups = sorted(
            anomaly_groups,
            key=lambda x: (x.get("time_window_start", ""), -x.get("severity_score", 0))
        )

        # 按时间分组显示
        current_period = None
        for group in sorted_groups:
            time_period = group.get("time_window_start", "未知")
            dept = group.get("dept_name", "全院")
            severity = group.get("severity_level", "低")
            score = group.get("severity_score", 0)
            desc = group.get("description", "")[:30]

            # 时间标题
            if time_period != current_period:
                current_period = time_period
                print(f"\n  {self._bold('◆ ' + time_period)}")
                print(f"  {'─' * 40}")

            # 严重度颜色
            if severity == "高":
                sev_color = RED
                sev_icon = "●"
            elif severity == "中":
                sev_color = YELLOW
                sev_icon = "○"
            else:
                sev_color = GREEN
                sev_icon = "◎"

            # 行
            score_bar = self._make_score_bar(score, severity)
            row = f"    {self._color(sev_icon, sev_color)} {dept:<8} {score_bar} {desc}"
            if len(row) > 60:
                row = row[:57] + "..."
            print(row)

        print()

    def _make_score_bar(self, score: float, severity: str) -> str:
        """生成评分条形图"""
        bar_length = 10
        filled = int(score / 10)

        if severity == "高":
            color = RED
        elif severity == "中":
            color = YELLOW
        else:
            color = GREEN

        bar = "█" * filled + "░" * (bar_length - filled)
        return self._color(f"[{bar}] {score:5.1f}", color)

    def print_anomaly_group(
        self,
        group: Dict[str, Any],
        events: Optional[List[Dict[str, Any]]] = None,
        narrative: Optional[str] = None
    ) -> None:
        """
        卡片式输出单个异常组详情

        Args:
            group: 异常组数据
            events: 异常事件列表（可选）
            narrative: 叙事文本（可选）
        """
        group_id = group.get("group_id", "未知")
        dept = group.get("dept_name", "全院")
        time_start = group.get("time_window_start", "")
        time_end = group.get("time_window_end", "")
        severity = group.get("severity_level", "低")
        score = group.get("severity_score", 0)
        group_type = group.get("group_type", "")
        desc = group.get("description", "")
        causes = group.get("possible_causes", "")

        # 严重度颜色
        if severity == "高":
            sev_color = RED
            sev_label = "高严重度"
        elif severity == "中":
            sev_color = YELLOW
            sev_label = "中严重度"
        else:
            sev_color = GREEN
            sev_label = "低严重度"

        # 边框
        border = "═" * 56

        print(f"\n{self._color(border, CYAN)}")
        score_text = f"评分: {score:.1f}"
        print(f"{self._color('║', CYAN)} {self._bold(group_id)} {self._color('[', DIM)}{self._color(sev_label, sev_color)}{self._color(']', DIM)} {self._color(score_text, CYAN)}")
        print(f"{self._color(border, CYAN)}")

        # 基本信息
        print(f"{self._color('║', CYAN)} {self._dim('科室:') if not self.use_color else ''}{dept}    {self._dim('时间:') if not self.use_color else ''}{time_start} ~ {time_end}")
        print(f"{self._color('║', CYAN)} {self._dim('类型:') if not self.use_color else ''}{group_type}")
        print(f"{self._color('─' * 56, CYAN)}")

        # 描述
        print(f"{self._color('║', CYAN)} {self._bold('异常描述:')}")
        print(f"{self._color('║', CYAN)} {desc}")

        # 可能原因
        if causes:
            print(f"{self._color('║', CYAN)} {self._bold('可能原因:')}")
            print(f"{self._color('║', CYAN)} {causes}")

        # 涉及指标
        indicators = group.get("indicators", [])
        if indicators:
            print(f"{self._color('─' * 56, CYAN)}")
            print(f"{self._color('║', CYAN)} {self._bold('涉及指标:')}")
            for ind in indicators:
                print(f"{self._color('║', CYAN)}   {self._color('•', RED)} {ind}")

        # 异常事件详情
        if events:
            print(f"{self._color('─' * 56, CYAN)}")
            print(f"{self._color('║', CYAN)} {self._bold('事件详情:')}")
            for evt in events[:5]:
                evt_name = evt.get("indicator_name", "")
                evt_value = evt.get("actual_value", 0)
                evt_dev = evt.get("deviation_ratio", 0)
                evt_type = evt.get("event_type", "")
                print(f"{self._color('║', CYAN)}   {self._color('→', YELLOW)} {evt_name}: {evt_value:.2f} (偏离 {evt_dev:.2%}) [{evt_type}]")

        # 叙事
        if narrative:
            print(f"{self._color('─' * 56, CYAN)}")
            print(f"{self._color('║', CYAN)} {self._bold('异常故事链:')}")
            # 叙事文本可能较长，分行显示
            narrative_lines = narrative.split("\n")
            for line in narrative_lines[:4]:
                if line.strip():
                    print(f"{self._color('║', CYAN)} {line}")
            if len(narrative_lines) > 4:
                print(f"{self._color('║', CYAN)}   {self._dim('...')} ")

        print(f"{self._color(border, CYAN)}")

    def print_dashboard(
        self,
        anomaly_groups: List[Dict[str, Any]],
        correlation_pairs: List[Dict[str, Any]],
        stats: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        打印完整仪表板视图

        Args:
            anomaly_groups: 异常组列表
            correlation_pairs: 相关性对列表
            stats: 统计摘要字典
        """
        # 标题
        print(f"\n{self._bold('╔' + '═' * 58 + '╗')}")
        print(f"{self._bold('║')} {self._color('质控指标异常关联侦探台账 - 可视化仪表板', CYAN)}")
        print(f"{self._bold('╚' + '═' * 58 + '╝')}")

        # 统计摘要
        if stats:
            print(f"\n{self._bold('【统计摘要】')}")
            print(f"  异常组总数: {stats.get('total_groups', 0)}")
            high = stats.get('high_severity', 0)
            medium = stats.get('medium_severity', 0)
            low = stats.get('low_severity', 0)
            print(f"  {self._color('●', RED)} 高严重度: {high}  {self._color('○', YELLOW)} 中严重度: {medium}  {self._color('◎', GREEN)} 低严重度: {low}")
            print(f"  强相关对数量: {stats.get('total_correlations', 0)}")

        # 严重度分布条形图
        if anomaly_groups:
            print(f"\n{self._bold('【严重度分布】')}")
            high = len([g for g in anomaly_groups if g.get("severity_level") == "高"])
            medium = len([g for g in anomaly_groups if g.get("severity_level") == "中"])
            low = len([g for g in anomaly_groups if g.get("severity_level") == "低"])
            total = len(anomaly_groups)

            if total > 0:
                high_bar = "█" * high + "░" * (total - high)
                medium_bar = "░" * medium + "█" * medium + "░" * (total - medium)
                low_bar = "░" * (total - low) + "█" * low

                print(f"  高 ({high:2d}): {self._color(high_bar, RED)} {high * 100 // total if total > 0 else 0}%")
                print(f"  中 ({medium:2d}): {self._color(medium_bar, YELLOW)} {medium * 100 // total if total > 0 else 0}%")
                print(f"  低 ({low:2d}): {self._color(low_bar, GREEN)} {low * 100 // total if total > 0 else 0}%")

        # 相关系数矩阵（Top 5）
        print()
        self.print_correlation_matrix(correlation_pairs, top_n=5)

        # 科室分布
        if anomaly_groups:
            print(f"\n{self._bold('【科室分布 Top 5】')}")
            dept_counts: Dict[str, int] = {}
            for g in anomaly_groups:
                dept = g.get("dept_name", "未知")
                dept_counts[dept] = dept_counts.get(dept, 0) + 1

            sorted_depts = sorted(dept_counts.items(), key=lambda x: -x[1])[:5]
            max_count = max([c for _, c in sorted_depts]) if sorted_depts else 1

            for dept, count in sorted_depts:
                bar_len = int(count / max_count * 20)
                bar = "█" * bar_len + "░" * (20 - bar_len)
                print(f"  {dept:<10} {self._color(bar, MAGENTA)} {count}")

        # 异常组列表（按时间线）
        if anomaly_groups:
            print()
            self.print_anomaly_timeline(anomaly_groups[:15])

        print()

    def print_legend(self) -> None:
        """打印图例"""
        print(f"\n{self._bold('【颜色图例】')}")
        print(f"  {RED}■{RESET} 高严重度 / 负相关")
        print(f"  {YELLOW}■{RESET} 中严重度 / 警告")
        print(f"  {GREEN}■{RESET} 低严重度 / 正相关")
        print(f"  {CYAN}■{RESET} 信息/标题")
        print(f"  {MAGENTA}■{RESET} 科室分布")
        print()


if __name__ == "__main__":
    # 测试终端可视化器
    from src.db import get_connection

    viz = TerminalVisualizer()

    # 从数据库加载数据测试
    db_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "data", "quality_ledger.db"
    )

    conn = get_connection(db_path)
    cursor = conn.cursor()

    # 查询异常组
    cursor.execute("""
        SELECT group_id, severity_level, severity_score, dept_name,
               time_window_start, time_window_end, description, possible_causes,
               group_type
        FROM anomaly_groups
        ORDER BY severity_score DESC
        LIMIT 10
    """)
    groups = [dict(row) for row in cursor.fetchall()]

    # 查询相关性
    cursor.execute("""
        SELECT indicator_a as indicator_1, indicator_b as indicator_2,
               correlation_coefficient as correlation,
               CASE WHEN correlation_coefficient > 0 THEN 'positive' ELSE 'negative' END as direction
        FROM correlation_results
        ORDER BY ABS(correlation_coefficient) DESC
        LIMIT 10
    """)
    correlations = [dict(row) for row in cursor.fetchall()]

    conn.close()

    if groups or correlations:
        # 打印图例
        viz.print_legend()

        # 打印仪表板
        viz.print_dashboard(
            anomaly_groups=groups,
            correlation_pairs=correlations,
            stats={
                "total_groups": len(groups),
                "high_severity": len([g for g in groups if g.get("severity_level") == "高"]),
                "medium_severity": len([g for g in groups if g.get("severity_level") == "中"]),
                "low_severity": len([g for g in groups if g.get("severity_level") == "低"]),
                "total_correlations": len(correlations)
            }
        )
    else:
        print("暂无数据，请先运行 analyze 命令")
