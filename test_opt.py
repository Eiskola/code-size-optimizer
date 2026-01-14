#!/usr/bin/env python3
"""测试opt工具是否可用"""

import subprocess
import os

# 测试opt工具
clang_path = "/usr/local/llvm-15/bin/clang"
clang_dir = os.path.dirname(clang_path)
opt_path = os.path.join(clang_dir, "opt")

print(f"Clang路径: {clang_path}")
print(f"Opt路径: {opt_path}")
print(f"Opt存在: {os.path.exists(opt_path)}")

if os.path.exists(opt_path):
    result = subprocess.run([opt_path, "--version"], capture_output=True, text=True)
    print(f"\nOpt版本信息:")
    print(result.stdout)
    print(f"返回码: {result.returncode}")
else:
    print("❌ Opt工具不存在")
