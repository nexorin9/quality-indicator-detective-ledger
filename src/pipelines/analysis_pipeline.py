"""
分析流程编排模块
编排全量分析流程：加载→计算→关联→标记→叙事→存储
"""
import os
import json
from typing import Optional, Dict, Any, List
from pathlib import Path

from src.adapters.base import Adapter
from src.adapters.his_fee_adapter import HisFeeAdapter
from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
from src.adapters.hospitalization_adapter import HospitalizationAdapter
from src.engines.indicator_calculator import IndicatorCalculator
from src.engines.correlation_analyzer import CorrelationAnalyzer
from src.engines.anomaly_rule_engine import AnomalyRuleEngine
from src.generators.narrator import NarrativeGenerator
from src.config import get_config, CORRELATION_THRESHOLD
from src.db import init_db, get_connection


class AnalysisPipeline:
    """分析流程编排器"""

    def __init__(
        self,
        db_path: Optional[str] = None,
        data_dir: Optional[str] = None,
        correlation_threshold: float = CORRELATION_THRESHOLD,
        use_llm: bool = False
    ):
        """
        初始化分析流程编排器

        Args:
            db_path: 数据库路径
            data_dir: 数据目录路径
            correlation_threshold: 相关系数筛选门槛
            use_llm: 是否使用LLM生成叙事
        """
        self.config = get_config()
        self.db_path = db_path or os.path.join(
            os.path.dirname(__file__), "..", "..", "data", "quality_ledger.db"
        )
        self.data_dir = data_dir or os.path.join(
            os.path.dirname(__file__), "..", "..", "data"
        )
        self.correlation_threshold = correlation_threshold
        self.use_llm = use_llm

        # 初始化数据库
        init_db(self.db_path)

        # 各阶段组件
        self._adapters: Dict[str, Adapter] = {}
        self._calculator: Optional[IndicatorCalculator] = None
        self._analyzer: Optional[CorrelationAnalyzer] = None
        self._rule_engine: Optional[AnomalyRuleEngine] = None
        self._narrator: Optional[NarrativeGenerator] = None

        # 分析结果
        self._indicators_df = None
        self._correlation_matrix = None
        self._strong_correlations: List[Dict[str, Any]] = []
        self._lagged_correlations: List[Dict[str, Any]] = []
        self._anomaly_groups: List[Dict[str, Any]] = []
        self._narratives: List[Dict[str, Any]] = []
        self._analysis_metadata: Dict[str, Any] = {}

    def _create_adapters(self) -> None:
        """创建数据适配器"""
        # 为每个适配器构建正确的配置字典
        his_fee_config = {
            "data_path": os.path.join(self.data_dir, "sample", "his_fee_data.json"),
            "dept_field": "dept_name",
            "time_field": "time_period",
            "amount_field": "total_amount",
            "drug_amount_field": "drug_amount",
            "visit_count_field": "visit_count",
        }
        prescription_config = {
            "data_path": os.path.join(self.data_dir, "sample", "prescription_data.json"),
            "dept_field": "dept_name",
            "time_field": "time_period",
        }
        hospitalization_config = {
            "data_path": os.path.join(self.data_dir, "sample", "hospitalization_data.json"),
            "dept_field": "dept_name",
            "time_field": "time_period",
        }

        self._adapters = {
            "his_fee": HisFeeAdapter(his_fee_config),
            "prescription": EmrPrescriptionAdapter(prescription_config),
            "hospitalization": HospitalizationAdapter(hospitalization_config),
        }

    def _load_data(self) -> Dict[str, Any]:
        """
        加载数据阶段

        Returns:
            Dict: 加载结果统计
        """
        load_results = {}

        for name, adapter in self._adapters.items():
            try:
                adapter.load()
                indicators = adapter.get_indicators()
                load_results[name] = {
                    "status": "success",
                    "indicator_count": len(indicators) if indicators is not None else 0
                }
            except Exception as e:
                load_results[name] = {
                    "status": "error",
                    "error": str(e)
                }

        return load_results

    def _calculate_indicators(self) -> None:
        """计算指标阶段"""
        self._calculator = IndicatorCalculator(
            correlation_threshold=self.correlation_threshold
        )

        for name, adapter in self._adapters.items():
            self._calculator.add_adapter(name, adapter)

        self._indicators_df = self._calculator.calculate_all()
        self._correlation_matrix = self._calculator.calculate_correlation()
        self._strong_correlations = self._calculator.get_strong_correlations()

    def _analyze_correlations(self) -> None:
        """相关性分析阶段"""
        if self._indicators_df is None or self._indicators_df.empty:
            return

        self._analyzer = CorrelationAnalyzer(
            correlation_threshold=self.correlation_threshold,
            max_lag_days=30
        )
        self._analyzer.set_indicators(self._indicators_df)

        # 检测强相关对
        self._strong_correlations = self._analyzer.get_strong_correlations()

        # 检测滞后相关性
        self._lagged_correlations = self._analyzer.detect_all_lagged_correlations(
            min_lag_correlation=0.5
        )

    def _detect_anomalies(self) -> None:
        """异常检测阶段"""
        if self._indicators_df is None or self._indicators_df.empty:
            return

        self._rule_engine = AnomalyRuleEngine()

        # 准备相关性数据
        correlation_data = []
        for corr in self._strong_correlations:
            correlation_data.append({
                "indicator_1": corr.get("indicator_1", ""),
                "indicator_2": corr.get("indicator_2", ""),
                "correlation": corr.get("correlation", 0),
                "type": "strong"
            })
        for lagged in self._lagged_correlations:
            correlation_data.append({
                "indicator_a": lagged.get("indicator_a", ""),
                "indicator_b": lagged.get("indicator_b", ""),
                "lag": lagged.get("lag", 0),
                "correlation": lagged.get("correlation", 0),
                "p_value": lagged.get("p_value", 1),
                "significant": lagged.get("significant", False),
                "type": "lagged"
            })

        # 设置数据
        self._rule_engine.set_indicators(self._indicators_df)
        self._rule_engine.set_correlation_data(
            lagged_correlations=self._lagged_correlations,
            strong_correlations=self._strong_correlations
        )

        # 应用规则
        threshold_events = self._rule_engine.apply_threshold_rules()
        sequence_events = self._rule_engine.apply_sequence_rules()
        causality_events = self._rule_engine.apply_causality_rules()

        # 合并所有事件
        all_events = threshold_events + sequence_events + causality_events

        # 生成异常组
        self._anomaly_groups = self._rule_engine.get_anomaly_groups(all_events)

    def _generate_narratives(self) -> None:
        """叙事生成阶段"""
        if not self._anomaly_groups:
            return

        self._narrator = NarrativeGenerator(db_path=self.db_path)

        # 准备相关性上下文
        correlation_context = {}
        for lagged in self._lagged_correlations:
            key = (lagged.get("indicator_a", ""), lagged.get("indicator_b", ""))
            correlation_context[key] = lagged

        for group in self._anomaly_groups:
            try:
                narrative_result = self._narrator.generate_narrative_for_group(
                    anomaly_group=group,
                    correlation_data=self._lagged_correlations,
                    save_to_db=True
                )
                self._narratives.append(narrative_result)
            except Exception as e:
                print(f"生成叙事失败 for group {group.get('group_id', 'unknown')}: {e}")

    def _store_results(self) -> None:
        """存储结果阶段"""
        if self._indicators_df is None or self._indicators_df.empty:
            return

        try:
            conn = get_connection(self.db_path)
            cursor = conn.cursor()

            # 存储指标数据
            for _, row in self._indicators_df.iterrows():
                try:
                    cursor.execute("""
                        INSERT INTO indicators (
                            indicator_name, dept_name, time_period, value, unit, source
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        row.get("indicator_name", ""),
                        row.get("dept_name", ""),
                        row.get("time_period", ""),
                        row.get("value", 0),
                        row.get("unit", ""),
                        row.get("source", "")
                    ))
                except Exception:
                    pass  # 忽略重复数据

            # 存储相关性结果
            for corr in self._strong_correlations:
                try:
                    cursor.execute("""
                        INSERT INTO correlation_results (
                            indicator_a, indicator_b, correlation_coefficient,
                            dept_name, analysis_period
                        ) VALUES (?, ?, ?, ?, ?)
                    """, (
                        corr.get("indicator_1", ""),
                        corr.get("indicator_2", ""),
                        corr.get("correlation", 0),
                        "",
                        self._analysis_metadata.get("analysis_time", "")
                    ))
                except Exception:
                    pass

            # 存储异常组
            for group in self._anomaly_groups:
                try:
                    cursor.execute("""
                        INSERT INTO anomaly_groups (
                            group_id, group_type, severity_level, severity_score,
                            dept_name, time_window_start, time_window_end,
                            description, possible_causes
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        group.get("group_id", ""),
                        group.get("group_type", ""),
                        group.get("severity_level", ""),
                        group.get("severity_score", 0),
                        group.get("dept_name", ""),
                        group.get("time_window_start", ""),
                        group.get("time_window_end", ""),
                        group.get("description", ""),
                        group.get("possible_causes", "")
                    ))
                except Exception:
                    pass  # 忽略重复

            conn.commit()
            conn.close()

        except Exception as e:
            print(f"存储结果失败: {e}")

    def run(self, data_dir: Optional[str] = None) -> Dict[str, Any]:
        """
        执行完整分析流程

        Args:
            data_dir: 数据目录路径（可选）

        Returns:
            Dict: 分析结果摘要
        """
        from datetime import datetime

        if data_dir:
            self.data_dir = data_dir

        # 记录分析开始时间
        start_time = datetime.now()
        self._analysis_metadata = {
            "start_time": start_time.isoformat(),
            "data_dir": self.data_dir,
            "correlation_threshold": self.correlation_threshold,
            "use_llm": self.use_llm
        }

        # 阶段1: 创建适配器
        self._create_adapters()

        # 阶段2: 加载数据
        load_results = self._load_data()

        # 阶段3: 计算指标
        self._calculate_indicators()

        # 阶段4: 相关性分析
        self._analyze_correlations()

        # 阶段5: 异常检测
        self._detect_anomalies()

        # 阶段6: 叙事生成
        self._generate_narratives()

        # 阶段7: 存储结果
        self._store_results()

        # 记录分析结束时间
        end_time = datetime.now()
        self._analysis_metadata["end_time"] = end_time.isoformat()
        self._analysis_metadata["duration_seconds"] = (end_time - start_time).total_seconds()

        # 生成摘要
        summary = self.get_results()

        return summary

    def get_results(self) -> Dict[str, Any]:
        """
        获取分析结果

        Returns:
            Dict: 分析结果字典
        """
        return {
            "metadata": self._analysis_metadata,
            "indicators": {
                "count": len(self._indicators_df) if self._indicators_df is not None else 0,
                "columns": list(self._indicators_df.columns) if self._indicators_df is not None else [],
            },
            "correlations": {
                "strong_count": len(self._strong_correlations),
                "lagged_count": len(self._lagged_correlations),
                "strong_correlations": self._strong_correlations[:10],  # 最多返回前10条
                "lagged_correlations": self._lagged_correlations[:10],
            },
            "anomaly_groups": {
                "total": len(self._anomaly_groups),
                "high_severity": len([g for g in self._anomaly_groups if g.get("severity_level") == "高"]),
                "medium_severity": len([g for g in self._anomaly_groups if g.get("severity_level") == "中"]),
                "low_severity": len([g for g in self._anomaly_groups if g.get("severity_level") == "低"]),
                "groups": self._anomaly_groups,
            },
            "narratives": {
                "count": len(self._narratives),
                "details": self._narratives,
            }
        }

    def get_indicators_df(self):
        """获取指标DataFrame"""
        return self._indicators_df

    def get_correlation_matrix(self):
        """获取相关系数矩阵"""
        return self._correlation_matrix

    def get_anomaly_groups(self) -> List[Dict[str, Any]]:
        """获取异常组列表"""
        return self._anomaly_groups

    def get_narratives(self) -> List[Dict[str, Any]]:
        """获取叙事列表"""
        return self._narratives

    def export_results(
        self,
        output_path: str,
        format: str = "json"
    ) -> bool:
        """
        导出分析结果

        Args:
            output_path: 输出文件路径
            format: 输出格式（json, csv）

        Returns:
            bool: 导出是否成功
        """
        results = self.get_results()

        # Convert numpy types to Python native types for JSON serialization
        def convert_to_native(obj):
            import numpy as np
            if isinstance(obj, dict):
                return {k: convert_to_native(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_to_native(item) for item in obj]
            elif isinstance(obj, (np.integer, np.floating)):
                return float(obj) if isinstance(obj, np.floating) else int(obj)
            elif isinstance(obj, (np.bool_,)):
                return bool(obj)
            elif isinstance(obj, np.ndarray):
                return obj.tolist()
            return obj

        try:
            if format == "json":
                results = convert_to_native(results)
                with open(output_path, "w", encoding="utf-8") as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
            elif format == "csv":
                # 导出异常组为CSV
                import pandas as pd
                if self._anomaly_groups:
                    df = pd.DataFrame(self._anomaly_groups)
                    df.to_csv(output_path, index=False, encoding="utf-8-sig")
                else:
                    return False
            else:
                return False

            return True

        except Exception as e:
            print(f"导出结果失败: {e}")
            return False


if __name__ == "__main__":
    # 测试分析流程
    import sys
    sys.path.insert(0, str(Path(__file__).parent.parent.parent))

    from src.adapters.his_fee_adapter import HisFeeAdapter

    print("=== 测试分析流程编排 ===")

    # 准备数据目录
    data_dir = Path(__file__).parent.parent.parent / "data"
    if not data_dir.exists():
        data_dir.mkdir(parents=True, exist_ok=True)

    # 创建模拟数据
    his_adapter = HisFeeAdapter(str(data_dir))
    his_adapter.load()

    # 创建流程
    pipeline = AnalysisPipeline(
        data_dir=str(data_dir),
        correlation_threshold=0.7,
        use_llm=False
    )

    # 运行分析
    print("开始分析...")
    results = pipeline.run()

    print(f"\n=== 分析完成 ===")
    print(f"指标数量: {results['indicators']['count']}")
    print(f"强相关对: {results['correlations']['strong_count']}")
    print(f"滞后相关: {results['correlations']['lagged_count']}")
    print(f"异常组总数: {results['anomaly_groups']['total']}")
    print(f"  - 高严重度: {results['anomaly_groups']['high_severity']}")
    print(f"  - 中严重度: {results['anomaly_groups']['medium_severity']}")
    print(f"  - 低严重度: {results['anomaly_groups']['low_severity']}")
    print(f"叙事数量: {results['narratives']['count']}")

    # 测试导出
    export_path = data_dir / "analysis_results.json"
    if pipeline.export_results(str(export_path)):
        print(f"\n结果已导出到: {export_path}")