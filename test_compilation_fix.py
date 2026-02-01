#!/usr/bin/env python3
"""
测试编译命令生成修复
"""

import os
import sys
import tempfile
import json
from pathlib import Path

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath('.'))

from src.compilation_db_manager import CompilationDatabaseManager
from src.differential_optimizer import DifferentialGAOptimizer

def test_compilation_command_generation():
    """测试编译命令生成"""
    print("测试编译命令生成修复...")
    
    # 创建一个简单的测试项目
    with tempfile.TemporaryDirectory() as tmpdir:
        # 创建源文件
        src_dir = os.path.join(tmpdir, "src")
        os.makedirs(src_dir)
        
        # 创建一个简单的C文件
        with open(os.path.join(src_dir, "main.c"), "w") as f:
            f.write("#include <stdio.h>\nint main() { printf(\"Hello, World!\n\"); return 0; }\n")
        
        # 创建Makefile
        with open(os.path.join(tmpdir, "Makefile"), "w") as f:
            f.write(f"CC = clang\nCFLAGS = -Wall -Wextra\n\nall:\n\t$(CC) $(CFLAGS) -c src/main.c -o src/main.o\n\t$(CC) -o demo src/main.o\n\nclean:\n\trm -f src/*.o demo\n")
        
        print(f"测试项目创建在: {tmpdir}")
        print("创建了简单的main.c和Makefile")
        
        # 测试编译数据库生成
        print("\n测试1: 编译命令生成")
        
        # 创建编译数据库管理器
        manager = CompilationDatabaseManager(tmpdir)
        
        # 直接创建一个简单的编译命令测试
        from src.compilation_db_manager import CompileCommand
        
        # 创建一个模拟的编译命令
        compile_cmd = CompileCommand(
            file=os.path.join(src_dir, "main.c"),
            directory=tmpdir,
            command=f"clang -Wall -Wextra -c src/main.c -o src/main.o",
            arguments=["clang", "-Wall", "-Wextra", "-c", "src/main.c", "-o", "src/main.o"]
        )
        
        print(f"\n原始编译命令: {compile_cmd.command}")
        print(f"原始参数: {compile_cmd.arguments}")
        
        # 测试标志过滤逻辑
        print("\n测试2: 标志过滤")
        
        # 模拟优化器中的标志过滤逻辑
        original_args = compile_cmd.arguments
        original_flags = original_args[1:] if len(original_args) > 1 else []
        
        # 过滤原始标志，移除冲突和不必要的选项
        filtered_flags = []
        i = 0
        while i < len(original_flags):
            flag = original_flags[i]
            
            # 跳过 -o 选项及其参数
            if flag == "-o" and i + 1 < len(original_flags):
                i += 2  # 跳过 -o 和输出文件
                continue
            
            # 跳过源文件（.c, .cpp, .cc等）
            if any(flag.endswith(ext) for ext in [".c", ".cpp", ".cc", ".cxx", ".C"]):
                i += 1
                continue
            
            # 跳过其他冲突标志
            if flag.startswith("-O") or flag == "-c" or flag.startswith("-emit-llvm"):
                i += 1
                continue
            
            # 保留其他标志
            filtered_flags.append(flag)
            i += 1
        
        flags_str = " ".join(filtered_flags)
        
        print(f"过滤前的标志: {original_flags}")
        print(f"过滤后的标志: {filtered_flags}")
        print(f"标志字符串: {flags_str}")
        
        # 测试生成的编译命令
        print("\n测试3: 生成的编译命令")
        
        source_file = os.path.abspath(compile_cmd.file)
        temp_dir = tmpdir
        source_name = os.path.basename(source_file)
        ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
        
        compiler = original_args[0] if original_args else "clang"
        cfg = {"frontend_level": "-O0", "pass_pipeline": "", "backend_level": "-Oz"}
        
        cmd1 = f"{compiler} {cfg['frontend_level']} {flags_str} -emit-llvm -c {source_file} -o {ir_file}"
        print(f"生成的IR命令: {cmd1}")
        
        # 验证命令是否正确
        if "src/main.c" in cmd1 and source_file in cmd1:
            print("❌ 错误: 命令中同时包含了相对路径和绝对路径")
        elif "src/main.c" not in cmd1 and source_file in cmd1:
            print("✅ 正确: 命令中只包含了绝对路径")
        else:
            print("❌ 错误: 命令格式不正确")
        
        # 测试完整的编译流程
        print("\n测试4: 执行编译命令")
        
        try:
            import subprocess
            
            # 执行生成的IR命令
            result = subprocess.run(cmd1, shell=True, capture_output=True, text=True, timeout=10)
            
            if result.returncode == 0:
                print("✅ 编译成功！")
                print(f"输出文件: {ir_file}")
                if os.path.exists(ir_file):
                    print(f"文件大小: {os.path.getsize(ir_file)} bytes")
            else:
                print("❌ 编译失败")
                print(f"返回码: {result.returncode}")
                print(f"标准错误: {result.stderr}")
                print(f"标准输出: {result.stdout}")
        except Exception as e:
            print(f"❌ 执行命令时出错: {e}")
    
    print("\n测试完成！")

if __name__ == "__main__":
    test_compilation_command_generation()
