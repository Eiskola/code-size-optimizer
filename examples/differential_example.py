# -*- coding: utf-8 -*-
"""
差异化分类 + 类别遗传算法搜索 完整示例

本示例演示如何使用差异分类和类别遗传算法搜索来优化多文件C项目。

核心流程：
1. 项目分析：自动发现并分类源文件
2. 智能分类：使用多策略对文件进行分类
3. 类别搜索：为每个类别使用GA搜索最优配置
4. 差异化构建：使用差异化配置构建项目
5. 结果分析：对比基准和优化的效果
"""

import os
import sys
import json
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.differential_optimizer import DifferentialGAOptimizer
from src.intelligent_classifier import ClassificationStrategy


def create_demo_project(project_dir: str):
    """创建演示项目"""
    print("=" * 70)
    print("创建演示项目")
    print("=" * 70)
    
    src_dir = os.path.join(project_dir, "src")
    os.makedirs(src_dir, exist_ok=True)
    
    # 创建不同类型的源文件
    
    # 1. 极小文件 (tiny)
    with open(os.path.join(src_dir, "constants.c"), 'w') as f:
        f.write('''/* constants.c - 常量定义文件 (tiny) */

#define PI 3.14159
#define MAX_BUFFER 1024
#define ERROR_CODE -1

int get_error_code(void) {
    return ERROR_CODE;
}

double get_pi(void) {
    return PI;
}

int unused_function(void) {
    return 12345;
}

int add_ints(int a, int b) {
    return a + b;
}
''')

    # 2. 小文件 (small)
    with open(os.path.join(src_dir, "utils.c"), 'w') as f:
        f.write('''/* utils.c - 工具函数文件 (small) */

#include <stdio.h>
#include <string.h>

void print_header(const char* title) {
    printf("=== %s ===\\n", title);
}

int compare_ints(int a, int b) {
    if (a > b) return 1;
    if (a < b) return -1;
    return 0;
}

size_t string_length(const char* str) {
    size_t len = 0;
    while (str[len] != '\\0') {
        len++;
    }
    return len;
}

void reverse_string(char* str) {
    int len = string_length(str);
    int i, j;
    char temp;
    
    for (i = 0, j = len - 1; i < j; i++, j--) {
        temp = str[i];
        str[i] = str[j];
        str[j] = temp;
    }
}

int unused_utility(void) {
    char buffer[100];
    strcpy(buffer, "unused");
    return strlen(buffer);
}
''')

    # 3. 中等文件 (medium)
    with open(os.path.join(src_dir, "processor.c"), 'w') as f:
        f.write('''/* processor.c - 数据处理文件 (medium) */

#include <stdio.h>
#include <stdlib.h>

typedef struct {
    int id;
    char name[50];
    double value;
} DataItem;

int process_items(DataItem* items, int count) {
    int processed = 0;
    
    for (int i = 0; i < count; i++) {
        if (items[i].value > 0) {
            items[i].value *= 1.1;
            processed++;
        }
    }
    
    return processed;
}

double calculate_average(DataItem* items, int count) {
    if (count <= 0) return 0;
    
    double sum = 0;
    for (int i = 0; i < count; i++) {
        sum += items[i].value;
    }
    
    return sum / count;
}

int find_max(DataItem* items, int count) {
    if (count <= 0) return -1;
    
    int max_idx = 0;
    double max_val = items[0].value;
    
    for (int i = 1; i < count; i++) {
        if (items[i].value > max_val) {
            max_val = items[i].value;
            max_idx = i;
        }
    }
    
    return items[max_idx].id;
}

void unused_processor_func(void) {
    DataItem temp[10];
    for (int i = 0; i < 10; i++) {
        temp[i].id = i;
        temp[i].value = i * 1.5;
    }
    process_items(temp, 10);
}
''')

    # 4. 大文件 (large)
    with open(os.path.join(src_dir, "manager.c"), 'w') as f:
        f.write('''/* manager.c - 复杂管理逻辑文件 (large) */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_ITEMS 100
#define MAX_NAME 64

typedef struct {
    int id;
    char name[MAX_NAME];
    int priority;
    double score;
} ManagerItem;

typedef struct {
    ManagerItem items[MAX_ITEMS];
    int count;
    double threshold;
} Manager;

void init_manager(Manager* m) {
    m->count = 0;
    m->threshold = 0.5;
}

int add_item(Manager* m, int id, const char* name, int priority, double score) {
    if (m->count >= MAX_ITEMS) return 0;
    
    ManagerItem* item = &m->items[m->count];
    item->id = id;
    strncpy(item->name, name, MAX_NAME - 1);
    item->name[MAX_NAME - 1] = '\\0';
    item->priority = priority;
    item->score = score;
    
    m->count++;
    return 1;
}

double calculate_priority_score(ManagerItem* item) {
    double base = item->score * 0.6;
    double priority_bonus = item->priority * 0.1;
    return base + priority_bonus;
}

int process_manager(Manager* m) {
    int processed = 0;
    
    for (int i = 0; i < m->count; i++) {
        double score = calculate_priority_score(&m->items[i]);
        if (score > m->threshold) {
            m->items[i].score *= 0.95;
            processed++;
        }
    }
    
    return processed;
}

void sort_by_priority(Manager* m) {
    for (int i = 0; i < m->count - 1; i++) {
        for (int j = i + 1; j < m->count; j++) {
            if (m->items[i].priority < m->items[j].priority) {
                ManagerItem temp = m->items[i];
                m->items[i] = m->items[j];
                m->items[j] = temp;
            }
        }
    }
}

int find_high_priority_items(Manager* m, int min_priority) {
    int count = 0;
    
    for (int i = 0; i < m->count; i++) {
        if (m->items[i].priority >= min_priority) {
            count++;
        }
    }
    
    return count;
}

double get_average_score(Manager* m) {
    if (m->count == 0) return 0;
    
    double sum = 0;
    for (int i = 0; i < m->count; i++) {
        sum += m->items[i].score;
    }
    
    return sum / m->count;
}

void reset_manager(Manager* m) {
    for (int i = 0; i < m->count; i++) {
        m->items[i].score = 0;
        m->items[i].priority = 0;
    }
}

int unused_manager_func(Manager* m) {
    add_item(m, 999, "unused", 0, 0.0);
    return m->count;
}
''')

    # 5. 计算密集型文件 (computational)
    with open(os.path.join(src_dir, "calculator.c"), 'w') as f:
        f.write('''/* calculator.c - 数值计算文件 (computational) */

#include <stdio.h>
#include <math.h>

double factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

double fibonacci(int n) {
    if (n <= 1) return n;
    return fibonacci(n - 1) + fibonacci(n - 2);
}

int fibonacci_iterative(int n) {
    if (n <= 1) return n;
    
    int a = 0, b = 1;
    for (int i = 2; i <= n; i++) {
        int temp = a + b;
        a = b;
        b = temp;
    }
    return b;
}

double calculate_series(int n) {
    double sum = 0;
    for (int i = 1; i <= n; i++) {
        sum += 1.0 / i;
    }
    return sum;
}

double power_sum(double base, int n) {
    double sum = 0;
    for (int i = 0; i < n; i++) {
        sum += pow(base, i);
    }
    return sum;
}

int count_primes(int limit) {
    int count = 0;
    
    for (int num = 2; num <= limit; num++) {
        int is_prime = 1;
        for (int i = 2; i * i <= num; i++) {
            if (num % i == 0) {
                is_prime = 0;
                break;
            }
        }
        if (is_prime) count++;
    }
    
    return count;
}

double matrix_trace(double* matrix, int size) {
    double trace = 0;
    for (int i = 0; i < size; i++) {
        trace += matrix[i * size + i];
    }
    return trace;
}

int unused_calc_func(void) {
    double result = factorial(10);
    result += fibonacci(20);
    result += calculate_series(100);
    return (int)result;
}
''')

    # 6. 主文件 (main)
    with open(os.path.join(src_dir, "main.c"), 'w') as f:
        f.write('''/* main.c - 主程序入口 */

#include <stdio.h>
#include <stdlib.h>

extern int add_ints(int a, int b);
extern int compare_ints(int a, int b);
extern void print_header(const char* title);
extern size_t string_length(const char* str);
extern int process_items(void* items, int count);
extern double calculate_average(void* items, int count);
extern void init_manager(void* m);
extern int add_item(void* m, int id, const char* name, int priority, double score);
extern double factorial(int n);
extern double fibonacci(int n);
extern int fibonacci_iterative(int n);
extern double calculate_series(int n);

int main(int argc, char* argv[]) {
    (void)argc;
    (void)argv;
    
    print_header("Code Size Optimization Demo");
    
    /* 数学计算测试 */
    printf("\\n=== Mathematical Calculations ===\\n");
    printf("2 + 3 = %d\\n", add_ints(2, 3));
    printf("compare(5, 3) = %d\\n", compare_ints(5, 3));
    printf("factorial(8) = %.0f\\n", factorial(8));
    printf("fibonacci(15) = %.0f\\n", fibonacci(15));
    printf("fibonacci_iterative(15) = %d\\n", fibonacci_iterative(15));
    printf("harmonic_series(10) = %.4f\\n", calculate_series(10));
    
    /* 字符串测试 */
    printf("\\n=== String Operations ===\\n");
    const char* test_str = "Hello";
    printf("length('%s') = %zu\\n", test_str, string_length(test_str));
    
    printf("\\n=== Demo Complete ===\\n");
    
    return 0;
}
''')

    # 创建Makefile
    with open(os.path.join(project_dir, "Makefile"), 'w') as f:
        f.write('''# Makefile for Demo Project

CC = clang
CFLAGS = -Wall -Wextra -O2
TARGET = demo_app
OBJS = src/constants.o src/utils.o src/processor.o src/manager.o src/calculator.o src/main.o

.PHONY: all clean

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CC) $(CFLAGS) -o $@ $^ -lm

src/%.o: src/%.c
	@mkdir -p src
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -f $(OBJS) $(TARGET)
''')

    print(f"演示项目已创建: {project_dir}")
    print("源文件:")
    for f in Path(src_dir).glob("*.c"):
        print(f"  - {f.name}")


