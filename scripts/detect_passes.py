#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
LLVM Pass 检测工具
用于检测当前 LLVM 版本支持的所有 pass
"""

import subprocess
import sys
import re
from typing import List, Dict, Set

def get_opt_path() -> str:
    """获取 opt 工具路径"""
    paths = [
        "/usr/local/llvm-15/bin/opt",
        "/usr/bin/opt",
        "opt"
    ]
    for path in paths:
        try:
            result = subprocess.run([path, "--version"], capture_output=True, timeout=5)
            if result.returncode == 0:
                return path
        except:
            continue
    return "opt"

def get_available_passes_new_pm(opt_path: str) -> Set[str]:
    """获取新 Pass Manager 支持的 pass"""
    try:
        result = subprocess.run(
            [opt_path, "--print-passes"],
            capture_output=True,
            text=True,
            timeout=10
        )
        if result.returncode == 0:
            passes = set()
            for line in result.stdout.split('\n'):
                line = line.strip()
                if line and not line.startswith('#'):
                    passes.add(line)
            return passes
    except Exception as e:
        print(f"获取新 PM pass 失败: {e}", file=sys.stderr)
    return set()

def test_legacy_pass(opt_path: str, pass_name: str) -> bool:
    """测试 legacy pass 是否可用"""
    # 创建简单的 LLVM IR
    test_ir = """
define i32 @main() {
  ret i32 0
}
"""
    try:
        result = subprocess.run(
            [opt_path, f"-{pass_name}", "-S"],
            input=test_ir,
            capture_output=True,
            text=True,
            timeout=5
        )
        # 如果没有 "unknown" 错误，说明 pass 可用
        return "unknown" not in result.stderr.lower()
    except:
        return False

def main():
    opt_path = get_opt_path()
    print(f"使用 opt: {opt_path}\n")
    
    # 获取版本信息
    try:
        result = subprocess.run([opt_path, "--version"], capture_output=True, text=True)
        print("LLVM 版本:")
        print(result.stdout.split('\n')[0])
        print()
    except:
        pass
    
    # 测试新 Pass Manager
    print("=" * 60)
    print("新 Pass Manager 支持的 pass:")
    print("=" * 60)
    new_passes = get_available_passes_new_pm(opt_path)
    if new_passes:
        for p in sorted(new_passes):
            print(f"  {p}")
        print(f"\n总计: {len(new_passes)} 个 pass")
    else:
        print("  无法获取或不支持")
    
    print("\n" + "=" * 60)
    print("测试常用 Legacy Pass:")
    print("=" * 60)
    
    # 测试项目中使用的 pass
    test_passes = [
        "dce", "bdce", "globaldce",
        "constmerge", "constprop",
        "globalopt", "mergefunc",
        "gvn", "sroa",
        "inline", "always-inline",
        "loop-deletion", "loop-idiom",
        "internalize", "strip", "strip-debug", "strip-dead-prototypes",
        "simplify-libcalls", "function-attrs"
    ]
    
    available = []
    unavailable = []
    
    for pass_name in test_passes:
        if test_legacy_pass(opt_path, pass_name):
            available.append(pass_name)
            print(f"  ✓ -{pass_name}")
        else:
            unavailable.append(pass_name)
            print(f"  ✗ -{pass_name} (不可用)")
    
    print(f"\n可用: {len(available)}/{len(test_passes)}")
    
    if unavailable:
        print(f"\n不可用的 pass: {', '.join(unavailable)}")
        print("\n建议: 从配置中移除这些 pass")

if __name__ == "__main__":
    main()
