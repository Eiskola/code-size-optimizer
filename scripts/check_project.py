#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
项目完整性检查脚本
检查所有模块、依赖和功能
"""

import sys
import os

# 添加项目路径
sys.path.insert(0, '/home/eiskola/workspace/code-size-optimizer')

def check_module(module_name, description):
    """检查模块是否可导入"""
    try:
        __import__(module_name)
        print(f"✓ {description}")
        return True
    except ImportError as e:
        print(f"✗ {description} - {e}")
        return False

def main():
    print("=" * 70)
    print("AI驱动代码体积优化器 - 项目完整性检查")
    print("=" * 70)
    
    # 1. 核心模块检查
    print("\n【核心模块】")
    core_modules = [
        ("src.pass_discovery", "Pass 动态发现模块"),
        ("src.llvm_pass_manager", "LLVM Pass 管理模块"),
        ("src.compiler_executor", "编译器执行模块"),
        ("src.feature_extractor", "特征提取模块"),
        ("src.result_evaluator", "结果评估模块"),
        ("src.cli", "命令行接口模块"),
    ]
    
    core_ok = all(check_module(m, d) for m, d in core_modules)
    
    # 2. 可选模块检查
    print("\n【可选模块】")
    optional_modules = [
        ("src.optimizer_search", "优化搜索模块 (需要 optuna)"),
        ("src.ml_models", "机器学习模块 (需要 xgboost)"),
        ("src.visualization", "可视化模块 (需要 matplotlib)"),
        ("src.performance_monitor", "性能监控模块 (需要 psutil)"),
        ("src.main", "主程序模块 (需要 yaml)"),
    ]
    
    for m, d in optional_modules:
        check_module(m, d)
    
    # 3. 功能测试
    print("\n【功能测试】")
    
    try:
        from src.pass_discovery import PassDiscovery
        discovery = PassDiscovery(opt_path="/usr/local/llvm-15/bin/opt")
        print("✓ PassDiscovery 实例化成功")
        
        # 测试发现功能（使用缓存）
        passes = discovery.discover_all()
        print(f"✓ 发现 {len(passes)} 个可用 pass")
        
        # 测试过滤功能
        test_list = ["-dce", "-constmerge", "-globalopt"]
        filtered = discovery.filter_passes(test_list)
        print(f"✓ Pass 过滤功能正常: {test_list} -> {filtered}")
        
    except Exception as e:
        print(f"✗ PassDiscovery 测试失败: {e}")
    
    try:
        from src.llvm_pass_manager import LLVMPassManager
        manager = LLVMPassManager()
        print("✓ LLVMPassManager 实例化成功")
        
        # 测试创建流水线
        pipeline = manager.create_size_optimization_pipeline("standard")
        print(f"✓ 创建标准流水线: {len(pipeline.passes)} 个 pass")
        print(f"  Pass 列表: {pipeline.passes}")
        
    except Exception as e:
        print(f"✗ LLVMPassManager 测试失败: {e}")
    
    try:
        from src.compiler_executor import CompilerExecutor
        executor = CompilerExecutor({"clang_path": "/usr/local/llvm-15/bin/clang"})
        print("✓ CompilerExecutor 实例化成功")
        
        info = executor.get_compiler_info()
        print(f"  编译器版本: {info.get('version', 'Unknown')}")
        
    except Exception as e:
        print(f"✗ CompilerExecutor 测试失败: {e}")
    
    # 4. 配置文件检查
    print("\n【配置文件】")
    config_file = "/home/eiskola/workspace/code-size-optimizer/config/optimizer_config.yaml"
    if os.path.exists(config_file):
        print(f"✓ 配置文件存在: {config_file}")
    else:
        print(f"✗ 配置文件不存在: {config_file}")
    
    # 5. 脚本文件检查
    print("\n【脚本文件】")
    scripts = [
        "scripts/detect_passes.py",
        "scripts/test_pass_discovery.py",
        "scripts/run_tests.sh",
        "scripts/run_demo.sh",
    ]
    
    for script in scripts:
        path = f"/home/eiskola/workspace/code-size-optimizer/{script}"
        if os.path.exists(path):
            print(f"✓ {script}")
        else:
            print(f"✗ {script} (不存在)")
    
    # 6. 文档检查
    print("\n【文档文件】")
    docs = [
        "README.md",
        "docs/API.md",
        "docs/PASS_ARCHITECTURE.md",
    ]
    
    for doc in docs:
        path = f"/home/eiskola/workspace/code-size-optimizer/{doc}"
        if os.path.exists(path):
            print(f"✓ {doc}")
        else:
            print(f"✗ {doc} (不存在)")
    
    # 总结
    print("\n" + "=" * 70)
    if core_ok:
        print("✓ 核心功能完整，项目可以正常使用")
        print("\n建议:")
        print("  1. 安装可选依赖以启用完整功能:")
        print("     pip install pyyaml optuna xgboost matplotlib psutil")
        print("  2. 运行示例测试:")
        print("     python examples/simple_example.py")
    else:
        print("✗ 核心模块存在问题，请检查")
    print("=" * 70)

if __name__ == "__main__":
    main()
