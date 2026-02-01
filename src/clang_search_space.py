# -*- coding: utf-8 -*-
"""
基于Clang Driver的搜索空间定义
Search Space for Clang Driver Optimization
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from enum import Enum


class OptimizationLevel(Enum):
    """优化级别"""
    O0 = "-O0"  # 无优化
    O1 = "-O1"  # 基础优化
    O2 = "-O2"  # 标准优化（速度）
    O3 = "-O3"  # 激进优化（速度）
    Os = "-Os"  # 体积优化（保守）
    Oz = "-Oz"  # 体积优化（激进）


@dataclass
class ClangSearchSpace:
    """
    Clang编译器搜索空间
    
    6大维度，约 6×10×2×2×2×3 = 1440 种组合
    """
    
    # ============ 1. 优化级别（6种） ============
    optimization_levels: List[str] = None
    
    # ============ 2. 内联控制（10种配置） ============
    inline_thresholds: List[int] = None      # 内联阈值: 0, 25, 50, 75, 100, 150, 225, 300, 500, 1000
    
    # ============ 3. 循环优化（2种） ============
    loop_unroll: List[bool] = None           # 循环展开: True/False
    
    # ============ 4. 向量化（2种） ============
    vectorize: List[bool] = None             # 向量化: True/False
    
    # ============ 5. LTO链接时优化（2种） ============
    lto: List[bool] = None                   # LTO: True/False
    
    # ============ 6. 代码段优化（3种配置） ============
    section_optimization: List[str] = None   # 段优化: "none", "basic", "aggressive"
    
    def __post_init__(self):
        """初始化默认值"""
        if self.optimization_levels is None:
            self.optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Os", "-Oz"]
        
        if self.inline_thresholds is None:
            self.inline_thresholds = [0, 25, 50, 75, 100, 150, 225, 300, 500, 1000]
        
        if self.loop_unroll is None:
            self.loop_unroll = [True, False]
        
        if self.vectorize is None:
            self.vectorize = [True, False]
        
        if self.lto is None:
            self.lto = [True, False]
        
        if self.section_optimization is None:
            self.section_optimization = ["none", "basic", "aggressive"]
    
    def get_total_combinations(self) -> int:
        """计算总组合数"""
        return (
            len(self.optimization_levels) *
            len(self.inline_thresholds) *
            len(self.loop_unroll) *
            len(self.vectorize) *
            len(self.lto) *
            len(self.section_optimization)
        )


@dataclass
class CompilationConfig:
    """单个编译配置"""
    
    # 基础优化级别
    optimization_level: str = "-Oz"
    
    # 内联控制
    inline_threshold: Optional[int] = None
    disable_inline: bool = False
    
    # 循环优化
    loop_unroll: bool = True
    loop_unroll_threshold: Optional[int] = None
    
    # 向量化
    vectorize: bool = True
    slp_vectorize: bool = True
    
    # LTO
    lto: bool = False
    lto_mode: str = "full"  # "full" or "thin"
    
    # 代码段优化
    function_sections: bool = False
    data_sections: bool = False
    gc_sections: bool = False
    
    # 其他优化
    merge_functions: bool = False
    strip_debug: bool = False
    
    def to_clang_flags(self) -> List[str]:
        """转换为Clang命令行参数"""
        flags = [self.optimization_level]
        
        # 内联控制
        if self.inline_threshold is not None:
            flags.extend(["-mllvm", f"-inline-threshold={self.inline_threshold}"])
        if self.disable_inline:
            flags.append("-fno-inline")
        
        # 循环优化
        if not self.loop_unroll:
            flags.append("-fno-unroll-loops")
        elif self.loop_unroll_threshold is not None:
            flags.extend(["-mllvm", f"-unroll-threshold={self.loop_unroll_threshold}"])
        
        # 向量化
        if not self.vectorize:
            flags.append("-fno-vectorize")
        if not self.slp_vectorize:
            flags.append("-fno-slp-vectorize")
        
        # LTO
        if self.lto:
            if self.lto_mode == "thin":
                flags.append("-flto=thin")
            else:
                flags.append("-flto")
        
        # 代码段优化
        if self.function_sections:
            flags.append("-ffunction-sections")
        if self.data_sections:
            flags.append("-fdata-sections")
        if self.gc_sections:
            flags.extend(["-Wl,--gc-sections"])
        
        # 其他优化
        if self.merge_functions:
            flags.append("-fmerge-all-constants")
        if self.strip_debug:
            flags.append("-Wl,--strip-debug")
        
        return flags
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "optimization_level": self.optimization_level,
            "inline_threshold": self.inline_threshold,
            "disable_inline": self.disable_inline,
            "loop_unroll": self.loop_unroll,
            "vectorize": self.vectorize,
            "lto": self.lto,
            "function_sections": self.function_sections,
            "data_sections": self.data_sections,
            "gc_sections": self.gc_sections,
        }
    
    def __hash__(self):
        """支持哈希（用于缓存）"""
        return hash(tuple(self.to_clang_flags()))


# ============ 预定义配置策略 ============

PRESET_CONFIGS = {
    "minimal": CompilationConfig(
        optimization_level="-Oz",
        inline_threshold=25,
        loop_unroll=False,
        vectorize=False,
        lto=False,
    ),
    
    "standard": CompilationConfig(
        optimization_level="-Oz",
        inline_threshold=75,
        loop_unroll=True,
        vectorize=True,
        lto=False,
        function_sections=True,
        data_sections=True,
        gc_sections=True,
    ),
    
    "aggressive": CompilationConfig(
        optimization_level="-Oz",
        inline_threshold=50,
        loop_unroll=False,
        vectorize=False,
        lto=True,
        lto_mode="full",
        function_sections=True,
        data_sections=True,
        gc_sections=True,
        merge_functions=True,
        strip_debug=True,
    ),
    
    "balanced": CompilationConfig(
        optimization_level="-Os",
        inline_threshold=100,
        loop_unroll=True,
        vectorize=True,
        lto=False,
        function_sections=True,
        data_sections=True,
        gc_sections=True,
    ),
}


# ============ 搜索空间采样器 ============

import random
from typing import Iterator

class SearchSpaceSampler:
    """搜索空间采样器"""
    
    def __init__(self, search_space: ClangSearchSpace):
        self.space = search_space
    
    def random_sample(self, n: int = 1) -> List[CompilationConfig]:
        """随机采样"""
        configs = []
        for _ in range(n):
            config = CompilationConfig(
                optimization_level=random.choice(self.space.optimization_levels),
                inline_threshold=random.choice(self.space.inline_thresholds),
                loop_unroll=random.choice(self.space.loop_unroll),
                vectorize=random.choice(self.space.vectorize),
                lto=random.choice(self.space.lto),
            )
            
            # 根据段优化策略设置
            section_opt = random.choice(self.space.section_optimization)
            if section_opt == "basic":
                config.function_sections = True
                config.data_sections = True
            elif section_opt == "aggressive":
                config.function_sections = True
                config.data_sections = True
                config.gc_sections = True
            
            configs.append(config)
        
        return configs
    
    def grid_sample(self) -> Iterator[CompilationConfig]:
        """网格采样（遍历所有组合）"""
        for opt_level in self.space.optimization_levels:
            for inline_th in self.space.inline_thresholds:
                for loop_unroll in self.space.loop_unroll:
                    for vectorize in self.space.vectorize:
                        for lto in self.space.lto:
                            for section_opt in self.space.section_optimization:
                                config = CompilationConfig(
                                    optimization_level=opt_level,
                                    inline_threshold=inline_th,
                                    loop_unroll=loop_unroll,
                                    vectorize=vectorize,
                                    lto=lto,
                                )
                                
                                if section_opt == "basic":
                                    config.function_sections = True
                                    config.data_sections = True
                                elif section_opt == "aggressive":
                                    config.function_sections = True
                                    config.data_sections = True
                                    config.gc_sections = True
                                
                                yield config


# ============ 使用示例 ============

def demo_search_space():
    """演示搜索空间"""
    print("=" * 70)
    print("Clang Driver 搜索空间")
    print("=" * 70)
    
    # 1. 创建搜索空间
    space = ClangSearchSpace()
    print(f"\n总组合数: {space.get_total_combinations():,}")
    
    # 2. 预定义配置
    print("\n预定义配置:")
    for name, config in PRESET_CONFIGS.items():
        flags = config.to_clang_flags()
        print(f"  {name:12s}: {' '.join(flags)}")
    
    # 3. 随机采样
    print("\n随机采样 (5个):")
    sampler = SearchSpaceSampler(space)
    samples = sampler.random_sample(5)
    for i, config in enumerate(samples, 1):
        flags = config.to_clang_flags()
        print(f"  样本{i}: {' '.join(flags)}")
    
    # 4. 搜索空间维度
    print("\n搜索空间维度:")
    print(f"  优化级别:     {len(space.optimization_levels)} 种")
    print(f"  内联阈值:     {len(space.inline_thresholds)} 种")
    print(f"  循环展开:     {len(space.loop_unroll)} 种")
    print(f"  向量化:       {len(space.vectorize)} 种")
    print(f"  LTO:          {len(space.lto)} 种")
    print(f"  段优化:       {len(space.section_optimization)} 种")
    
    print("\n" + "=" * 70)


if __name__ == "__main__":
    demo_search_space()
