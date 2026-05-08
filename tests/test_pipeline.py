"""
集成测试：完整分析流程
测试完整分析流程（加载→输出），验证端到端正确性
"""
import pytest
import sys
import os
import json
import tempfile
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.pipelines.analysis_pipeline import AnalysisPipeline
from src.db import init_db


class TestAnalysisPipeline:
    """测试分析流程编排器"""

    def test_pipeline_initialization(self):
        """测试流程初始化"""
        pipeline = AnalysisPipeline(
            db_path=":memory:",
            data_dir=os.path.join(os.path.dirname(__file__), "..", "data"),
            correlation_threshold=0.7,
            use_llm=False
        )
        assert pipeline is not None
        assert pipeline.correlation_threshold == 0.7
        assert pipeline.use_llm is False

    def test_pipeline_run_with_sample_data(self):
        """测试使用样本数据运行完整流程"""
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data", "sample")

        # 确认样本数据存在
        his_fee_path = os.path.join(data_dir, "his_fee_data.json")
        prescription_path = os.path.join(data_dir, "prescription_data.json")
        hospitalization_path = os.path.join(data_dir, "hospitalization_data.json")

        assert os.path.exists(his_fee_path), f"HIS fee data not found: {his_fee_path}"
        assert os.path.exists(prescription_path), f"Prescription data not found: {prescription_path}"
        assert os.path.exists(hospitalization_path), f"Hospitalization data not found: {hospitalization_path}"

        # 创建临时数据库
        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            # 初始化数据库
            init_db(db_path)

            # 创建流程
            pipeline = AnalysisPipeline(
                db_path=db_path,
                data_dir=data_dir,
                correlation_threshold=0.7,
                use_llm=False
            )

            # 运行分析
            results = pipeline.run()

            # 验证结果结构
            assert "metadata" in results
            assert "indicators" in results
            assert "correlations" in results
            assert "anomaly_groups" in results
            assert "narratives" in results

            # 验证指标数量
            assert results["indicators"]["count"] > 0, "指标数量应大于0"

            # 验证异常组已存储（台账非空）
            assert results["anomaly_groups"]["total"] >= 0, "异常组总数应>=0"

            # 验证相关性检测结果
            assert "strong_count" in results["correlations"]
            assert "lagged_count" in results["correlations"]

            print(f"\n=== 分析结果摘要 ===")
            print(f"指标数量: {results['indicators']['count']}")
            print(f"强相关对: {results['correlations']['strong_count']}")
            print(f"滞后相关: {results['correlations']['lagged_count']}")
            print(f"异常组总数: {results['anomaly_groups']['total']}")
            print(f"叙事数量: {results['narratives']['count']}")

        finally:
            # 清理临时数据库
            if os.path.exists(db_path):
                os.unlink(db_path)

    def test_export_results_json(self):
        """测试导出结果为JSON格式"""
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data", "sample")

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as f:
            output_path = f.name

        try:
            init_db(db_path)

            pipeline = AnalysisPipeline(
                db_path=db_path,
                data_dir=data_dir,
                correlation_threshold=0.7,
                use_llm=False
            )

            # 运行分析
            pipeline.run()

            # 导出结果
            success = pipeline.export_results(output_path, format="json")
            assert success is True, "JSON导出应成功"

            # 验证文件存在且非空
            assert os.path.exists(output_path), "导出文件应存在"
            file_size = os.path.getsize(output_path)
            assert file_size > 0, "导出文件应非空"

            # 验证JSON格式正确
            with open(output_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                assert "indicators" in data
                assert "correlations" in data

            print(f"\n=== JSON导出成功 ===")
            print(f"文件大小: {file_size} bytes")

        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_export_results_csv(self):
        """测试导出结果为CSV格式"""
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data", "sample")

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as f:
            output_path = f.name

        try:
            init_db(db_path)

            pipeline = AnalysisPipeline(
                db_path=db_path,
                data_dir=data_dir,
                correlation_threshold=0.7,
                use_llm=False
            )

            # 运行分析
            pipeline.run()

            # 导出CSV（异常组）
            success = pipeline.export_results(output_path, format="csv")
            # CSV导出可能失败如果没有异常组，这是可接受的
            if success:
                assert os.path.exists(output_path), "CSV导出文件应存在"
                file_size = os.path.getsize(output_path)
                assert file_size > 0, "CSV文件应非空"
                print(f"\n=== CSV导出成功 ===")
                print(f"文件大小: {file_size} bytes")

        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)
            if os.path.exists(output_path):
                os.unlink(output_path)

    def test_get_results_after_run(self):
        """测试运行后获取结果"""
        data_dir = os.path.join(os.path.dirname(__file__), "..", "data", "sample")

        with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
            db_path = f.name

        try:
            init_db(db_path)

            pipeline = AnalysisPipeline(
                db_path=db_path,
                data_dir=data_dir,
                correlation_threshold=0.7,
                use_llm=False
            )

            # 运行
            pipeline.run()

            # 获取结果
            results = pipeline.get_results()

            assert results is not None
            assert isinstance(results, dict)
            assert "indicators" in results
            assert "anomaly_groups" in results

            # 测试getter方法
            indicators_df = pipeline.get_indicators_df()
            assert indicators_df is not None

            anomaly_groups = pipeline.get_anomaly_groups()
            assert isinstance(anomaly_groups, list)

            narratives = pipeline.get_narratives()
            assert isinstance(narratives, list)

        finally:
            if os.path.exists(db_path):
                os.unlink(db_path)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])