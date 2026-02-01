#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import sys
import os

from src.differential_optimizer import DifferentialGAOptimizer

def test_tiny_category_fix():
    """测试tiny类别的修复效果"""
    print("="*70)
    print("测试tiny类别的修复效果")
    print("="*70)
    
    # 初始化优化器
    optimizer = DifferentialGAOptimizer(
        project_root='/tmp/test_tiny',
        clang_path='clang'
    )
    
    # 生成编译数据库
    print("\n1. 生成编译数据库...")
    success = optimizer.generate_compilation_database(build_command='make')
    if not success:
        print("生成编译数据库失败")
        return
    
    # 分类文件
    print("\n2. 分类文件...")
    category_files = optimizer.classify_files()
    print(f"分类结果: {category_files}")
    
    # 运行优化
    print("\n3. 运行优化...")
    result = optimizer.optimize(
        build_command='make',
        n_iterations_per_category=10,
        build_baseline=True
    )
    
    # 打印结果
    print("\n4. 优化结果:")
    print(f"基准 .text: {result.original_text_size} bytes")
    print(f"优化 .text: {result.optimized_text_size} bytes")
    print(f'.text减小: {result.text_reduction_bytes} bytes ({result.text_reduction_percent:.2f}%)')
    print(f"总大小: {result.optimized_size} bytes (基准: {result.original_size} bytes)")
    
    # 打印分类配置
    print("\n5. 分类配置:")
    for cat, cfg in result.category_configs.items():
        print(f'{cat}: {cfg.config}')
    
    # 检查tiny类别的配置
    print("\n6. 检查tiny类别的Pass流水线:")
    if 'tiny' in result.category_configs:
        tiny_pass_pipeline = result.category_configs['tiny'].config['pass_pipeline']
        print(f'tiny类别Pass流水线: {tiny_pass_pipeline}')
        if '-dce -globalopt' in tiny_pass_pipeline or '-dce' in tiny_pass_pipeline or '-globalopt' in tiny_pass_pipeline:
            print("✅ 修复成功！tiny类别现在有了正确的Pass流水线")
        else:
            print("❌ 修复失败！tiny类别仍然没有Pass流水线")
    else:
        print("❌ 没有找到tiny类别")

if __name__ == "__main__":
    test_tiny_category_fix()
