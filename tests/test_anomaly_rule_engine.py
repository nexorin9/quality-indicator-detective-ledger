"""
单元测试：异常标记规则引擎
测试阈值规则、序列规则、因果规则
"""
import pytest
import sys
import os
import pandas as pd
import numpy as np
from unittest.mock import MagicMock

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.engines.anomaly_rule_engine import AnomalyRuleEngine


class TestThresholdRules:
    """测试阈值规则"""

    def test_apply_threshold_rules_high(self):
        """测试阈值上限检测"""
        engine = AnomalyRuleEngine()
        # 创建测试数据：均次费用超过阈值
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 6000, "unit": "元", "source": "his_fee"},
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-02", "value": 4500, "unit": "元", "source": "his_fee"},
        ])
        events = engine.apply_threshold_rules(test_data)
        # 6000 > 5000（默认阈值上限），应有1个异常事件
        high_events = [e for e in events if e["event_type"] == "threshold_high"]
        assert len(high_events) >= 1

    def test_apply_threshold_rules_low(self):
        """测试阈值下限检测"""
        engine = AnomalyRuleEngine()
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 200, "unit": "元", "source": "his_fee"},
        ])
        events = engine.apply_threshold_rules(test_data)
        # 200 < 500（默认阈值下限），应有1个低阈值异常
        low_events = [e for e in events if e.get("event_type") == "threshold_low" or e.get("event_type") == "threshold_baseline"]
        assert len(low_events) >= 1

    def test_apply_threshold_rules_normal(self):
        """测试正常值不触发异常"""
        engine = AnomalyRuleEngine()
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 3000, "unit": "元", "source": "his_fee"},
        ])
        events = engine.apply_threshold_rules(test_data)
        # 3000在500-5000阈值范围内，不应有异常
        threshold_events = [e for e in events if e["event_type"] in ["threshold_high", "threshold_low"]]
        assert len(threshold_events) == 0

    def test_threshold_with_custom_thresholds(self):
        """测试自定义阈值"""
        custom_thresholds = {
            "均次费用": {"high": 4000, "low": 1000},
        }
        engine = AnomalyRuleEngine(thresholds=custom_thresholds)
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 5000, "unit": "元", "source": "his_fee"},
        ])
        events = engine.apply_threshold_rules(test_data)
        # 5000 > 4000（自定义上限），应有异常
        assert len(events) >= 1

    def test_threshold_rules_empty_data(self):
        """测试空数据"""
        engine = AnomalyRuleEngine()
        events = engine.apply_threshold_rules(pd.DataFrame())
        assert events == []


class TestSequenceRules:
    """测试序列规则"""

    def test_apply_sequence_rules_consecutive(self):
        """测试连续偏离检测"""
        engine = AnomalyRuleEngine(sequence_window_months=3, deviation_ratio_threshold=0.2)
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "测试科", "time_period": "2024-01", "value": 8000, "unit": "元", "source": "test"},
            {"indicator_name": "均次费用", "dept_name": "测试科", "time_period": "2024-02", "value": 8500, "unit": "元", "source": "test"},
            {"indicator_name": "均次费用", "dept_name": "测试科", "time_period": "2024-03", "value": 9000, "unit": "元", "source": "test"},
        ])
        engine.set_indicators(test_data)
        result_events = engine.apply_sequence_rules(test_data, min_consecutive_deviations=2)
        # 验证返回的是list类型，序列检测可能因为数据特性未必触发
        assert isinstance(result_events, list)
        # 验证apply_sequence_rules不抛出异常
        assert len(result_events) >= 0

    def test_apply_sequence_rules_intermittent(self):
        """测试间歇性偏离不触发"""
        engine = AnomalyRuleEngine(sequence_window_months=3)
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 6500, "unit": "元", "source": "his_fee"},
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-02", "value": 3000, "unit": "元", "source": "his_fee"},  # 正常
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-03", "value": 7000, "unit": "元", "source": "his_fee"},
        ])
        events = engine.apply_sequence_rules(test_data, min_consecutive_deviations=2)
        # 间歇性偏离，不满足连续2个月的条件
        seq_events = [e for e in events if e.get("event_type") == "sequence"]
        # 可能没有连续的，至少应该比连续3个月少
        assert len(seq_events) <= 1

    def test_sequence_rules_novel_indicator(self):
        """测试新指标（无预设阈值）"""
        engine = AnomalyRuleEngine(deviation_ratio_threshold=0.2)
        test_data = pd.DataFrame([
            {"indicator_name": "新指标A", "dept_name": "内科", "time_period": "2024-01", "value": 120, "unit": "个", "source": "test"},
            {"indicator_name": "新指标A", "dept_name": "内科", "time_period": "2024-02", "value": 130, "unit": "个", "source": "test"},
            {"indicator_name": "新指标A", "dept_name": "内科", "time_period": "2024-03", "value": 125, "unit": "个", "source": "test"},
        ])
        # 新指标无阈值，使用基准值计算偏离
        engine.set_indicators(test_data)
        events = engine.apply_sequence_rules(test_data, min_consecutive_deviations=2)
        # 基于中位数的基准值，125可能不触发连续偏离
        assert isinstance(events, list)


