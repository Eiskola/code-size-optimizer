# -*- coding: utf-8 -*-
"""
动态 Pass 搜索示例
Dynamic Pass Search Example

演示如何使用人工智能算法自动从所有可用 Pass 中搜索最优组合。
"""

import os
import sys
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src import CodeSizeOptimizer
from src.optimizer_search import optimize_with_dynamic_search


def main():
    """
    主函数 - 演示动态 Pass 搜索流程
    """
    print("="*70)
    print("AI驱动代码体积优化器 - 动态 Pass 搜索示例")
    print("="*70)

    optimizer = CodeSizeOptimizer(
        config_path="config/optimizer_config.yaml"
    )

    test_source = "/tmp/test_dynamic_search.c"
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

    try:
        result, search_result = optimize_with_dynamic_search(
            optimizer,
            test_source,
            n_iterations=500,
            algorithm="bayesian"
        )

        opt = result.optimized_result
        print("\n" + "="*70)
        print("优化结果")
        print("="*70)

        print("\n体积指标（基于 .text 段）：")
        print(f"  基准 .text 大小:        {opt.original_text_size:,} bytes")
        print(f"  优化后 .text 大小:      {opt.optimized_text_size:,} bytes")
        print(f"  .text段减小:            {opt.text_section_reduction:,} bytes ({opt.size_reduction_percent:.2f}%)")

        print(f"\n文件体积指标（辅助信息）：")
        print(f"  原始文件大小:           {opt.original_size:,} bytes")
        print(f"  优化后文件大小:         {opt.optimized_size:,} bytes")

        print(f"\n搜索结果：")
        print(f"  最佳配置:")
        frontend_level = search_result.best_config.get("frontend_level", "N/A")
        backend_level = search_result.best_config.get("backend_level", "N/A")
        print(f"    前端优化层级:          {frontend_level}")
        print(f"    后端优化层级:          {backend_level}")
        print(f"  最佳 Pass 组合:")
        best_passes = search_result.best_config.get("passes", [])
        for i, p in enumerate(best_passes):
            print(f"    {i+1}. {p}")
        print(f"  .text段减小百分比:      {search_result.best_value:.4f}%")
        print(f"  总迭代次数:             {search_result.total_iterations}")
        print(f"  搜索耗时:               {search_result.total_time:.2f}秒")
        print(f"  收敛:                   {'是' if search_result.converged else '否'}")

        if search_result.search_history:
            values = [h.get("value", 0) for h in search_result.search_history]
            print(f"\n搜索历史统计:")
            print(f"  样本数:   {len(values)}")
            print(f"  平均值:   {sum(values)/len(values):.4f}%")
            print(f"  最大值:   {max(values):.4f}%")
            print(f"  最小值:   {min(values):.4f}%")

        if opt.size_reduction_percent > 0:
            print("\n✅ 动态搜索成功找到有效的 Pass 组合！")
            print(f"   从 {len(optimizer.searcher.available_passes)} 个可用 Pass 中搜索出最优组合")
        else:
            print("\n⚠️  优化效果不明显，可能需要：")
            print("   1. 增加迭代次数")
            print("   2. 使用更复杂的测试程序")
            print("   3. 调整搜索参数")

    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()

    finally:
        if os.path.exists(test_source):
            os.remove(test_source)

    print("\n" + "="*70)
    print("动态 Pass 搜索示例完成！")
    print("="*70)


if __name__ == "__main__":
    main()
