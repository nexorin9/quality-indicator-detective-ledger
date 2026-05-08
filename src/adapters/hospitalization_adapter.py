"""
住院指标数据适配器
对接住院数据，计算平均住院天数、再入院率、床位使用率等指标
"""
import os
import json
import pandas as pd
from typing import Optional, Dict, Any, List
from .base import Adapter


class HospitalizationAdapter(Adapter):
    """住院指标数据适配器"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化住院指标适配器

        Args:
            config: 配置字典，支持以下键：
                - data_path: 住院数据文件路径（JSON格式）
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
        加载住院数据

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
            print(f"加载住院数据失败: {e}")
            return False

    def _generate_mock_data(self) -> List[Dict[str, Any]]:
        """生成模拟住院数据"""
        import random
        from datetime import datetime, timedelta

        departments = ["内科", "外科", "儿科", "妇产科", "急诊科", "ICU", "中医科", "骨科"]
        base_date = datetime(2024, 1, 1)

        records = []
        for i in range(120):
            dept = random.choice(departments)
            days_offset = random.randint(0, 180)
            record_date = base_date + timedelta(days=days_offset)

            # 基础住院天数根据科室浮动
            base_days = {
                "内科": 8, "外科": 10, "儿科": 5, "妇产科": 6,
                "急诊科": 4, "ICU": 15, "中医科": 7, "骨科": 12
            }.get(dept, 7)

            avg_stay_days = base_days + random.uniform(-2, 3)
            discharged_count = random.randint(20, 100)
            readmit_count = int(discharged_count * random.uniform(0.03, 0.12))
            bed_count = {
                "内科": 50, "外科": 40, "儿科": 30, "妇产科": 35,
                "急诊科": 20, "ICU": 15, "中医科": 25, "骨科": 30
            }.get(dept, 40)
            occupied_beds = int(bed_count * random.uniform(0.6, 0.95))

            records.append({
                "dept_name": dept,
                "time_period": record_date.strftime("%Y-%m"),
                "avg_stay_days": round(avg_stay_days, 1),
                "discharged_count": discharged_count,
                "readmit_count": readmit_count,
                "bed_count": bed_count,
                "occupied_beds": occupied_beds,
                "emergency_count": random.randint(10, 50),
                "death_count": random.randint(0, 5),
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
            "avg_stay_days": "mean",
            "discharged_count": "sum",
            "readmit_count": "sum",
            "bed_count": "sum",
            "occupied_beds": "sum",
            "emergency_count": "sum",
            "death_count": "sum"
        }).reset_index()

        for _, row in grouped.iterrows():
            dept = row[self.dept_field]
            time_period = row[self.time_field]
            avg_stay = row["avg_stay_days"]
            discharged = row["discharged_count"]
            readmit = row["readmit_count"]
            bed_count = row["bed_count"]
            occupied = row["occupied_beds"]
            emergency = row["emergency_count"]
            death = row["death_count"]

            # 平均住院天数
            indicators.append({
                "indicator_name": "平均住院天数",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(avg_stay, 1),
                "unit": "天",
                "source": "住院指标"
            })

            # 再入院率
            readmit_rate = readmit / discharged if discharged > 0 else 0
            indicators.append({
                "indicator_name": "再入院率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(readmit_rate, 4),
                "unit": "%",
                "source": "住院指标"
            })

            # 床位使用率
            bed_util_rate = occupied / bed_count if bed_count > 0 else 0
            indicators.append({
                "indicator_name": "床位使用率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(bed_util_rate, 4),
                "unit": "%",
                "source": "住院指标"
            })

            # 出院人数
            indicators.append({
                "indicator_name": "出院人数",
                "dept_name": dept,
                "time_period": time_period,
                "value": int(discharged),
                "unit": "人",
                "source": "住院指标"
            })

            # 急诊收治率
            emergency_rate = emergency / discharged if discharged > 0 else 0
            indicators.append({
                "indicator_name": "急诊收治率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(emergency_rate, 4),
                "unit": "%",
                "source": "住院指标"
            })

            # 住院死亡率
            death_rate = death / discharged if discharged > 0 else 0
            indicators.append({
                "indicator_name": "住院死亡率",
                "dept_name": dept,
                "time_period": time_period,
                "value": round(death_rate, 4),
                "unit": "%",
                "source": "住院指标"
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
        获取原始住院数据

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
    adapter = HospitalizationAdapter()
    if adapter.load():
        print("数据加载成功")
        indicators = adapter.get_indicators()
        print(f"共生成 {len(indicators)} 条指标")
        print(indicators.head(10))
    else:
        print("数据加载失败")