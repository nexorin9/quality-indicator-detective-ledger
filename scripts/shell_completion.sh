#!/bin/bash
# CLI自动补全脚本 - bash/zsh 自动补全支持
# 使用方法: source scripts/shell_completion.sh

# 检测shell类型
if [[ -n "$ZSH_VERSION" ]]; then
    SHELL_TYPE="zsh"
elif [[ -n "$BASH_VERSION" ]]; then
    SHELL_TYPE="bash"
else
    SHELL_TYPE="unknown"
fi

# CLI命令列表
COMMANDS="analyze query export history help"
# analyze子命令选项
ANALYZE_OPTIONS="--data --dept --time-range --output --format --verbose --help"
# query子命令选项
QUERY_OPTIONS="--dept --time-range --severity --format --output --help"
# export子命令选项
EXPORT_OPTIONS="--format --output --include-narratives --help"
# history子命令选项
HISTORY_OPTIONS="--limit --start-date --end-date --dept --help"

# 获取可用的科室列表
get_departments() {
    echo "内科 外科 儿科 妇产科 急诊科 ICU 手术室 药房 检验科 影像科"
}

# 获取可用的异常等级
get_severity_levels() {
    echo "高 中 低"
}

# 获取可用的输出格式
get_formats() {
    echo "csv json pdf console"
}

# bash补全函数
_bash_complete() {
    local cur prev opts
    COMPREPLY=()
    cur="${COMP_WORDS[COMP_CWORD]}"
    prev="${COMP_WORDS[COMP_CWORD-1]}"

    # 主命令补全
    if [[ $COMP_CWORD -eq 1 ]]; then
        COMPREPLY=$(compgen -W "${COMMANDS}" -- "$cur")
        return 0
    fi

    # 子命令选项补全
    case "${COMP_WORDS[1]}" in
        analyze)
            if [[ "$prev" == "--"* ]]; then
                COMPREPLY=$(compgen -W "${ANALYZE_OPTIONS}" -- "$cur")
            elif [[ "$prev" == "--data" || "$prev" == "-d" ]]; then
                COMPREPLY=$(compgen -d -- "$cur")
            fi
            ;;
        query)
            if [[ "$prev" == "--"* ]]; then
                COMPREPLY=$(compgen -W "${QUERY_OPTIONS}" -- "$cur")
            elif [[ "$prev" == "--dept" || "$prev" == "-d" ]]; then
                COMPREPLY=$(compgen -W "$(get_departments)" -- "$cur")
            elif [[ "$prev" == "--severity" || "$prev" == "-s" ]]; then
                COMPREPLY=$(compgen -W "$(get_severity_levels)" -- "$cur")
            elif [[ "$prev" == "--format" || "$prev" == "-f" ]]; then
                COMPREPLY=$(compgen -W "$(get_formats)" -- "$cur")
            fi
            ;;
        export)
            if [[ "$prev" == "--"* ]]; then
                COMPREPLY=$(compgen -W "${EXPORT_OPTIONS}" -- "$cur")
            elif [[ "$prev" == "--format" || "$prev" == "-f" ]]; then
                COMPREPLY=$(compgen -W "$(get_formats)" -- "$cur")
            fi
            ;;
        history)
            if [[ "$prev" == "--"* ]]; then
                COMPREPLY=$(compgen -W "${HISTORY_OPTIONS}" -- "$cur")
            elif [[ "$prev" == "--dept" || "$prev" == "-d" ]]; then
                COMPREPLY=$(compgen -W "$(get_departments)" -- "$cur")
            fi
            ;;
    esac

    return 0
}

# zsh补全函数
_zsh_complete() {
    local -a commands opts

    commands=(
        'analyze:运行全量指标关联分析'
        'query:查询异常台账'
        'export:导出分析报告'
        'history:查询历史分析记录'
        'help:显示帮助信息'
    )

    opts_analyze=(
        '--data[数据目录路径]:--dept[科室筛选]:--time-range[时间范围]:--output[输出文件]:--format[输出格式]:--verbose[详细输出]:--help[显示帮助]'
    )

    opts_query=(
        '--dept[科室筛选]:--time-range[时间范围]:--severity[异常等级]:--format[输出格式]:--output[输出文件]:--help[显示帮助]'
    )

    opts_export=(
        '--format[输出格式]:--output[输出文件]:--include-narratives[包含叙事]:--help[显示帮助]'
    )

    opts_history=(
        '--limit[记录数量]:--start-date[开始日期]:--end-date[结束日期]:--dept[科室筛选]:--help[显示帮助]'
    )

    _describe 'command' commands
    _describe 'analyze options' opts_analyze
    _describe 'query options' opts_query
    _describe 'export options' opts_export
    _describe 'history options' opts_history
}

# 注册补全函数
if [[ "$SHELL_TYPE" == "bash" ]]; then
    complete -F _bash_complete python
    complete -F _bash_complete python3
    complete -F _bash_complete -o filenames src/cli.py
elif [[ "$SHELL_TYPE" == "zsh" ]]; then
    compdef _zsh_complete src/cli.py
fi

# 导出便捷函数
ql-analyze() {
    python -m src.cli analyze "$@"
}

ql-query() {
    python -m src.cli query "$@"
}

ql-export() {
    python -m src.cli export "$@"
}

ql-history() {
    python -m src.cli history "$@"
}

ql-help() {
    python -m src.cli help "$@"
}

echo "质量指标侦探台账 CLI 补全已启用 (Shell: $SHELL_TYPE)"
echo "可用快捷命令: ql-analyze, ql-query, ql-export, ql-history, ql-help"
echo "或者直接使用: python -m src.cli <command>"