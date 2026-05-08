"""
数据库模块 - SQLite表结构定义与初始化
"""
import sqlite3
import os
from contextlib import contextmanager
from typing import Optional

# 导入日志模块
from .logging_config import get_logger

# 获取日志记录器
logger = get_logger(__name__)

# 默认数据库路径
DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "quality_ledger.db")


def get_connection(db_path: Optional[str] = None) -> sqlite3.Connection:
    """获取数据库连接"""
    if db_path is None:
        db_path = DEFAULT_DB_PATH

    # 跳过 :memory: 数据库的目录创建
    if db_path != ":memory:":
        # 确保目录存在
        db_dir = os.path.dirname(db_path)
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_cursor(db_path: Optional[str] = None):
    """上下文管理器：自动管理数据库连接的游标"""
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        yield cursor
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise e
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    """初始化数据库，创建所有必要的表"""
    logger.info("开始初始化数据库", extra={"db_path": db_path or DEFAULT_DB_PATH})
    conn = get_connection(db_path)
    cursor = conn.cursor()

    # 1. 指标表 - 存储计算后的标准化指标
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS indicators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            indicator_name TEXT NOT NULL,
            dept_name TEXT,
            time_period TEXT NOT NULL,
            value REAL NOT NULL,
            unit TEXT,
            source TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_indicators_dept
        ON indicators(dept_name)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_indicators_time
        ON indicators(time_period)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_indicators_name
        ON indicators(indicator_name)
    """)

    # 2. 相关性结果表 - 存储指标间的相关性分析结果
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS correlation_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            indicator_a TEXT NOT NULL,
            indicator_b TEXT NOT NULL,
            correlation_coefficient REAL NOT NULL,
            p_value REAL,
            time_lag_days INTEGER DEFAULT 0,
            dept_name TEXT,
            analysis_period TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_corr_indicators
        ON correlation_results(indicator_a, indicator_b)
    """)

    # 3. 异常组表 - 存储检测到的异常指标组
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS anomaly_groups (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            group_id TEXT UNIQUE NOT NULL,
            group_type TEXT NOT NULL,
            severity_level TEXT NOT NULL,
            severity_score REAL,
            dept_name TEXT,
            time_window_start TEXT NOT NULL,
            time_window_end TEXT NOT NULL,
            description TEXT,
            possible_causes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_group_dept
        ON anomaly_groups(dept_name)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_group_severity
        ON anomaly_groups(severity_level)
    """)

    # 4. 异常事件表 - 存储具体的异常事件详情
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS anomaly_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT UNIQUE NOT NULL,
            group_id TEXT NOT NULL,
            indicator_name TEXT NOT NULL,
            dept_name TEXT,
            time_period TEXT NOT NULL,
            actual_value REAL NOT NULL,
            expected_value REAL,
            deviation REAL,
            deviation_ratio REAL,
            threshold_value REAL,
            event_type TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES anomaly_groups(group_id)
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_event_group
        ON anomaly_events(group_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_event_indicator
        ON anomaly_events(indicator_name)
    """)

    # 5. 叙事表 - 存储生成的异常故事链叙事
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS narratives (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            narrative_id TEXT UNIQUE NOT NULL,
            group_id TEXT NOT NULL,
            story_text TEXT NOT NULL,
            key_indicators TEXT,
            causal_chain TEXT,
            recommendation TEXT,
            generated_by TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (group_id) REFERENCES anomaly_groups(group_id)
        )
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_narrative_group
        ON narratives(group_id)
    """)

    conn.commit()
    conn.close()
    logger.info("数据库初始化完成")


if __name__ == "__main__":
    init_db()
    print("数据库初始化完成")
