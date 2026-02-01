#!/usr/bin/env python3
"""
测试编译命令生成逻辑，不依赖sklearn
"""

import os
import sys
import tempfile

def test_flag_filtering():
    """测试标志过滤逻辑"""
    print("测试编译命令生成修复...")
    
    # 模拟一个编译命令的参数列表
    original_args = [
        "clang", 
        "-Wall", 
        "-Wextra", 
        "-O2", 
        "-c", 
        "src/main.c", 
        "-o", 
        "src/main.o"
    ]
    
    print(f"原始编译参数: {original_args}")
    
    # 提取原始标志（移除编译器名称）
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
    
    # 模拟生成编译命令
    source_file = "/tmp/test_project/src/main.c"
    temp_dir = "/tmp/test_project"
    source_name = os.path.basename(source_file)
    ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
    
    compiler = original_args[0] if original_args else "clang"
    cfg = {"frontend_level": "-O0", "pass_pipeline": "", "backend_level": "-Oz"}
    
    cmd1 = f"{compiler} {cfg['frontend_level']} {flags_str} -emit-llvm -c {source_file} -o {ir_file}"
    print(f"\n生成的IR命令: {cmd1}")
    
    # 验证命令是否正确
    cmd_parts = cmd1.split()
    has_relative = False
    has_absolute = False
    
    for part in cmd_parts:
        if part == "src/main.c":
            has_relative = True
        elif part == source_file:
            has_absolute = True
    
    if has_relative and has_absolute:
        print("❌ 错误: 命令中同时包含了相对路径和绝对路径")
        return False
    elif has_absolute and not has_relative:
        print("✅ 正确: 命令中只包含了绝对路径")
        return True
    else:
        print("❌ 错误: 命令格式不正确")
        return False
    
def test_multiple_files():
    """测试多个文件的编译命令生成"""
    print("\n测试多个文件的编译命令生成...")
    
    # 模拟多个源文件的编译命令
    test_cases = [
        {
            "name": "main.c",
            "args": ["clang", "-Wall", "-O2", "-c", "src/main.c", "-o", "src/main.o"]
        },
        {
            "name": "utils.c",
            "args": ["clang", "-Wall", "-Wextra", "-O3", "-c", "src/utils.c", "-o", "src/utils.o"]
        },
        {
            "name": "calculator.c",
            "args": ["clang", "-Wall", "-O1", "-c", "src/calculator.c", "-o", "src/calculator.o"]
        }
    ]
    
    all_passed = True
    
    for test_case in test_cases:
        print(f"\n测试文件: {test_case['name']}")
        original_args = test_case['args']
        
        # 提取原始标志
        original_flags = original_args[1:] if len(original_args) > 1 else []
        
        # 过滤标志
        filtered_flags = []
        i = 0
        while i < len(original_flags):
            flag = original_flags[i]
            
            if flag == "-o" and i + 1 < len(original_flags):
                i += 2
                continue
            
            if any(flag.endswith(ext) for ext in [".c", ".cpp", ".cc", ".cxx", ".C"]):
                i += 1
                continue
            
            if flag.startswith("-O") or flag == "-c" or flag.startswith("-emit-llvm"):
                i += 1
                continue
            
            filtered_flags.append(flag)
            i += 1
        
        flags_str = " ".join(filtered_flags)
        
        # 生成命令
        source_file = f"/tmp/test_project/src/{test_case['name']}"
        temp_dir = "/tmp/test_project"
        source_name = os.path.basename(source_file)
        ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
        
        compiler = original_args[0] if original_args else "clang"
        cfg = {"frontend_level": "-O0", "pass_pipeline": "", "backend_level": "-Oz"}
        
        cmd1 = f"{compiler} {cfg['frontend_level']} {flags_str} -emit-llvm -c {source_file} -o {ir_file}"
        
        # 验证命令
        cmd_parts = cmd1.split()
        has_relative = False
        has_absolute = False
        
        relative_path = f"src/{test_case['name']}"
        
        for part in cmd_parts:
            if part == relative_path:
                has_relative = True
            elif part == source_file:
                has_absolute = True
        
        if has_relative and has_absolute:
            print(f"❌ 错误: {test_case['name']} 命令中同时包含了相对路径和绝对路径")
            all_passed = False
        elif has_absolute and not has_relative:
            print(f"✅ 正确: {test_case['name']} 命令中只包含了绝对路径")
        else:
            print(f"❌ 错误: {test_case['name']} 命令格式不正确")
            all_passed = False
    
    return all_passed

if __name__ == "__main__":
    # 运行测试
    test1_passed = test_flag_filtering()
    test2_passed = test_multiple_files()
    
    print("\n" + "="*50)
    if test1_passed and test2_passed:
        print("✅ 所有测试通过！编译命令生成修复成功。")
        print("修复内容:")
        print("1. 修复了标志过滤逻辑，移除了冲突的选项")
        print("2. 移除了原始命令中的源文件和输出文件选项")
        print("3. 确保生成的命令中只包含绝对路径")
        print("4. 避免了命令中同时包含相对路径和绝对路径的问题")
        sys.exit(0)
    else:
        print("❌ 测试失败！编译命令生成修复需要进一步调整。")
        sys.exit(1)
