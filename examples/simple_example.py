# -*- coding: utf-8 -*-
"""
简单示例程序
Simple Example Program

演示如何使用AI驱动代码体积优化器。
"""

import os
import sys

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src import CodeSizeOptimizer


def main():
    """
    主函数 - 演示基本使用流程
    """
    print("="*70)
    print("AI驱动代码体积优化器 - 简单示例")
    print("="*70)

    # 初始化优化器
    optimizer = CodeSizeOptimizer(
        config_path="config/optimizer_config.yaml",
        clang_path="clang"
    )

    # 获取编译器信息
    print("\n编译器信息:")
    info = optimizer.get_compiler_info()
    print(f"  Clang路径: {info['clang_path']}")

    # 创建测试程序
    test_source = "/tmp/test_optimization.c"
    test_content = """
    #include <stdio.h>

    int calculate_sum(int n) {
        int sum = 0;
        for (int i = 1; i <= n; i++) {
            sum += i;
        }
        return sum;
    }

    int calculate_factorial(int n) {
        if (n <= 1) return 1;
        return n * calculate_factorial(n - 1);
    }

    void print_results(int n) {
        int sum = calculate_sum(n);
        int fact = calculate_factorial(n);
        printf("Sum: %d, Factorial: %d\\n", sum, fact);
    }

    int main() {
        int n = 10;
        print_results(n);
        return 0;
    }
    """

    with open(test_source, 'w') as f:
        f.write(test_content)

    print(f"\n测试程序: {test_source}")

    # 提取程序特征
    print("\n1. 提取程序特征...")
    features = optimizer.extract_features(test_source)
    print(f"   函数数量: {features.syntax.function_count}")
    print(f"   代码行数: {features.syntax.code_lines}")
    print(f"   总指令数: {features.semantic.total_instructions}")

    # 比较不同策略
    print("\n2. 比较优化策略...")
    strategy_results = optimizer.compare_strategies(test_source)

    print("\n   策略比较结果:")
    print("   " + "-"*60)
    print(f"   {'策略':<15} {'体积减小':<12} {'性能变化':<12} {'效率得分':<12}")
    print("   " + "-"*60)

    for strategy, result in strategy_results.items():
        opt = result.optimized_result
        print(f"   {strategy:<15} {opt.size_reduction_percent:>8.2f}% "
              f"{opt.execution_time_change_percent:>+9.2f}% "
              f"{opt.efficiency_score:>10.2f}")

    # 使用标准策略优化
    print("\n3. 使用标准策略优化...")
    pipeline = optimizer.create_pipeline("standard")
    result = optimizer.optimize(test_source, pass_pipeline=pipeline)

    print(f"\n   优化结果:")
    print(f"   体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
    print(f"   性能变化: {result.optimized_result.execution_time_change_percent:+.2f}%")
    print(f"   效率得分: {result.optimized_result.efficiency_score:.2f}")
    print(f"   约束满足: {'是' if result.optimized_result.passed_constraints else '否'}")

    # 清理
    os.remove(test_source)

    print("\n" + "="*70)
    print("示例完成！")
    print("="*70)


if __name__ == "__main__":
    main()
