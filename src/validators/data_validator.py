"""
数据验证模块
验证输入数据格式与完整性，过滤脏数据
"""
import pandas as pd
from typing import List, Dict, Any, Tuple, Optional


class ValidationResult:
    """验证结果容器"""

    def __init__(self):
        self.is_valid: bool = True
        self.errors: List[str] = []
        self.warnings: List[str] = []
        self.cleaned_data: Optional[pd.DataFrame] = None

    def add_error(self, message: str):
        self.is_valid = False
        self.errors.append(message)

    def add_warning(self, message: str):
        self.warnings.append(message)

    def __repr__(self) -> str:
        status = "PASS" if self.is_valid else "FAIL"
        return f"ValidationResult({status}, errors={len(self.errors)}, warnings={len(self.warnings)})"


def validate_his_fee_data(df: pd.DataFrame) -> ValidationResult:
    """
    验证HIS费用数据格式与完整性

    必需字段: dept_name, time_period, total_amount, drug_amount, visit_count
    可选字段: material_amount, lab_amount

    数据质量规则:
    - dept_name: 非空字符串
    - time_period: 符合 YYYY-MM 格式
    - total_amount: >= 0
    - drug_amount: >= 0 且 <= total_amount
    - visit_count: > 0
    - material_amount, lab_amount: >= 0 (若存在)

    Args:
        df: 原始费用数据DataFrame

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult()

    if df is None or df.empty:
        result.add_error("数据为空")
        return result

    # 必需字段
    required_fields = ["dept_name", "time_period", "total_amount", "drug_amount", "visit_count"]
    missing_fields = [f for f in required_fields if f not in df.columns]
    if missing_fields:
        result.add_error(f"缺少必需字段: {', '.join(missing_fields)}")
        return result

    # 复制数据避免修改原数据
    cleaned = df.copy()

    # 1. 验证 dept_name - 非空字符串
    if cleaned["dept_name"].isna().any():
        null_depts = cleaned[cleaned["dept_name"].isna()].index.tolist()
        result.add_warning(f"存在{len(null_depts)}条dept_name为空记录，已过滤")
        cleaned = cleaned[cleaned["dept_name"].notna()]

    if not cleaned.empty and not cleaned["dept_name"].apply(lambda x: isinstance(x, str) and len(str(x).strip()) > 0).all():
        result.add_warning("部分dept_name不是有效字符串，已过滤")

    # 2. 验证 time_period - 符合 YYYY-MM 格式
    import re
    time_pattern = re.compile(r"^\d{4}-\d{2}$")
    valid_time = cleaned["time_period"].apply(
        lambda x: isinstance(x, str) and bool(time_pattern.match(str(x)))
    )
    if not valid_time.all():
        invalid_times = cleaned[~valid_time]["time_period"].unique().tolist()
        result.add_warning(f"存在{len(invalid_times)}个不符合YYYY-MM格式的time_period，已过滤: {invalid_times[:5]}")
        cleaned = cleaned[valid_time]

    # 3. 验证 total_amount - >= 0 数值
    if not pd.api.types.is_numeric_dtype(cleaned["total_amount"]):
        result.add_error("total_amount 必须是数值类型")
        return result

    if (cleaned["total_amount"] < 0).any():
        neg_amounts = cleaned[cleaned["total_amount"] < 0].index.tolist()
        result.add_warning(f"存在{len(neg_amounts)}条total_amount为负的记录，已过滤")
        cleaned = cleaned[cleaned["total_amount"] >= 0]

    # 4. 验证 drug_amount - >= 0 且 <= total_amount
    if not pd.api.types.is_numeric_dtype(cleaned["drug_amount"]):
        result.add_error("drug_amount 必须是数值类型")
        return result

    if (cleaned["drug_amount"] < 0).any():
        result.add_warning("存在drug_amount为负的记录，已过滤")
        cleaned = cleaned[cleaned["drug_amount"] >= 0]

    if not cleaned.empty and (cleaned["drug_amount"] > cleaned["total_amount"]).any():
        drug_exceed = cleaned[cleaned["drug_amount"] > cleaned["total_amount"]].index.tolist()
        result.add_warning(f"存在{len(drug_exceed)}条drug_amount超过total_amount的记录，已修正为等于total_amount")
        cleaned.loc[cleaned["drug_amount"] > cleaned["total_amount"], "drug_amount"] = cleaned.loc[cleaned["drug_amount"] > cleaned["total_amount"], "total_amount"]

    # 5. 验证 visit_count - > 0 整数
    if not pd.api.types.is_numeric_dtype(cleaned["visit_count"]):
        result.add_error("visit_count 必须是数值类型")
        return result

    if (cleaned["visit_count"] <= 0).any():
        zero_visits = cleaned[cleaned["visit_count"] <= 0].index.tolist()
        result.add_warning(f"存在{len(zero_visits)}条visit_count<=0的记录，已过滤")
        cleaned = cleaned[cleaned["visit_count"] > 0]

    # 6. 验证可选字段 material_amount, lab_amount - >= 0 (若存在)
    optional_numeric_fields = ["material_amount", "lab_amount"]
    for field in optional_numeric_fields:
        if field in cleaned.columns:
            if not pd.api.types.is_numeric_dtype(cleaned[field]):
                result.add_warning(f"{field}必须是数值类型，已设为0")
                cleaned[field] = 0.0
            elif (cleaned[field] < 0).any():
                neg_vals = cleaned[cleaned[field] < 0].index.tolist()
                result.add_warning(f"存在{len(neg_vals)}条{field}为负的记录，已修正为0")
                cleaned.loc[cleaned[field] < 0, field] = 0.0

    result.cleaned_data = cleaned
    return result


def validate_prescription_data(df: pd.DataFrame) -> ValidationResult:
    """
    验证处方点评数据格式与完整性

    必需字段: dept_name, time_period, total_prescriptions, qualified_prescriptions
    可选字段: antibiotic_use_rate, iv_infusion_rate, overtime_rate, unqualified_reasons

    数据质量规则:
    - dept_name: 非空字符串
    - time_period: 符合 YYYY-MM 格式
    - total_prescriptions: > 0
    - qualified_prescriptions: >= 0 且 <= total_prescriptions
    - *_rate 字段: 0 <= value <= 1 (若存在)
    - unqualified_reasons: 字符串或None (若存在)

    Args:
        df: 原始处方数据DataFrame

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult()

    if df is None or df.empty:
        result.add_error("数据为空")
        return result

    # 必需字段
    required_fields = ["dept_name", "time_period", "total_prescriptions", "qualified_prescriptions"]
    missing_fields = [f for f in required_fields if f not in df.columns]
    if missing_fields:
        result.add_error(f"缺少必需字段: {', '.join(missing_fields)}")
        return result

    # 复制数据
    cleaned = df.copy()

    # 1. 验证 dept_name
    if cleaned["dept_name"].isna().any():
        null_depts = cleaned[cleaned["dept_name"].isna()].index.tolist()
        result.add_warning(f"存在{len(null_depts)}条dept_name为空记录，已过滤")
        cleaned = cleaned[cleaned["dept_name"].notna()]

    # 2. 验证 time_period - YYYY-MM 格式
    import re
    time_pattern = re.compile(r"^\d{4}-\d{2}$")
    valid_time = cleaned["time_period"].apply(
        lambda x: isinstance(x, str) and bool(time_pattern.match(str(x)))
    )
    if not valid_time.all():
        invalid_times = cleaned[~valid_time]["time_period"].unique().tolist()
        result.add_warning(f"存在{len(invalid_times)}个不符合YYYY-MM格式的time_period，已过滤: {invalid_times[:5]}")
        cleaned = cleaned[valid_time]

    # 3. 验证 total_prescriptions - > 0
    if not pd.api.types.is_numeric_dtype(cleaned["total_prescriptions"]):
        result.add_error("total_prescriptions 必须是数值类型")
        return result

    if (cleaned["total_prescriptions"] <= 0).any():
        zero_total = cleaned[cleaned["total_prescriptions"] <= 0].index.tolist()
        result.add_warning(f"存在{len(zero_total)}条total_prescriptions<=0的记录，已过滤")
        cleaned = cleaned[cleaned["total_prescriptions"] > 0]

    # 4. 验证 qualified_prescriptions - >= 0 且 <= total_prescriptions
    if not pd.api.types.is_numeric_dtype(cleaned["qualified_prescriptions"]):
        result.add_error("qualified_prescriptions 必须是数值类型")
        return result

    if (cleaned["qualified_prescriptions"] < 0).any():
        result.add_warning("存在qualified_prescriptions为负的记录，已修正为0")
        cleaned.loc[cleaned["qualified_prescriptions"] < 0, "qualified_prescriptions"] = 0

    if not cleaned.empty and (cleaned["qualified_prescriptions"] > cleaned["total_prescriptions"]).any():
        over_qualified = cleaned[cleaned["qualified_prescriptions"] > cleaned["total_prescriptions"]].index.tolist()
        result.add_warning(f"存在{len(over_qualified)}条qualified_prescriptions超过total_prescriptions的记录，已修正为等于total_prescriptions")
        cleaned.loc[cleaned["qualified_prescriptions"] > cleaned["total_prescriptions"], "qualified_prescriptions"] = \
            cleaned.loc[cleaned["qualified_prescriptions"] > cleaned["total_prescriptions"], "total_prescriptions"]

    # 5. 验证 *_rate 字段 - 0 <= value <= 1
    rate_fields = ["antibiotic_use_rate", "iv_infusion_rate", "overtime_rate"]
    for field in rate_fields:
        if field in cleaned.columns:
            if not pd.api.types.is_numeric_dtype(cleaned[field]):
                result.add_warning(f"{field}必须是数值类型，已设为0")
                cleaned[field] = 0.0
            else:
                # 修正超出范围的值
                if (cleaned[field] < 0).any():
                    result.add_warning(f"存在{cleaned[field].lt(0).sum()}条{field}<0的记录，已修正为0")
                    cleaned.loc[cleaned[field] < 0, field] = 0.0
                if (cleaned[field] > 1).any():
                    result.add_warning(f"存在{cleaned[field].gt(1).sum()}条{field}>1的记录，已修正为1")
                    cleaned.loc[cleaned[field] > 1, field] = 1.0

    # 6. 验证 unqualified_reasons - 字符串或None
    if "unqualified_reasons" in cleaned.columns:
        # 保留字符串或None
        valid_reasons = cleaned["unqualified_reasons"].apply(
            lambda x: x is None or isinstance(x, str)
        )
        if not valid_reasons.all():
            invalid_count = (~valid_reasons).sum()
            result.add_warning(f"存在{invalid_count}条unqualified_reasons类型无效的记录，已置为空")
            cleaned.loc[~valid_reasons, "unqualified_reasons"] = None

    result.cleaned_data = cleaned
    return result


