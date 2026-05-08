"""
指标计算引擎
整合多源适配器数据，计算标准化指标表和相关性矩阵
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any
from scipy import stats


class IndicatorCalculator:
    """指标计算引擎"""

    def __init__(self, correlation_threshold: float = 0.7):
        """
        初始化指标计算引擎

        Args:
            correlation_threshold: 相关系数筛选门槛，默认0.7
        """
        self.correlation_threshold = correlation_threshold
        self._indicators_df: Optional[pd.DataFrame] = None
        self._correlation_matrix: Optional[pd.DataFrame] = None
        self._source_adapters: Dict[str, Any] = {}

    def add_adapter(self, name: str, adapter: Any) -> None:
        """
        添加数据适配器

        Args:
            name: 适配器名称
            adapter: 适配器实例
        """
        self._source_adapters[name] = adapter

    def calculate_all(self) -> pd.DataFrame:
        """
        整合三源数据，计算标准化指标

        Returns:
            pd.DataFrame: 标准化指标数据
        """
        all_indicators = []

        for name, adapter in self._source_adapters.items():
            try:
                indicators = adapter.get_indicators()
                if indicators is not None and not indicators.empty:
                    indicators = indicators.copy()
                    indicators["adapter_source"] = name
                    all_indicators.append(indicators)
            except Exception as e:
                print(f"从适配器 {name} 获取指标失败: {e}")

        if not all_indicators:
            self._indicators_df = pd.DataFrame()
            return self._indicators_df

        # 合并所有指标
        self._indicators_df = pd.concat(all_indicators, ignore_index=True)

        # 标准化时间周期格式
        self._normalize_time_periods()

        # 按指标名称、科室、时间周期分组去重（取平均值）
        if not self._indicators_df.empty:
            self._indicators_df = self._indicators_df.groupby(
                ["indicator_name", "dept_name", "time_period"], as_index=False
            ).agg({"value": "mean", "unit": "first", "source": "first", "adapter_source": "first"})

        return self._indicators_df

    def _normalize_time_periods(self) -> None:
        """标准化时间周期格式"""
        if self._indicators_df is None or self._indicators_df.empty:
            return

        def parse_time_period(tp: str) -> str:
            """将时间周期统一为YYYY-MM格式"""
            tp = str(tp)
            if "-" in tp and len(tp) >= 7:
                return tp[:7]
            if "/" in tp:
                parts = tp.split("/")
                if len(parts) == 3:
                    return f"{parts[0]}-{parts[1].zfill(2)}"
            return tp

        self._indicators_df["time_period"] = self._indicators_df["time_period"].apply(parse_time_period)

    def get_indicators_df(self) -> pd.DataFrame:
        """
        获取标准化指标DataFrame

        Returns:
            pd.DataFrame: 指标数据
        """
        if self._indicators_df is None:
            self.calculate_all()
        return self._indicators_df if self._indicators_df is not None else pd.DataFrame()

    def calculate_correlation(self, pivot: bool = True) -> pd.DataFrame:
        """
        计算皮尔逊相关系数矩阵

        Args:
            pivot: 是否将数据透视为宽表格式计算相关性

        Returns:
            pd.DataFrame: 相关系数矩阵
        """
        if self._indicators_df is None or self._indicators_df.empty:
            self.calculate_all()

        if self._indicators_df is None or self._indicators_df.empty:
            self._correlation_matrix = pd.DataFrame()
            return self._correlation_matrix

        if pivot:
            # 透视成宽表：每列是一个指标，每行是一个科室-时间组合
            pivot_df = self._indicators_df.pivot_table(
                index=["dept_name", "time_period"],
                columns="indicator_name",
                values="value",
                aggfunc="mean"
            ).fillna(0)

            # 计算相关系数矩阵
            self._correlation_matrix = pivot_df.corr(method="pearson")
        else:
            # 使用原始数据直接计算相关性
            numeric_df = self._indicators_df[["indicator_name", "value"]].copy()
            indicator_list = numeric_df["indicator_name"].unique()

            corr_data = {}
            for i, ind1 in enumerate(indicator_list):
                corr_row = {}
                for j, ind2 in enumerate(indicator_list):
                    if i == j:
                        corr_row[ind2] = 1.0
                    elif j < i:
                        # 避免重复计算
                        corr_row[ind2] = self._correlation_matrix.loc[ind1, ind2] if self._correlation_matrix is not None else np.nan
                    else:
                        vals1 = self._get_indicator_values(ind1)
                        vals2 = self._get_indicator_values(ind2)
                        if len(vals1) > 1 and len(vals2) > 1:
                            corr, _ = stats.pearsonr(vals1, vals2)
                            corr_row[ind2] = corr
                        else:
                            corr_row[ind2] = np.nan
                corr_data[ind1] = corr_row

            self._correlation_matrix = pd.DataFrame(corr_data)

        return self._correlation_matrix

    def _get_indicator_values(self, indicator_name: str) -> np.ndarray:
        """获取指定指标的所有值"""
        if self._indicators_df is None or self._indicators_df.empty:
            return np.array([])

        values = self._indicators_df[
            self._indicators_df["indicator_name"] == indicator_name
        ]["value"].values

        return values

    def get_correlation_matrix(self) -> pd.DataFrame:
        """
        获取相关系数矩阵

        Returns:
            pd.DataFrame: 相关系数矩阵
        """
        if self._correlation_matrix is None:
            self.calculate_correlation()
        return self._correlation_matrix if self._correlation_matrix is not None else pd.DataFrame()

    def get_strong_correlations(self, threshold: Optional[float] = None) -> List[Dict[str, Any]]:
        """
        筛选强相关对（r > threshold 或 r < -threshold）

        Args:
            threshold: 相关系数门槛，默认使用初始化时的值

        Returns:
            List[Dict]: 强相关对列表
        """
        if threshold is None:
            threshold = self.correlation_threshold

        corr_matrix = self.get_correlation_matrix()
        if corr_matrix.empty:
            return []

        strong_correlations = []
        processed_pairs = set()

        for i, ind1 in enumerate(corr_matrix.index):
            for j, ind2 in enumerate(corr_matrix.columns):
                if i >= j:
                    continue

                pair_key = tuple(sorted([ind1, ind2]))
                if pair_key in processed_pairs:
                    continue

                corr_value = corr_matrix.loc[ind1, ind2]
                if pd.isna(corr_value):
                    continue

                if abs(corr_value) >= threshold:
                    strong_correlations.append({
                        "indicator_1": ind1,
                        "indicator_2": ind2,
                        "correlation": round(corr_value, 4),
                        "direction": "positive" if corr_value > 0 else "negative",
                        "strength": "strong" if abs(corr_value) >= 0.8 else "moderate"
                    })
                    processed_pairs.add(pair_key)

        # 按相关系数绝对值排序
        strong_correlations.sort(key=lambda x: abs(x["correlation"]), reverse=True)

        return strong_correlations

    def get_indicator_stats(self) -> Dict[str, Dict[str, float]]:
        """
        获取各指标的基本统计量

        Returns:
            Dict: 指标统计量字典
        """
        if self._indicators_df is None or self._indicators_df.empty:
            return {}

        stats_dict = {}
        for ind_name in self._indicators_df["indicator_name"].unique():
            ind_data = self._get_indicator_values(ind_name)
            if len(ind_data) > 0:
                stats_dict[ind_name] = {
                    "count": len(ind_data),
                    "mean": round(float(np.mean(ind_data)), 4),
                    "std": round(float(np.std(ind_data)), 4),
                    "min": round(float(np.min(ind_data)), 4),
                    "max": round(float(np.max(ind_data)), 4),
                    "median": round(float(np.median(ind_data)), 4)
                }

        return stats_dict


if __name__ == "__main__":
    # 测试指标计算引擎
    from src.adapters.his_fee_adapter import HisFeeAdapter
    from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
    from src.adapters.hospitalization_adapter import HospitalizationAdapter

    calculator = IndicatorCalculator(correlation_threshold=0.7)

    # 添加适配器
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
    print(f"共计算 {len(indicators_df)} 条指标")
    print(indicators_df.head(10))

    # 计算相关性
    corr_matrix = calculator.calculate_correlation()
    print(f"\n相关系数矩阵形状: {corr_matrix.shape}")

    # 获取强相关对
    strong_corrs = calculator.get_strong_correlations()
    print(f"\n发现 {len(strong_corrs)} 对强相关指标:")
    for corr in strong_corrs[:5]:
        print(f"  {corr['indicator_1']} <-> {corr['indicator_2']}: {corr['correlation']}")