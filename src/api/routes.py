"""
API 路由模块
基于Flask的简单API接口
"""
import os
import sys
from flask import Blueprint, request, jsonify, current_app

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from src.pipelines.analysis_pipeline import AnalysisPipeline
from src.db import get_connection

api_bp = Blueprint("api", __name__)


@api_bp.route("/analyze", methods=["POST"])
def analyze():
    """
    执行全量分析

    Request JSON (optional):
        {
            "correlation_threshold": 0.7,
            "max_lag_days": 60,
            "data_dir": "data/sample/"
        }

    Returns:
        JSON: 分析结果摘要
    """
    try:
        # 获取配置
        correlation_threshold = request.json.get(
            "correlation_threshold",
            current_app.config.get("CORRELATION_THRESHOLD", 0.7)
        )
        max_lag_days = request.json.get(
            "max_lag_days",
            current_app.config.get("MAX_LAG_DAYS", 60)
        )
        data_dir = request.json.get("data_dir", None)

        # 获取数据库路径
        db_path = current_app.config.get("DB_PATH")

        # 创建并运行分析流程
        pipeline = AnalysisPipeline(
            db_path=db_path,
            data_dir=data_dir,
            correlation_threshold=correlation_threshold,
            use_llm=False
        )

        results = pipeline.run(data_dir=data_dir)

        return jsonify({
            "success": True,
            "data": results
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/query", methods=["GET"])
def query():
    """
    查询异常组

    Query Parameters:
        dept: 科室名称（可选）
        severity: 严重度等级 高/中/低（可选）
        start_date: 开始日期 YYYY-MM-DD（可选）
        end_date: 结束日期 YYYY-MM-DD（可选）
        limit: 返回结果数量（默认20）

    Returns:
        JSON: 异常组列表
    """
    try:
        db_path = current_app.config.get("DB_PATH")
        conn = get_connection(db_path)
        cursor = conn.cursor()

        # 构建查询条件
        where_clauses = []
        params = []

        dept = request.args.get("dept")
        severity = request.args.get("severity")
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")
        limit = request.args.get("limit", 20, type=int)

        if dept:
            where_clauses.append("dept_name = ?")
            params.append(dept)

        if severity:
            where_clauses.append("severity_level = ?")
            params.append(severity)

        if start_date:
            where_clauses.append("time_window_start >= ?")
            params.append(start_date)

        if end_date:
            where_clauses.append("time_window_end <= ?")
            params.append(end_date)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        # 查询异常组
        sql = f"""
            SELECT group_id, group_type, severity_level, severity_score,
                   dept_name, time_window_start, time_window_end,
                   description, possible_causes
            FROM anomaly_groups
            WHERE {where_sql}
            ORDER BY severity_score DESC
            LIMIT ?
        """
        params.append(limit)

        cursor.execute(sql, params)
        groups = [dict(row) for row in cursor.fetchall()]

        conn.close()

        return jsonify({
            "success": True,
            "data": {
                "total": len(groups),
                "groups": groups
            }
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/export", methods=["GET"])
def export_data():
    """
    导出数据

    Query Parameters:
        format: 导出格式 csv/json（默认csv）
        dept: 科室筛选（可选）
        severity: 严重度筛选（可选）

    Returns:
        JSON或CSV文件
    """
    try:
        export_format = request.args.get("format", "csv")
        db_path = current_app.config.get("DB_PATH")

        conn = get_connection(db_path)
        cursor = conn.cursor()

        # 构建查询条件
        where_clauses = []
        params = []

        dept = request.args.get("dept")
        severity = request.args.get("severity")

        if dept:
            where_clauses.append("dept_name = ?")
            params.append(dept)

        if severity:
            where_clauses.append("severity_level = ?")
            params.append(severity)

        where_sql = " AND ".join(where_clauses) if where_clauses else "1=1"

        # 查询数据
        cursor.execute(f"""
            SELECT ag.group_id, ag.severity_level, ag.severity_score,
                   ag.dept_name, ag.time_window_start, ag.description,
                   ae.indicator_name, ae.actual_value, ae.deviation_ratio
            FROM anomaly_groups ag
            LEFT JOIN anomaly_events ae ON ag.group_id = ae.group_id
            WHERE {where_sql}
            ORDER BY ag.severity_score DESC
        """, params)

        rows = [dict(row) for row in cursor.fetchall()]
        conn.close()

        if export_format == "json":
            return jsonify({
                "success": True,
                "data": {
                    "anomaly_groups": rows,
                    "export_format": "json"
                }
            }), 200
        else:
            # CSV格式
            import csv
            import io

            output = io.StringIO()
            if rows:
                writer = csv.DictWriter(output, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)

            response = current_app.make_response(output.getvalue())
            response.headers["Content-Type"] = "text/csv; charset=utf-8-sig"
            response.headers["Content-Disposition"] = "attachment; filename=anomaly_groups.csv"
            return response

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/stats", methods=["GET"])
def stats():
    """
    获取统计信息

    Returns:
        JSON: 异常组统计信息
    """
    try:
        db_path = current_app.config.get("DB_PATH")
        conn = get_connection(db_path)
        cursor = conn.cursor()

        # 按科室统计
        cursor.execute("""
            SELECT dept_name, COUNT(*) as count,
                   AVG(severity_score) as avg_score,
                   MAX(severity_level) as max_level
            FROM anomaly_groups
            GROUP BY dept_name
            ORDER BY count DESC
        """)
        by_dept = [dict(row) for row in cursor.fetchall()]

        # 按时间统计
        cursor.execute("""
            SELECT DATE(time_window_start) as date, COUNT(*) as count
            FROM anomaly_groups
            GROUP BY DATE(time_window_start)
            ORDER BY date DESC
            LIMIT 30
        """)
        by_time = [dict(row) for row in cursor.fetchall()]

        # 按严重度统计
        cursor.execute("""
            SELECT severity_level, COUNT(*) as count
            FROM anomaly_groups
            GROUP BY severity_level
        """)
        by_severity = [dict(row) for row in cursor.fetchall()]

        conn.close()

        return jsonify({
            "success": True,
            "data": {
                "by_dept": by_dept,
                "by_time": by_time,
                "by_severity": by_severity
            }
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@api_bp.route("/groups/<group_id>", methods=["GET"])
def get_group_detail(group_id):
    """
    获取异常组详情

    Args:
        group_id: 异常组ID

    Returns:
        JSON: 异常组详情和关联事件
    """
    try:
        db_path = current_app.config.get("DB_PATH")
        conn = get_connection(db_path)
        cursor = conn.cursor()

        # 查询异常组
        cursor.execute("""
            SELECT * FROM anomaly_groups WHERE group_id = ?
        """, (group_id,))
        group = cursor.fetchone()

        if not group:
            conn.close()
            return jsonify({
                "success": False,
                "error": "Group not found"
            }), 404

        group = dict(group)

        # 查询关联事件
        cursor.execute("""
            SELECT * FROM anomaly_events WHERE group_id = ?
        """, (group_id,))
        events = [dict(row) for row in cursor.fetchall()]

        # 查询叙事
        cursor.execute("""
            SELECT * FROM narratives WHERE group_id = ?
        """, (group_id,))
        narratives = [dict(row) for row in cursor.fetchall()]

        conn.close()

        return jsonify({
            "success": True,
            "data": {
                "group": group,
                "events": events,
                "narratives": narratives
            }
        }), 200

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500