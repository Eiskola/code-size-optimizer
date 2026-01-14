#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
诊断体积优化问题
"""

import os
import sys
import tempfile
import subprocess

sys.path.insert(0, os.path.dirname(__file__))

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

void unused_function() {
    printf("This should be removed\\n");
}

int main() {
    printf("Sum: %d\\n", sum(100));
    return 0;
}
"""

with tempfile.NamedTemporaryFile(mode='w', suffix='.c', delete=False) as f:
    f.write(test_content)
    test_file = f.name

try:
    print("="*70)
    print("诊断：为什么体积优化为 0")
    print("="*70)
    
    clang = "/usr/local/llvm-15/bin/clang"
    opt = "/usr/local/llvm-15/bin/opt"
    
    # 测试1：编译不同优化级别
    print("\n【测试1】不同优化级别的文件大小对比：")
    print("-"*70)
    
    for opt_level in ["-O0", "-O2", "-O3", "-Oz"]:
        output = f"/tmp/test{opt_level.replace('-', '_')}"
        cmd = [clang, opt_level, "-o", output, test_file]
        subprocess.run(cmd, capture_output=True)
        
        if os.path.exists(output):
            size = os.path.getsize(output)
            result = subprocess.run(["size", output], capture_output=True, text=True)
            lines = result.stdout.strip().split('\n')
            if len(lines) >= 2:
                parts = lines[-1].split()
                text_size = parts[0] if len(parts) > 0 else "N/A"
                print(f"{opt_level:6s}: {size:6d} bytes (text: {text_size:6s} bytes)")
            os.remove(output)
    
    # 测试2：-Oz + 额外Pass
    print("\n【测试2】-Oz 基础上添加额外 Pass：")
    print("-"*70)
    
    # 先编译为 LLVM IR
    ir_file = "/tmp/test.bc"
    cmd = [clang, "-emit-llvm", "-c", "-Oz", "-o", ir_file, test_file]
    subprocess.run(cmd, capture_output=True)
    
    # 测试不同的 Pass 组合
    pass_combinations = [
        ("无额外Pass", []),
        ("死代码消除", ["-dce", "-globaldce"]),
        ("函数合并", ["-mergefunc"]),
        ("全局优化", ["-globalopt"]),
        ("组合优化", ["-dce", "-globaldce", "-mergefunc", "-globalopt", "-strip-dead-prototypes"]),
    ]
    
    baseline_size = None
    
    for name, passes in pass_combinations:
        if passes:
            optimized_ir = "/tmp/test_opt.bc"
            cmd = [opt] + passes + ["-o", optimized_ir, ir_file]
            result = subprocess.run(cmd, capture_output=True, text=True)
            
            if result.returncode != 0:
                print(f"{name:20s}: Pass 执行失败 - {result.stderr[:50]}")
                continue
            
            # 链接为可执行文件
            output = "/tmp/test_opt"
            cmd = [clang, "-Oz", "-o", output, optimized_ir]
            subprocess.run(cmd, capture_output=True)
            
            if os.path.exists(optimized_ir):
                os.remove(optimized_ir)
        else:
            # 直接从 IR 链接
            output = "/tmp/test_baseline"
            cmd = [clang, "-Oz", "-o", output, ir_file]
            subprocess.run(cmd, capture_output=True)
        
        if os.path.exists(output):
            size = os.path.getsize(output)
            result = subprocess.run(["size", output], capture_output=True, text=True)
            lines = result.stdout.strip().split('\n')
            if len(lines) >= 2:
                parts = lines[-1].split()
                text_size = int(parts[0]) if len(parts) > 0 else 0
                
                if baseline_size is None:
                    baseline_size = size
                    baseline_text = text_size
                    reduction = 0
                    text_reduction = 0
                else:
                    reduction = ((baseline_size - size) / baseline_size * 100) if baseline_size > 0 else 0
                    text_reduction = ((baseline_text - text_size) / baseline_text * 100) if baseline_text > 0 else 0
                
                print(f"{name:20s}: {size:6d} bytes (text: {text_size:6d}) | 减小: {reduction:5.2f}% (text: {text_reduction:5.2f}%)")
            
            os.remove(output)
    
    if os.path.exists(ir_file):
        os.remove(ir_file)
    
    # 结论
    print("\n" + "="*70)
    print("【结论】")
    print("="*70)
    print("如果所有 Pass 组合的体积减小都接近 0%，说明：")
    print("1. -Oz 已经包含了大部分体积优化 Pass")
    print("2. 测试程序太简单，没有可优化的空间")
    print("3. 需要使用更复杂的测试程序或更高级的 Pass")
    print("\n建议：")
    print("- 使用更大、更复杂的程序进行测试（如 SPEC2006）")
    print("- 尝试使用 -O2 作为基准，而不是 -Oz")
    print("- 添加链接时优化（LTO）")
    print("="*70)
    
finally:
    if os.path.exists(test_file):
        os.remove(test_file)
