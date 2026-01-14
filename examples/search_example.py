# -*- coding: utf-8 -*-
"""
搜索优化示例
Search Optimization Example

演示如何使用搜索算法自动寻找最优的代码优化配置。
"""

import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src import CodeSizeOptimizer


def main():
    """
    主函数 - 演示搜索优化流程
    """
    print("="*70)
    print("AI驱动代码体积优化器 - 搜索优化示例")
    print("="*70)

    # 初始化优化器
    optimizer = CodeSizeOptimizer(
        config_path="config/optimizer_config.yaml",
        clang_path="clang"
    )

    # 创建测试程序
    test_source = "/tmp/test_search_optimization.c"
    test_content = """
    #include <stdio.h>
    #include <stdlib.h>

    typedef struct {
        int *data;
        int size;
        int capacity;
    } Array;

    void array_init(Array *arr, int capacity) {
        arr->data = (int *)malloc(capacity * sizeof(int));
        arr->size = 0;
        arr->capacity = capacity;
    }

    void array_push(Array *arr, int value) {
        if (arr->size >= arr->capacity) {
            arr->capacity *= 2;
            arr->data = (int *)realloc(arr->data, arr->capacity * sizeof(int));
        }
        arr->data[arr->size++] = value;
    }

    void array_free(Array *arr) {
        free(arr->data);
        arr->data = NULL;
        arr->size = 0;
        arr->capacity = 0;
    }

    int array_sum(Array *arr) {
        int sum = 0;
        for (int i = 0; i < arr->size; i++) {
            sum += arr->data[i];
        }
        return sum;
    }

    double array_average(Array *arr) {
        if (arr->size == 0) return 0.0;
        int sum = array_sum(arr);
        return (double)sum / arr->size;
    }

    int main() {
        Array arr;
        array_init(&arr, 10);

        for (int i = 0; i < 100; i++) {
            array_push(&arr, i * 2);
        }

        printf("Sum: %d\\n", array_sum(&arr));
        printf("Average: %.2f\\n", array_average(&arr));

        array_free(&arr);
        return 0;
    }
    """

    with open(test_source, 'w') as f:
        f.write(test_content)

    print(f"\n测试程序: {test_source}")

    # 使用搜索算法优化
    print("\n1. 使用贝叶斯搜索寻找最优配置...")
    print("   搜索参数:")
    print("   - 迭代次数: 50")
    print("   - 算法: 贝叶斯优化")
    print("   - 搜索空间: Pass组合、内联阈值等")

    result, search_result = optimizer.optimize_with_search(
        test_source,
        n_iterations=50,
        algorithm="bayesian"
    )

    # 显示搜索结果
    print("\n2. 搜索结果:")
    print(f"   最佳配置: {json.dumps(search_result.best_config, indent=4)}")
    print(f"   最佳值: {search_result.best_value:.4f}")
    print(f"   总迭代次数: {search_result.total_iterations}")
    print(f"   收敛: {'是' if search_result.converged else '否'}")

    # 显示优化效果
    print("\n3. 优化效果:")
    print(f"   体积减小: {result.optimized_result.size_reduction_percent:.2f}%")
    print(f"   性能变化: {result.optimized_result.execution_time_change_percent:+.2f}%")
    print(f"   效率得分: {result.optimized_result.efficiency_score:.2f}")

    # 搜索历史统计
    if search_result.search_history:
        values = [h.get("value", 0) for h in search_result.search_history]
        print(f"\n4. 搜索历史统计:")
        print(f"   样本数: {len(values)}")
        print(f"   平均值: {sum(values)/len(values):.4f}")
        print(f"   最大值: {max(values):.4f}")
        print(f"   最小值: {min(values):.4f}")

    # 清理
    os.remove(test_source)

    print("\n" + "="*70)
    print("搜索优化示例完成！")
    print("="*70)


if __name__ == "__main__":
    main()
