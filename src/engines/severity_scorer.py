"""
异常等级评分模块
根据异常组内指标数量、偏离幅度、相关性强度计算综合严重度分数
"""
from typing import Optional, Dict, List, Any, Tuple
import pandas as pd
import numpy as np


class SeverityScorer:
    """异常等级评分器"""

    # 严重度等级阈值
    LEVEL_HIGH = 70
    LEVEL_MEDIUM = 40

    # 各维度权重配置
    DEFAULT_WEIGHTS = {
        "indicator_count": 0.20,      # 指标数量权重
        "max_deviation": 0.25,        # 最大偏离权重
        "avg_deviation": 0.15,       # 平均偏离权重
        "correlation_strength": 0.20, # 相关性强度权重
        "event_diversity": 0.10,      # 事件类型多样性权重
        "temporal_spread": 0.10,      # 时间跨度权重
    }

    # 事件类型权重
    EVENT_TYPE_WEIGHTS = {
        "causality": 1.5,     # 因果链事件权重最高
        "sequence": 1.3,      # 序列异常次之
        "threshold_high": 1.0, # 阈值超标
        "threshold_low": 1.0,  # 阈值低标
        "threshold_baseline": 0.8,  # 基准偏离
    }

    def __init__(
        self,
        weights: Optional[Dict[str, float]] = None,
        level_high: float = 70.0,
        level_medium: float = 40.0
    ):
        """
        初始化异常等级评分器

        Args:
            weights: 各维度权重配置，默认使用 DEFAULT_WEIGHTS
            level_high: 高严重度阈值，默认70
            level_medium: 中严重度阈值，默认40
        """
        self.weights = weights or self.DEFAULT_WEIGHTS.copy()
        self.level_high = level_high
        self.level_medium = level_medium

        self._last_scores: Dict[str, float] = {}
        self._last_level: Optional[str] = None

    def calculate_group_score(
        self,
        group: Dict[str, Any],
        events: Optional[List[Dict[str, Any]]] = None,
        correlations: Optional[List[Dict[str, Any]]] = None
    ) -> float:
        """
        计算异常组的综合严重度评分

        Args:
            group: 异常组数据字典，需包含：
                - indicator_count: 组内指标数量
                - max_deviation_ratio: 最大偏离比率
                - avg_deviation_ratio: 平均偏离比率
                - dept_name: 科室名称
                - time_window_start: 时间窗口开始
                - time_window_end: 时间窗口结束
            events: 异常事件列表（可选），用于计算事件多样性和时间跨度
            correlations: 相关性数据列表（可选），用于计算相关性强度

        Returns:
            float: 综合严重度评分（0-100）
        """
        # 1. 指标数量得分（0-100）
        indicator_count = group.get("indicator_count", 1)
        count_score = self._score_indicator_count(indicator_count)

        # 2. 最大偏离得分（0-100）
        max_dev = abs(group.get("max_deviation_ratio", 0))
        max_score = self._score_deviation(max_dev)

        # 3. 平均偏离得分（0-100）
        avg_dev = abs(group.get("avg_deviation_ratio", 0))
        avg_score = self._score_deviation(avg_dev)

        # 4. 相关性强度得分（0-100）
        corr_score = self._score_correlation_strength(
            group.get("indicators", []),
            correlations
        )

        # 5. 事件类型多样性得分（0-100）
        diversity_score = self._score_event_diversity(events)

        # 6. 时间跨度得分（0-100）
        temporal_score = self._score_temporal_spread(
            group.get("time_window_start", ""),
            group.get("time_window_end", ""),
            events
        )

        # 加权求和得到总分
        total_score = (
            count_score * self.weights["indicator_count"] +
            max_score * self.weights["max_deviation"] +
            avg_score * self.weights["avg_deviation"] +
            corr_score * self.weights["correlation_strength"] +
            diversity_score * self.weights["event_diversity"] +
            temporal_score * self.weights["temporal_spread"]
        )

        # 确保分数在0-100范围内
        total_score = max(0.0, min(100.0, total_score))

        # 缓存结果
        self._last_scores = {
            "total": total_score,
            "count_score": count_score,
            "max_score": max_score,
            "avg_score": avg_score,
            "corr_score": corr_score,
            "diversity_score": diversity_score,
            "temporal_score": temporal_score,
            "indicator_count": indicator_count,
            "max_deviation": max_dev,
            "avg_deviation": avg_dev,
        }
        self._last_level = None  # 清除缓存的等级

        return round(total_score, 2)

    def _score_indicator_count(self, count: int) -> float:
        """
        计算指标数量的得分

        采用对数 scale：指标越多，得分越高，但边际效益递减
        5个指标约得80分，10个指标约得100分

        Args:
            count: 指标数量

        Returns:
            float: 得分（0-100）
        """
        if count <= 0:
            return 0.0
        # 使用对数函数实现边际效益递减
        score = min(100.0, 40 + 30 * np.log1p(count))
        return round(score, 2)

    def _score_deviation(self, deviation: float) -> float:
        """
        计算偏离值的得分

        Args:
            deviation: 偏离比率（如0.3表示偏离30%）

        Returns:
            float: 得分（0-100）
        """
        if deviation <= 0:
            return 0.0
        # 偏离50%得满分100
        score = min(100.0, deviation * 200)
        return round(score, 2)

    def _score_correlation_strength(
        self,
        indicators: List[str],
        correlations: Optional[List[Dict[str, Any]]] = None
    ) -> float:
        """
        计算相关性强度得分

        Args:
            indicators: 组内指标列表
            correlations: 所有相关性数据

        Returns:
            float: 得分（0-100）
        """
        if not indicators or len(indicators) < 2 or not correlations:
            return 50.0  # 无相关性数据时给中等分

        # 找出组内指标对之间的相关性
        indicator_set = set(indicators)
        relevant_correlations = []

        for corr in correlations:
            ind_a = corr.get("indicator_a", "") or corr.get("indicator_1", "")
            ind_b = corr.get("indicator_b", "") or corr.get("indicator_2", "")

            if ind_a in indicator_set and ind_b in indicator_set:
                corr_value = corr.get("correlation", 0)
                if corr_value is not None:
                    relevant_correlations.append(abs(corr_value))

        if not relevant_correlations:
            return 50.0

        # 平均相关性强度
        avg_corr = sum(relevant_correlations) / len(relevant_correlations)

        # 强相关（>0.8）得高分，弱相关得低分
        score = avg_corr * 100
        return round(score, 2)

    def _score_event_diversity(
        self,
        events: Optional[List[Dict[str, Any]]] = None
    ) -> float:
        """
        计算事件类型多样性得分

        Args:
            events: 事件列表

        Returns:
            float: 得分（0-100）
        """
        if not events:
            return 50.0  # 无事件数据时给中等分

        # 统计事件类型
        event_types: Dict[str, int] = {}
        weighted_sum = 0.0
        total_weight = 0.0

        for event in events:
            evt_type = event.get("event_type", "unknown")
            weight = self.EVENT_TYPE_WEIGHTS.get(evt_type, 1.0)

            if evt_type not in event_types:
                event_types[evt_type] = 0
            event_types[evt_type] += 1

            weighted_sum += weight
            total_weight += weight

        # 类型越多、多样性越均衡，得分越高
        type_count = len(event_types)
        max_types = 5  # 假设最多5种事件类型

        # 多样性因子
        diversity_factor = type_count / max_types if max_types > 0 else 0

        # 加权平均事件重要度
        avg_weighted = (weighted_sum / len(events)) if len(events) > 0 else 1.0

        score = (diversity_factor * 50) + (avg_weighted * 50)
        return round(min(100.0, score), 2)

    def _score_temporal_spread(
        self,
        time_start: str,
        time_end: str,
        events: Optional[List[Dict[str, Any]]] = None
    ) -> float:
        """
        计算时间跨度得分

        Args:
            time_start: 时间窗口开始
            time_end: 时间窗口结束
            events: 事件列表（用于计算时间分布）

        Returns:
            float: 得分（0-100）
        """
        # 计算时间窗口跨度
        try:
            year_s, month_s = map(int, time_start.split("-"))
            year_e, month_e = map(int, time_end.split("-"))
            months_span = (year_e - year_s) * 12 + (month_e - month_s) + 1
        except:
            months_span = 1

        # 跨度越大，风险暴露时间越长
        span_score = min(100.0, months_span * 20)

        # 如果有事件数据，计算事件的时间分布
        if events and len(events) > 1:
            time_periods = set()
            for evt in events:
                tp = evt.get("time_period", "")
                if tp:
                    time_periods.add(tp)

            # 时间点越分散，持续性风险越高
            time_distribution_score = min(100.0, len(time_periods) * 25)
            return round((span_score + time_distribution_score) / 2, 2)

        return round(span_score, 2)

    def get_severity_level(
        self,
        score: Optional[float] = None
    ) -> str:
        """
        根据评分确定严重度等级

        Args:
            score: 严重度评分；若未提供则使用最近一次计算的评分

        Returns:
            str: 严重等级（高/中/低）
        """
        if score is None:
            if self._last_scores:
                score = self._last_scores.get("total", 0)
            else:
                return "低"

        if score >= self.level_high:
            level = "高"
        elif score >= self.level_medium:
            level = "中"
        else:
            level = "低"

        self._last_level = level
        return level

    def get_score_breakdown(
        self,
        score: Optional[float] = None
    ) -> Dict[str, Any]:
        """
        获取评分的详细分解

        Args:
            score: 严重度评分；若未提供则使用最近一次计算的评分

        Returns:
            Dict: 评分分解信息
        """
        if score is None:
            score = self._last_scores.get("total", 0)

        return {
            "total_score": score,
            "severity_level": self.get_severity_level(score),
            "score_components": {
                "indicator_count": self._last_scores.get("count_score", 0),
                "max_deviation": self._last_scores.get("max_score", 0),
                "avg_deviation": self._last_scores.get("avg_score", 0),
                "correlation_strength": self._last_scores.get("corr_score", 0),
                "event_diversity": self._last_scores.get("diversity_score", 0),
                "temporal_spread": self._last_scores.get("temporal_score", 0),
            },
            "weights": self.weights,
            "raw_metrics": {
                "indicator_count": self._last_scores.get("indicator_count", 0),
                "max_deviation_ratio": self._last_scores.get("max_deviation", 0),
                "avg_deviation_ratio": self._last_scores.get("avg_deviation", 0),
            }
        }

    def batch_score_groups(
        self,
        groups: List[Dict[str, Any]],
        events_map: Optional[Dict[str, List[Dict[str, Any]]]] = None,
        correlations: Optional[List[Dict[str, Any]]] = None
    ) -> List[Dict[str, Any]]:
        """
        批量计算多个异常组的严重度评分

        Args:
            groups: 异常组列表
            events_map: 事件映射，key为group_id，value为事件列表
            correlations: 相关性数据列表

        Returns:
            List[Dict]: 包含评分结果的异常组列表
        """
        scored_groups = []

        for group in groups:
            group_id = group.get("group_id", "")

            # 获取该组的事件
            group_events = None
            if events_map and group_id in events_map:
                group_events = events_map[group_id]

            # 计算评分
            score = self.calculate_group_score(group, group_events, correlations)
            level = self.get_severity_level(score)

            # 添加评分信息到组数据
            scored_group = group.copy()
            scored_group["severity_score"] = score
            scored_group["severity_level"] = level
            scored_group["score_breakdown"] = self.get_score_breakdown(score)

            scored_groups.append(scored_group)

        # 按评分降序排序
        scored_groups.sort(key=lambda x: x.get("severity_score", 0), reverse=True)

        return scored_groups


