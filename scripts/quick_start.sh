#!/bin/bash
# 快速启动脚本 - 一键运行完整分析流程
# 使用方法: bash scripts/quick_start.sh [选项]
#
# 选项:
#   --skip-data-gen    跳过数据生成步骤
#   --skip-analysis    跳过分析步骤
#   --export-format    导出格式 (csv, json, pdf) 默认: csv
#   --help             显示帮助信息

set -e  # 遇到错误立即退出

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
RESET='\033[0m'

# 配置
EXPORT_FORMAT="csv"
SKIP_DATA_GEN=false
SKIP_ANALYSIS=false
SKIP_EXPORT=false

# 解析命令行参数
while [[ $# -gt 0 ]]; do
    case $1 in
        --skip-data-gen)
            SKIP_DATA_GEN=true
            shift
            ;;
        --skip-analysis)
            SKIP_ANALYSIS=true
            shift
            ;;
        --export-format)
            EXPORT_FORMAT="$2"
            shift 2
            ;;
        --help)
            echo "用法: bash scripts/quick_start.sh [选项]"
            echo ""
            echo "选项:"
            echo "  --skip-data-gen     跳过数据生成步骤"
            echo "  --skip-analysis     跳过分析步骤"
            echo "  --export-format     导出格式 (csv, json, pdf) 默认: csv"
            echo "  --help              显示帮助信息"
            exit 0
            ;;
        *)
            echo "未知选项: $1"
            echo "使用 --help 查看帮助"
            exit 1
            ;;
    esac
done

# 获取脚本所在目录
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo -e "${BOLD}${BLUE}============================================${RESET}"
echo -e "${BOLD}${BLUE}  质控指标关联异常侦探台账 - 快速启动${RESET}"
echo -e "${BOLD}${BLUE}============================================${RESET}"
echo ""

# 步骤 1: 生成模拟数据
if [ "$SKIP_DATA_GEN" = false ]; then
    echo -e "${CYAN}[1/3]${RESET} 生成模拟数据..."
    echo "--------------------------------------------"

    if [ ! -f "data/generate_mock_data.py" ]; then
        echo -e "${RED}错误: 找不到 data/generate_mock_data.py${RESET}"
        exit 1
    fi

    python data/generate_mock_data.py

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ 模拟数据生成完成${RESET}"
    else
        echo -e "${RED}✗ 模拟数据生成失败${RESET}"
        exit 1
    fi
    echo ""
else
    echo -e "${YELLOW}[SKIPPED]${RESET} 数据生成步骤已跳过"
    echo ""
fi

# 步骤 2: 运行分析
if [ "$SKIP_ANALYSIS" = false ]; then
    echo -e "${CYAN}[2/3]${RESET} 运行全量分析..."
    echo "--------------------------------------------"

    python -m src.cli analyze --correlation-threshold 0.7 --max-lag-days 60

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ 分析完成${RESET}"
    else
        echo -e "${RED}✗ 分析失败${RESET}"
        exit 1
    fi
    echo ""
else
    echo -e "${YELLOW}[SKIPPED]${RESET} 分析步骤已跳过"
    echo ""
fi

# 步骤 3: 导出报告
if [ "$SKIP_EXPORT" = false ]; then
    echo -e "${CYAN}[3/3]${RESET} 导出报告..."
    echo "--------------------------------------------"

    OUTPUT_FILE="results_$(date +%Y%m%d_%H%M%S).$EXPORT_FORMAT"

    python -m src.cli export --format "$EXPORT_FORMAT" --output "$OUTPUT_FILE"

    if [ $? -eq 0 ]; then
        echo -e "${GREEN}✓ 报告已导出到: $OUTPUT_FILE${RESET}"
    else
        echo -e "${RED}✗ 报告导出失败${RESET}"
        exit 1
    fi
    echo ""
else
    echo -e "${YELLOW}[SKIPPED]${RESET} 导出步骤已跳过"
    echo ""
fi

# 完成
echo -e "${BOLD}${GREEN}============================================${RESET}"
echo -e "${BOLD}${GREEN}  快速启动完成！${RESET}"
echo -e "${GREEN}============================================${RESET}"
echo ""
echo "后续操作:"
echo "  查看异常组:   python -m src.cli query"
echo "  可视化输出:   python -m src.cli visualize"
echo "  历史记录:     python -m src.cli history --list"
echo ""