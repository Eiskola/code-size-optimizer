# -*- coding: utf-8 -*-
"""
批量优化示例
Batch Optimization Example

演示如何批量处理多个程序进行代码体积优化。
"""

import os
import sys
import json
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src import CodeSizeOptimizer


def main():
    """
    主函数 - 演示批量优化流程
    """
    print("="*70)
    print("AI驱动代码体积优化器 - 批量优化示例")
    print("="*70)

    # 初始化优化器
    optimizer = CodeSizeOptimizer(
        config_path="config/optimizer_config.yaml",
        clang_path="clang"
    )

    # 创建测试程序列表
    test_programs = [
        {
            "name": "array_operations",
            "source": "/tmp/batch_array.c",
            "content": """
            #include <stdio.h>

            void fill_array(int *arr, int n, int value) {
                for (int i = 0; i < n; i++) {
                    arr[i] = value;
                }
            }

            int sum_array(int *arr, int n) {
                int sum = 0;
                for (int i = 0; i < n; i++) {
                    sum += arr[i];
                }
                return sum;
            }

            double average_array(int *arr, int n) {
                if (n == 0) return 0.0;
                return (double)sum_array(arr, n) / n;
            }

            int main() {
                int arr[100];
                fill_array(arr, 100, 5);
                printf("Sum: %d\\n", sum_array(arr, 100));
                printf("Average: %.2f\\n", average_array(arr, 100));
                return 0;
            }
            """
        },
        {
            "name": "string_processing",
            "source": "/tmp/batch_string.c",
            "content": """
            #include <stdio.h>
            #include <string.h>

            int count_char(const char *str, char c) {
                int count = 0;
                for (int i = 0; str[i]; i++) {
                    if (str[i] == c) count++;
                }
                return count;
            }

            void reverse_string(char *str) {
                int len = strlen(str);
                for (int i = 0; i < len / 2; i++) {
                    char temp = str[i];
                    str[i] = str[len - i - 1];
                    str[len - i - 1] = temp;
                }
            }

            int main() {
                char str[] = "Hello World";
                printf("Original: %s\\n", str);
                printf("Count 'l': %d\\n", count_char(str, 'l'));
                reverse_string(str);
                printf("Reversed: %s\\n", str);
                return 0;
            }
            """
        },
        {
            "name": "math_operations",
            "source": "/tmp/batch_math.c",
            "content": """
            #include <stdio.h>

            int factorial(int n) {
                if (n <= 1) return 1;
                return n * factorial(n - 1);
            }

            int fibonacci(int n) {
                if (n <= 1) return n;
                return fibonacci(n - 1) + fibonacci(n - 2);
            }

            int power(int base, int exp) {
                int result = 1;
                for (int i = 0; i < exp; i++) {
                    result *= base;
                }
                return result;
            }

            int main() {
                printf("Factorial(5): %d\\n", factorial(5));
                printf("Fibonacci(10): %d\\n", fibonacci(10));
                printf("Power(2, 10): %d\\n", power(2, 10));
                return 0;
            }
            """
        }
    ]

    # 创建测试源文件
    print("\n1. 创建测试程序...")
    for prog in test_programs:
        with open(prog["source"], 'w') as f:
            f.write(prog["content"])
        print(f"   创建: {prog['name']}")

    # 批量优化
    print("\n2. 执行批量优化...")
    source_files = [prog["source"] for prog in test_programs]

    results = optimizer.optimize_batch(
        source_files,
        pipeline_strategy="standard",
        parallel=False
    )

    # 显示结果
    print("\n3. 优化结果:")
    print("="*70)

    all_results = []
    for result in results:
        print(f"\n程序: {result.program_name}")
        print(f"  体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
        print(f"  性能变化: {result.optimized_result.execution_time_change_percent:+.2f}%")
        print(f"  效率得分: {result.optimized_result.efficiency_score:.2f}")

        all_results.append(result.to_dict())

    # 汇总统计
    print("\n" + "="*70)
    print("4. 汇总统计:")
    print("-"*70)

    analysis = optimizer.evaluator.analyze_trends(
        [r.optimized_result for r in results]
    )

    print(f"  处理程序数: {len(results)}")
    print(f"  平均体积减小: {analysis['volume_reduction']['mean']:.2f}%")
    print(f"  平均性能变化: {analysis['performance_change']['mean']:+.2f}%")
    print(f"  平均效率得分: {analysis['efficiency_score']['mean']:.2f}")
    print(f"  约束满足率: {analysis['constraint_pass_rate']*100:.1f}%")

    # 保存结果
    print("\n5. 保存结果...")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = f"/tmp/batch_results_{timestamp}.json"

    optimizer.export_results(results, result_file, "json")
    print(f"   结果已保存: {result_file}")

    # 清理
    print("\n6. 清理临时文件...")
    for prog in test_programs:
        if os.path.exists(prog["source"]):
            os.remove(prog["source"])
    print("   清理完成")

    print("\n" + "="*70)
    print("批量优化示例完成！")
    print("="*70)


if __name__ == "__main__":
    main()
