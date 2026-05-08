"""
异常根因追溯模块
基于因果链规则追溯异常组的最可能根因指标
"""
from typing import Optional, Dict, List, Any, Tuple
from collections import defaultdict


class RootCauseTracer:
    """异常根因追溯器"""

    def __init__(
        self,
        max_trace_depth: int = 3,
        min_causality_correlation: float = 0.6
    ):
        """
        初始化异常根因追溯器

        Args:
            max_trace_depth: 最大追溯深度，默认3层
            min_causality_correlation: 最小因果相关系数，默认0.6
        """
        self.max_trace_depth = max_trace_depth
        self.min_causality_correlation = min_causality_correlation

        self._causality_events: List[Dict[str, Any]] = []
        self._anomaly_groups: List[Dict[str, Any]] = []
        self._root_cause_results: List[Dict[str, Any]] = []

    def set_causality_events(
        self,
        causality_events: List[Dict[str, Any]]
    ) -> None:
        """
        设置因果链事件列表

        Args:
            causality_events: 因果链事件列表
        """
        self._causality_events = causality_events or []

    def set_anomaly_groups(
        self,
        anomaly_groups: List[Dict[str, Any]]
    ) -> None:
        """
        设置异常组列表

        Args:
            anomaly_groups: 异常组列表
        """
        self._anomaly_groups = anomaly_groups or []

    def trace(
        self,
        group_id: Optional[str] = None,
        dept_name: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        追溯异常组的根因

        Args:
            group_id: 可选，指定异常组ID；若不指定则分析所有异常组
            dept_name: 可选，指定科室名称

        Returns:
            List[Dict[str, Any]]: 根因追溯结果列表
        """
        root_causes = []

        # 按科室组织因果链事件
        causality_by_dept = self._group_causality_by_dept()

        # 获取要分析的异常组
        groups_to_analyze = self._get_groups_to_analyze(group_id, dept_name)

        for group in groups_to_analyze:
            group_id_val = group.get("group_id", "")
            dept = group.get("dept_name", "全院")

            # 获取该组的因果链事件
            dept_causality = causality_by_dept.get(dept, [])

            # 构建该科室的因果链图
            chain_graph = self._build_chain_graph(dept_causality)

            # 追溯根因
            group_root_causes = self._find_root_causes(
                group, chain_graph, dept_causality
            )

            root_causes.extend(group_root_causes)

        self._root_cause_results = root_causes
        return root_causes

    def _group_causality_by_dept(
        self
    ) -> Dict[str, List[Dict[str, Any]]]:
        """按科室组织因果链事件"""
        causality_by_dept: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        for event in self._causality_events:
            if event.get("event_type") != "causality":
                continue

            dept = event.get("dept_name", "全院")
            correlation = abs(event.get("correlation", 0))

            # 过滤弱相关性
            if correlation < self.min_causality_correlation:
                continue

            causality_by_dept[dept].append(event)

        return causality_by_dept

    def _get_groups_to_analyze(
        self,
        group_id: Optional[str],
        dept_name: Optional[str]
    ) -> List[Dict[str, Any]]:
        """获取要分析的异常组"""
        if group_id:
            for g in self._anomaly_groups:
                if g.get("group_id") == group_id:
                    return [g]
            return []

        if dept_name:
            return [g for g in self._anomaly_groups
                     if g.get("dept_name") == dept_name]

        return self._anomaly_groups

    def _build_chain_graph(
        self,
        causality_events: List[Dict[str, Any]]
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        构建因果链图

        Args:
            causality_events: 因果链事件列表

        Returns:
            Dict[str, List[Dict]]: 邻接表表示的因果链图
                                 key: 先导指标, value: 跟随指标列表及事件信息
        """
        graph: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        for event in causality_events:
            leading = event.get("leading_indicator", "")
            following = event.get("following_indicator", "")

            if not leading or not following:
                continue

            graph[leading].append({
                "indicator": following,
                "lag": event.get("lag_months", 0),
                "correlation": event.get("correlation", 0),
                "leading_time": event.get("leading_time", ""),
                "event": event
            })

        return graph

    def _find_root_causes(
        self,
        group: Dict[str, Any],
        chain_graph: Dict[str, List[Dict[str, Any]]],
        causality_events: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        找出异常组的根因

        Args:
            group: 异常组
            chain_graph: 因果链图
            causality_events: 因果链事件列表

        Returns:
            List[Dict[str, Any]]: 根因列表
        """
        group_indicators = set(group.get("indicators", []))
        root_causes = []

        # 找出没有前驱节点的指标（可能是根因）
        all_following = set()
        for leading, followings in chain_graph.items():
            for f in followings:
                all_following.add(f["indicator"])

        # 根因候选：组内指标中，不作为任何因果链跟随项的指标
        # 或者是被其他组内指标作为先导的指标
        candidate_indicators = []

        for indicator in group_indicators:
            # 如果该指标在组内作为先导出现，它是根因候选
            if indicator in chain_graph:
                candidate_indicators.append(indicator)
            # 如果该指标不是任何因果链的跟随项，它是根因候选
            elif indicator not in all_following:
                candidate_indicators.append(indicator)

        # 如果没有候选，说明所有指标都有关联依赖，选择关联最强的作为根因
        if not candidate_indicators:
            strongest = self._find_strongest_correlation_indicator(
                group_indicators, causality_events
            )
            if strongest:
                candidate_indicators = [strongest]

        # 为每个候选根因构建追溯报告
        for candidate in candidate_indicators:
            root_cause = self._build_root_cause_report(
                candidate, group, chain_graph, causality_events
            )
            if root_cause:
                root_causes.append(root_cause)

        # 按影响范围和强度排序
        root_causes.sort(
            key=lambda x: (x.get("affected_count", 0) * x.get("correlation_strength", 0)),
            reverse=True
        )

        return root_causes

    def _find_strongest_correlation_indicator(
        self,
        indicators: set,
        causality_events: List[Dict[str, Any]]
    ) -> Optional[str]:
        """找出相关性最强的指标"""
        indicator_scores: Dict[str, float] = defaultdict(float)

        for event in causality_events:
            leading = event.get("leading_indicator", "")
            following = event.get("following_indicator", "")
            correlation = abs(event.get("correlation", 0))

            if leading in indicators:
                indicator_scores[leading] += correlation
            if following in indicators:
                indicator_scores[following] += correlation

        if not indicator_scores:
            return None

        return max(indicator_scores.items(), key=lambda x: x[1])[0]

    def _build_root_cause_report(
        self,
        root_indicator: str,
        group: Dict[str, Any],
        chain_graph: Dict[str, List[Dict[str, Any]]],
        causality_events: List[Dict[str, Any]]
    ) -> Optional[Dict[str, Any]]:
        """
        构建根因报告

        Args:
            root_indicator: 根因指标名称
            group: 所属异常组
            chain_graph: 因果链图
            causality_events: 因果链事件列表

        Returns:
            Dict[str, Any]: 根因报告
        """
        # 获取该指标直接影响的跟随指标
        direct_effects = chain_graph.get(root_indicator, [])

        # 递归查找间接影响（深度追溯）
        all_affected = []
        visited = set()

        self._recursive_trace_effects(
            root_indicator, chain_graph, all_affected, visited, depth=0
        )

        # 计算综合影响评分
        correlation_strength = sum(
            abs(e.get("correlation", 0)) for e in direct_effects
        ) / max(len(direct_effects), 1)

        # 查找最早的触发时间
        earliest_time = None
        for event in causality_events:
            if event.get("leading_indicator") == root_indicator:
                time = event.get("leading_time", "")
                if not earliest_time or time < earliest_time:
                    earliest_time = time

        return {
            "root_cause_indicator": root_indicator,
            "group_id": group.get("group_id", ""),
            "dept_name": group.get("dept_name", "全院"),
            "earliest_trigger_time": earliest_time or group.get("time_window_start", ""),
            "affected_indicators": [e["indicator"] for e in all_affected],
            "affected_count": len(all_affected),
            "direct_effect_count": len(direct_effects),
            "correlation_strength": round(correlation_strength, 4),
            "chain_length": self._get_chain_length(root_indicator, chain_graph),
            "description": self._generate_root_cause_description(
                root_indicator, all_affected, correlation_strength
            )
        }

    def _recursive_trace_effects(
        self,
        indicator: str,
        chain_graph: Dict[str, List[Dict[str, Any]]],
        all_affected: List[Dict[str, Any]],
        visited: set,
        depth: int
    ) -> None:
        """
        递归追溯影响链

        Args:
            indicator: 当前指标
            chain_graph: 因果链图
            all_affected: 受影响指标列表（输出参数）
            visited: 已访问节点集合
            depth: 当前深度
        """
        if depth >= self.max_trace_depth:
            return

        if indicator in visited:
            return

        visited.add(indicator)

        effects = chain_graph.get(indicator, [])
        for effect in effects:
            affected_indicator = effect["indicator"]
            all_affected.append({
                "indicator": affected_indicator,
                "lag": effect.get("lag", 0),
                "correlation": effect.get("correlation", 0),
                "depth": depth + 1
            })

            # 递归追溯
            self._recursive_trace_effects(
                affected_indicator, chain_graph,
                all_affected, visited, depth + 1
            )

    def _get_chain_length(
        self,
        root_indicator: str,
        chain_graph: Dict[str, List[Dict[str, Any]]]
    ) -> int:
        """计算因果链长度"""
        if root_indicator not in chain_graph:
            return 0

        max_depth = 0
        visited = set()

        def trace_depth(indicator: str, depth: int) -> int:
            if indicator not in chain_graph or indicator in visited:
                return depth

            visited.add(indicator)
            effects = chain_graph[indicator]

            if not effects:
                return depth

            max_child_depth = 0
            for effect in effects:
                child_depth = trace_depth(effect["indicator"], depth + 1)
                max_child_depth = max(max_child_depth, child_depth)

            return max_child_depth

        return trace_depth(root_indicator, 1)

    def _generate_root_cause_description(
        self,
        root_indicator: str,
        affected: List[Dict[str, Any]],
        correlation: float
    ) -> str:
        """生成根因描述文本"""
        affected_names = [a["indicator"] for a in affected[:3]]
        affected_str = "、".join(affected_names)

        if len(affected) > 3:
            affected_str += f"等{len(affected)}项"

        chain_desc = "传导" if affected else "独立"

        return (
            f"{root_indicator}为先导指标的异常组，"
            f"{chain_desc}影响{len(affected)}个指标"
            f"（{affected_str}），"
            f"相关性强度{correlation:.2f}"
        )

    def get_root_cause_report(
        self,
        group_id: Optional[str] = None,
        dept_name: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        获取根因报告

        Args:
            group_id: 可选，指定异常组ID
            dept_name: 可选，指定科室名称

        Returns:
            Dict[str, Any]: 根因报告汇总
        """
        # 如果没有已计算的结果，先执行追溯
        if not self._root_cause_results:
            self.trace(group_id, dept_name)

        # 按科室和严重度分组
        report_by_dept: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

        for rc in self._root_cause_results:
            dept = rc.get("dept_name", "全院")
            report_by_dept[dept].append(rc)

        return {
            "total_root_causes": len(self._root_cause_results),
            "departments": list(report_by_dept.keys()),
            "report_by_department": dict(report_by_dept),
            "summary": self._generate_summary()
        }

    def _generate_summary(self) -> str:
        """生成报告摘要"""
        if not self._root_cause_results:
            return "未发现显著根因"

        dept_count = len(set(rc.get("dept_name", "") for rc in self._root_cause_results))
        total_affected = sum(rc.get("affected_count", 0) for rc in self._root_cause_results)

        # 找出最高相关的根因
        strongest = max(
            self._root_cause_results,
            key=lambda x: x.get("correlation_strength", 0)
        )

        summary = (
            f"共发现{len(self._root_cause_results)}个根因，"
            f"涉及{dept_count}个科室，"
            f"累计影响{total_affected}个指标。"
        )

        if strongest:
            summary += (
                f"最强关联根因：{strongest.get('root_cause_indicator', '未知')}，"
                f"相关性强度{strongest.get('correlation_strength', 0):.2f}。"
            )

        return summary

    def get_analysis_summary(self) -> Dict[str, Any]:
        """
        获取分析摘要

        Returns:
            Dict[str, Any]: 分析摘要信息
        """
        return {
            "total_root_causes": len(self._root_cause_results),
            "max_trace_depth": self.max_trace_depth,
            "min_causality_correlation": self.min_causality_correlation,
            "total_causality_events": len(self._causality_events),
            "total_anomaly_groups": len(self._anomaly_groups)
        }


if __name__ == "__main__":
    # 测试根因追溯模块
    from src.engines.anomaly_rule_engine import AnomalyRuleEngine
    from src.adapters.his_fee_adapter import HisFeeAdapter
    from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
    from src.adapters.hospitalization_adapter import HospitalizationAdapter
    from src.engines.indicator_calculator import IndicatorCalculator
    from src.engines.correlation_analyzer import CorrelationAnalyzer

    print("=== 测试异常根因追溯模块 ===")

    # 加载数据
    calculator = IndicatorCalculator(correlation_threshold=0.7)

    his_adapter = HisFeeAdapter()
    his_adapter.load()
    calculator.add_adapter("his_fee", his_adapter)

    pres_adapter = EmrPrescriptionAdapter()
    pres_adapter.load()
    calculator.add_adapter("prescription", pres_adapter)

    hosp_adapter = HospitalizationAdapter()
    hosp_adapter.load()
    calculator.add_adapter("hospitalization", hosp_adapter)

    # 计算指标
    indicators_df = calculator.calculate_all()
    print(f"共 {len(indicators_df)} 条指标")

    # 初始化相关性分析引擎并检测滞后相关性
    corr_analyzer = CorrelationAnalyzer(correlation_threshold=0.7, max_lag_days=60)
    corr_analyzer.set_indicators(indicators_df)

    # 检测所有滞后相关性
    lagged_correlations = corr_analyzer.detect_all_lagged_correlations(
        min_lag_correlation=0.5
    )
    print(f"发现 {len(lagged_correlations)} 对滞后相关指标")

    # 初始化异常标记规则引擎
    rule_engine = AnomalyRuleEngine()
    rule_engine.set_indicators(indicators_df)
    rule_engine.set_correlation_data(lagged_correlations=lagged_correlations)

    # 应用因果链规则
    causality_events = rule_engine.apply_causality_rules()
    print(f"因果链事件: {len(causality_events)} 个")

    # 获取异常组
    anomaly_groups = rule_engine.get_anomaly_groups()
    print(f"异常组: {len(anomaly_groups)} 个")

    # 初始化根因追溯器
    tracer = RootCauseTracer(max_trace_depth=3, min_causality_correlation=0.6)
    tracer.set_causality_events(causality_events)
    tracer.set_anomaly_groups(anomaly_groups)

    # 执行追溯
    root_causes = tracer.trace()
    print(f"\n发现 {len(root_causes)} 个根因:")

    for rc in root_causes[:5]:
        print(f"\n根因指标: {rc['root_cause_indicator']}")
        print(f"  科室: {rc['dept_name']}")
        print(f"  最早触发时间: {rc['earliest_trigger_time']}")
        print(f"  影响指标数: {rc['affected_count']}")
        print(f"  相关性强度: {rc['correlation_strength']}")
        print(f"  描述: {rc['description']}")

    # 获取汇总报告
    print("\n=== 根因报告汇总 ===")
    report = tracer.get_root_cause_report()
    print(f"总计根因数: {report['total_root_causes']}")
    print(f"涉及科室: {', '.join(report['departments'])}")
    print(f"摘要: {report['summary']}")

    print("\n=== 分析摘要 ===")
    summary = tracer.get_analysis_summary()
    for key, value in summary.items():
        print(f"  {key}: {value}")