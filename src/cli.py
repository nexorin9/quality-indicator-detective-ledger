"""
CLI入口和交互界面
命令行交互界面，支持加载数据、查询异常、导出报告
"""
import argparse
import sys
import os
from typing import Optional, Dict, Any, List

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.adapters.his_fee_adapter import HisFeeAdapter
from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
from src.adapters.hospitalization_adapter import HospitalizationAdapter
from src.engines.indicator_calculator import IndicatorCalculator
from src.engines.correlation_analyzer import CorrelationAnalyzer
from src.engines.anomaly_rule_engine import AnomalyRuleEngine
from src.generators.narrator import NarrativeGenerator
from src.db import init_db, get_connection


class CLI:
    """命令行交互界面"""

    def __init__(self, db_path: Optional[str] = None):
        """
        初始化CLI

        Args:
            db_path: 数据库路径
        """
        self.db_path = db_path or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "data", "quality_ledger.db"
        )
        self.indicators_df = None
        self.correlation_matrix = None
        self.anomaly_groups = []
        self.narratives = []

    def cmd_analyze(self, args) -> int:
        """
        触发全量分析

        Args:
            args: 命令行参数

        Returns:
            int: 0表示成功
        """
        print("=" * 60)
        print("质控指标关联异常侦探台账 - 全量分析")
        print("=" * 60)

        # 初始化数据库
        init_db(self.db_path)

        # 1. 加载数据
        print("\n[1/6] 加载数据源...")
        his_adapter = HisFeeAdapter()
        his_adapter.load()
        print(f"  - HIS费用台账: {len(his_adapter.get_indicators())} 条指标")

        pres_adapter = EmrPrescriptionAdapter()
        pres_adapter.load()
        print(f"  - 处方点评数据: {len(pres_adapter.get_indicators())} 条指标")

        hosp_adapter = HospitalizationAdapter()
        hosp_adapter.load()
        print(f"  - 住院指标数据: {len(hosp_adapter.get_indicators())} 条指标")

        # 2. 计算指标
        print("\n[2/6] 计算标准化指标...")
        calculator = IndicatorCalculator(correlation_threshold=args.correlation_threshold)
        calculator.add_adapter("his_fee", his_adapter)
        calculator.add_adapter("prescription", pres_adapter)
        calculator.add_adapter("hospitalization", hosp_adapter)

        self.indicators_df = calculator.calculate_all()
        print(f"  - 共 {len(self.indicators_df)} 条标准化指标")

        # 3. 相关性分析
        print("\n[3/6] 相关性分析...")
        analyzer = CorrelationAnalyzer(
            correlation_threshold=args.correlation_threshold,
            max_lag_days=args.max_lag_days
        )
        analyzer.set_indicators(self.indicators_df)

        strong_correlations = analyzer.get_strong_correlations()
        print(f"  - 发现 {len(strong_correlations)} 对强相关指标")

        lagged_correlations = analyzer.detect_all_lagged_correlations()
        print(f"  - 发现 {len(lagged_correlations)} 条滞后相关性")

        # 4. 异常检测
        print("\n[4/6] 异常检测...")
        rule_engine = AnomalyRuleEngine()
        rule_engine.set_indicators(self.indicators_df)
        rule_engine.set_correlation_data(
            lagged_correlations=lagged_correlations,
            strong_correlations=strong_correlations
        )

        threshold_events = rule_engine.apply_threshold_rules()
        print(f"  - 阈值规则: {len(threshold_events)} 个异常事件")

        sequence_events = rule_engine.apply_sequence_rules()
        print(f"  - 序列规则: {len(sequence_events)} 个序列异常")

        causality_events = rule_engine.apply_causality_rules()
        print(f"  - 因果规则: {len(causality_events)} 个因果链事件")

        all_events = threshold_events + sequence_events + causality_events
        self.anomaly_groups = rule_engine.get_anomaly_groups(all_events)
        print(f"  - 共生成 {len(self.anomaly_groups)} 个异常组")

        # 5. 生成叙事
        print("\n[5/6] 生成异常故事链...")
        narrator = NarrativeGenerator()

        for group in self.anomaly_groups[:5]:  # 最多处理前5个高严重度组
            story = narrator.generate_story(group)
            group["story"] = story
            self.narratives.append({
                "group_id": group["group_id"],
                "story": story
            })

        print(f"  - 已生成 {len(self.narratives)} 条叙事")

        # 6. 保存结果
        print("\n[6/6] 保存结果...")
        self._save_results()
        print("  - 结果已保存到数据库")

        # 显示摘要
        print("\n" + "=" * 60)
        print("分析完成！")
        print("=" * 60)
        print(f"  异常组总数: {len(self.anomaly_groups)}")
        high = len([g for g in self.anomaly_groups if g["severity_level"] == "高"])
        medium = len([g for g in self.anomaly_groups if g["severity_level"] == "中"])
        low = len([g for g in self.anomaly_groups if g["severity_level"] == "低"])
        print(f"  - 高严重度: {high}")
        print(f"  - 中严重度: {medium}")
        print(f"  - 低严重度: {low}")

        return 0

    def cmd_query(self, args) -> int:
        """
        查询异常组

        Args:
            args: 命令行参数

        Returns:
            int: 0表示成功
        """
        print("=" * 60)
        print("异常组查询")
        print("=" * 60)

        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        # 构建查询条件
        where_clauses = []
        params = []

        if args.dept:
            where_clauses.append("dept_name = ?")
            params.append(args.dept)

        if args.severity:
            where_clauses.append("severity_level = ?")
            params.append(args.severity)

        if args.start_date:
            where_clauses.append("time_window_start >= ?")
            params.append(args.start_date)

        if args.end_date:
            where_clauses.append("time_window_end <= ?")
            params.append(args.end_date)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        # 查询异常组
        sql = f"""
            SELECT group_id, group_type, severity_level, severity_score,
                   dept_name, time_window_start, time_window_end,
                   description, possible_causes
            FROM anomaly_groups
            WHERE {where_sql}
            ORDER BY severity_score DESC
            LIMIT {args.limit}
        """

        cursor.execute(sql, params)
        groups = cursor.fetchall()

        if not groups:
            print("\n未找到匹配的异常组")
            conn.close()
            return 0

        print(f"\n找到 {len(groups)} 个异常组:\n")

        for i, group in enumerate(groups):
            print(f"【{i + 1}】{group['group_id']}")
            print(f"    科室: {group['dept_name']}")
            print(f"    时间: {group['time_window_start']} ~ {group['time_window_end']}")
            print(f"    严重度: {group['severity_level']} (评分: {group['severity_score']})")
            print(f"    类型: {group['group_type']}")
            print(f"    描述: {group['description']}")
            print(f"    可能原因: {group['possible_causes']}")

            # 查询组内的事件
            cursor.execute(
                "SELECT event_id, indicator_name, actual_value, deviation_ratio, event_type "
                "FROM anomaly_events WHERE group_id = ?",
                (group["group_id"],)
            )
            events = cursor.fetchall()
            if events:
                print(f"    涉及事件: {len(events)} 个")
                for evt in events[:3]:
                    print(f"      - {evt['indicator_name']}: {evt['actual_value']} (偏离 {evt['deviation_ratio']:.2%})")
                if len(events) > 3:
                    print(f"      ... 还有 {len(events) - 3} 个事件")
            print()

        conn.close()
        return 0

    def filter_by_dept(self, cursor, dept_name: str) -> List[Dict[str, Any]]:
        """
        按科室筛选异常组

        Args:
            cursor: 数据库游标
            dept_name: 科室名称

        Returns:
            List[Dict[str, Any]]: 异常组列表
        """
        cursor.execute(
            "SELECT * FROM anomaly_groups WHERE dept_name = ? ORDER BY severity_score DESC",
            (dept_name,)
        )
        return cursor.fetchall()

    def filter_by_time_range(
        self, cursor, start_date: str, end_date: str
    ) -> List[Dict[str, Any]]:
        """
        按时间范围筛选异常组

        Args:
            cursor: 数据库游标
            start_date: 开始日期 (YYYY-MM-DD)
            end_date: 结束日期 (YYYY-MM-DD)

        Returns:
            List[Dict[str, Any]]: 异常组列表
        """
        cursor.execute(
            """SELECT * FROM anomaly_groups
               WHERE time_window_start >= ? AND time_window_end <= ?
               ORDER BY severity_score DESC""",
            (start_date, end_date)
        )
        return cursor.fetchall()

    def filter_by_severity(
        self, cursor, severity_level: str
    ) -> List[Dict[str, Any]]:
        """
        按异常等级筛选异常组

        Args:
            cursor: 数据库游标
            severity_level: 严重度等级 (高/中/低)

        Returns:
            List[Dict[str, Any]]: 异常组列表
        """
        cursor.execute(
            "SELECT * FROM anomaly_groups WHERE severity_level = ? ORDER BY severity_score DESC",
            (severity_level,)
        )
        return cursor.fetchall()

    def cmd_export(self, args) -> int:
        """
        导出CSV/Excel报告

        Args:
            args: 命令行参数

        Returns:
            int: 0表示成功
        """
        print("=" * 60)
        print("导出报告")
        print("=" * 60)

        output_path = args.output or os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "results.csv"
        )

        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        if args.format == "csv":
            # 导出CSV格式
            import csv

            cursor.execute("""
                SELECT ag.group_id, ag.severity_level, ag.severity_score,
                       ag.dept_name, ag.time_window_start, ag.description,
                       ae.indicator_name, ae.actual_value, ae.deviation_ratio
                FROM anomaly_groups ag
                LEFT JOIN anomaly_events ae ON ag.group_id = ae.group_id
                ORDER BY ag.severity_score DESC
            """)

            rows = cursor.fetchall()
            if not rows:
                print("\n没有数据可导出")
                conn.close()
                return 1

            with open(output_path, "w", encoding="utf-8-sig", newline="") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows([dict(row) for row in rows])

            print(f"\n已导出到: {output_path}")
            print(f"共 {len(rows)} 条记录")

        elif args.format == "json":
            # 导出JSON格式
            import json

            cursor.execute("SELECT * FROM anomaly_groups ORDER BY severity_score DESC")
            groups = [dict(row) for row in cursor.fetchall()]

            with open(output_path, "w", encoding="utf-8") as f:
                json.dump({
                    "anomaly_groups": groups,
                    "export_time": str(datetime.now())
                }, f, ensure_ascii=False, indent=2)

            print(f"\n已导出到: {output_path}")
            print(f"共 {len(groups)} 个异常组")

        conn.close()
        return 0

    def cmd_visualize(self, args) -> int:
        """
        终端彩色输出异常关联图

        Args:
            args: 命令行参数

        Returns:
            int: 0表示成功
        """
        # ANSI颜色代码
        RESET = "\033[0m"
        RED = "\033[91m"
        YELLOW = "\033[93m"
        GREEN = "\033[92m"
        BLUE = "\033[94m"
        CYAN = "\033[96m"
        MAGENTA = "\033[95m"
        BOLD = "\033[1m"

        print("=" * 60)
        print(f"{BOLD}质控指标异常关联可视化{RESET}")
        print("=" * 60)

        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        # 查询异常组
        cursor.execute("""
            SELECT group_id, severity_level, severity_score, dept_name,
                   time_window_start, time_window_end, description
            FROM anomaly_groups
            ORDER BY severity_score DESC
            LIMIT 10
        """)
        groups = cursor.fetchall()

        if not groups:
            print("\n暂无异常组数据，请先运行 analyze 命令")
            conn.close()
            return 0

        # 显示severity legend
        print(f"\n{BOLD}[严重度等级]{RESET}")
        print(f"  {RED}■ 高 (≥70){RESET}")
        print(f"  {YELLOW}■ 中 (40-69){RESET}")
        print(f"  {GREEN}■ 低 (<40){RESET}")

        # 显示异常组列表
        print(f"\n{BOLD}[异常组列表 (Top 10)]{RESET}")
        print("-" * 60)

        for i, group in enumerate(groups):
            severity = group["severity_level"]
            severity_color = RED if severity == "高" else (YELLOW if severity == "中" else GREEN)

            print(f"\n{CYAN}{i + 1}. {group['group_id']}{RESET}")
            print(f"   科室: {group['dept_name']} | 时间: {group['time_window_start']}")
            print(f"   严重度: {severity_color}{severity}{RESET} (评分: {group['severity_score']:.1f})")
            print(f"   描述: {group['description']}")

        print()
        return 0

    def cmd_history(self, args) -> int:
        """
        查询历史分析记录

        Args:
            args: 命令行参数

        Returns:
            int: 0表示成功
        """
        RESET = "\033[0m"
        BOLD = "\033[1m"
        CYAN = "\033[96m"
        YELLOW = "\033[93m"

        print("=" * 60)
        print(f"{BOLD}历史分析记录查询{RESET}")
        print("=" * 60)

        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        if args.list:
            # 列出所有历史分析记录
            cursor.execute("""
                SELECT created_at, COUNT(*) as group_count,
                       AVG(severity_score) as avg_severity,
                       MAX(severity_level) as max_severity
                FROM anomaly_groups
                GROUP BY DATE(created_at)
                ORDER BY created_at DESC
                LIMIT ?
            """, (args.limit,))

            records = cursor.fetchall()
            if not records:
                print("\n暂无历史分析记录")
                conn.close()
                return 0

            print(f"\n{BOLD}[历史分析记录]{RESET}")
            print("-" * 60)
            for record in records:
                date_str = record["created_at"][:10] if record["created_at"] else "unknown"
                print(f"{CYAN}{date_str}{RESET} | 异常组: {record['group_count']} | 平均严重度: {record['avg_severity']:.1f} | 最高等级: {record['max_severity']}")

        elif args.diff:
            # 对比两个历史版本的异常差异
            parts = args.diff.split(",")
            if len(parts) != 2:
                print("错误: --diff 参数格式应为 DATE1,DATE2 (如: 2024-01-01,2024-01-02)")
                conn.close()
                return 1

            date1, date2 = parts[0].strip(), parts[1].strip()
            self.diff_history(cursor, date1, date2)

        else:
            # 默认显示最近的分析
            cursor.execute("""
                SELECT * FROM anomaly_groups
                ORDER BY created_at DESC
                LIMIT ?
            """, (args.limit,))

            groups = cursor.fetchall()
            if not groups:
                print("\n暂无历史分析记录")
                conn.close()
                return 0

            print(f"\n{BOLD}[最近 {len(groups)} 条异常组记录]{RESET}")
            print("-" * 60)
            for i, group in enumerate(groups):
                print(f"\n{CYAN}{i + 1}. {group['group_id']}{RESET}")
                print(f"   科室: {group['dept_name']} | 时间: {group['time_window_start']}")
                print(f"   严重度: {group['severity_level']} (评分: {group['severity_score']:.1f})")
                print(f"   描述: {group['description'][:50]}...")

        conn.close()
        return 0

    def query_history(self, cursor, limit: int = 20) -> List[Dict[str, Any]]:
        """
        查询历史分析记录

        Args:
            cursor: 数据库游标
            limit: 返回记录数量

        Returns:
            List[Dict[str, Any]]: 历史记录列表
        """
        cursor.execute("""
            SELECT * FROM anomaly_groups
            ORDER BY created_at DESC
            LIMIT ?
        """, (limit,))
        return cursor.fetchall()

    def diff_history(self, cursor, date1: str, date2: str) -> None:
        """
        对比两个历史版本的异常差异

        Args:
            cursor: 数据库游标
            date1: 第一个日期 (YYYY-MM-DD)
            date2: 第二个日期 (YYYY-MM-DD)
        """
        RESET = "\033[0m"
        GREEN = "\033[92m"
        RED = "\033[91m"
        YELLOW = "\033[93m"
        BOLD = "\033[1m"
        CYAN = "\033[96m"

        print(f"\n{BOLD}异常差异对比: {date1} vs {date2}{RESET}")
        print("=" * 60)

        # 查询第一个日期的异常组
        cursor.execute("""
            SELECT * FROM anomaly_groups
            WHERE DATE(created_at) = ?
            ORDER BY severity_score DESC
        """, (date1,))
        groups1 = {g["group_id"]: g for g in cursor.fetchall()}

        # 查询第二个日期的异常组
        cursor.execute("""
            SELECT * FROM anomaly_groups
            WHERE DATE(created_at) = ?
            ORDER BY severity_score DESC
        """, (date2,))
        groups2 = {g["group_id"]: g for g in cursor.fetchall()}

        if not groups1 and not groups2:
            print(f"\n两个日期均无异常组记录")
            return

        ids1 = set(groups1.keys())
        ids2 = set(groups2.keys())

        # 新增的异常组（只在date2中出现）
        new_groups = ids2 - ids1
        # 消失的异常组（只在date1中出现）
        removed_groups = ids1 - ids2
        # 共有的异常组
        common_groups = ids1 & ids2

        print(f"\n{BOLD}[统计概览]{RESET}")
        print(f"  {date1}: {len(groups1)} 个异常组")
        print(f"  {date2}: {len(groups2)} 个异常组")
        print(f"  新增: {len(new_groups)} 个")
        print(f"  消失: {len(removed_groups)} 个")
        print(f"  共有: {len(common_groups)} 个")

        if new_groups:
            print(f"\n{GREEN}[新增异常组]{RESET}")
            for gid in sorted(new_groups):
                g = groups2[gid]
                print(f"  + {gid} | {g['dept_name']} | {g['severity_level']} | {g['description'][:40]}...")

        if removed_groups:
            print(f"\n{RED}[消失异常组]{RESET}")
            for gid in sorted(removed_groups):
                g = groups1[gid]
                print(f"  - {gid} | {g['dept_name']} | {g['severity_level']} | {g['description'][:40]}...")

        if common_groups:
            print(f"\n{YELLOW}[共有异常组（严重度变化）]{RESET}")
            for gid in sorted(common_groups):
                g1, g2 = groups1[gid], groups2[gid]
                score_change = g2["severity_score"] - g1["severity_score"]
                change_str = f"+{score_change:.1f}" if score_change >= 0 else f"{score_change:.1f}"
                change_color = GREEN if score_change >= 0 else RED
                print(f"  {gid}: {g1['severity_score']:.1f} → {g2['severity_score']:.1f} ({change_color}{change_str}{RESET})")

    def _save_results(self) -> None:
        """保存分析结果到数据库"""
        conn = get_connection(self.db_path)
        cursor = conn.cursor()

        # 保存异常组
        for group in self.anomaly_groups:
            cursor.execute("""
                INSERT OR REPLACE INTO anomaly_groups
                (group_id, group_type, severity_level, severity_score, dept_name,
                 time_window_start, time_window_end, description, possible_causes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                group["group_id"],
                group["group_type"],
                group["severity_level"],
                group["severity_score"],
                group["dept_name"],
                group["time_window_start"],
                group["time_window_end"],
                group["description"],
                group.get("possible_causes", "")
            ))

        # 保存异常事件（从阈值事件获取）
        for group in self.anomaly_groups:
            # 为每个异常组创建关联事件
            for indicator in group.get("indicators", []):
                event_id = f"EVT_{group['group_id'][4:]}"
                cursor.execute("""
                    INSERT OR IGNORE INTO anomaly_events
                    (event_id, group_id, indicator_name, dept_name, time_period,
                     actual_value, deviation_ratio, event_type)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    event_id,
                    group["group_id"],
                    indicator,
                    group["dept_name"],
                    group["time_window_start"],
                    0, 0, "grouped"
                ))

        # 保存叙事
        for narrative in self.narratives:
            cursor.execute("""
                INSERT OR REPLACE INTO narratives
                (narrative_id, group_id, story_text, generated_by)
                VALUES (?, ?, ?, ?)
            """, (
                f"NARR_{narrative['group_id'][4:]}",
                narrative["group_id"],
                narrative["story"],
                "LLM" if len(narrative["story"]) > 100 else "RULE"
            ))

        conn.commit()
        conn.close()


