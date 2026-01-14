#!/bin/bash
# -*- coding: utf-8 -*-
"""
策略比较脚本
Strategy Comparison Script

比较不同优化策略的效果并生成报告。
"""

set -e

echo "========================================"
echo "AI驱动代码体积优化器 - 策略比较"
echo "========================================"

# 检查参数
if [ -z "$1" ]; then
    echo "用法: $0 <源文件> [策略1] [策略2] ..."
    echo "默认策略: minimal standard aggressive balanced"
    exit 1
fi

SOURCE_FILE="$1"
shift

# 默认策略
STRATEGIES="${@:-minimal standard aggressive balanced}"

echo ""
echo "源文件: $SOURCE_FILE"
echo "比较策略: $STRATEGIES"

# 运行比较
echo ""
echo "开始比较..."

python -c "
import sys
sys.path.insert(0, 'src')
from src import CodeSizeOptimizer

optimizer = CodeSizeOptimizer()
results = optimizer.compare_strategies('$SOURCE_FILE', '$STRATEGIES'.split())

print('')
print('='*70)
print('策略比较结果')
print('='*70)
print(f\"{'策略':<15} {'体积减小':<12} {'性能变化':<12} {'效率得分':<12}\")
print('-'*70)

for strategy, result in results.items():
    opt = result.optimized_result
    print(f\"{strategy:<15} {opt.size_reduction_percent:>8.2f}% {opt.execution_time_change_percent:>+9.2f}% {opt.efficiency_score:>10.2f}\")

print('='*70)
"

echo ""
echo "比较完成！"