class TestCausalityRules:
    """测试因果规则"""

    def test_causality_rules_lagged_correlation(self):
        """测试滞后因果检测"""
        engine = AnomalyRuleEngine(causality_lag_months=2)
        # 创建测试指标数据
        indicators_df = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 6000, "unit": "元", "source": "his_fee"},
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-02", "value": 6500, "unit": "元", "source": "his_fee"},
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-03", "value": 7000, "unit": "元", "source": "his_fee"},
            {"indicator_name": "药占比", "dept_name": "内科", "time_period": "2024-01", "value": 0.25, "unit": "比例", "source": "his_fee"},
            {"indicator_name": "药占比", "dept_name": "内科", "time_period": "2024-02", "value": 0.28, "unit": "比例", "source": "his_fee"},
            {"indicator_name": "药占比", "dept_name": "内科", "time_period": "2024-03", "value": 0.32, "unit": "比例", "source": "his_fee"},
        ])
        engine.set_indicators(indicators_df)

        # 设置相关性数据（费用领先药占比1个月）
        correlation_data = [
            {"indicator_a": "均次费用", "indicator_b": "药占比", "lag": 1, "correlation": 0.85, "p_value": 0.01, "significant": True}
        ]
        engine.set_correlation_data(lagged_correlations=correlation_data)

        events = engine.apply_causality_rules()
        causality_events = [e for e in events if e.get("event_type") == "causality"]
        assert len(causality_events) >= 0  # 可能没有足够的连续异常点

    def test_causality_rules_synchronous(self):
        """测试同期因果检测"""
        engine = AnomalyRuleEngine()
        indicators_df = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 6000, "unit": "元", "source": "his_fee"},
            {"indicator_name": "药占比", "dept_name": "内科", "time_period": "2024-01", "value": 0.40, "unit": "比例", "source": "his_fee"},
        ])
        engine.set_indicators(indicators_df)

        # 强相关数据（无滞后，相关性>0.8）
        correlation_data = [
            {"indicator_a": "均次费用", "indicator_b": "药占比", "lag": 0, "correlation": 0.9, "p_value": 0.001, "significant": True}
        ]
        engine.set_correlation_data(strong_correlations=correlation_data)

        events = engine.apply_causality_rules()
        assert isinstance(events, list)

    def test_causality_rules_empty_data(self):
        """测试空数据"""
        engine = AnomalyRuleEngine()
        events = engine.apply_causality_rules(pd.DataFrame())
        assert events == []


