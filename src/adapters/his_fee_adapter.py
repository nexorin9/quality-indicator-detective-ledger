"""
HIS费用数据适配器
对接HIS费用台账数据，计算均次费用、药占比等指标
"""
import os
import json
import pandas as pd
from typing import Optional, Dict, Any, List
from .base import Adapter


class HisFeeAdapter(Adapter):
    """HIS费用数据适配器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化HIS费用适配器

        Args:
            config: 配置字典，支持以下键：
                - data_path: 费用数据文件路径（JSON格式）
                - dept_field: 科室字段名
                - time_field: 时间字段名
                - amount_field: 金额字段名
        """
        super().__init__(config)
        self.data_path = self.config.get("data_path")
        self.dept_field = self.config.get("dept_field", "dept_name")
        self.time_field = self.config.get("time_field", "time_period")
        self.amount_field = self.config.get("amount_field", "total_amount")
        self.drug_amount_field = self.config.get("drug_amount_field", "drug_amount")
        self.visit_count_field = self.config.get("visit_count_field", "visit_count")

        self._data: Optional[pd.DataFrame] = None
        self._indicators: Optional[pd.DataFrame] = None

    def load(self) -> bool:
        """
        加载HIS费用数据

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
            print(f"加载HIS费用数据失败: {e}")
            return False

    def _generate_mock_data(self) -> List[Dict[str, Any]]:
        """生成模拟费用数据"""
        import random
        from datetime import datetime, timedelta

        departments = ["内科", "外科", "儿科", "妇产科", "急诊科", "ICU", "中医科", "骨科"]
        base_date = datetime(2024, 1, 1)

        records = []
        for i in range(120):
            dept = random.choice(departments)
            days_offset = random.randint(0, 180)
            record_date = base_date + timedelta(days=days_offset)

            # 基础金额根据科室浮动
            base_amount = {
                "内科": 2500, "外科": 4500, "儿科": 1500, "妇产科": 3500,
                "急诊科": 2800, "ICU": 12000, "中医科": 1800, "骨科": 5000
            }.get(dept, 3000)

            total_amount = base_amount + random.uniform(-0.2, 0.3) * base_amount
            drug_amount = total_amount * random.uniform(0.25, 0.45)
            visit_count = random.randint(30, 200)

            records.append({
                "dept_name": dept,
                "time_period": record_date.strftime("%Y-%m"),
                "total_amount": round(total_amount, 2),
                "drug_amount": round(drug_amount, 2),
                "visit_count": visit_count,
                "material_amount": round(total_amount * random.uniform(0.05, 0.15), 2),
                "lab_amount": round(total_amount * random.uniform(0.1, 0.2), 2),
            })

        return records

    def _calculate_indicators(self) -> pd.DataFrame:
        """
        计算标准化指标

        Returns:
            pd.DataFrame: 指标数据，包含以下列：
                - indicator_name: 指标名称
                - dept_name: 科室名称
                - time_period: 时间周期
                - value: 指标值
                - unit: 单位
                - source: 数据来源
        """
        if self._data is None or self._data.empty:
            return pd.DataFrame()

        indicators = []

        # 按科室和时间聚合
        grouped = self._data.groupby([self.dept_field, self.time_field]).agg({
            self.amount_field: "sum",
            self.drug_amount_field: "sum",
            self.visit_count_field: "sum"
        }).reset_index()

        for _, row in grouped.iterrows():
            dept = row[self.dept_field]
            time_period = row[self.time_field]
            total = row[self.amount_field]
            drug = row[self.drug_amount_field]
            visits = row[self.visit_count_field]

            # 均次费用
            avg_cost = total / visits if visits > 0 else 0
            indicators.append({
                "indicator_name": "均次费用",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(avg_cost, 2),
                "unit": "元",
                "source": "HIS费用台账"
            })

            # 药占比
            drug_ratio = drug / total if total > 0 else 0
            indicators.append({
                "indicator_name": "药占比",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(drug_ratio, 4),
                "unit": "%",
                "source": "HIS费用台账"
            })

            # 总费用
            indicators.append({
                "indicator_name": "科室总费用",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(total, 2),
                "unit": "元",
                "source": "HIS费用台账"
            })

            # 药品费用
            indicators.append({
                "indicator_name": "药品费用",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(drug, 2),
                "unit": "元",
                "source": "HIS费用台账"
            })

            # 材料费用占比
            if "material_amount" in row:
                material_ratio = row["material_amount"] / total if total > 0 else 0
                indicators.append({
                    "indicator_name": "材料费用占比",
                    "dept_name": dept,
                    "time_period": time_period,
                    "value": round(material_ratio, 4),
                    "unit": "%",
                    "source": "HIS费用台账"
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
        获取原始费用数据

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
    adapter = HisFeeAdapter()
    if adapter.load():
        print("数据加载成功")
        indicators = adapter.get_indicators()
        print(f"共生成 {len(indicators)} 条指标")
        print(indicators.head(10))
    else:
        print("数据加载失败")