"""
异常标记规则引擎
规则引擎标记异常组与可疑因果链
"""
import uuid
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any, Tuple
from collections import defaultdict


class AnomalyRuleEngine:
    """异常标记规则引擎"""

    # 默认阈值配置
    DEFAULT_THRESHOLDS = {
        "均次费用": {"high": 5000, "low": 500},
        "药占比": {"high": 0.35, "low": 0.05},
        "均次处方金额": {"high": 800, "low": 50},
        "处方合格率": {"high": 1.0, "low": 0.7},
        "处方点评超时率": {"high": 0.3, "low": 0},
        "平均住院天数": {"high": 15, "low": 2},
        "再入院率": {"high": 0.15, "low": 0},
        "床位使用率": {"high": 0.95, "low": 0.3},
        "出院人数": {"high": 500, "low": 5},
        "急诊收治率": {"high": 0.8, "low": 0.1},
        "住院死亡率": {"high": 0.05, "low": 0},
    }

    def __init__(
        self,
        thresholds: Optional[Dict[str, Dict[str, float]]] = None,
        sequence_window_months: int = 3,
        causality_lag_months: int = 2,
        deviation_ratio_threshold: float = 0.2
    ):
        """
        初始化异常标记规则引擎

        Args:
            thresholds: 指标阈值配置字典，格式为 {指标名: {"high": 上限, "low": 下限}}
            sequence_window_months: 序列异常检测的时间窗口月数，默认3个月
            causality_lag_months: 因果链推断的最大滞后月数，默认2个月
            deviation_ratio_threshold: 偏离比率阈值，默认0.2（表示偏离基准20%）
        """
        self.thresholds = thresholds or self.DEFAULT_THRESHOLDS
        self.sequence_window_months = sequence_window_months
        self.causality_lag_months = causality_lag_months
        self.deviation_ratio_threshold = deviation_ratio_threshold

        self._indicators_df: Optional[pd.DataFrame] = None
        self._correlation_data: Optional[List[Dict[str, Any]]] = None
        self._anomaly_events: List[Dict[str, Any]] = []
        self._anomaly_groups: List[Dict[str, Any]] = []
        self._indicator_baselines: Dict[str, float] = {}

    def set_indicators(self, indicators_df: pd.DataFrame) -> None:
        """
        设置指标数据

        Args:
            indicators_df: 标准化指标DataFrame
        """
        self._indicators_df = indicators_df.copy() if indicators_df is not None else pd.DataFrame()
        self._calculate_baselines()

    def set_correlation_data(
        self,
        lagged_correlations: Optional[List[Dict[str, Any]]] = None,
        strong_correlations: Optional[List[Dict[str, Any]]] = None
    ) -> None:
        """
        设置相关性数据（用于因果链推断）

        Args:
            lagged_correlations: 滞后相关性结果列表
            strong_correlations: 强相关对列表
        """
        self._correlation_data = []
        if lagged_correlations:
            for corr in lagged_correlations:
                self._correlation_data.append({
                    "indicator_a": corr.get("indicator_a", ""),
                    "indicator_b": corr.get("indicator_b", ""),
                    "lag": corr.get("lag", 0),
                    "correlation": corr.get("correlation", 0),
                    "p_value": corr.get("p_value", 1),
                    "significant": corr.get("significant", False),
                    "type": "lagged"
                })
        if strong_correlations:
            for corr in strong_correlations:
                self._correlation_data.append({
                    "indicator_a": corr.get("indicator_1", ""),
                    "indicator_b": corr.get("indicator_2", ""),
                    "lag": 0,
                    "correlation": corr.get("correlation", 0),
                    "p_value": 0,
                    "significant": True,
                    "type": "strong"
                })

    def _calculate_baselines(self) -> None:
        """计算各指标的基准值（使用中位数作为基准）"""
        if self._indicators_df is None or self._indicators_df.empty:
            self._indicator_baselines = {}
            return

        for indicator_name in self._indicators_df["indicator_name"].unique():
            values = self._indicators_df[
                self._indicators_df["indicator_name"] == indicator_name
            ]["value"].values
            if len(values) > 0:
                self._indicator_baselines[indicator_name] = float(np.median(values))

    def apply_threshold_rules(
        self,
        indicators_df: Optional[pd.DataFrame] = None
    ) -> List[Dict[str, Any]]:
        """
        应用阈值规则：超标标记

        Args:
            indicators_df: 可选，指定指标数据；若未提供则使用已设置的指标数据

        Returns:
            List[Dict]: 异常事件列表
        """
        df = indicators_df if indicators_df is not None else self._indicators_df
        if df is None or df.empty:
            return []

        anomaly_events = []

        for _, row in df.iterrows():
            indicator_name = row["indicator_name"]
            dept_name = row.get("dept_name", "全院")
            time_period = row["time_period"]
            value = row["value"]

            # 获取该指标的阈值
            threshold = self.thresholds.get(indicator_name, None)

            if threshold is None:
                # 如果没有预设阈值，使用基准值计算偏离
                baseline = self._indicator_baselines.get(indicator_name, value)
                if baseline != 0:
                    deviation_ratio = abs(value - baseline) / baseline
                else:
                    deviation_ratio = 0

                if deviation_ratio >= self.deviation_ratio_threshold:
                    anomaly_events.append(self._create_anomaly_event(
                        indicator_name=indicator_name,
                        dept_name=dept_name,
                        time_period=time_period,
                        actual_value=value,
                        expected_value=baseline,
                        deviation_ratio=deviation_ratio,
                        event_type="threshold_baseline"
                    ))
            else:
                # 检查是否超过阈值
                if "high" in threshold and value > threshold["high"]:
                    deviation_ratio = (value - threshold["high"]) / threshold["high"] if threshold["high"] != 0 else 0
                    anomaly_events.append(self._create_anomaly_event(
                        indicator_name=indicator_name,
                        dept_name=dept_name,
                        time_period=time_period,
                        actual_value=value,
                        expected_value=threshold["high"],
                        deviation_ratio=deviation_ratio,
                        threshold_value=threshold["high"],
                        event_type="threshold_high"
                    ))

                if "low" in threshold and value < threshold["low"]:
                    deviation_ratio = (threshold["low"] - value) / threshold["low"] if threshold["low"] != 0 else 0
                    anomaly_events.append(self._create_anomaly_event(
                        indicator_name=indicator_name,
                        dept_name=dept_name,
                        time_period=time_period,
                        actual_value=value,
                        expected_value=threshold["low"],
                        deviation_ratio=deviation_ratio,
                        threshold_value=threshold["low"],
                        event_type="threshold_low"
                    ))

        self._anomaly_events.extend(anomaly_events)
        return anomaly_events

    def apply_sequence_rules(
        self,
        indicators_df: Optional[pd.DataFrame] = None,
        min_consecutive_deviations: int = 2
    ) -> List[Dict[str, Any]]:
        """
        应用序列异常检测规则：时间窗口内连续偏离

        Args:
            indicators_df: 可选，指定指标数据；若未提供则使用已设置的指标数据
            min_consecutive_deviations: 最少连续异常次数

        Returns:
            List[Dict]: 序列异常事件列表
        """
        df = indicators_df if indicators_df is not None else self._indicators_df
        if df is None or df.empty:
            return []

        # 按指标和科室分组
        anomaly_events = []

        for (indicator_name, dept_name), group in df.groupby(["indicator_name", "dept_name"]):
            if pd.isna(dept_name):
                dept_name = "全院"

            # 按时间排序
            group = group.sort_values("time_period")

            # 获取基准值
            baseline = self._indicator_baselines.get(indicator_name, None)
            if baseline is None:
                continue

            # 找到连续偏离的时间段
            consecutive_count = 0
            sequence_start = None

            for _, row in group.iterrows():
                value = row["value"]
                time_period = row["time_period"]

                if baseline != 0:
                    deviation_ratio = abs(value - baseline) / baseline
                else:
                    deviation_ratio = 0

                if deviation_ratio >= self.deviation_ratio_threshold:
                    if consecutive_count == 0:
                        sequence_start = time_period
                    consecutive_count += 1
                else:
                    # 偏离中断
                    if consecutive_count >= min_consecutive_deviations:
                        # 记录序列异常事件
                        anomaly_events.append({
                            "event_id": f"SEQ_{uuid.uuid4().hex[:8]}",
                            "indicator_name": indicator_name,
                            "dept_name": dept_name,
                            "time_period": sequence_start,
                            "sequence_length": consecutive_count,
                            "deviation_ratio": deviation_ratio,
                            "event_type": "sequence",
                            "description": f"连续{consecutive_count}个月偏离基准"
                        })
                    consecutive_count = 0
                    sequence_start = None

            # 检查末尾是否有未完成的序列
            if consecutive_count >= min_consecutive_deviations:
                anomaly_events.append({
                    "event_id": f"SEQ_{uuid.uuid4().hex[:8]}",
                    "indicator_name": indicator_name,
                    "dept_name": dept_name,
                    "time_period": sequence_start,
                    "sequence_length": consecutive_count,
                    "deviation_ratio": deviation_ratio,
                    "event_type": "sequence",
                    "description": f"连续{consecutive_count}个月偏离基准"
                })

        return anomaly_events

    def apply_causality_rules(
        self,
        indicators_df: Optional[pd.DataFrame] = None,
        correlation_data: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        应用因果链推断规则：先导指标触发跟随指标

        Args:
            indicators_df: 可选，指定指标数据
            correlation_data: 可选，指定相关性数据；若未提供则使用已设置的数据

        Returns:
            List[Dict]: 因果链事件列表
        """
        df = indicators_df if indicators_df is not None else self._indicators_df
        corr_data = correlation_data if correlation_data is not None else self._correlation_data

        if df is None or df.empty or not corr_data:
            return []

        causality_events = []

        # 按科室分组分析
        for dept_name in df["dept_name"].unique():
            if pd.isna(dept_name):
                dept_name = "全院"

            dept_data = df[df["dept_name"] == dept_name].copy()
            dept_data = dept_data.sort_values("time_period")

            # 获取该科室的时间周期列表
            time_periods = sorted(dept_data["time_period"].unique())

            for corr in corr_data:
                indicator_a = corr.get("indicator_a", "")
                indicator_b = corr.get("indicator_b", "")
                lag = corr.get("lag", 0)
                correlation = corr.get("correlation", 0)

                if not indicator_a or not indicator_b:
                    continue

                # 对于滞后相关，检测A领先B的情况
                if lag > 0:
                    # 检查是否有指标A先异常，随后指标B也异常
                    causality_events.extend(
                        self._detect_causality_chain(
                            dept_data, time_periods,
                            indicator_a, indicator_b,
                            lag, correlation, "lagged"
                        )
                    )
                elif abs(correlation) >= 0.8:
                    # 强相关（无滞后）视为同期因果
                    causality_events.extend(
                        self._detect_causality_chain(
                            dept_data, time_periods,
                            indicator_a, indicator_b,
                            0, correlation, "synchronous"
                        )
                    )

        return causality_events

    def _detect_causality_chain(
        self,
        dept_data: pd.DataFrame,
        time_periods: List[str],
        indicator_a: str,
        indicator_b: str,
        lag: int,
        correlation: float,
        chain_type: str
    ) -> List[Dict[str, Any]]:
        """检测单个因果链"""
        causality_events = []

        # 获取两个指标的数据
        data_a = dept_data[dept_data["indicator_name"] == indicator_a].copy()
        data_b = dept_data[dept_data["indicator_name"] == indicator_b].copy()

        if data_a.empty or data_b.empty:
            return []

        # 建立索引映射
        time_to_idx = {tp: i for i, tp in enumerate(time_periods)}

        baseline_a = self._indicator_baselines.get(indicator_a, 0)
        baseline_b = self._indicator_baselines.get(indicator_b, 0)

        # 检查每个时间点
        for i, tp in enumerate(time_periods):
            # 获取时间点A的值
            row_a = data_a[data_a["time_period"] == tp]
            if row_a.empty:
                continue
            value_a = row_a["value"].values[0]

            # 判断A是否异常
            if baseline_a != 0:
                deviation_a = abs(value_a - baseline_a) / baseline_a
            else:
                deviation_a = 0

            if deviation_a < self.deviation_ratio_threshold:
                continue  # A此时未异常

            # 计算B应该出现的时间（滞后）
            b_idx = i + lag
            if b_idx >= len(time_periods):
                continue

            tp_b = time_periods[b_idx]

            # 获取时间点B的值
            row_b = data_b[data_b["time_period"] == tp_b]
            if row_b.empty:
                continue
            value_b = row_b["value"].values[0]

            # 判断B是否也异常
            if baseline_b != 0:
                deviation_b = abs(value_b - baseline_b) / baseline_b
            else:
                deviation_b = 0

            if deviation_b >= self.deviation_ratio_threshold:
                causality_events.append({
                    "event_id": f"CAU_{uuid.uuid4().hex[:8]}",
                    "leading_indicator": indicator_a,
                    "following_indicator": indicator_b,
                    "leading_time": tp,
                    "following_time": tp_b,
                    "lag_months": lag,
                    "leading_deviation": round(deviation_a, 4),
                    "following_deviation": round(deviation_b, 4),
                    "correlation": round(correlation, 4),
                    "chain_type": chain_type,
                    "dept_name": dept_data["dept_name"].iloc[0] if "dept_name" in dept_data.columns else "全院",
                    "event_type": "causality",
                    "description": f"{indicator_a}异常后{lag}个月{indicator_b}也出现异常"
                })

        return causality_events

    def get_anomaly_groups(
        self,
        anomaly_events: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        获取异常组：将时间相近、相关的异常聚合为异常组

        Args:
            anomaly_events: 可选，指定异常事件列表；若未提供则使用已收集的事件

        Returns:
            List[Dict]: 异常组列表
        """
        events = anomaly_events if anomaly_events else self._anomaly_events
        if not events:
            return []

        anomaly_groups = []

        # 按时间和科室聚类
        # 首先将所有事件加上时间窗口信息
        grouped_by_context: Dict[Tuple, List[Dict]] = defaultdict(list)

        for event in events:
            dept = event.get("dept_name", "全院")
            time_period = event.get("time_period", "")

            # 解析时间周期
            try:
                year, month = map(int, time_period.split("-"))
            except:
                continue

            # 以月为单位的时间窗口
            key = (dept, time_period)
            grouped_by_context[key].append(event)

        # 为每个聚类生成异常组
        for (dept, time_period), group_events in grouped_by_context.items():
            if len(group_events) < 1:
                continue

            # 计算组内偏离信息
            indicators = [e.get("indicator_name", "") for e in group_events]
            deviation_ratios = [abs(e.get("deviation_ratio", 0)) for e in group_events]
            max_deviation = max(deviation_ratios) if deviation_ratios else 0
            avg_deviation = sum(deviation_ratios) / len(deviation_ratios) if deviation_ratios else 0

            # 计算严重度评分
            severity_score = self._calculate_group_severity(
                len(indicators), max_deviation, avg_deviation
            )

            # 确定严重等级
            severity_level = self._get_severity_level(severity_score)

            # 生成异常组
            group_id = f"GRP_{uuid.uuid4().hex[:8]}"
            group = {
                "group_id": group_id,
                "group_type": "contextual",  # 上下文关联组
                "severity_level": severity_level,
                "severity_score": round(severity_score, 2),
                "dept_name": dept,
                "time_window_start": time_period,
                "time_window_end": time_period,
                "indicators": indicators,
                "indicator_count": len(indicators),
                "max_deviation_ratio": round(max_deviation, 4),
                "avg_deviation_ratio": round(avg_deviation, 4),
                "event_count": len(group_events),
                "description": self._generate_group_description(dept, time_period, indicators),
                "possible_causes": self._infer_possible_causes(indicators)
            }

            anomaly_groups.append(group)

        # 按严重度排序
        anomaly_groups.sort(key=lambda x: x["severity_score"], reverse=True)
        self._anomaly_groups = anomaly_groups
        return anomaly_groups

    def _calculate_group_severity(
        self,
        indicator_count: int,
        max_deviation: float,
        avg_deviation: float
    ) -> float:
        """
        计算异常组的综合严重度评分

        Args:
            indicator_count: 组内指标数量
            max_deviation: 最大偏离比率
            avg_deviation: 平均偏离比率

        Returns:
            float: 严重度评分（0-100）
        """
        # 指标数量贡献（最多30分）
        count_score = min(indicator_count / 5.0, 1.0) * 30

        # 最大偏离贡献（最多40分）
        max_score = min(max_deviation / 0.5, 1.0) * 40

        # 平均偏离贡献（最多30分）
        avg_score = min(avg_deviation / 0.3, 1.0) * 30

        return count_score + max_score + avg_score

    def _get_severity_level(self, severity_score: float) -> str:
        """
        根据严重度评分确定严重等级

        Args:
            severity_score: 严重度评分

        Returns:
            str: 严重等级（高/中/低）
        """
        if severity_score >= 70:
            return "高"
        elif severity_score >= 40:
            return "中"
        else:
            return "低"

    def _generate_group_description(
        self,
        dept_name: str,
        time_period: str,
        indicators: List[str]
    ) -> str:
        """生成异常组描述"""
        indicator_str = "、".join(indicators[:3])
        if len(indicators) > 3:
            indicator_str += f"等{len(indicators)}项"

        return f"{dept_name}{time_period}期间{indicator_str}出现异常关联"

    def _infer_possible_causes(self, indicators: List[str]) -> str:
        """根据异常指标推断可能的原因"""
        # 常见指标组合与原因的映射
        cause_mapping = {
            ("均次费用", "药占比"): "药品使用异常，可能存在大处方或药品滥用",
            ("均次费用", "平均住院天数"): "住院时间延长或费用结构异常",
            ("药占比", "处方合格率"): "处方质量下降，可能与药品选择有关",
            ("再入院率", "平均住院天数"): "出院标准可能过低或随访不到位",
            ("床位使用率", "出院人数"): "床位周转效率异常",
            ("急诊收治率", "住院死亡率"): "急诊收治的危重患者比例增加",
        }

        causes = []
        for i, ind1 in enumerate(indicators):
            for ind2 in indicators[i + 1:]:
                key = (ind1, ind2)
                if key in cause_mapping:
                    causes.append(cause_mapping[key])

        if causes:
            return "; ".join(causes[:2])  # 最多返回2个原因
        return "需进一步分析具体指标组合确定根因"

    def _create_anomaly_event(
        self,
        indicator_name: str,
        dept_name: str,
        time_period: str,
        actual_value: float,
        expected_value: float,
        deviation_ratio: float,
        threshold_value: Optional[float] = None,
        event_type: str = "threshold"
    ) -> Dict[str, Any]:
        """创建异常事件字典"""
        deviation = actual_value - expected_value

        return {
            "event_id": f"EVT_{uuid.uuid4().hex[:8]}",
            "indicator_name": indicator_name,
            "dept_name": dept_name if dept_name else "全院",
            "time_period": time_period,
            "actual_value": round(float(actual_value), 4),
            "expected_value": round(float(expected_value), 4),
            "deviation": round(float(deviation), 4),
            "deviation_ratio": round(float(abs(deviation_ratio)), 4),
            "threshold_value": round(float(threshold_value), 4) if threshold_value else None,
            "event_type": event_type
        }

    def get_anomaly_events(self) -> List[Dict[str, Any]]:
        """获取所有异常事件"""
        return self._anomaly_events

    def get_anomaly_groups_static(
        self,
        indicators_df: Optional[pd.DataFrame] = None,
        correlation_data: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        静态方法：对给定数据执行完整的异常检测流程

        Args:
            indicators_df: 指标数据
            correlation_data: 相关性数据

        Returns:
            List[Dict]: 异常组列表
        """
        self.set_indicators(indicators_df)
        self.set_correlation_data(
            lagged_correlations=correlation_data if correlation_data else None
        )

        # 执行各种规则
        threshold_events = self.apply_threshold_rules()
        sequence_events = self.apply_sequence_rules()
        causality_events = self.apply_causality_rules()

        # 合并所有事件
        all_events = threshold_events + sequence_events + causality_events

        # 生成异常组
        return self.get_anomaly_groups(all_events)


if __name__ == "__main__":
    # 测试异常标记规则引擎
    from src.adapters.his_fee_adapter import HisFeeAdapter
    from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
    from src.adapters.hospitalization_adapter import HospitalizationAdapter
    from src.engines.indicator_calculator import IndicatorCalculator
    from src.engines.correlation_analyzer import CorrelationAnalyzer

    print("=== 测试异常标记规则引擎 ===")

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

    # 初始化异常标记规则引擎
    rule_engine = AnomalyRuleEngine()
    rule_engine.set_indicators(indicators_df)

    # 应用阈值规则
    threshold_events = rule_engine.apply_threshold_rules()
    print(f"\n阈值规则检测到 {len(threshold_events)} 个异常事件")

    # 应用序列规则
    sequence_events = rule_engine.apply_sequence_rules()
    print(f"序列规则检测到 {len(sequence_events)} 个序列异常")

    # 获取异常组
    anomaly_groups = rule_engine.get_anomaly_groups()
    print(f"\n共生成 {len(anomaly_groups)} 个异常组")

    # 显示高严重度异常组
    high_severity = [g for g in anomaly_groups if g["severity_level"] == "高"]
    print(f"其中高严重度异常组: {len(high_severity)} 个")

    for group in anomaly_groups[:3]:
        print(f"\n异常组 {group['group_id']}:")
        print(f"  科室: {group['dept_name']}")
        print(f"  时间: {group['time_window_start']}")
        print(f"  严重等级: {group['severity_level']} (评分: {group['severity_score']})")
        print(f"  涉及指标: {', '.join(group['indicators'])}")
        print(f"  描述: {group['description']}")