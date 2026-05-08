"""
日志配置模块
配置日志格式和级别，记录分析过程关键事件
"""
import logging
import sys
from pathlib import Path
from typing import Optional, List
from datetime import datetime


# 日志格式
LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s:%(lineno)d | %(message)s"
LOG_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# 默认日志级别
DEFAULT_LOG_LEVEL = "INFO"

# 日志文件目录
LOG_DIR = Path("logs")
LOG_FILE_PREFIX = "quality_ledger"


class ColoredFormatter(logging.Formatter):
    """带颜色的日志格式化器（用于终端输出）"""

    # 颜色代码
    COLORS = {
        "DEBUG": "\033[36m",     # 青色
        "INFO": "\033[32m",      # 绿色
        "WARNING": "\033[33m",   # 黄色
        "ERROR": "\033[31m",     # 红色
        "CRITICAL": "\033[35m",  # 紫色
    }
    RESET = "\033[0m"

    def format(self, record):
        """格式化日志记录"""
        # 添加颜色
        levelname = record.levelname
        if levelname in self.COLORS:
            record.levelname = f"{self.COLORS[levelname]}{levelname}{self.RESET}"
        return super().format(record)


class FileHandler(logging.FileHandler):
    """自定义文件处理器，支持日志轮转"""

    def __init__(self, filename: str, mode: str = "a", encoding: str = "utf-8"):
        """初始化文件处理器"""
        # 确保日志目录存在
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        super().__init__(filename, mode=mode, encoding=encoding)

    def _open(self):
        """重写以支持日志目录创建"""
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        return open(self.baseFilename, self.mode, encoding=self.encoding)


def setup_logging(
    log_level: str = DEFAULT_LOG_LEVEL,
    log_file: Optional[str] = None,
    console_output: bool = True,
    file_output: bool = True,
) -> logging.Logger:
    """
    设置日志配置

    Args:
        log_level: 日志级别（DEBUG, INFO, WARNING, ERROR, CRITICAL）
        log_file: 日志文件路径（若为None则自动生成）
        console_output: 是否输出到控制台
        file_output: 是否输出到文件

    Returns:
        logging.Logger: 根日志记录器
    """
    # 获取根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper(), logging.INFO))

    # 清除现有的处理器
    root_logger.handlers.clear()

    # 控制台处理器
    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.DEBUG)
        console_formatter = ColoredFormatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)

    # 文件处理器
    if file_output:
        if log_file is None:
            # 自动生成日志文件名
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_file = str(LOG_DIR / f"{LOG_FILE_PREFIX}_{timestamp}.log")

        # 确保日志目录存在
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(LOG_FORMAT, datefmt=LOG_DATE_FORMAT)
        file_handler.setFormatter(file_formatter)
        root_logger.addHandler(file_handler)

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    获取指定名称的日志记录器

    Args:
        name: 日志记录器名称（通常使用模块名）

    Returns:
        logging.Logger: 日志记录器
    """
    return logging.getLogger(name)


class LogContext:
    """日志上下文管理器，用于为代码块添加额外上下文"""

    def __init__(self, logger: logging.Logger, **context):
        """
        初始化日志上下文

        Args:
            logger: 日志记录器
            **context: 额外的上下文信息
        """
        self.logger = logger
        self.context = context
        self._old_factory = None

    def __enter__(self):
        """进入上下文"""
        self._old_factory = logging.getLogRecordFactory()

        def context_record_factory(*args, **kwargs):
            record = self._old_factory(*args, **kwargs)
            for key, value in self.context.items():
                setattr(record, key, value)
            return record

        logging.setLogRecordFactory(context_record_factory)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        """退出上下文"""
        if self._old_factory:
            logging.setLogRecordFactory(self._old_factory)

        if exc_type:
            self.logger.error(
                "Exception in context: %s - %s",
                exc_type.__name__,
                str(exc_val),
                exc_info=True
            )
        return False


def log_function_call(logger: logging.Logger, func_name: str, **kwargs):
    """记录函数调用"""
    if kwargs:
        args_str = ", ".join(f"{k}={v!r}" for k, v in kwargs.items())
        logger.debug("调用函数: %s(%s)", func_name, args_str)
    else:
        logger.debug("调用函数: %s()", func_name)


def log_anomaly_event(
    logger: logging.Logger,
    event_type: str,
    indicators: List[str],
    severity: str,
    details: Optional[str] = None
):
    """
    记录异常事件

    Args:
        logger: 日志记录器
        event_type: 事件类型
        indicators: 相关指标列表
        severity: 严重程度
        details: 详细描述
    """
    indicator_str = ", ".join(indicators)
    msg = f"[{severity}] 异常事件: {event_type} | 指标: {indicator_str}"
    if details:
        msg += f" | 详情: {details}"

    if severity == "HIGH":
        logger.warning(msg)
    elif severity == "CRITICAL":
        logger.error(msg)
    else:
        logger.info(msg)


def log_analysis_stage(logger: logging.Logger, stage: str, status: str, **details):
    """
    记录分析阶段

    Args:
        logger: 日志记录器
        stage: 阶段名称
        status: 状态（STARTED, COMPLETED, FAILED）
        **details: 额外详细信息
    """
    details_str = ""
    if details:
        details_str = " | " + " | ".join(f"{k}={v}" for k, v in details.items())

    logger.info(f"[{status}] 分析阶段: {stage}{details_str}")


# 默认导出
default_logger = setup_logging()


if __name__ == "__main__":
    # 测试日志配置
    logger = get_logger(__name__)

    print("\n=== 测试日志模块 ===")

    # 测试不同级别的日志
    logger.debug("这是一个 DEBUG 消息")
    logger.info("这是一个 INFO 消息")
    logger.warning("这是一个 WARNING 消息")
    logger.error("这是一个 ERROR 消息")

    # 测试异常事件记录
    log_anomaly_event(
        logger,
        event_type="指标异常共现",
        indicators=["门诊费用", "处方合格率"],
        severity="HIGH",
        details="相关系数 0.85，超过阈值 0.7"
    )

    # 测试分析阶段记录
    log_analysis_stage(
        logger,
        stage="相关性分析",
        status="COMPLETED",
        duration="2.3s",
        correlations_found=15
    )

    print("\n日志文件已保存到:", LOG_DIR / f"{LOG_FILE_PREFIX}_*.log")