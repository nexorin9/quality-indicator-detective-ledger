# CLI 使用说明

## 概述

质控指标关联异常侦探台账 CLI 提供命令行交互界面，用于加载数据、查询异常组、导出报告和可视化输出。

## 环境要求

- Python 3.10+
- SQLite3

## 安装

```bash
# 安装依赖
pip install -r requirements.txt

# 初始化数据库
python -m src.db
```

## 命令详解

### 1. analyze - 全量分析

执行完整的分析流程：加载数据 → 计算指标 → 相关性分析 → 异常检测 → 叙事生成 → 存储结果。

```bash
python -m src.cli analyze [选项]
```

**选项：**

| 选项 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--correlation-threshold` | float | 0.7 | 相关系数筛选门槛 |
| `--max-lag-days` | int | 60 | 最大滞后天数 |

**示例：**

```bash
# 默认参数分析
python -m src.cli analyze

# 自定义相关系数门槛
python -m src.cli analyze --correlation-threshold 0.8

# 自定义滞后天数
python -m src.cli analyze --max-lag-days 30
```

**输出示例：**

```
质控指标关联异常侦探台账 - 全量分析
============================================================
[1/6] 加载数据源...
  - HIS费用台账: 48 条指标
  - 处方点评数据: 24 条指标
  - 住院指标数据: 36 条指标

[2/6] 计算标准化指标...
  - 共 108 条标准化指标

[3/6] 相关性分析...
  - 发现 12 对强相关指标
  - 发现 5 条滞后相关性

[4/6] 异常检测...
  - 阈值规则: 8 个异常事件
  - 序列规则: 3 个序列异常
  - 因果规则: 2 个因果链事件
  - 共生成 6 个异常组

[5/6] 生成异常故事链...
  - 已生成 5 条叙事

[6/6] 保存结果...
  - 结果已保存到数据库

============================================================
分析完成！
  异常组总数: 6
  - 高严重度: 2
  - 中严重度: 3
  - 低严重度: 1
```

---

### 2. query - 查询异常组

从数据库查询异常组，支持多种筛选条件。

```bash
python -m src.cli query [选项]
```

**选项：**

| 选项 | 类型 | 说明 |
|------|------|------|
| `--dept` | string | 按科室名称筛选 |
| `--severity` | string | 按严重度筛选 (高/中/低) |
| `--start-date` | string | 按开始日期筛选 (YYYY-MM-DD) |
| `--end-date` | string | 按结束日期筛选 (YYYY-MM-DD) |
| `--limit` | int | 返回结果数量，默认 20 |

**示例：**

```bash
# 查询内科异常组
python -m src.cli query --dept 内科

# 查询高严重度异常组
python -m src.cli query --severity 高

# 查询2024年1月期间的异常组
python -m src.cli query --start-date 2024-01-01 --end-date 2024-01-31

# 组合条件查询
python -m src.cli query --dept 内科 --severity 高 --limit 10
```

**输出示例：**

```
============================================================
异常组查询
============================================================

找到 3 个异常组:

【1】GRP_001
    科室: 内科
    时间: 2024-01-01 ~ 2024-01-31
    严重度: 高 (评分: 85.5)
    类型: threshold_sequence
    描述: 门诊均次费用超标且药占比异常升高
    可能原因: 药品价格调整、处方习惯改变
    涉及事件: 3 个
      - 门诊均次费用: 156.8 (偏离 23.50%)
      - 门诊药占比: 58.3% (偏离 18.60%)
      - 出院患者均次费用: 8920.5 (偏离 12.30%)
```

---

### 3. export - 导出报告

将异常组数据导出为 CSV 或 JSON 格式。

```bash
python -m src.cli export --format [csv|json] --output <path>
```

**选项：**

| 选项 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `--format` | string | csv | 导出格式 (csv/json) |
| `--output` | string | results.csv | 输出文件路径 |

**示例：**

```bash
# 导出为CSV
python -m src.cli export --format csv --output anomaly_report.csv

# 导出为JSON
python -m src.cli export --format json --output anomaly_report.json
```

**CSV输出格式：**

```csv
group_id,severity_level,severity_score,dept_name,time_window_start,description,indicator_name,actual_value,deviation_ratio
GRP_001,高,85.5,内科,2024-01-01,门诊均次费用超标...,门诊均次费用,156.8,0.235
```

---

### 4. visualize - 终端可视化

在终端中以彩色方式展示异常关联图。

```bash
python -m src.cli visualize
```

**输出示例：**

```
============================================================
质控指标异常关联可视化
============================================================

[严重度等级]
  ■ 高 (≥70)
  ■ 中 (40-69)
  ■ 低 (<40)

[异常组列表 (Top 10)]
------------------------------------------------------------

1. GRP_001
   科室: 内科 | 时间: 2024-01-01
   严重度: 高 (评分: 85.5)
   描述: 门诊均次费用超标且药占比异常升高
```

---

## 环境变量

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `LLM_API_KEY` | - | LLM API 密钥 (可选，无密钥时使用规则回退) |
| `DB_PATH` | `data/quality_ledger.db` | SQLite 数据库路径 |
| `CORRELATION_THRESHOLD` | 0.7 | 相关系数门槛 |

**配置示例 (.env)：**

```bash
LLM_API_KEY=your-api-key-here
DB_PATH=data/quality_ledger.db
CORRELATION_THRESHOLD=0.7
```

---

## 完整工作流

```bash
# 1. 生成模拟数据
python data/generate_mock_data.py

# 2. 执行全量分析
python -m src.cli analyze --correlation-threshold 0.7

# 3. 查询异常组
python -m src.cli query --severity 高

# 4. 可视化输出
python -m src.cli visualize

# 5. 导出报告
python -m src.cli export --format csv --output results.csv
```

---

## 故障排除

### 常见问题

**Q: 提示 `No module named 'src'`**

A: 确保从项目根目录运行，且 `src/` 目录存在。可尝试：
```bash
cd quality-indicator-detective-ledger
python -m src.cli analyze
```

**Q: 数据库错误**

A: 删除 `data/quality_ledger.db` 后重新运行 analyze 命令初始化。

**Q: LLM API 调用失败**

A: 系统会自动回退到规则生成，不影响核心功能。设置 `LLM_API_KEY` 环境变量以启用 LLM 叙事生成。