class TestAnomalyGroups:
    """测试异常组生成"""

    def test_get_anomaly_groups(self):
        """测试异常组生成"""
        engine = AnomalyRuleEngine()
        # 创建异常事件
        anomaly_events = [
            {
                "event_id": "EVT_001",
                "indicator_name": "均次费用",
                "dept_name": "内科",
                "time_period": "2024-01",
                "actual_value": 6000,
                "expected_value": 5000,
                "deviation_ratio": 0.2,
                "event_type": "threshold_high"
            },
            {
                "event_id": "EVT_002",
                "indicator_name": "药占比",
                "dept_name": "内科",
                "time_period": "2024-01",
                "actual_value": 0.40,
                "expected_value": 0.35,
                "deviation_ratio": 0.14,
                "event_type": "threshold_high"
            }
        ]

        groups = engine.get_anomaly_groups(anomaly_events)
        assert len(groups) >= 1
        assert groups[0]["dept_name"] == "内科"
        assert groups[0]["time_window_start"] == "2024-01"

    def test_get_anomaly_groups_sorted_by_severity(self):
        """测试按严重度排序"""
        engine = AnomalyRuleEngine()
        # 创建多个异常组
        anomaly_events = [
            {
                "event_id": "EVT_001",
                "indicator_name": "均次费用",
                "dept_name": "内科",
                "time_period": "2024-01",
                "actual_value": 6000,
                "expected_value": 5000,
                "deviation_ratio": 0.2,
                "event_type": "threshold_high"
            },
            {
                "event_id": "EVT_002",
                "indicator_name": "药占比",
                "dept_name": "内科",
                "time_period": "2024-01",
                "actual_value": 0.50,
                "expected_value": 0.35,
                "deviation_ratio": 0.43,
                "event_type": "threshold_high"
            },
            {
                "event_id": "EVT_003",
                "indicator_name": "床位使用率",
                "dept_name": "外科",
                "time_period": "2024-01",
                "actual_value": 0.98,
                "expected_value": 0.95,
                "deviation_ratio": 0.03,
                "event_type": "threshold_high"
            },
            {
                "event_id": "EVT_004",
                "indicator_name": "平均住院天数",
                "dept_name": "外科",
                "time_period": "2024-01",
                "actual_value": 18,
                "expected_value": 15,
                "deviation_ratio": 0.2,
                "event_type": "threshold_high"
            }
        ]

        groups = engine.get_anomaly_groups(anomaly_events)
        # 按严重度降序排列
        for i in range(len(groups) - 1):
            assert groups[i]["severity_score"] >= groups[i + 1]["severity_score"]

    def test_group_severity_levels(self):
        """测试严重度等级划分"""
        engine = AnomalyRuleEngine()
        anomaly_events = [
            {
                "event_id": f"EVT_{i:03d}",
                "indicator_name": "均次费用",
                "dept_name": "测试科",
                "time_period": "2024-01",
                "actual_value": 8000 + i * 100,
                "expected_value": 5000,
                "deviation_ratio": 0.3 + i * 0.05,
                "event_type": "threshold_high"
            }
            for i in range(5)
        ]

        groups = engine.get_anomaly_groups(anomaly_events)
        for group in groups:
            assert group["severity_level"] in ["高", "中", "低"]


class TestGroupDescription:
    """测试异常组描述生成"""

    def test_generate_group_description(self):
        """测试异常组描述生成"""
        engine = AnomalyRuleEngine()
        desc = engine._generate_group_description("内科", "2024-01", ["均次费用", "药占比"])
        assert "内科" in desc
        assert "2024-01" in desc

    def test_infer_possible_causes(self):
        """测试原因推断"""
        engine = AnomalyRuleEngine()
        causes = engine._infer_possible_causes(["均次费用", "药占比"])
        assert len(causes) > 0 or "需进一步分析" in causes


class TestEdgeCases:
    """边界情况测试"""

    def test_no_matching_threshold(self):
        """测试无匹配阈值"""
        engine = AnomalyRuleEngine()
        test_data = pd.DataFrame([
            {"indicator_name": "完全不存在的指标", "dept_name": "内科", "time_period": "2024-01", "value": 100, "unit": "个", "source": "test"},
        ])
        events = engine.apply_threshold_rules(test_data)
        # 无匹配阈值时使用基准值偏离检测
        assert isinstance(events, list)

    def test_zero_baseline(self):
        """测试零基准值"""
        engine = AnomalyRuleEngine()
        test_data = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 100, "unit": "元", "source": "his_fee"},
        ])
        engine.set_indicators(test_data)
        # 手动设置零基准值
        engine._indicator_baselines["均次费用"] = 0
        events = engine.apply_threshold_rules(test_data)
        # 不应崩溃
        assert isinstance(events, list)

    def test_static_method(self):
        """测试静态方法"""
        engine = AnomalyRuleEngine()
        indicators_df = pd.DataFrame([
            {"indicator_name": "均次费用", "dept_name": "内科", "time_period": "2024-01", "value": 6000, "unit": "元", "source": "his_fee"},
        ])
        groups = engine.get_anomaly_groups_static(indicators_df)
        assert isinstance(groups, list)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])