def main():
    """主入口函数"""
    parser = argparse.ArgumentParser(
        description="质控指标关联异常侦探台账",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.cli analyze                              # 全量分析
  python -m src.cli query --dept 内科                     # 查询内科异常组
  python -m src.cli query --severity 高                   # 查询高严重度异常组
  python -m src.cli export --format csv --output results.csv  # 导出CSV
  python -m src.cli visualize                             # 可视化输出

技术细节:
  数据源: HIS费用台账、处方点评数据、住院指标数据
  异常检测: 阈值规则 + 序列规则 + 因果规则
  相关性: 皮尔逊相关系数 + 时间滞后相关
  叙事生成: LLM生成异常故事链 (无API key时使用规则回退)

环境变量:
  LLM_API_KEY       - LLM API密钥 (可选)
  DB_PATH           - 数据库路径 (默认: data/quality_ledger.db)
  CORRELATION_THRESHOLD - 相关系数门槛 (默认: 0.7)
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # analyze 命令
    analyze_parser = subparsers.add_parser("analyze", help="执行全量分析")
    analyze_parser.add_argument(
        "--correlation-threshold",
        type=float,
        default=0.7,
        help="相关系数筛选门槛 (默认: 0.7)"
    )
    analyze_parser.add_argument(
        "--max-lag-days",
        type=int,
        default=60,
        help="最大滞后天数 (默认: 60)"
    )

    # query 命令
    query_parser = subparsers.add_parser("query", help="查询异常组")
    query_parser.add_argument("--dept", type=str, help="按科室筛选")
    query_parser.add_argument("--severity", type=str, choices=["高", "中", "低"], help="按严重度筛选")
    query_parser.add_argument("--limit", type=int, default=20, help="返回结果数量 (默认: 20)")
    query_parser.add_argument("--start-date", type=str, help="按开始日期筛选 (格式: YYYY-MM-DD)")
    query_parser.add_argument("--end-date", type=str, help="按结束日期筛选 (格式: YYYY-MM-DD)")

    # export 命令
    export_parser = subparsers.add_parser("export", help="导出报告")
    export_parser.add_argument("--format", type=str, choices=["csv", "json"], default="csv", help="导出格式 (默认: csv)")
    export_parser.add_argument("--output", type=str, help="输出文件路径")

    # visualize 命令
    visualize_parser = subparsers.add_parser("visualize", help="终端可视化")

    # history 命令
    history_parser = subparsers.add_parser("history", help="查询历史分析记录")
    history_parser.add_argument("--list", action="store_true", help="列出历史分析日期")
    history_parser.add_argument("--diff", type=str, help="对比两个日期的异常差异 (格式: YYYY-MM-DD,YYYY-MM-DD)")
    history_parser.add_argument("--limit", type=int, default=20, help="返回结果数量 (默认: 20)")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    cli = CLI()

    if args.command == "analyze":
        return cli.cmd_analyze(args)
    elif args.command == "query":
        return cli.cmd_query(args)
    elif args.command == "export":
        return cli.cmd_export(args)
    elif args.command == "visualize":
        return cli.cmd_visualize(args)
    elif args.command == "history":
        return cli.cmd_history(args)
    else:
        parser.print_help()
        return 1


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())