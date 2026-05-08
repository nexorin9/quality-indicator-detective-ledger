# 质控指标关联异常侦探台账
# Dockerfile - 容器化部署配置

FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY requirements.txt .

# 安装Python依赖
RUN pip install --no-cache-dir -r requirements.txt

# 复制项目文件
COPY . .

# 创建数据目录
RUN mkdir -p /app/data

# 设置环境变量
ENV PYTHONUNBUFFERED=1
ENV DB_PATH=/app/data/quality_ledger.db
ENV CORRELATION_THRESHOLD=0.7
ENV MAX_LAG_DAYS=60
ENV PORT=5000

# 暴露端口
EXPOSE 5000

# 默认命令 - 启动Flask API
CMD ["python", "-m", "src.api.app"]

# 备用命令 - 运行CLI分析
# CMD ["python", "-m", "src.cli", "analyze"]