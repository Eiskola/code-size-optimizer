#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试动态 Pass 发现功能
"""

import sys
sys.path.insert(0, '/home/eiskola/workspace/code-size-optimizer')

from src.pass_discovery import PassDiscovery

def main():
    print("=" * 70)
    print("LLVM Pass 动态发现测试")
    print("=" * 70)
    
    # 初始化发现器
    discovery = PassDiscovery(opt_path="/usr/local/llvm-15/bin/opt")
    
    # 发现所有可用的 pass
    print("\n正在发现可用的 pass...")
    passes = discovery.discover_all(force_refresh=True)
    
    print(f"\n发现 {len(passes)} 个可用的 pass\n")
    
    # 按类别显示
    print("按类别分组:")
    print("-" * 70)
    
    categories = {}
    for name, info in passes.items():
        if info.category not in categories:
            categories[info.category] = []
        categories[info.category].append(name)
    
    for category, pass_list in sorted(categories.items()):
        print(f"\n{category.upper()} ({len(pass_list)} 个):")
        for pass_name in sorted(pass_list)[:10]:  # 只显示前10个
            print(f"  - {pass_name}")
        if len(pass_list) > 10:
            print(f"  ... 还有 {len(pass_list) - 10} 个")
    
    # 测试过滤功能
    print("\n" + "=" * 70)
    print("测试 Pass 过滤功能")
    print("=" * 70)
    
    test_passes = [
        "-dce", "-bdce", "-globaldce",
        "-constmerge",  # 可能不可用
        "-constprop",   # 可能不可用
        "-globalopt", "-mergefunc",
        "-strip-dead-prototypes"
    ]
    
    print(f"\n原始 pass 列表: {test_passes}")
    filtered = discovery.filter_passes(test_passes)
    print(f"过滤后的列表: {filtered}")
    
    # 建议替代方案
    print("\n" + "=" * 70)
    print("不可用 Pass 的替代建议")
    print("=" * 70)
    
    for pass_name in ["-constmerge", "-constprop"]:
        if not discovery.is_available(pass_name.lstrip('-')):
            alternatives = discovery.suggest_alternatives(pass_name)
            print(f"\n{pass_name} 不可用")
            print(f"  建议替代: {alternatives}")
    
    # 统计信息
    print("\n" + "=" * 70)
    print("统计信息")
    print("=" * 70)
    stats = discovery.get_statistics()
    for key, value in sorted(stats.items()):
        print(f"  {key}: {value}")

if __name__ == "__main__":
    main()
