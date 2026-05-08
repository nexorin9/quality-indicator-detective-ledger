"""
处方点评数据适配器
对接电子病历处方点评数据，提取合格率/超时率等指标
"""
import os
import json
import pandas as pd
from typing import Optional, Dict, Any, List
from .base import Adapter


class EmrPrescriptionAdapter(Adapter):
    """处方点评数据适配器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化处方点评适配器

        Args:
            config: 配置字典，支持以下键：
                - data_path: 处方点评数据文件路径（JSON格式）
                - dept_field: 科室字段名
                - time_field: 时间字段名
        """
        super().__init__(config)
        self.data_path = self.config.get("data_path")
        self.dept_field = self.config.get("dept_field", "dept_name")
        self.time_field = self.config.get("time_field", "time_period")

        self._data: Optional[pd.DataFrame] = None
        self._indicators: Optional[pd.DataFrame] = None

    def load(self) -> bool:
        """
        加载处方点评数据

        Returns:
            bool: 加载是否成功
        """
        try:
            if self.data_path and os.path.exists(self.data_path):
                with open(self.data_path, "r", encoding="utf-8") as f:
                    raw_data = json.load(f)
            else:
                # 使用内嵌的模拟数据
                raw_data = self._generate_mock_data()

            # 转换为DataFrame
            if isinstance(raw_data, list):
                self._data = pd.DataFrame(raw_data)
            elif isinstance(raw_data, dict) and "records" in raw_data:
                self._data = pd.DataFrame(raw_data["records"])
            else:
                self._data = pd.DataFrame([raw_data])

            # 计算指标
            self._indicators = self._calculate_indicators()
            return True

        except Exception as e:
            print(f"加载处方点评数据失败: {e}")
            return False

    def _generate_mock_data(self) -> List[Dict[str, Any]]:
        """生成模拟处方点评数据"""
        import random
        from datetime import datetime, timedelta

        departments = ["内科", "外科", "儿科", "妇产科", "急诊科", "ICU", "中医科", "骨科"]
        base_date = datetime(2024, 1, 1)

        records = []
        for i in range(150):
            dept = random.choice(departments)
            days_offset = random.randint(0, 180)
            record_date = base_date + timedelta(days=days_offset)

            # 点评结果：根据科室设置不同的合格率区间
            base_pass_rate = {
                "内科": 0.88, "外科": 0.85, "儿科": 0.90, "妇产科": 0.87,
                "急诊科": 0.80, "ICU": 0.92, "中医科": 0.89, "骨科": 0.86
            }.get(dept, 0.85)

            # 处方总数
            total_prescriptions = random.randint(100, 500)
            # 合格处方数
            qualified = int(total_prescriptions * base_pass_rate * random.uniform(0.95, 1.05))
            qualified = max(0, min(qualified, total_prescriptions))

            # 抗生素使用
            antibiotic_use = random.uniform(0.15, 0.35)
            # 静脉输液率
            iv_rate = random.uniform(0.20, 0.45)
            # 超时处方率（处方开具时间超过规定时间）
            overtime_rate = random.uniform(0.02, 0.10)

            records.append({
                "dept_name": dept,
                "time_period": record_date.strftime("%Y-%m"),
                "total_prescriptions": total_prescriptions,
                "qualified_prescriptions": qualified,
                "antibiotic_use_rate": round(antibiotic_use, 4),
                "iv_infusion_rate": round(iv_rate, 4),
                "overtime_rate": round(overtime_rate, 4),
                "unqualified_reasons": random.choice([
                    "用法用量不当",
                    "遴选药品不适宜",
                    "无正当理由开具高价药品",
                    "重复用药",
                    None
                ])
            })

        return records

    def _calculate_indicators(self) -> pd.DataFrame:
        """
        计算标准化指标

        Returns:
            pd.DataFrame: 指标数据
        """
        if self._data is None or self._data.empty:
            return pd.DataFrame()

        indicators = []

        # 检查必要字段
        required_fields = ["total_prescriptions", "qualified_prescriptions"]
        if not all(f in self._data.columns for f in required_fields):
            return pd.DataFrame()

        # 按科室和时间聚合
        grouped = self._data.groupby([self.dept_field, self.time_field]).agg({
            "total_prescriptions": "sum",
            "qualified_prescriptions": "sum",
            "antibiotic_use_rate": "mean",
            "iv_infusion_rate": "mean",
            "overtime_rate": "mean"
        }).reset_index()

        for _, row in grouped.iterrows():
            dept = row[self.dept_field]
            time_period = row[self.time_field]
            total = row["total_prescriptions"]
            qualified = row["qualified_prescriptions"]

            # 处方合格率
            pass_rate = qualified / total if total > 0 else 0
            indicators.append({
                "indicator_name": "处方合格率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(pass_rate, 4),
                "unit": "%",
                "source": "处方点评"
            })

            # 抗生素使用率
            indicators.append({
                "indicator_name": "抗生素使用率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(row["antibiotic_use_rate"], 4),
                "unit": "%",
                "source": "处方点评"
            })

            # 静脉输液率
            indicators.append({
                "indicator_name": "静脉输液率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(row["iv_infusion_rate"], 4),
                "unit": "%",
                "source": "处方点评"
            })

            # 超时处方率
            indicators.append({
                "indicator_name": "超时处方率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(row["overtime_rate"], 4),
                "unit": "%",
                "source": "处方点评"
            })

            # 处方总数
            indicators.append({
                "indicator_name": "处方总数",
                "dept_name": dept,
                "time_period": time_period,
                "value": int(total),
                "unit": "份",
                "source": "处方点评"
            })

        return pd.DataFrame(indicators)

    def get_indicators(self) -> pd.DataFrame:
        """
        获取指标数据

        Returns:
            pd.DataFrame: 指标数据
        """
        if self._indicators is None:
            self.load()
        return self._indicators if self._indicators is not None else pd.DataFrame()

    def get_raw_data(self) -> pd.DataFrame:
        """
        获取原始处方数据

        Returns:
            pd.DataFrame: 原始数据
        """
        if self._data is None:
            self.load()
        return self._data if self._data is not None else pd.DataFrame()

    def get_departments(self) -> List[str]:
        """获取所有科室列表"""
        if self._data is None:
            self.load()
        if self._data is not None and not self._data.empty:
            return sorted(self._data[self.dept_field].unique().tolist())
        return []

    def get_time_periods(self) -> List[str]:
        """获取所有时间周期列表"""
        if self._data is None:
            self.load()
        if self._data is not None and not self._data.empty:
            return sorted(self._data[self.time_field].unique().tolist())
        return []


if __name__ == "__main__":
    # 测试适配器
    adapter = EmrPrescriptionAdapter()
    if adapter.load():
        print("数据加载成功")
        indicators = adapter.get_indicators()
        print(f"共生成 {len(indicators)} 条指标")
        print(indicators.head(10))
    else:
        print("数据加载失败")