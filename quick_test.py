#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""快速测试体积优化"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))

from src import CodeSizeOptimizer

# 测试程序
test_content = """
#include <stdio.h>

int sum(int n) {
    int result = 0;
    for (int i = 1; i <= n; i++) {
        result += i;
    }
    return result;
}

int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    printf("Sum: %d\\n", sum(100));
    printf("Factorial: %d\\n", factorial(10));
    return 0;
}
"""

with tempfile.NamedTemporaryFile(mode='w', suffix='.c', delete=False) as f:
    f.write(test_content)
    test_file = f.name

try:
    print("="*70)
    print("快速测试：体积优化修复验证")
    print("="*70)
    
    optimizer = CodeSizeOptimizer()
    
    print(f"\n测试文件: {test_file}")
    print("\n执行优化（使用 standard 策略）...")
    
    pipeline = optimizer.create_pipeline("standard")
    result = optimizer.optimize(test_file, pass_pipeline=pipeline, run_benchmark=False)
    
    print("\n" + "="*70)
    print("优化结果:")
    print("="*70)
    print(f"基准大小 (-O2):     {result.optimized_result.original_size:,} bytes")
    print(f"优化后大小 (-Oz+Pass): {result.optimized_result.optimized_size:,} bytes")
    print(f"体积减小:           {result.optimized_result.size_reduction:,} bytes")
    print(f"体积减小百分比:     {result.optimized_result.size_reduction_percent:.2f}%")
    print(f"效率得分:           {result.optimized_result.efficiency_score:.2f}")
    
    if result.optimized_result.size_reduction_percent > 0:
        print("\n✅ 成功！体积优化正常工作")
    else:
        print("\n⚠️  警告：体积减小仍为0，可能需要更复杂的测试程序")
    
    print("="*70)
    
finally:
    if os.path.exists(test_file):
        os.remove(test_file)
