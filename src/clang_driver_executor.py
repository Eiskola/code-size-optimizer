# -*- coding: utf-8 -*-
"""
基于Clang Driver的正确实现
使用Clang的原生优化机制，而不是手动管理opt
"""

import os
import subprocess
import time
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass

@dataclass
class CompilationResult:
    success: bool
    output_file: str = ""
    compilation_time: float = 0.0
    file_size: int = 0
    text_section_size: int = 0
    error_message: str = ""


class ClangDriverExecutor:
    """
    正确的Clang Driver使用方式
    
    核心思想：让Clang自己管理优化流程，我们只控制优化策略
    """
    
    def __init__(self, clang_path: str = "clang"):
        self.clang_path = clang_path
    
    def compile_with_custom_optimization(
        self,
        source_file: str,
        output_file: str,
        base_level: str = "-Oz",
        enable_passes: Optional[List[str]] = None,
        disable_passes: Optional[List[str]] = None,
        pass_options: Optional[Dict[str, str]] = None
    ) -> CompilationResult:
        """
        使用Clang Driver进行优化编译
        
        Args:
            source_file: 源文件
            output_file: 输出文件
            base_level: 基础优化级别 (-O0/-O1/-O2/-O3/-Oz)
            enable_passes: 要启用的额外Pass
            disable_passes: 要禁用的Pass
            pass_options: Pass选项 (如 {"inline-threshold": "100"})
        """
        cmd = [self.clang_path, base_level, "-o", output_file]
        
        # 方式1: 使用-mllvm传递Pass参数（推荐）
        if enable_passes:
            for pass_name in enable_passes:
                cmd.extend(["-mllvm", f"-enable-{pass_name}"])
        
        if disable_passes:
            for pass_name in disable_passes:
                cmd.extend(["-mllvm", f"-disable-{pass_name}"])
        
        # 方式2: 传递Pass选项
        if pass_options:
            for key, value in pass_options.items():
                cmd.extend(["-mllvm", f"-{key}={value}"])
        
        cmd.append(source_file)
        
        start = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            size = os.path.getsize(output_file)
            text_size = self._get_text_size(output_file)
            return CompilationResult(
                success=True,
                output_file=output_file,
                compilation_time=time.time() - start,
                file_size=size,
                text_section_size=text_size
            )
        else:
            return CompilationResult(
                success=False,
                error_message=result.stderr,
                compilation_time=time.time() - start
            )
    
    def compile_with_optimization_level(
        self,
        source_file: str,
        output_file: str,
        level: str = "-Oz",
        extra_flags: Optional[List[str]] = None
    ) -> CompilationResult:
        """
        使用标准优化级别编译（最简单直接的方式）
        
        这才是正确的做法：
        - 让Clang自己决定Pass顺序
        - 利用Clang内置的优化管道
        - 通过优化级别控制策略
        """
        cmd = [self.clang_path, level, "-o", output_file]
        
        if extra_flags:
            cmd.extend(extra_flags)
        
        cmd.append(source_file)
        
        start = time.time()
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            size = os.path.getsize(output_file)
            text_size = self._get_text_size(output_file)
            return CompilationResult(
                success=True,
                output_file=output_file,
                compilation_time=time.time() - start,
                file_size=size,
                text_section_size=text_size
            )
        else:
            return CompilationResult(
                success=False,
                error_message=result.stderr,
                compilation_time=time.time() - start
            )
    
    def _get_text_size(self, executable: str) -> int:
        """获取.text段大小"""
        try:
            result = subprocess.run(
                ["size", executable],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split('\n')[-1].split()
                return int(parts[0]) if parts else 0
        except:
            pass
        return 0


def demo_correct_approach():
    """演示正确的做法"""
    print("=" * 70)
    print("正确做法：直接使用Clang Driver")
    print("=" * 70)
    
    # 创建测试文件
    test_c = "/tmp/test_correct.c"
    with open(test_c, 'w') as f:
        f.write("""
#include <stdio.h>

void unused() { printf("unused\\n"); }

int main() {
    int sum = 0;
    for (int i = 0; i < 100; i++) sum += i;
    printf("Sum: %d\\n", sum);
    return 0;
}
""")
    
    executor = ClangDriverExecutor()
    
    # 方式1: 标准优化级别（推荐）
    print("\n方式1: 使用标准优化级别")
    result1 = executor.compile_with_optimization_level(
        test_c, "/tmp/test_oz", "-Oz"
    )
    print(f"  -Oz: {result1.text_section_size} bytes")
    
    # 方式2: 自定义优化（如果真的需要）
    print("\n方式2: 自定义优化参数")
    result2 = executor.compile_with_custom_optimization(
        test_c, "/tmp/test_custom", "-Oz",
        pass_options={"inline-threshold": "50"}
    )
    print(f"  自定义: {result2.text_section_size} bytes")
    
    print("\n" + "=" * 70)
    print("结论：直接用Clang Driver，简单、高效、正确！")
    print("=" * 70)


if __name__ == "__main__":
    demo_correct_approach()