def run_optimization_demo():
    """运行优化演示"""
    print("\n" + "=" * 70)
    print("差异化分类 + 类别遗传算法搜索 完整示例")
    print("=" * 70)
    
    # 创建演示项目
    project_dir = "/tmp/differential_demo_project"
    create_demo_project(project_dir)
    
    # 创建优化器
    optimizer = DifferentialGAOptimizer(
        project_root=project_dir,
        clang_path="/usr/local/llvm-15/bin/clang",
        project_name="demo_project",
        classification_strategy=ClassificationStrategy.HYBRID
    )
    
    # 执行完整优化流程
    result = optimizer.optimize(
        output_dir=project_dir,
        n_iterations_per_category=15,  # 演示用，减少迭代次数
        build_baseline=True
    )
    
    # 打印结果
    print("\n" + "=" * 70)
    print("优化结果汇总")
    print("=" * 70)
    print(f"项目名称: {result.project_name}")
    print(f"源文件数量: {sum(result.category_summary.values())}")
    print(f"基准 .text: {result.original_text_size} bytes")
    print(f"优化 .text: {result.optimized_text_size} bytes")
    print(f".text减小: {result.text_reduction_bytes} bytes ({result.text_reduction_percent:.2f}%)")
    print(f"总大小: {result.optimized_size} bytes (基准: {result.original_size} bytes)")
    print(f"构建时间: {result.build_time:.2f}s")
    print(f"\n基准版本配置:")
    print(f"  优化级别: -Oz (LLVM预设优化，包含完整的前端、中端和后端Pass流水线)")
    print(f"  LTO: 禁用")
    
    print("\\n分类汇总:")
    for category, count in sorted(result.category_summary.items()):
        print(f"  {category}: {count} 个文件")
    
    print("\\n各类别最优配置:")
    for category, cat_config in result.category_configs.items():
        cfg = cat_config.config
        print(f"  [{category}]")
        print(f"    前端优化: {cfg['frontend_level']}")
        print(f"    Pass流水线: {cfg['pass_pipeline']}")
        print(f"    后端优化: {cfg['backend_level']}")
        print(f"    置信度: {cat_config.confidence:.2f}")
    
    # 导出配置
    config_path = os.path.join(project_dir, "optimization_config.json")
    optimizer.export_config(config_path)
    print(f"\\n配置已导出: {config_path}")
    
    # 导出结果
    result_path = os.path.join(project_dir, "optimization_result.json")
    with open(result_path, 'w') as f:
        json.dump(result.to_dict(), f, indent=2)
    print(f"结果已导出: {result_path}")
    
    return result


