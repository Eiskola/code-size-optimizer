#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
使用复杂测试程序验证优化器
"""

import os
import sys
import tempfile

import os
import sys

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src import CodeSizeOptimizer

# 创建一个更复杂的测试程序
complex_test_content = """
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

// 未使用的函数（应该被删除）
void unused_function_1() {
    printf("This is never called\\n");
}

void unused_function_2() {
    int x = 100;
    x = x * 2;
}

// 重复的函数（应该被合并）
int add_numbers_v1(int a, int b) {
    return a + b;
}

int add_numbers_v2(int a, int b) {
    return a + b;
}

// 可以内联的小函数
inline int square(int x) {
    return x * x;
}

// 包含死代码的函数
int function_with_dead_code(int n) {
    int result = 0;
    
    if (n > 0) {
        result = n * 2;
    }
    
    // 死代码：永远不会执行
    if (0) {
        result = result + 1000;
        printf("Dead code\\n");
    }
    
    // 更多死代码
    int unused_var = 999;
    int another_unused = 888;
    
    return result;
}

// 可以优化的循环
int sum_with_redundant_loop(int n) {
    int sum = 0;
    
    // 第一个循环
    for (int i = 0; i < n; i++) {
        sum += i;
    }
    
    // 冗余的第二个循环（可以合并）
    int temp = 0;
    for (int j = 0; j < n; j++) {
        temp += j;
    }
    
    return sum + temp;
}

// 包含常量的函数（可以常量传播）
int calculate_with_constants() {
    const int A = 10;
    const int B = 20;
    const int C = 30;
    
    int result = A + B + C;
    result = result * 2;
    result = result / 3;
    
    return result;
}

// 全局变量（可以优化）
int global_counter = 0;
int global_unused = 999;

void increment_counter() {
    global_counter++;
}

// 包含多个分支的函数
int complex_branching(int x) {
    if (x < 0) {
        return -1;
    } else if (x == 0) {
        return 0;
    } else if (x < 10) {
        return 1;
    } else if (x < 100) {
        return 2;
    } else {
        return 3;
    }
}

// 字符串处理函数
void string_operations() {
    char buffer[100];
    strcpy(buffer, "Hello");
    strcat(buffer, " World");
    printf("%s\\n", buffer);
}

// 递归函数
int fibonacci(int n) {
    if (n <= 1) return n;
    return fibonacci(n-1) + fibonacci(n-2);
}

// 主函数
int main() {
    int result = 0;
    
    // 使用一些函数
    result += add_numbers_v1(5, 10);
    result += square(4);
    result += function_with_dead_code(10);
    result += sum_with_redundant_loop(5);
    result += calculate_with_constants();
    
    increment_counter();
    
    result += complex_branching(50);
    
    string_operations();
    
    result += fibonacci(10);
    
    printf("Final result: %d\\n", result);
    printf("Counter: %d\\n", global_counter);
    
    return 0;
}
"""

with tempfile.NamedTemporaryFile(mode='w', suffix='.c', delete=False) as f:
    f.write(complex_test_content)
    test_file = f.name

try:
    print("="*70)
    print("使用复杂测试程序验证优化器")
    print("="*70)
    
    optimizer = CodeSizeOptimizer()
    
    print(f"\n测试文件: {test_file}")
    print("\n程序特点：")
    print("  - 包含未使用的函数（应被删除）")
    print("  - 包含重复的函数（应被合并）")
    print("  - 包含死代码（应被消除）")
    print("  - 包含冗余循环（应被优化）")
    print("  - 包含常量计算（应被传播）")
    print("  - 包含未使用的全局变量（应被删除）")
    
    print("\n" + "="*70)
    print("比较不同优化策略...")
    print("="*70)
    
    strategy_results = optimizer.compare_strategies(test_file)
    
    print("\n策略比较结果:")
    print("-"*70)
    print(f"{'策略':<15} {'原始大小':<12} {'优化后':<12} {'减小':<10} {'效率得分':<10}")
    print("-"*70)
    
    for strategy, result in strategy_results.items():
        opt = result.optimized_result
        print(f"{strategy:<15} {opt.original_size:>10}B {opt.optimized_size:>10}B "
              f"{opt.size_reduction_percent:>8.2f}% {opt.efficiency_score:>9.2f}")
    
    print("\n" + "="*70)
    print("结论:")
    print("="*70)
    
    best_result = max(strategy_results.values(), 
                     key=lambda x: x.optimized_result.size_reduction_percent)
    
    if best_result.optimized_result.size_reduction_percent > 0:
        print(f"✅ 成功！最佳策略实现了 {best_result.optimized_result.size_reduction_percent:.2f}% 的体积减小")
        print(f"   原始大小: {best_result.optimized_result.original_size:,} bytes")
        print(f"   优化后: {best_result.optimized_result.optimized_size:,} bytes")
        print(f"   减小: {best_result.optimized_result.size_reduction:,} bytes")
    else:
        print("⚠️  即使使用复杂程序，体积减小仍为 0")
        print("   可能原因：")
        print("   1. -Oz 优化已经非常彻底")
        print("   2. 额外的 Pass 与 -Oz 重复")
        print("   3. 需要使用更大规模的程序（如 SPEC2006）")
    
    print("="*70)
    
finally:
    if os.path.exists(test_file):
        os.remove(test_file)
