"""
API 数据模型
Pydantic 模型定义（Pydantic v1 风格，用于数据验证和序列化）
"""
from typing import Optional, List, Any, Dict
from datetime import datetime


class AnalyzeRequest:
    """分析请求模型"""

    def __init__(
        self,
        correlation_threshold: float = 0.7,
        max_lag_days: int = 60,
        data_dir: Optional[str] = None
    ):
        self.correlation_threshold = correlation_threshold
        self.max_lag_days = max_lag_days
        self.data_dir = data_dir

    def validate(self) -> bool:
        """验证请求参数"""
        if not (0 <= self.correlation_threshold <= 1):
            raise ValueError("correlation_threshold must be between 0 and 1")
        if self.max_lag_days < 0:
            raise ValueError("max_lag_days must be non-negative")
        return True


class QueryRequest:
    """查询请求模型"""

    def __init__(
        self,
        dept: Optional[str] = None,
        severity: Optional[str] = None,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        limit: int = 20
    ):
        self.dept = dept
        self.severity = severity
        self.start_date = start_date
        self.end_date = end_date
        self.limit = limit

    def validate(self) -> bool:
        """验证请求参数"""
        valid_severities = ["高", "中", "低"]
        if self.severity and self.severity not in valid_severities:
            raise ValueError(f"severity must be one of {valid_severities}")
        if self.limit < 1 or self.limit > 1000:
            raise ValueError("limit must be between 1 and 1000")
        return True


class AnomalyGroupResponse:
    """异常组响应模型"""

    def __init__(
        self,
        group_id: str,
        group_type: str,
        severity_level: str,
        severity_score: float,
        dept_name: str,
        time_window_start: str,
        time_window_end: str,
        description: str,
        possible_causes: Optional[str] = None
    ):
        self.group_id = group_id
        self.group_type = group_type
        self.severity_level = severity_level
        self.severity_score = severity_score
        self.dept_name = dept_name
        self.time_window_start = time_window_start
        self.time_window_end = time_window_end
        self.description = description
        self.possible_causes = possible_causes

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "group_id": self.group_id,
            "group_type": self.group_type,
            "severity_level": self.severity_level,
            "severity_score": self.severity_score,
            "dept_name": self.dept_name,
            "time_window_start": self.time_window_start,
            "time_window_end": self.time_window_end,
            "description": self.description,
            "possible_causes": self.possible_causes
        }


class AnalyzeResponse:
    """分析响应模型"""

    def __init__(
        self,
        success: bool,
        metadata: Optional[Dict[str, Any]] = None,
        indicators_count: int = 0,
        anomaly_groups_count: int = 0,
        narratives_count: int = 0,
        error: Optional[str] = None
    ):
        self.success = success
        self.metadata = metadata or {}
        self.indicators_count = indicators_count
        self.anomaly_groups_count = anomaly_groups_count
        self.narratives_count = narratives_count
        self.error = error

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "metadata": self.metadata,
            "indicators_count": self.indicators_count,
            "anomaly_groups_count": self.anomaly_groups_count,
            "narratives_count": self.narratives_count,
            "error": self.error
        }


class ErrorResponse:
    """错误响应模型"""

    def __init__(self, error: str, details: Optional[Dict[str, Any]] = None):
        self.error = error
        self.details = details or {}

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": False,
            "error": self.error,
            "details": self.details
        }


# 响应辅助函数
def success_response(data: Any, message: Optional[str] = None) -> Dict[str, Any]:
    """成功响应"""
    response = {"success": True, "data": data}
    if message:
        response["message"] = message
    return response


def error_response(error: str, status_code: int = 500) -> tuple:
    """错误响应"""
    return {"success": False, "error": error}, status_code