# -*- coding: utf-8 -*-
"""
Docker配置文件
Docker Configuration File

提供项目的Docker镜像构建配置，支持在容器环境中运行优化器。
"""

# 使用Python官方镜像
FROM python:3.10-slim

# 设置维护者信息
LABEL maintainer="example@example.com"
LABEL description="AI驱动的代码体积优化器"

# 设置工作目录
WORKDIR /app

# 设置环境变量
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    wget \
    gnupg \
    lsb-release \
    ca-certificates \
    build-essential \
    clang-15 \
    llvm-15 \
    && rm -rf /var/lib/apt/lists/*

# 配置LLVM
ENV LLVM_DIR=/usr/lib/llvm-15
ENV PATH=${LLVM_DIR}/bin:${PATH}

# 安装Python依赖
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install -r requirements.txt

# 复制项目文件
COPY . .

# 创建工作目录
RUN mkdir -p /app/workdir /app/results

# 设置默认命令
CMD ["python", "-m", "src.main", "--help"]

# 健康检查
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import sys; sys.path.insert(0, '/app'); from src import CodeSizeOptimizer; print('OK')" || exit 1
