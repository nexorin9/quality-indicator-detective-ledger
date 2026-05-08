"""
单元测试：数据适配器
测试三个数据适配器的load和get_indicators方法
"""
import pytest
import sys
import os

# 添加项目根目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from src.adapters.his_fee_adapter import HisFeeAdapter
from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
from src.adapters.hospitalization_adapter import HospitalizationAdapter


class TestHisFeeAdapter:
    """测试HIS费用数据适配器"""

    def test_load_success(self):
        """测试数据加载成功"""
        adapter = HisFeeAdapter()
        result = adapter.load()
        assert result is True

    def test_get_indicators_returns_dataframe(self):
        """测试get_indicators返回DataFrame"""
        adapter = HisFeeAdapter()
        adapter.load()
        indicators = adapter.get_indicators()
        assert indicators is not None
        assert len(indicators) > 0

    def test_indicators_have_required_columns(self):
        """测试指标包含必要字段"""
        adapter = HisFeeAdapter()
        adapter.load()
        indicators = adapter.get_indicators()
        required_columns = ["indicator_name", "dept_name", "time_period", "value", "unit", "source"]
        for col in required_columns:
            assert col in indicators.columns

    def test_get_departments(self):
        """测试获取科室列表"""
        adapter = HisFeeAdapter()
        adapter.load()
        depts = adapter.get_departments()
        assert isinstance(depts, list)
        assert len(depts) > 0

    def test_get_time_periods(self):
        """测试获取时间周期列表"""
        adapter = HisFeeAdapter()
        adapter.load()
        periods = adapter.get_time_periods()
        assert isinstance(periods, list)
        assert len(periods) > 0

    def test_load_from_sample_data(self):
        """测试从样本数据加载"""
        sample_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "his_fee_data.json")
        if os.path.exists(sample_path):
            adapter = HisFeeAdapter({"data_path": sample_path})
            result = adapter.load()
            assert result is True
            indicators = adapter.get_indicators()
            assert len(indicators) > 0


class TestEmrPrescriptionAdapter:
    """测试处方点评数据适配器"""

    def test_load_success(self):
        """测试数据加载成功"""
        adapter = EmrPrescriptionAdapter()
        result = adapter.load()
        assert result is True

    def test_get_indicators_returns_dataframe(self):
        """测试get_indicators返回DataFrame"""
        adapter = EmrPrescriptionAdapter()
        adapter.load()
        indicators = adapter.get_indicators()
        assert indicators is not None
        assert len(indicators) > 0

    def test_indicators_have_required_columns(self):
        """测试指标包含必要字段"""
        adapter = EmrPrescriptionAdapter()
        adapter.load()
        indicators = adapter.get_indicators()
        required_columns = ["indicator_name", "dept_name", "time_period", "value", "unit", "source"]
        for col in required_columns:
            assert col in indicators.columns

    def test_get_departments(self):
        """测试获取科室列表"""
        adapter = EmrPrescriptionAdapter()
        adapter.load()
        depts = adapter.get_departments()
        assert isinstance(depts, list)
        assert len(depts) > 0

    def test_get_time_periods(self):
        """测试获取时间周期列表"""
        adapter = EmrPrescriptionAdapter()
        adapter.load()
        periods = adapter.get_time_periods()
        assert isinstance(periods, list)
        assert len(periods) > 0

    def test_load_from_sample_data(self):
        """测试从样本数据加载"""
        sample_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "prescription_data.json")
        if os.path.exists(sample_path):
            adapter = EmrPrescriptionAdapter({"data_path": sample_path})
            result = adapter.load()
            assert result is True
            indicators = adapter.get_indicators()
            assert len(indicators) > 0


class TestHospitalizationAdapter:
    """测试住院指标数据适配器"""

    def test_load_success(self):
        """测试数据加载成功"""
        adapter = HospitalizationAdapter()
        result = adapter.load()
        assert result is True

    def test_get_indicators_returns_dataframe(self):
        """测试get_indicators返回DataFrame"""
        adapter = HospitalizationAdapter()
        adapter.load()
        indicators = adapter.get_indicators()
        assert indicators is not None
        assert len(indicators) > 0

    def test_indicators_have_required_columns(self):
        """测试指标包含必要字段"""
        adapter = HospitalizationAdapter()
        adapter.load()
        indicators = adapter.get_indicators()
        required_columns = ["indicator_name", "dept_name", "time_period", "value", "unit", "source"]
        for col in required_columns:
            assert col in indicators.columns

    def test_get_departments(self):
        """测试获取科室列表"""
        adapter = HospitalizationAdapter()
        adapter.load()
        depts = adapter.get_departments()
        assert isinstance(depts, list)
        assert len(depts) > 0

    def test_get_time_periods(self):
        """测试获取时间周期列表"""
        adapter = HospitalizationAdapter()
        adapter.load()
        periods = adapter.get_time_periods()
        assert isinstance(periods, list)
        assert len(periods) > 0

    def test_load_from_sample_data(self):
        """测试从样本数据加载"""
        sample_path = os.path.join(os.path.dirname(__file__), "..", "data", "sample", "hospitalization_data.json")
        if os.path.exists(sample_path):
            adapter = HospitalizationAdapter({"data_path": sample_path})
            result = adapter.load()
            assert result is True
            indicators = adapter.get_indicators()
            assert len(indicators) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])