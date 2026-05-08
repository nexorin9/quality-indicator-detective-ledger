"""
Flask API 应用入口
"""
import os
import sys
from flask import Flask

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.api.routes import api_bp
from src.api.middleware import setup_middleware


def create_app():
    """创建Flask应用"""
    app = Flask(__name__)

    # 配置
    app.config["DB_PATH"] = os.environ.get(
        "DB_PATH",
        os.path.join(os.path.dirname(__file__), "..", "..", "data", "quality_ledger.db")
    )
    app.config["CORRELATION_THRESHOLD"] = float(os.environ.get("CORRELATION_THRESHOLD", "0.7"))
    app.config["MAX_LAG_DAYS"] = int(os.environ.get("MAX_LAG_DAYS", "60"))

    # 设置中间件
    setup_middleware(app)

    # 注册蓝图
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.route("/health")
    def health():
        return {"status": "ok", "service": "quality-indicator-detective-ledger"}

    return app


if __name__ == "__main__":
    app = create_app()
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)