"""
相关性分析引擎
检测指标间时间滞后相关性与异常共现模式
"""
import pandas as pd
import numpy as np
from typing import Optional, Dict, List, Any, Tuple
from scipy import stats


class CorrelationAnalyzer:
    """相关性分析引擎"""

    def __init__(self, correlation_threshold: float = 0.7, max_lag_days: int = 30):
        """
        初始化相关性分析引擎

        Args:
            correlation_threshold: 相关系数筛选门槛，默认0.7
            max_lag_days: 最大滞后天数，默认30天
        """
        self.correlation_threshold = correlation_threshold
        self.max_lag_days = max_lag_days
        self._indicators_df: Optional[pd.DataFrame] = None
        self._lagged_correlations: List[Dict[str, Any]] = []
        self._anomaly_cooccurrences: List[Dict[str, Any]] = []
        self._strong_correlations: List[Dict[str, Any]] = []

    def set_indicators(self, indicators_df: pd.DataFrame) -> None:
        """
        设置指标数据

        Args:
            indicators_df: 标准化指标DataFrame
        """
        self._indicators_df = indicators_df.copy() if indicators_df is not None else pd.DataFrame()

    def detect_lagged_correlation(
        self,
        indicator_a: str,
        indicator_b: str,
        max_lag: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        检测两个指标之间的时间滞后相关性

        Args:
            indicator_a: 指标A名称
            indicator_b: 指标B名称
            max_lag: 最大滞后周期数（默认为初始化时的max_lag_days对应的月数）

        Returns:
            List[Dict]: 滞后相关性结果列表，每项包含：
                - lag: 滞后月数（正数表示A领先B）
                - correlation: 相关系数
                - p_value: p值
                - significant: 是否统计显著
        """
        if self._indicators_df is None or self._indicators_df.empty:
            return []

        if max_lag is None:
            max_lag = min(3, self.max_lag_days // 30)  # 默认最多检测3个月滞后

        # 获取两个指标的时间序列数据
        series_a = self._get_indicator_series(indicator_a)
        series_b = self._get_indicator_series(indicator_b)

        if series_a.empty or series_b.empty:
            return []

        # 对齐时间索引
        common_index = series_a.index.intersection(series_b.index)
        if len(common_index) < 3:
            return []

        # 重新构建对齐后的数组，确保长度完全一致
        aligned_a = series_a.loc[common_index].values
        aligned_b = series_b.loc[common_index].values

        # 确保两个数组长度完全相同
        min_len = min(len(aligned_a), len(aligned_b))
        aligned_a = aligned_a[:min_len]
        aligned_b = aligned_b[:min_len]

        results = []

        for lag in range(-max_lag, max_lag + 1):
            if lag == 0:
                # 无滞后直接计算
                if len(aligned_a) > 1 and len(aligned_b) > 1 and len(aligned_a) == len(aligned_b):
                    corr, p_value = stats.pearsonr(aligned_a, aligned_b)
                    results.append({
                        "indicator_a": indicator_a,
                        "indicator_b": indicator_b,
                        "lag": lag,
                        "correlation": round(float(corr), 4),
                        "p_value": round(float(p_value), 4),
                        "significant": p_value < 0.05
                    })
            elif lag > 0:
                # A领先B，检测A的未来值是否与B的当前值相关
                a_shifted = aligned_a[lag:]
                b_original = aligned_b[:-lag]
                if len(a_shifted) > 1 and len(b_shifted) > 1 and len(a_shifted) == len(b_original):
                    corr, p_value = stats.pearsonr(a_shifted, b_original)
                    results.append({
                        "indicator_a": indicator_a,
                        "indicator_b": indicator_b,
                        "lag": lag,
                        "correlation": round(float(corr), 4),
                        "p_value": round(float(p_value), 4),
                        "significant": p_value < 0.05
                    })
            else:
                # B领先A，检测B的未来值是否与A的当前值相关
                lag_abs = abs(lag)
                b_shifted = aligned_b[lag_abs:]
                a_original = aligned_a[:-lag_abs]
                if len(b_shifted) > 1 and len(a_original) > 1 and len(b_shifted) == len(a_original):
                    corr, p_value = stats.pearsonr(b_shifted, a_original)
                    results.append({
                        "indicator_a": indicator_a,
                        "indicator_b": indicator_b,
                        "lag": lag,
                        "correlation": round(float(corr), 4),
                        "p_value": round(float(p_value), 4),
                        "significant": p_value < 0.05
                    })

        # 按相关性绝对值排序
        results.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        return results

    def detect_all_lagged_correlations(
        self,
        min_lag_correlation: float = 0.5,
        max_lag: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        检测所有指标对之间的滞后相关性

        Args:
            min_lag_correlation: 最小相关系数门槛
            max_lag: 最大滞后月数

        Returns:
            List[Dict]: 所有显著的滞后相关性结果
        """
        if self._indicators_df is None or self._indicators_df.empty:
            return []

        indicator_names = self._indicators_df["indicator_name"].unique()
        all_lagged = []

        for i, ind_a in enumerate(indicator_names):
            for ind_b in indicator_names[i + 1:]:
                lagged = self.detect_lagged_correlation(ind_a, ind_b, max_lag)
                # 只保留显著且相关性较高的结果
                for result in lagged:
                    if result["significant"] and abs(result["correlation"]) >= min_lag_correlation:
                        all_lagged.append(result)

        # 按相关性绝对值排序
        all_lagged.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        self._lagged_correlations = all_lagged
        return all_lagged

    def detect_anomaly_cooccurrence(
        self,
        anomaly_df: pd.DataFrame,
        time_window_months: int = 1
    ) -> List[Dict[str, Any]]:
        """
        检测异常共现模式：在同一时间窗口内多个指标同时异常

        Args:
            anomaly_df: 异常事件DataFrame，需包含 indicator_name, time_period, dept_name 等列
            time_window_months: 时间窗口月数，默认1个月

        Returns:
            List[Dict]: 异常共现模式列表
        """
        if anomaly_df is None or anomaly_df.empty:
            return []

        # 确保time_period是字符串格式
        anomaly_df = anomaly_df.copy()
        if "time_period" not in anomaly_df.columns:
            return []

        cooccurrence_groups = []

        # 按时间窗口和科室分组
        for (time_period, dept_name), group in anomaly_df.groupby(["time_period", "dept_name"] if "dept_name" in anomaly_df.columns else ["time_period"]):
            if len(group) < 2:
                continue

            indicators = group["indicator_name"].unique().tolist()
            if len(indicators) < 2:
                continue

            # 计算共现异常的综合评分
            avg_deviation = group["deviation_ratio"].mean() if "deviation_ratio" in group.columns else 0
            max_severity = group["deviation_ratio"].max() if "deviation_ratio" in group.columns else 0

            cooccurrence_groups.append({
                "time_period": str(time_period),
                "dept_name": dept_name if dept_name else "全院",
                "anomaly_indicators": indicators,
                "indicator_count": len(indicators),
                "avg_deviation_ratio": round(float(avg_deviation), 4) if avg_deviation else 0,
                "max_deviation_ratio": round(float(max_severity), 4) if max_severity else 0,
                "severity": self._calculate_cooccurrence_severity(len(indicators), avg_deviation)
            })

        # 按严重程度排序
        cooccurrence_groups.sort(key=lambda x: x["severity"], reverse=True)
        self._anomaly_cooccurrences = cooccurrence_groups
        return cooccurrence_groups

    def _calculate_cooccurrence_severity(self, indicator_count: int, avg_deviation: float) -> float:
        """
        计算异常共现的严重程度评分

        Args:
            indicator_count: 共现的异常指标数量
            avg_deviation: 平均偏离比率

        Returns:
            float: 严重程度评分
        """
        # 指标数量越多、偏离越大，严重程度越高
        base_score = min(indicator_count / 5.0, 1.0) * 50  # 最多50分
        deviation_score = min(abs(avg_deviation) / 0.5, 1.0) * 50 if avg_deviation else 0  # 最多50分
        return round(base_score + deviation_score, 2)

    def get_strong_correlations(
        self,
        threshold: Optional[float] = None,
        exclude_same_indicator: bool = True
    ) -> List[Dict[str, Any]]:
        """
        筛选强相关对（r > threshold 或 r < -threshold）

        Args:
            threshold: 相关系数门槛，默认使用初始化时的值
            exclude_same_indicator: 是否排除同一指标的自相关

        Returns:
            List[Dict]: 强相关对列表
        """
        if threshold is None:
            threshold = self.correlation_threshold

        if self._indicators_df is None or self._indicators_df.empty:
            return []

        # 计算相关系数矩阵
        corr_matrix = self._calculate_correlation_matrix()

        if corr_matrix.empty:
            return []

        strong_correlations = []
        processed_pairs = set()

        for ind1 in corr_matrix.index:
            for ind2 in corr_matrix.columns:
                if exclude_same_indicator and ind1 == ind2:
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
                        "correlation": round(float(corr_value), 4),
                        "direction": "positive" if corr_value > 0 else "negative",
                        "strength": "strong" if abs(corr_value) >= 0.8 else "moderate"
                    })
                    processed_pairs.add(pair_key)

        # 按相关系数绝对值排序
        strong_correlations.sort(key=lambda x: abs(x["correlation"]), reverse=True)
        self._strong_correlations = strong_correlations
        return strong_correlations

    def _calculate_correlation_matrix(self) -> pd.DataFrame:
        """
        计算指标间的相关系数矩阵

        Returns:
            pd.DataFrame: 相关系数矩阵
        """
        if self._indicators_df is None or self._indicators_df.empty:
            return pd.DataFrame()

        # 透视成宽表
        try:
            pivot_df = self._indicators_df.pivot_table(
                index=["dept_name", "time_period"],
                columns="indicator_name",
                values="value",
                aggfunc="mean"
            ).fillna(0)

            return pivot_df.corr(method="pearson")
        except Exception:
            return pd.DataFrame()

    def _get_indicator_series(self, indicator_name: str) -> pd.Series:
        """
        获取指定指标的时间序列

        Args:
            indicator_name: 指标名称

        Returns:
            pd.Series: 指标时间序列（以time_period为索引）
        """
        if self._indicators_df is None or self._indicators_df.empty:
            return pd.Series()

        ind_data = self._indicators_df[self._indicators_df["indicator_name"] == indicator_name]
        if ind_data.empty:
            return pd.Series()

        # 按时间排序
        ind_data = ind_data.sort_values("time_period")

        # 创建以时间为索引的序列
        series = pd.Series(
            ind_data["value"].values,
            index=pd.to_datetime(ind_data["time_period"], format="%Y-%m")
        )
        return series

    def get_lagged_correlations(self) -> List[Dict[str, Any]]:
        """
        获取已检测的滞后相关性结果

        Returns:
            List[Dict]: 滞后相关性列表
        """
        return self._lagged_correlations

    def get_anomaly_cooccurrences(self) -> List[Dict[str, Any]]:
        """
        获取已检测的异常共现模式

        Returns:
            List[Dict]: 异常共现模式列表
        """
        return self._anomaly_cooccurrences

    def get_analysis_summary(self) -> Dict[str, Any]:
        """
        获取分析摘要

        Returns:
            Dict: 分析摘要信息
        """
        return {
            "total_strong_correlations": len(self._strong_correlations),
            "total_lagged_correlations": len(self._lagged_correlations),
            "total_anomaly_cooccurrences": len(self._anomaly_cooccurrences),
            "correlation_threshold": self.correlation_threshold,
            "max_lag_days": self.max_lag_days
        }


