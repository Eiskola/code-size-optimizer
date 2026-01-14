#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
验证正确的优化思路：
基准：-Oz
优化：-O0 (前端) → 自定义Pass (中端) → -Oz (后端)
"""

import os
import sys
import tempfile

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.main import CodeSizeOptimizer

# 创建测试程序（包含可优化的内容）
test_content = """
#include <stdio.h>

// 未使用的函数
void unused_func() {
    printf("Never called\\n");
}

// 重复的函数
int add1(int a, int b) { return a + b; }
int add2(int a, int b) { return a + b; }

// 包含死代码
int func_with_dead_code(int x) {
    int result = x * 2;
    
    if (0) {  // 死代码
        result += 1000;
    }
    
    int unused = 999;  // 未使用变量
    
    return result;
}

// 可以常量传播
int const_calc() {
    const int A = 10;
    const int B = 20;
    return A + B + 30;
}

int main() {
    int result = add1(5, 10);
    result += func_with_dead_code(3);
    result += const_calc();
    printf("Result: %d\\n", result);
    return 0;
}
"""

with tempfile.NamedTemporaryFile(mode='w', suffix='.c', delete=False) as f:
    f.write(test_content)
    test_file = f.name

try:
    print("\n实验设计：")
    print("  基准编译：clang -Oz → baseline")
    print("  优化编译：clang -O0 → opt [passes] → clang -Oz → optimized")
    print("\n关键点：")
    print("  ✓ 前端使用 -O0 保留完整未优化的 IR")
    print("  ✓ 中端自定义 Pass 有充分的优化空间")
    print("  ✓ 后端使用 -Oz 保证代码生成质量")
    print("="*70)
    
    optimizer = CodeSizeOptimizer()
    
    print(f"\n测试文件: {test_file}")
    print("\n执行优化...")
    
    # 测试不同策略
    strategies = ["minimal", "standard", "aggressive"]
    
    print("\n" + "="*70)
    print("优化结果对比")
    print("="*70)
    print(f"{'策略':<15} {'基准大小':<12} {'优化后':<12} {'减小':<10} {'减小%':<10}")
    print("-"*70)
    
    for strategy in strategies:
        pipeline = optimizer.create_pipeline(strategy)
        result = optimizer.optimize(test_file, pass_pipeline=pipeline, run_benchmark=False)
        
        opt = result.optimized_result
        print(f"{strategy:<15} {opt.original_size:>10}B {opt.optimized_size:>10}B "
              f"{opt.size_reduction:>8}B {opt.size_reduction_percent:>8.2f}%")
    
    print("="*70)
    
    # 详细分析最佳结果
    pipeline = optimizer.create_pipeline("aggressive")
    result = optimizer.optimize(test_file, pass_pipeline=pipeline, run_benchmark=False)
    opt = result.optimized_result
    
    print("\n详细分析（aggressive 策略）：")
    print("-"*70)
    
    # 主要体积指标：.text 段
    print("体积指标（基于 .text 段）：")
    print(f"  基准 .text 大小:        {opt.original_text_size:,} bytes")
    print(f"  优化后 .text 大小:      {opt.optimized_text_size:,} bytes")
    print(f"  .text段减小:            {opt.text_section_reduction:,} bytes ({opt.size_reduction_percent:.2f}%)")
    
    # 辅助信息：文件大小
    print(f"\n文件体积指标（辅助信息）：")
    print(f"  原始文件大小:           {opt.original_size:,} bytes")
    print(f"  优化后文件大小:         {opt.optimized_size:,} bytes")
    
    print(f"\n性能信息:")
    print(f"  执行时间变化:           {opt.execution_time_change_percent:+.2f}%")
    
    print(f"\n综合评估:")
    print(f"  体积减小(.text):        {opt.size_reduction_percent:.2f}%")
    
    if opt.size_reduction_percent > 0:
        print("\n✅ 成功！自定义 Pass Pipeline 实现了额外的体积优化")
        print(f"   证明：-O0 (前端) + 自定义Pass (中端) + -Oz (后端)")
        print(f"        比纯 -Oz 更优 {opt.size_reduction_percent:.2f}%")
    elif opt.size_reduction_percent < 0:
        print("\n⚠️  优化后体积反而增大")
        print("   可能原因：自定义 Pass 组合不如 -Oz 的内置优化")
    else:
        print("\n⚠️  体积减小为 0")
        print("   可能原因：")
        print("   1. 测试程序仍然太简单")
        print("   2. 自定义 Pass 效果与 -Oz 相当")
        print("   3. 需要更复杂的真实程序验证")
    
    print("="*70)
    
finally:
    if os.path.exists(test_file):
        os.remove(test_file)
