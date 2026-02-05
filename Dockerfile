FROM python:3.11-slim

WORKDIR /app

# 设置环境变量
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制程序
COPY baidu_uploader.py .
COPY web_app.py .

# 创建数据目录
RUN mkdir -p /data /app/bypy_config

# 设置 bypy 配置目录
ENV BYPY_CONFIG_DIR=/app/bypy_config

# 暴露 Web 端口
EXPOSE 5000

# 入口点
ENTRYPOINT ["python", "baidu_uploader.py"]
CMD ["--help"]
