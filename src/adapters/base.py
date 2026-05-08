"""
数据适配器基类
定义所有数据适配器的抽象接口
"""
from abc import ABC, abstractmethod
from typing import Optional, Dict, Any
import pandas as pd


class Adapter(ABC):
    """数据适配器基类"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化适配器

        Args:
            config: 配置字典
        """
        self.config = config or {}

    @abstractmethod
    def load(self) -> bool:
        """
        加载数据

        Returns:
            bool: 加载是否成功
        """
        pass

    @abstractmethod
    def get_indicators(self) -> pd.DataFrame:
        """
        获取指标数据

        Returns:
            pd.DataFrame: 包含指标名称、部门、时间周期、值等字段
        """
        pass

    def validate(self) -> bool:
        """
        验证数据是否有效

        Returns:
            bool: 数据是否有效
        """
        try:
            df = self.get_indicators()
            return df is not None and not df.empty
        except Exception:
            return False