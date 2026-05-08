"""
API 中间件模块
日志记录、CORS、错误处理中间件
"""
import time
import logging
from flask import request, g
from functools import wraps


def setup_middleware(app):
    """设置中间件"""

    # 请求日志中间件
    @app.before_request
    def before_request():
        g.start_time = time.time()

    @app.after_request
    def after_request(response):
        if hasattr(g, "start_time"):
            elapsed = time.time() - g.start_time
            logging.info(
                f"{request.method} {request.path} - {response.status_code} - {elapsed:.3f}s"
            )
        return response

    # 错误处理
    @app.errorhandler(404)
    def not_found(error):
        return {"success": False, "error": "Resource not found"}, 404

    @app.errorhandler(500)
    def internal_error(error):
        return {"success": False, "error": "Internal server error"}, 500

    # CORS 中间件
    @app.after_request
    def add_cors_headers(response):
        response.headers["Access-Control-Allow-Origin"] = "*"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, DELETE, OPTIONS"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        return response


def logging_middleware(f):
    """日志装饰器"""
    @wraps(f)
    def decorated(*args, **kwargs):
        start = time.time()
        result = f(*args, **kwargs)
        elapsed = time.time() - start
        logging.info(f"{f.__name__} executed in {elapsed:.3f}s")
        return result
    return decorated


def error_handler(f):
    """错误处理装饰器"""
    @wraps(f)
    def decorated(*args, **kwargs):
        try:
            return f(*args, **kwargs)
        except Exception as e:
            logging.error(f"Error in {f.__name__}: {str(e)}")
            return {"success": False, "error": str(e)}, 500
    return decorated