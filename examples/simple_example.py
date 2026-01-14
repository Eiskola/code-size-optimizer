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

    # 初始化优化器（使用配置文件中的clang路径）
    optimizer = CodeSizeOptimizer(
        config_path="config/optimizer_config.yaml"
    )

    # 获取编译器信息
    print("\n编译器信息:")
    info = optimizer.get_compiler_info()
    print(f"  Clang路径: {info['clang_path']}")

    # 创建测试程序（包含可优化的内容）
    test_source = "/tmp/test_optimization.c"
    test_content = """
    #include <stdio.h>

    // 未使用的函数（应该被删除）
    void unused_function() {
        printf("This is never called\\n");
    }

    // 重复的函数（应该被合并）
    int add_v1(int a, int b) {
        return a + b;
    }

    int add_v2(int a, int b) {
        return a + b;
    }

    // 包含死代码的函数
    int calculate_sum(int n) {
        int sum = 0;
        for (int i = 1; i <= n; i++) {
            sum += i;
        }
        
        // 死代码：永远不会执行
        if (0) {
            sum += 1000;
            printf("Dead code\\n");
        }
        
        int unused_var = 999;  // 未使用的变量
        
        return sum;
    }

    // 可以常量传播的函数
    int calculate_factorial(int n) {
        if (n <= 1) return 1;
        return n * calculate_factorial(n - 1);
    }

    // 包含常量计算
    int const_calculation() {
        const int A = 10;
        const int B = 20;
        const int C = 30;
        return A + B + C;
    }

    void print_results(int n) {
        int sum = calculate_sum(n);
        int fact = calculate_factorial(n);
        int const_val = const_calculation();
        printf("Sum: %d, Factorial: %d, Const: %d\\n", sum, fact, const_val);
    }

    int main() {
        int n = 10;
        print_results(n);
        
        // 使用其中一个add函数
        int result = add_v1(5, 10);
        printf("Add result: %d\\n", result);
        
        return 0;
    }
    """

    with open(test_source, 'w') as f:
        f.write(test_content)

    print(f"\n测试程序: {test_source}")
    print("\n程序特点（包含可优化的内容）：")
    print("  - 未使用的函数（unused_function）")
    print("  - 重复的函数（add_v1 和 add_v2）")
    print("  - 死代码（if (0) 块）")
    print("  - 未使用的变量（unused_var）")
    print("  - 常量计算（可以常量传播）")
    print("\n实验设计：")
    print("  基准编译：clang -Oz → baseline")
    print("  优化编译：clang -O0 → opt [passes] → clang -Oz → optimized")
    print("  目标：验证自定义Pass能否超越纯-Oz优化")

    # 提取程序特征
    print("\n1. 提取程序特征...")
    features = optimizer.extract_features(test_source)
    print(f"   函数数量: {features.syntax.function_count}")
    print(f"   代码行数: {features.syntax.code_lines}")
    print(f"   总指令数: {features.semantic.total_instructions}")
    print(f"   循环数量: {features.syntax.loop_count}")

    # 比较不同策略
    print("\n2. 比较优化策略...")
    strategy_results = optimizer.compare_strategies(test_source)

    print("\n   策略比较结果（基于 .text 段）：")
    print("   " + "-"*70)
    print(f"   {'策略':<15} {'基准.text':<12} {'优化后.text':<12} {'减小%':<10}")
    print("   " + "-"*70)

    for strategy, result in strategy_results.items():
        opt = result.optimized_result
        print(f"   {strategy:<15} {opt.original_text_size:>10}B {opt.optimized_text_size:>10}B "
              f"{opt.size_reduction_percent:>8.2f}%")

    # 使用标准策略优化
    print("\n3. 使用标准策略优化...")
    print("   (前端-O0 + 中端自定义Pass + 后端-Oz)")
    pipeline = optimizer.create_pipeline("standard")
    result = optimizer.optimize(test_source, pass_pipeline=pipeline)

    print(f"\n   优化结果:")
    print(f"   体积指标（基于 .text 段）：")
    print(f"   基准 .text 大小:           {result.optimized_result.original_text_size:,} bytes")
    print(f"   优化后 .text 大小:         {result.optimized_result.optimized_text_size:,} bytes")
    print(f"   .text段减小:               {result.optimized_result.text_section_reduction:,} bytes ({result.optimized_result.size_reduction_percent:.2f}%)")
    print(f"   性能变化:                  {result.optimized_result.execution_time_change_percent:+.2f}%")
    print(f"   约束满足:                  {'是' if result.optimized_result.passed_constraints else '否'}")
    
    # 辅助信息：文件大小
    print(f"\n   文件体积指标（辅助信息）：")
    print(f"   原始文件大小:              {result.optimized_result.original_size:,} bytes")
    print(f"   优化后文件大小:            {result.optimized_result.optimized_size:,} bytes")
    
    if result.optimized_result.size_reduction_percent > 0:
        print(f"\n   ✅ 成功！自定义Pass实现了 {result.optimized_result.size_reduction_percent:.2f}% 的额外优化")
        print(f"      证明：-O0(前端) + 自定义Pass(中端) + -Oz(后端) > 纯-Oz")
    else:
        print(f"\n   ⚠️  体积减小为 {result.optimized_result.size_reduction_percent:.2f}%")
        print("      可能需要更复杂的程序才能看到显著效果")

    # 清理
    os.remove(test_source)

    print("\n" + "="*70)
    print("示例完成！")
    print("="*70)
    print("\n说明：")
    print("  本示例验证了正确的实验思路：")
    print("  - 基准：纯 -Oz 优化")
    print("  - 优化：-O0(前端) + 自定义Pass(中端) + -Oz(后端)")
    print("  - 目标：证明精心设计的Pass组合可以超越标准-Oz")
    print("\n  对于更复杂的程序（如SPEC2006），优化效果会更显著！")
    print("="*70)


if __name__ == "__main__":
    main()