def validate_hospitalization_data(df: pd.DataFrame) -> ValidationResult:
    """
    验证住院指标数据格式与完整性

    必需字段: dept_name, time_period, avg_stay_days, discharged_count
    可选字段: readmit_count, bed_count, occupied_beds, emergency_count, death_count

    数据质量规则:
    - dept_name: 非空字符串
    - time_period: 符合 YYYY-MM 格式
    - avg_stay_days: > 0
    - discharged_count: >= 0
    - readmit_count: >= 0 且 <= discharged_count
    - bed_count: > 0
    - occupied_beds: >= 0 且 <= bed_count
    - emergency_count, death_count: >= 0

    Args:
        df: 原始住院数据DataFrame

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult()

    if df is None or df.empty:
        result.add_error("数据为空")
        return result

    # 必需字段
    required_fields = ["dept_name", "time_period", "avg_stay_days", "discharged_count"]
    missing_fields = [f for f in required_fields if f not in df.columns]
    if missing_fields:
        result.add_error(f"缺少必需字段: {', '.join(missing_fields)}")
        return result

    # 复制数据
    cleaned = df.copy()

    # 1. 验证 dept_name
    if cleaned["dept_name"].isna().any():
        null_depts = cleaned[cleaned["dept_name"].isna()].index.tolist()
        result.add_warning(f"存在{len(null_depts)}条dept_name为空记录，已过滤")
        cleaned = cleaned[cleaned["dept_name"].notna()]

    # 2. 验证 time_period - YYYY-MM 格式
    import re
    time_pattern = re.compile(r"^\d{4}-\d{2}$")
    valid_time = cleaned["time_period"].apply(
        lambda x: isinstance(x, str) and bool(time_pattern.match(str(x)))
    )
    if not valid_time.all():
        invalid_times = cleaned[~valid_time]["time_period"].unique().tolist()
        result.add_warning(f"存在{len(invalid_times)}个不符合YYYY-MM格式的time_period，已过滤: {invalid_times[:5]}")
        cleaned = cleaned[valid_time]

    # 3. 验证 avg_stay_days - > 0
    if not pd.api.types.is_numeric_dtype(cleaned["avg_stay_days"]):
        result.add_error("avg_stay_days 必须是数值类型")
        return result

    if (cleaned["avg_stay_days"] <= 0).any():
        zero_days = cleaned[cleaned["avg_stay_days"] <= 0].index.tolist()
        result.add_warning(f"存在{len(zero_days)}条avg_stay_days<=0的记录，已过滤")
        cleaned = cleaned[cleaned["avg_stay_days"] > 0]

    # 4. 验证 discharged_count - >= 0
    if not pd.api.types.is_numeric_dtype(cleaned["discharged_count"]):
        result.add_error("discharged_count 必须是数值类型")
        return result

    if (cleaned["discharged_count"] < 0).any():
        result.add_warning("存在discharged_count为负的记录，已修正为0")
        cleaned.loc[cleaned["discharged_count"] < 0, "discharged_count"] = 0

    # 5. 验证 readmit_count - >= 0 且 <= discharged_count
    if "readmit_count" in cleaned.columns:
        if not pd.api.types.is_numeric_dtype(cleaned["readmit_count"]):
            result.add_warning("readmit_count必须是数值类型，已设为0")
            cleaned["readmit_count"] = 0
        else:
            if (cleaned["readmit_count"] < 0).any():
                result.add_warning("存在readmit_count为负的记录，已修正为0")
                cleaned.loc[cleaned["readmit_count"] < 0, "readmit_count"] = 0

            if not cleaned.empty and (cleaned["readmit_count"] > cleaned["discharged_count"]).any():
                over_readmit = cleaned[cleaned["readmit_count"] > cleaned["discharged_count"]].index.tolist()
                result.add_warning(f"存在{len(over_readmit)}条readmit_count>discharged_count的记录，已修正为等于discharged_count")
                cleaned.loc[cleaned["readmit_count"] > cleaned["discharged_count"], "readmit_count"] = \
                    cleaned.loc[cleaned["readmit_count"] > cleaned["discharged_count"], "discharged_count"]

    # 6. 验证 bed_count - > 0
    if "bed_count" in cleaned.columns:
        if not pd.api.types.is_numeric_dtype(cleaned["bed_count"]):
            result.add_warning("bed_count必须是数值类型，已设为1")
            cleaned["bed_count"] = 1
        else:
            if (cleaned["bed_count"] <= 0).any():
                zero_beds = cleaned[cleaned["bed_count"] <= 0].index.tolist()
                result.add_warning(f"存在{len(zero_beds)}条bed_count<=0的记录，已修正为1")
                cleaned.loc[cleaned["bed_count"] <= 0, "bed_count"] = 1

    # 7. 验证 occupied_beds - >= 0 且 <= bed_count
    if "occupied_beds" in cleaned.columns:
        if not pd.api.types.is_numeric_dtype(cleaned["occupied_beds"]):
            result.add_warning("occupied_beds必须是数值类型，已设为0")
            cleaned["occupied_beds"] = 0
        else:
            if (cleaned["occupied_beds"] < 0).any():
                result.add_warning("存在occupied_beds为负的记录，已修正为0")
                cleaned.loc[cleaned["occupied_beds"] < 0, "occupied_beds"] = 0

            if "bed_count" in cleaned.columns and not cleaned.empty and (cleaned["occupied_beds"] > cleaned["bed_count"]).any():
                over_occupied = cleaned[cleaned["occupied_beds"] > cleaned["bed_count"]].index.tolist()
                result.add_warning(f"存在{len(over_occupied)}条occupied_beds>bed_count的记录，已修正为等于bed_count")
                cleaned.loc[cleaned["occupied_beds"] > cleaned["bed_count"], "occupied_beds"] = \
                    cleaned.loc[cleaned["occupied_beds"] > cleaned["bed_count"], "bed_count"]

    # 8. 验证 emergency_count, death_count - >= 0
    count_fields = ["emergency_count", "death_count"]
    for field in count_fields:
        if field in cleaned.columns:
            if not pd.api.types.is_numeric_dtype(cleaned[field]):
                result.add_warning(f"{field}必须是数值类型，已设为0")
                cleaned[field] = 0
            elif (cleaned[field] < 0).any():
                neg_count = cleaned[cleaned[field] < 0].index.tolist()
                result.add_warning(f"存在{len(neg_count)}条{field}为负的记录，已修正为0")
                cleaned.loc[cleaned[field] < 0, field] = 0

    result.cleaned_data = cleaned
    return result


def validate_indicator_data(df: pd.DataFrame) -> ValidationResult:
    """
    验证标准化指标数据格式

    必需字段: indicator_name, dept_name, time_period, value, unit, source

    数据质量规则:
    - indicator_name: 非空字符串
    - dept_name: 非空字符串
    - time_period: 符合 YYYY-MM 格式
    - value: 数值
    - unit: 非空字符串
    - source: 非空字符串

    Args:
        df: 指标数据DataFrame

    Returns:
        ValidationResult: 验证结果
    """
    result = ValidationResult()

    if df is None or df.empty:
        result.add_error("指标数据为空")
        return result

    # 必需字段
    required_fields = ["indicator_name", "dept_name", "time_period", "value", "unit", "source"]
    missing_fields = [f for f in required_fields if f not in df.columns]
    if missing_fields:
        result.add_error(f"缺少必需字段: {', '.join(missing_fields)}")
        return result

    # 复制数据
    cleaned = df.copy()

    # 1. 验证 indicator_name - 非空字符串
    if cleaned["indicator_name"].isna().any():
        result.add_warning("存在indicator_name为空的记录，已过滤")
        cleaned = cleaned[cleaned["indicator_name"].notna()]

    # 2. 验证 dept_name
    if cleaned["dept_name"].isna().any():
        result.add_warning("存在dept_name为空的记录，已过滤")
        cleaned = cleaned[cleaned["dept_name"].notna()]

    # 3. 验证 time_period
    import re
    time_pattern = re.compile(r"^\d{4}-\d{2}$")
    valid_time = cleaned["time_period"].apply(
        lambda x: isinstance(x, str) and bool(time_pattern.match(str(x)))
    )
    if not valid_time.all():
        result.add_warning("存在不符合YYYY-MM格式的time_period，已过滤")
        cleaned = cleaned[valid_time]

    # 4. 验证 value - 数值
    if not pd.api.types.is_numeric_dtype(cleaned["value"]):
        result.add_error("value 必须是数值类型")
        return result

    # 5. 验证 unit - 非空字符串
    if cleaned["unit"].isna().any():
        result.add_warning("存在unit为空的记录，已过滤")
        cleaned = cleaned[cleaned["unit"].notna()]

    # 6. 验证 source - 非空字符串
    if cleaned["source"].isna().any():
        result.add_warning("存在source为空的记录，已过滤")
        cleaned = cleaned[cleaned["source"].notna()]

    result.cleaned_data = cleaned
    return result


if __name__ == "__main__":
    # 简单测试
    import json
    import os

    # 测试HIS费用数据验证
    print("=" * 50)
    print("测试 HIS 费用数据验证")
    print("=" * 50)

    # 使用模拟数据测试
    from src.adapters.his_fee_adapter import HisFeeAdapter
    adapter = HisFeeAdapter()
    adapter.load()
    raw_df = adapter.get_raw_data()

    result = validate_his_fee_data(raw_df)
    print(f"验证结果: {result}")
    if result.errors:
        print(f"错误: {result.errors}")
    if result.warnings:
        print(f"警告: {result.warnings}")
    if result.cleaned_data is not None:
        print(f"清理后记录数: {len(result.cleaned_data)}")

    # 测试处方数据验证
    print("\n" + "=" * 50)
    print("测试处方点评数据验证")
    print("=" * 50)

    from src.adapters.emr_prescription_adapter import EmrPrescriptionAdapter
    adapter2 = EmrPrescriptionAdapter()
    adapter2.load()
    raw_df2 = adapter2.get_raw_data()

    result2 = validate_prescription_data(raw_df2)
    print(f"验证结果: {result2}")
    if result2.errors:
        print(f"错误: {result2.errors}")
    if result2.warnings:
        print(f"警告: {result2.warnings}")
    if result2.cleaned_data is not None:
        print(f"清理后记录数: {len(result2.cleaned_data)}")

    # 测试住院数据验证
    print("\n" + "=" * 50)
    print("测试住院指标数据验证")
    print("=" * 50)

    from src.adapters.hospitalization_adapter import HospitalizationAdapter
    adapter3 = HospitalizationAdapter()
    adapter3.load()
    raw_df3 = adapter3.get_raw_data()

    result3 = validate_hospitalization_data(raw_df3)
    print(f"验证结果: {result3}")
    if result3.errors:
        print(f"错误: {result3.errors}")
    if result3.warnings:
        print(f"警告: {result3.warnings}")
    if result3.cleaned_data is not None:
        print(f"清理后记录数: {len(result3.cleaned_data)}")

    print("\n所有验证测试完成!")