if __name__ == "__main__":
    # 测试异常等级评分器
    print("=== 测试异常等级评分器 ===")

    # 创建模拟异常组数据
    test_groups = [
        {
            "group_id": "GRP_001",
            "group_type": "contextual",
            "dept_name": "内科",
            "time_window_start": "2024-01",
            "time_window_end": "2024-03",
            "indicator_count": 3,
            "max_deviation_ratio": 0.45,
            "avg_deviation_ratio": 0.30,
            "indicators": ["均次费用", "药占比", "均次处方金额"],
        },
        {
            "group_id": "GRP_002",
            "group_type": "contextual",
            "dept_name": "外科",
            "time_window_start": "2024-02",
            "time_window_end": "2024-02",
            "indicator_count": 1,
            "max_deviation_ratio": 0.15,
            "avg_deviation_ratio": 0.15,
            "indicators": ["平均住院天数"],
        },
    ]

    # 模拟事件数据
    test_events_map = {
        "GRP_001": [
            {"event_type": "threshold_high", "time_period": "2024-01"},
            {"event_type": "sequence", "time_period": "2024-02"},
            {"event_type": "causality", "time_period": "2024-03"},
        ],
        "GRP_002": [
            {"event_type": "threshold_low", "time_period": "2024-02"},
        ],
    }

    # 模拟相关性数据
    test_correlations = [
        {"indicator_a": "均次费用", "indicator_b": "药占比", "correlation": 0.85},
        {"indicator_a": "药占比", "indicator_b": "均次处方金额", "correlation": 0.72},
    ]

    # 创建评分器
    scorer = SeverityScorer()

    # 测试批量评分
    print("\n--- 批量评分结果 ---")
    results = scorer.batch_score_groups(
        test_groups,
        events_map=test_events_map,
        correlations=test_correlations
    )

    for group in results:
        print(f"\n异常组: {group['group_id']}")
        print(f"  科室: {group['dept_name']}")
        print(f"  严重度评分: {group['severity_score']}")
        print(f"  严重等级: {group['severity_level']}")

        breakdown = group.get("score_breakdown", {})
        components = breakdown.get("score_components", {})
        print(f"  评分分解:")
        for key, value in components.items():
            print(f"    - {key}: {value}")

    # 测试单个评分
    print("\n--- 单个评分测试 ---")
    single_group = test_groups[0]
    single_score = scorer.calculate_group_score(
        single_group,
        events=test_events_map.get(single_group["group_id"]),
        correlations=test_correlations
    )
    single_level = scorer.get_severity_level(single_score)

    print(f"组 {single_group['group_id']} 评分: {single_score}, 等级: {single_level}")
    print(f"评分详情: {scorer.get_score_breakdown(single_score)}")
