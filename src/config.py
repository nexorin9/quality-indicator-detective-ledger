"""
配置管理模块
从环境变量或配置文件读取阈值、相关系数、LLM配置等
"""
import os
import yaml
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field


# 默认相关系数门槛
CORRELATION_THRESHOLD = 0.7

# 默认异常判定阈值
DEFAULT_THRESHOLDS: Dict[str, float] = {
    # 费用类指标
    "avg_cost_deviation": 0.3,        # 均次费用偏离阈值（30%）
    "drug_ratio_deviation": 0.2,      # 药占比偏离阈值（20%）
    # 处方类指标
    "prescription_pass_rate": 0.85,   # 处方合格率下限
    "prescription_timeout_rate": 0.1,  # 处方超时率上限
    # 住院类指标
    "avg_stay_days_deviation": 0.25,  # 平均住院天数偏离阈值
    "readmission_rate": 0.15,         # 再入院率上限
    # 综合阈值
    "severity_score_high": 70,         # 高严重度分数阈值
    "severity_score_medium": 40,       # 中严重度分数阈值
}


@dataclass
class TimeWindowConfig:
    """时间窗口配置"""
    # 滞后检测范围（天）
    LAG_WINDOW_DAYS: int = 30
    # 异常共现时间窗口（月）
    CO_OCCURRENCE_WINDOW_MONTHS: int = 1
    # 滚动计算窗口（月）
    ROLLING_WINDOW_MONTHS: int = 3


@dataclass
class VisualizationConfig:
    """可视化配置"""
    # 颜色主题：default, dark, light
    COLOR_THEME: str = "default"
    # 输出格式偏好：terminal, html, pdf
    OUTPUT_FORMAT: str = "terminal"
    # 是否启用ANSI颜色
    USE_ANSI_COLORS: bool = True
    # 终端宽度
    TERMINAL_WIDTH: int = 120


@dataclass
class LLMConfig:
    """LLM配置"""
    # API密钥
    API_KEY: Optional[str] = None
    # API基础URL
    BASE_URL: str = "https://api.openai.com/v1"
    # 模型名称
    MODEL: str = "gpt-3.5-turbo"
    # 最大Token数
    MAX_TOKENS: int = 1000
    # 温度参数
    TEMPERATURE: float = 0.7
    # 是否启用LLM（False时使用规则生成）
    ENABLED: bool = False


@dataclass
class DatabaseConfig:
    """数据库配置"""
    # 数据库路径
    DB_PATH: str = "data/quality_ledger.db"
    # 连接超时（秒）
    TIMEOUT: int = 30
    # 是否启用WAL模式
    WAL_MODE: bool = True


@dataclass
class AlertConfig:
    """告警配置"""
    # 是否启用告警
    ENABLED: bool = False
    # 高严重度告警阈值
    HIGH_SEVERITY_THRESHOLD: float = 70
    # 告警接收人列表
    recipients: List[str] = field(default_factory=list)


class Config:
    """配置管理类"""

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置

        Args:
            config_path: 配置文件路径（YAML格式），若为None则使用默认配置
        """
        self.config_path = config_path
        self._config: Dict[str, Any] = {}

        # 加载配置
        self._load_config()

        # 子配置对象
        self.time_window = TimeWindowConfig()
        self.visualization = VisualizationConfig()
        self.llm = LLMConfig()
        self.database = DatabaseConfig()
        self.alert = AlertConfig()

        # 从环境变量覆盖
        self._load_from_env()

    def _load_config(self) -> None:
        """从YAML文件加载配置"""
        if self.config_path and os.path.exists(self.config_path):
            with open(self.config_path, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}

    def _load_from_env(self) -> None:
        """从环境变量覆盖配置"""
        # 数据库配置
        if os.getenv("DB_PATH"):
            self.database.DB_PATH = os.getenv("DB_PATH")

        # LLM配置
        if os.getenv("LLM_API_KEY"):
            self.llm.API_KEY = os.getenv("LLM_API_KEY")
            self.llm.ENABLED = True
        if os.getenv("LLM_BASE_URL"):
            self.llm.BASE_URL = os.getenv("LLM_BASE_URL")
        if os.getenv("LLM_MODEL"):
            self.llm.MODEL = os.getenv("LLM_MODEL")

        # 阈值配置
        if os.getenv("CORRELATION_THRESHOLD"):
            global CORRELATION_THRESHOLD
            CORRELATION_THRESHOLD = float(os.getenv("CORRELATION_THRESHOLD"))

        # 可视化配置
        if os.getenv("COLOR_THEME"):
            self.visualization.COLOR_THEME = os.getenv("COLOR_THEME")
        if os.getenv("OUTPUT_FORMAT"):
            self.visualization.OUTPUT_FORMAT = os.getenv("OUTPUT_FORMAT")

    def get_threshold(self, key: str, default: Optional[float] = None) -> float:
        """
        获取阈值

        Args:
            key: 阈值键名
            default: 默认值

        Returns:
            float: 阈值
        """
        return self._config.get("thresholds", {}).get(key,
               DEFAULT_THRESHOLDS.get(key, default if default is not None else 0.0))

    def get_correlation_threshold(self) -> float:
        """获取相关系数门槛"""
        return CORRELATION_THRESHOLD

    def is_llm_enabled(self) -> bool:
        """检查LLM是否启用"""
        return self.llm.ENABLED and bool(self.llm.API_KEY)

    def to_dict(self) -> Dict[str, Any]:
        """导出配置为字典"""
        return {
            "correlation_threshold": CORRELATION_THRESHOLD,
            "thresholds": DEFAULT_THRESHOLDS,
            "time_window": {
                "LAG_WINDOW_DAYS": self.time_window.LAG_WINDOW_DAYS,
                "CO_OCCURRENCE_WINDOW_MONTHS": self.time_window.CO_OCCURRENCE_WINDOW_MONTHS,
            },
            "visualization": {
                "COLOR_THEME": self.visualization.COLOR_THEME,
                "OUTPUT_FORMAT": self.visualization.OUTPUT_FORMAT,
            },
            "llm": {
                "enabled": self.llm.ENABLED,
                "model": self.llm.MODEL,
                "base_url": self.llm.BASE_URL,
            },
            "database": {
                "db_path": self.database.DB_PATH,
            }
        }


# 全局配置实例
_global_config: Optional[Config] = None


def load_config(config_path: Optional[str] = None) -> Config:
    """
    加载配置（全局单例）

    Args:
        config_path: 配置文件路径

    Returns:
        Config: 配置对象
    """
    global _global_config
    if _global_config is None:
        _global_config = Config(config_path)
    return _global_config


def get_config() -> Config:
    """
    获取全局配置实例

    Returns:
        Config: 配置对象
    """
    global _global_config
    if _global_config is None:
        _global_config = Config()
    return _global_config


def reset_config() -> None:
    """重置全局配置（主要用于测试）"""
    global _global_config
    _global_config = None


if __name__ == "__main__":
    # 测试配置加载
    print("=== 测试配置模块 ===")

    # 测试默认配置
    config = Config()
    print(f"相关系数门槛: {config.get_correlation_threshold()}")
    print(f"LLM启用状态: {config.is_llm_enabled()}")

    # 测试阈值获取
    print(f"均次费用偏离阈值: {config.get_threshold('avg_cost_deviation')}")
    print(f"处方合格率下限: {config.get_threshold('prescription_pass_rate')}")

    # 导出配置
    print("\n完整配置:")
    import json
    print(json.dumps(config.to_dict(), indent=2, ensure_ascii=False))