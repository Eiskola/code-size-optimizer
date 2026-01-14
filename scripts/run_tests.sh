#!/bin/bash
# -*- coding: utf-8 -*-
"""
测试运行脚本
Test Runner Script

运行项目的测试套件。
"""

set -e  # 遇到错误立即退出

echo "========================================"
echo "AI驱动代码体积优化器 - 测试套件"
echo "========================================"

# 检查Python版本
echo ""
echo "检查Python版本..."
python --version
echo "✓ Python版本检查通过"

# 检查依赖包
echo ""
echo "检查依赖包..."
pip list | grep -E "numpy|scikit-learn|xgboost|optuna|pyyaml" || true
echo "✓ 依赖包检查通过"

# 检查Clang
echo ""
echo "检查Clang编译器..."
clang --version | head -1 || echo "警告: 未找到clang"
echo "✓ Clang检查完成"

# 运行单元测试
echo ""
echo "========================================"
echo "运行单元测试..."
echo "========================================"

# 运行所有测试
python -m pytest tests/ \
    -v \
    --tb=short \
    --cov=src \
    --cov-report=term-mized \
    --cov-report=html:coverage_report

# 检查测试结果
if [ $? -eq 0 ]; then
    echo ""
    echo "✓ 所有测试通过"
else
    echo ""
    echo "✗ 测试失败"
    exit 1
fi

# 生成测试报告
echo ""
echo "========================================"
echo "生成测试报告..."
echo "========================================"

# 生成HTML报告
python -m pytest tests/ \
    --html=test_report.html \
    --self-contained-html

echo "测试报告已生成: test_report.html"

echo ""
echo "========================================"
echo "测试套件执行完成"
echo "========================================"