def demonstrate_individual_steps():
    """演示各个步骤（分步执行，便于理解）"""
    print("\\n" + "=" * 70)
    print("分步演示")
    print("=" * 70)
    
    project_dir = "/tmp/differential_demo_project"
    
    # 创建优化器
    optimizer = DifferentialGAOptimizer(
        project_root=project_dir,
        clang_path="/usr/local/llvm-15/bin/clang",
        project_name="demo_project"
    )
    
    # 步骤1: 发现源文件
    print("\\n步骤1: 发现源文件")
    source_files = optimizer.discover_source_files()
    print(f"发现 {len(source_files)} 个源文件:")
    for f in source_files:
        print(f"  - {os.path.basename(f)}")
    
    # 步骤2: 分类
    print("\\n步骤2: 智能分类")
    category_files = optimizer.classify_files(source_files)
    print("分类结果:")
    for category, profiles in sorted(category_files.items()):
        print(f"  {category}:")
        for p in profiles:
            print(f"    - {p.name} (置信度: {p.category_confidence:.2f})")
    
    # 步骤3: 为每个类别搜索最优配置
    print("\\n步骤3: 类别遗传算法搜索")
    category_configs = optimizer.search_all_categories(
        n_iterations_per_category=10
    )
    print("各类别最优配置:")
    for category, config in category_configs.items():
        print(f"  {category}:")
        print(f"    前端: {config.config['frontend_level']}")
        print(f"    Pass: {config.config['pass_pipeline']}")
        print(f"    后端: {config.config['backend_level']}")
    
    # 步骤4: 构建
    print("\\n步骤4: 构建项目")
    optimized_path = os.path.join(project_dir, "step_by_step.out")
    size, build_time = optimizer.build_with_differential_configs(optimized_path)
    print(f"优化版本大小: {size} bytes, 构建时间: {build_time:.2f}s")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="差异化分类 + 类别遗传算法搜索示例",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--demo",
        action="store_true",
        help="运行完整演示（创建项目并优化）"
    )
    parser.add_argument(
        "--steps",
        action="store_true",
        help="分步演示（展示每个步骤）"
    )
    parser.add_argument(
        "--project",
        type=str,
        help="指定项目目录进行优化"
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=20,
        help="每个类别的搜索迭代次数（默认20）"
    )
    
    args = parser.parse_args()
    
    if args.demo:
        run_optimization_demo()
    elif args.steps:
        demonstrate_individual_steps()
    elif args.project:
        # 优化指定项目
        optimizer = DifferentialGAOptimizer(
            project_root=args.project,
            clang_path="/usr/local/llvm-15/bin/clang",
            project_name=os.path.basename(args.project)
        )
        
        result = optimizer.optimize(
            output_dir=args.project,
            n_iterations_per_category=args.iterations
        )
        
        print(f"优化完成！")
        print(f"基准大小: {result.original_size} bytes")
        print(f"优化大小: {result.optimized_size} bytes")
        print(f"体积减小: {result.reduction_percent:.2f}%")
    else:
        print("使用说明:")
        print("  --demo       运行完整演示")
        print("  --steps      分步演示")
        print("  --project    指定项目目录")
        print("  --iterations 设置迭代次数")
        print("\\n示例:")
        print("  python examples/differential_example.py --demo")
        print("  python examples/differential_example.py --project /path/to/project --iterations 30")


if __name__ == "__main__":
    main()
