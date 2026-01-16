# -*- coding: utf-8 -*-
"""
多文件项目优化示例
Multi-File Project Optimization Example

演示如何将代码体积优化器集成到使用Makefile构建的多文件C项目中。
遵循"最小侵入"原则，不修改源代码和原有Makefile。
"""

import os
import sys
import subprocess
import shutil
from typing import List, Dict, Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.makefile_integrator import (
    MultiFileOptimizer,
    MakefileAnalyzer,
    BuildSystemIntegrator,
    OptimizationConfig,
    IntegrationMode,
    create_project_integrator
)


class DemoProject:
    """演示项目"""
    
    def __init__(self, project_dir: str):
        self.project_dir = project_dir
        self.sources_dir = os.path.join(project_dir, 'src')
        self.build_dir = os.path.join(project_dir, 'build')
    
    def create(self):
        """创建演示项目结构"""
        print("="*70)
        print("创建演示项目")
        print("="*70)
        
        # 创建目录
        os.makedirs(self.sources_dir, exist_ok=True)
        os.makedirs(self.build_dir, exist_ok=True)
        
        # 创建源文件
        self._create_math_utils()
        self._create_string_utils()
        self._create_file_utils()
        self._create_main()
        
        # 创建Makefile
        self._create_makefile()
        
        # 创建头文件
        self._create_headers()
        
        print(f"\n演示项目已创建: {self.project_dir}")
        print("\n项目结构:")
        self._print_tree(self.project_dir)
    
    def _create_math_utils(self):
        """创建数学工具模块"""
        content = '''/* math_utils.c - 数学运算工具函数
 * 包含可优化内容：死代码、未使用的函数、常量传播
 */

#include "utils.h"
#include <stdio.h>

/* 未使用的函数（将被死代码消除Pass删除） */
int unused_math_function(int x) {
    return x * x + 999;  /* 999是死代码 */
}

int square(int x) {
    return x * x;
}

int cube(int x) {
    return x * x * x;
}

/* 包含死代码的函数 */
int calculate_with_dead_code(int n) {
    int result = 0;
    
    for (int i = 0; i < n; i++) {
        result += i;
    }
    
    /* 死代码：永远不会执行的分支 */
    if (0) {
        result += 1000000;
        printf("This should never be printed\\n");
    }
    
    /* 死代码：未使用的变量 */
    int unused_variable = 12345;
    (void)unused_variable;
    
    return result;
}

/* 可进行常量传播的函数 */
int constant_calculation(void) {
    const int A = 10;
    const int B = 20;
    const int C = 30;
    return (A + B) * C;  /* 编译时可计算为900 */
}

/* 重复的函数逻辑（可被合并） */
int add_ints_v1(int a, int b) {
    return a + b;
}

int add_ints_v2(int a, int b) {
    return a + b;
}

/* 斐波那契数列（递归） */
int fibonacci(int n) {
    if (n <= 1) return n;
    return fibonacci(n - 1) + fibonacci(n - 2);
}

/* 阶乘函数 */
int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}
'''
        
        with open(os.path.join(self.sources_dir, 'math_utils.c'), 'w') as f:
            f.write(content)
    
    def _create_string_utils(self):
        """创建字符串工具模块"""
        content = '''/* string_utils.c - 字符串处理工具
 * 包含可优化内容：重复代码、死代码
 */

#include "utils.h"
#include <string.h>
#include <stdio.h>

/* 未使用的字符串函数 */
char* unused_string_function(const char* str) {
    static char buffer[1000];
    strcpy(buffer, str);
    return buffer;
}

/* 计算字符串长度 */
size_t string_length(const char* str) {
    size_t len = 0;
    while (str[len] != '\\0') {
        len++;
    }
    return len;
}

/* 字符串反转 - 包含死代码 */
char* reverse_string(char* str) {
    int len = string_length(str);
    int i, j;
    char temp;
    
    for (i = 0, j = len - 1; i < j; i++, j--) {
        temp = str[i];
        str[i] = str[j];
        str[j] = temp;
    }
    
    /* 死代码：未使用的循环 */
    for (int k = 0; k < 0; k++) {
        str[k] = 'X';
    }
    
    return str;
}

/* 重复的字符串比较函数 */
int compare_strings_v1(const char* s1, const char* s2) {
    while (*s1 && *s2) {
        if (*s1 != *s2) return *s1 - *s2;
        s1++;
        s2++;
    }
    return *s1 - *s2;
}

int compare_strings_v2(const char* s1, const char* s2) {
    return strcmp(s1, s2);
}

/* 统计字符出现次数 */
int count_char(const char* str, char c) {
    int count = 0;
    for (size_t i = 0; str[i] != '\\0'; i++) {
        if (str[i] == c) count++;
    }
    return count;
}

/* 转换为大写 - 包含未使用的辅助函数 */
char to_upper_v1(char c) {
    if (c >= 'a' && c <= 'z') {
        return c - 'a' + 'A';
    }
    return c;
}

char to_upper_v2(char c) {
    return (c >= 'a' && c <= 'z') ? (c - 'a' + 'A') : c;
}

void to_upper_string(char* str) {
    for (size_t i = 0; str[i] != '\\0'; i++) {
        str[i] = to_upper_v1(str[i]);
    }
}
'''
        
        with open(os.path.join(self.sources_dir, 'string_utils.c'), 'w') as f:
            f.write(content)
    
    def _create_file_utils(self):
        """创建文件工具模块"""
        content = '''/* file_utils.c - 文件操作工具
 * 包含可优化内容：未使用的函数
 */

#include "utils.h"
#include <stdio.h>
#include <stdlib.h>

/* 未使用的文件函数 */
FILE* open_file_useless(const char* filename, const char* mode) {
    return fopen(filename, mode);
}

/* 读取文件内容到缓冲区 */
char* read_file(const char* filename, size_t* out_size) {
    FILE* f = fopen(filename, "rb");
    if (!f) return NULL;
    
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    
    char* buffer = malloc(size + 1);
    if (buffer) {
        fread(buffer, 1, size, f);
        buffer[size] = '\\0';
    }
    
    fclose(f);
    if (out_size) *out_size = size;
    return buffer;
}

/* 写入缓冲区到文件 */
int write_file(const char* filename, const char* buffer, size_t size) {
    FILE* f = fopen(filename, "wb");
    if (!f) return -1;
    
    size_t written = fwrite(buffer, 1, size, f);
    fclose(f);
    
    return (written == size) ? 0 : -1;
}

/* 获取文件大小 */
long get_file_size(const char* filename) {
    FILE* f = fopen(filename, "rb");
    if (!f) return -1;
    
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fclose(f);
    
    return size;
}

/* 复制文件 */
int copy_file(const char* src, const char* dst) {
    size_t size;
    char* data = read_file(src, &size);
    if (!data) return -1;
    
    int result = write_file(dst, data, size);
    free(data);
    
    return result;
}
'''
        
        with open(os.path.join(self.sources_dir, 'file_utils.c'), 'w') as f:
            f.write(content)
    
    def _create_main(self):
        """创建主程序"""
        content = '''/* main.c - 主程序入口
 * 演示多文件项目的优化效果
 */

#include "utils.h"
#include <stdio.h>

/* 主函数 */
int main(int argc, char* argv[]) {
    (void)argc;
    (void)argv;
    
    /* 数学运算测试 */
    printf("=== 数学运算测试 ===\\n");
    printf("Square(5): %d\\n", square(5));
    printf("Cube(3): %d\\n", cube(3));
    printf("Fibonacci(10): %d\\n", fibonacci(10));
    printf("Factorial(6): %d\\n", factorial(6));
    printf("Constant calc: %d\\n", constant_calculation());
    printf("Calculate(100): %d\\n", calculate_with_dead_code(100));
    
    /* 字符串操作测试 */
    printf("\\n=== 字符串操作测试 ===\\n");
    char str1[] = "Hello World";
    printf("Original: %s\\n", str1);
    reverse_string(str1);
    printf("Reversed: %s\\n", str1);
    
    char str2[] = "OpenAI";
    to_upper_string(str2);
    printf("Upper: %s\\n", str2);
    printf("Char count 'o': %d\\n", count_char(str2, 'O'));
    
    /* 结果 */
    printf("\\n=== 测试完成 ===\\n");
    printf("程序运行成功！\\n");
    
    return 0;
}
'''
        
        with open(os.path.join(self.sources_dir, 'main.c'), 'w') as f:
            f.write(content)
    
    def _create_headers(self):
        """创建头文件"""
        content = '''/* utils.h - 通用工具函数头文件 */

#ifndef UTILS_H
#define UTILS_H

#include <stddef.h>

/* 数学函数 */
int square(int x);
int cube(int x);
int calculate_with_dead_code(int n);
int constant_calculation(void);
int add_ints_v1(int a, int b);
int add_ints_v2(int a, int b);
int fibonacci(int n);
int factorial(int n);

/* 字符串函数 */
char* unused_string_function(const char* str);
size_t string_length(const char* str);
char* reverse_string(char* str);
int compare_strings_v1(const char* s1, const char* s2);
int compare_strings_v2(const char* s1, const char* s2);
int count_char(const char* str, char c);
char to_upper_v1(char c);
char to_upper_v2(char c);
void to_upper_string(char* str);

/* 文件函数 */
FILE* open_file_useless(const char* filename, const char* mode);
char* read_file(const char* filename, size_t* out_size);
int write_file(const char* filename, const char* buffer, size_t size);
long get_file_size(const char* filename);
int copy_file(const char* src, const char* dst);

#endif /* UTILS_H */
'''
        
        with open(os.path.join(self.sources_dir, 'utils.h'), 'w') as f:
            f.write(content)
    
    def _create_makefile(self):
        """创建Makefile"""
        content = '''# Makefile - 多文件演示项目
# 用于演示代码体积优化集成

CC = gcc
CFLAGS = -Wall -Wextra -O2
TARGET = demo_app
OBJS = build/main.o build/math_utils.o build/string_utils.o build/file_utils.o

.PHONY: all clean run

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CC) $(CFLAGS) -o $@ $^

build/%.o: src/%.c
	@mkdir -p build
	$(CC) $(CFLAGS) -c $< -o $@

clean:
	rm -rf build $(TARGET)

run: $(TARGET)
	./$(TARGET)
'''
        
        with open(os.path.join(self.project_dir, 'Makefile'), 'w') as f:
            f.write(content)
    
    def _print_tree(self, path: str, prefix: str = ""):
        """打印目录树"""
        path = os.path.abspath(path)
        
        entries = sorted(os.listdir(path))
        dirs = [e for e in entries if os.path.isdir(os.path.join(path, e)) and not e.startswith('.')]
        files = [e for e in entries if os.path.isfile(os.path.join(path, e))]
        
        for i, f in enumerate(files):
            connector = "└── " if i == len(files) - 1 and not dirs else "├── "
            print(f"{prefix}{connector}{f}")
        
        for i, d in enumerate(dirs):
            connector = "└── " if i == len(dirs) - 1 else "├── "
            new_prefix = prefix + ("    " if i == len(dirs) - 1 else "│   ")
            print(f"{prefix}{connector}{d}/")
            self._print_tree(os.path.join(path, d), new_prefix)
    
    def build_original(self):
        """构建原始版本"""
        print("\n构建原始版本...")
        
        result = subprocess.run(
            ['make', 'clean'],
            cwd=self.project_dir,
            capture_output=True,
            text=True
        )
        
        result = subprocess.run(
            ['make'],
            cwd=self.project_dir,
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            original_size = os.path.getsize(os.path.join(self.project_dir, 'demo_app'))
            print(f"原始版本构建成功，大小: {original_size} bytes")
            return original_size
        else:
            print(f"构建失败: {result.stderr}")
            return None
    
    def clean(self):
        """清理项目"""
        shutil.rmtree(self.build_dir, ignore_errors=True)
        target = os.path.join(self.project_dir, 'demo_app')
        if os.path.exists(target):
            os.remove(target)


def demonstrate_integration():
    """演示多文件项目集成"""
    print("="*70)
    print("AI驱动代码体积优化器 - 多文件项目集成示例")
    print("="*70)
    
    # 创建演示项目
    demo_dir = "/tmp/demo_project"
    demo = DemoProject(demo_dir)
    
    # 清理旧项目
    if os.path.exists(demo_dir):
        shutil.rmtree(demo_dir)
    
    demo.create()
    
    # 步骤1: 分析项目
    print("\n" + "="*70)
    print("步骤1: 分析项目结构")
    print("="*70)
    
    analyzer = MakefileAnalyzer(demo_dir)
    analysis = analyzer.analyze()
    
    print(f"\n分析结果:")
    print(f"  项目根目录: {analysis.project_root}")
    print(f"  源文件数量: {analysis.compilation_units}")
    print(f"  检测到的编译器: {analysis.compiler}")
    print(f"  估计优化收益: {analysis.estimated_optimization_gain:.1f}%")
    
    # 步骤2: 构建原始版本
    print("\n" + "="*70)
    print("步骤2: 构建原始版本（作为基准）")
    print("="*70)
    
    original_size = demo.build_original()
    if original_size:
        print(f"原始大小: {original_size} bytes")
    
    # 步骤3: 创建优化器
    print("\n" + "="*70)
    print("步骤3: 创建多文件优化器")
    print("="*70)
    
    config = OptimizationConfig(
        enabled=True,
        strategy="standard",
        frontend_level="-O0",
        backend_level="-Oz"
    )
    
    optimizer = MultiFileOptimizer(
        project_root=demo_dir,
        clang_path="/usr/local/llvm-15/bin/clang",
        optimization_config=config
    )
    
    # 步骤4: 执行优化构建
    print("\n" + "="*70)
    print("步骤4: 执行优化构建")
    print("="*70)
    
    # 重新分析
    optimizer.analyze_project()
    
    # 清理构建目录
    shutil.rmtree(demo.build_dir, ignore_errors=True)
    
    # 执行优化编译
    success = optimizer.build_with_optimization()
    
    if success:
        print("优化构建成功！")
        
        # 链接生成最终可执行文件
        link_cmd = [
            "/usr/local/llvm-15/bin/clang",
            "-Oz",
            "-o", os.path.join(demo_dir, "demo_app_optimized"),
        ]
        
        # 添加所有优化后的目标文件
        for f in os.listdir(demo.build_dir):
            if f.endswith('.o'):
                link_cmd.append(os.path.join(demo.build_dir, f))
        
        result = subprocess.run(link_cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            optimized_size = os.path.getsize(
                os.path.join(demo_dir, "demo_app_optimized")
            )
            
            print(f"\n优化后大小: {optimized_size} bytes")
            
            if original_size:
                reduction = original_size - optimized_size
                reduction_percent = reduction / original_size * 100
                
                print(f"体积减小: {reduction} bytes ({reduction_percent:.2f}%)")
                
                if reduction_percent > 0:
                    print(f"\n✅ 优化成功！实现了 {reduction_percent:.2f}% 的体积减小")
                else:
                    print(f"\n⚠️  优化效果不明显，可能需要：")
                    print(f"   - 使用更激进的优化策略 (aggressive)")
                    print(f"   - 检查Pass配置是否正确应用")
        else:
            print(f"链接失败: {result.stderr}")
    else:
        print("优化构建失败")
    
    # 步骤5: 演示集成脚本生成
    print("\n" + "="*70)
    print("步骤5: 生成集成脚本")
    print("="*70)
    
    script_path, usage = create_project_integrator(
        demo_dir,
        clang_path="/usr/local/llvm-15/bin/clang",
        strategy="standard"
    )
    
    print(f"\n集成脚本已生成: {script_path}")
    print(usage)
    
    # 清理
    print("\n" + "="*70)
    print("演示完成")
    print("="*70)
    print(f"\n演示项目位置: {demo_dir}")
    print("可以尝试运行生成的集成脚本来体验完整的优化流程")


def demonstrate_minimum_intrusion():
    """演示最小侵入原则"""
    print("\n" + "="*70)
    print("最小侵入原则演示")
    print("="*70)
    
    demo_dir = "/tmp/demo_project_intrusion"
    
    if not os.path.exists(demo_dir):
        print(f"请先运行演示: python examples/multi_file_example.py")
        return
    
    print("""
最小侵入集成原则：

1. ✅ 不修改源代码
   - 源代码保持原样
   - 优化在编译阶段透明进行
   - 无需重新编写或注释代码

2. ✅ 不修改原有Makefile
   - 生成独立的集成脚本
   - 保留原有构建系统
   - 可逆操作，随时可回退

3. ✅ 只在编译阶段注入优化
   - 三阶段编译流程：
     a) clang -O0 生成LLVM IR
     b) opt 运行优化Pass
     c) clang -Oz 生成目标文件
   - 对链接阶段无影响

4. ✅ 支持增量构建
   - 智能缓存机制
   - 只重新编译修改的文件
   - 保持构建效率

5. ✅ 易于启用/禁用
   - 一键启用: ./optimize_build.sh enable
   - 一键禁用: ./optimize_build.sh disable
   - 完全可逆
""")


def main():
    """主函数"""
    import argparse
    
    parser = argparse.ArgumentParser(
        description="多文件项目优化示例",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--demo-project",
        action="store_true",
        help="创建并优化演示项目"
    )
    parser.add_argument(
        "--intrusion-demo",
        action="store_true",
        help="演示最小侵入原则"
    )
    parser.add_argument(
        "--create-demo",
        action="store_true",
        help="仅创建演示项目（不优化）"
    )
    
    args = parser.parse_args()
    
    if args.demo_project:
        demonstrate_integration()
    elif args.intrusion_demo:
        demonstrate_minimum_intrusion()
    elif args.create_demo:
        demo_dir = "/tmp/demo_project"
        if os.path.exists(demo_dir):
            shutil.rmtree(demo_dir)
        demo = DemoProject(demo_dir)
        demo.create()
        print(f"\n演示项目已创建: {demo_dir}")
    else:
        # 默认运行完整演示
        demonstrate_integration()


if __name__ == "__main__":
    main()