if __name__ == "__main__":
    # 测试相关性分析引擎
    from src.adapters.his_fee_adapter import HisFeeAdapter
    from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
    from src.engines.indicator_calculator import IndicatorCalculator

    print("=== 测试相关性分析引擎 ===")

    # 加载数据
    calculator = IndicatorCalculator(correlation_threshold=0.7)

    his_adapter = HisFeeAdapter()
    his_adapter.load()
    calculator.add_adapter("his_fee", his_adapter)

    pres_adapter = EmrPrescriptionAdapter()
    pres_adapter.load()
    calculator.add_adapter("prescription", pres_adapter)

    # 计算指标
    indicators_df = calculator.calculate_all()
    print(f"共 {len(indicators_df)} 条指标")

    # 初始化相关性分析引擎
    analyzer = CorrelationAnalyzer(correlation_threshold=0.7, max_lag_days=60)
    analyzer.set_indicators(indicators_df)

    # 检测强相关对
    strong_corrs = analyzer.get_strong_correlations()
    print(f"\n发现 {len(strong_corrs)} 对强相关指标:")
    for corr in strong_corrs[:5]:
        print(f"  {corr['indicator_1']} <-> {corr['indicator_2']}: r={corr['correlation']} ({corr['direction']})")

    # 检测滞后相关性
    if len(indicators_df["indicator_name"].unique()) >= 2:
        indicators = indicators_df["indicator_name"].unique()
        lagged = analyzer.detect_lagged_correlation(indicators[0], indicators[1] if len(indicators) > 1 else indicators[0])
        print(f"\n滞后相关性检测结果: {len(lagged)} 条")
        for l in lagged[:3]:
            print(f"  lag={l['lag']}: r={l['correlation']}, p={l['p_value']}")

    print("\n=== 分析摘要 ===")
    summary = analyzer.get_analysis_summary()
    for key, value in summary.items():
        print(f"  {key}: {value}")