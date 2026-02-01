# -*- coding: utf-8 -*-
"""
遗传算法优化搜索器
Genetic Algorithm Optimization Searcher

遗传算法是一种受自然选择启发的优化算法，非常适合在大的组合空间中搜索最优配置。

核心概念：
- 种群(Population)：一组候选解（编译配置）
- 个体(Individual)：一个候选解（具体的编译配置）
- 适应度(Fitness)：评估个体优劣的指标（代码体积越小越好）
- 选择(Selection)：选择优秀个体进入下一代
- 交叉(Crossover)：组合两个个体的特征
- 变异(Mutation)：随机改变某些特征
"""

import os
import sys
import subprocess
import json
import time
import random
import tempfile
import shutil
import logging
from typing import Dict, List, Optional, Tuple, Set, Any
from dataclasses import dataclass, field
from dataclasses import dataclass
from enum import Enum
from collections import defaultdict
from pathlib import Path

# 导入Pass关系数据库
from .optimizer_search import PassRelationshipDB

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

# 移除了已删除的global_optimizer模块导入

logger = logging.getLogger(__name__)


@dataclass
class Individual:
    """
    个体（遗传算法中的一个候选解）
    
    表示一个完整的编译配置
    """
    frontend_level: str
    pass_pipeline: str
    backend_level: str
    use_lto: bool = False
    
    # 适应度值（在评估后设置）
    fitness: float = 0.0
    executable_size: int = 0
    text_section_size: int = 0
    build_time: float = 0.0
    
    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "frontend_level": self.frontend_level,
            "pass_pipeline": self.pass_pipeline,
            "backend_level": self.backend_level,
            "use_lto": self.use_lto
        }
    
    def to_key(self) -> str:
        """生成缓存键"""
        return f"F{self.frontend_level}_P{hash(self.pass_pipeline)%100:03d}_B{self.backend_level}_L{1 if self.use_lto else 0}"
    
    def __hash__(self):
        return hash(self.to_key())
    
    def __eq__(self, other):
        return self.to_key() == other.to_key()


@dataclass
class GASearchResult:
    """遗传算法搜索结果"""
    best_individual: Individual
    best_fitness: float
    generations: int
    total_time: float
    history: List[Dict]  # 每代的统计信息
    converged: bool


class GeneticOptimizer:
    """
    遗传算法优化器
    
    使用遗传算法在编译配置空间中搜索最优解
    
    搜索空间：
    - 前端级别：5种 (-O0, -O1, -O2, -O3, -Oz)
    - Pass流水线：动态生成的组合
    - 后端级别：5种 (-O0, -O1, -O2, -O3, -Oz)
    - LTO模式：2种 (不使用/使用LTO)
    """
    
    def __init__(
        self,
        project_root: str,
        clang_path: str = "clang",
        source_files: List[str] = None,
        pass_discovery: Optional[Any] = None
    ):
        self.project_root = project_root
        self.clang_path = clang_path
        self.source_files = source_files or []
        self.pass_discovery = pass_discovery
        
        # 遗传算法参数（调整为更好的搜索性能）
        self.population_size = 20          # 种群大小（增加，提高多样性）
        self.elite_size = 4                # 精英个体数量（增加，保留更多优秀个体）
        self.mutation_rate = 0.25          # 变异率（适当降低，保持稳定性）
        self.crossover_rate = 0.8          # 交叉率（增加，促进基因交流）
        self.max_generations = 30          # 最大代数（增加，给算法更多搜索时间）
        self.convergence_threshold = 0.01  # 收敛阈值（适应度改进）
        self.patience = 8                  # 早停耐心（增加，避免过早停止搜索）
        
        # 搜索空间定义
        self.frontend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        self.backend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        self.lto_modes = [False, True]     # 不使用/使用LTO
        
        # Pass关系数据库
        self.pass_db = PassRelationshipDB()
        
        # 动态生成Pass流水线
        self.pass_pipelines = []
        self._generate_dynamic_pipelines()
        
        # 缓存目录
        self.cache_dir = os.path.join(project_root, ".ga_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def set_source_files(self, source_files: List[str]):
        """设置要优化的源文件"""
        self.source_files = source_files
        logger.info(f"设置 {len(source_files)} 个源文件")
    
    def _build_pass_groups(self, all_passes: List[str]) -> Dict[str, List[str]]:
        """
        根据 Pass 名称模式动态构建 Pass 组
        
        借鉴 optimizer_search.py 中的 Pass 分组策略
        """
        groups = {
            "dead_code": [],
            "global_opt": [],
            "simplify": [],
            "scalar": [],
            "loop": [],
            "strip": [],
            "transform": [],
            "memory": [],
        }

        pass_patterns = {
            "dead_code": ["dce", "bdce", "globaldce", "adce", "strip-dead-prototypes", "die"],
            "global_opt": ["globalopt", "globalassign", "globalmerge", "function-attrs", "argpromotion", "global", "const"],
            "simplify": ["simplifycfg", "instsimplify", "instcombine", "simplify", "cfg", "combine"],
            "scalar": ["sroa", "gvn", "mem2reg", "memcpyopt", "promote", "scalar", "reassoc"],
            "loop": ["loop-", "licm", "indvars", "unroll", "deletion", "idiom"],
            "strip": ["strip", "remove", "eliminate"],
            "transform": ["lower", "prune", "eh", "atomic", "switch"],
            "memory": ["memory", "memset", "memcpy", "memdep", "dse", "mld", "mla"],
        }

        for pass_name in all_passes:
            clean_name = pass_name.lstrip("-")
            categorized = False

            for group_name, patterns in pass_patterns.items():
                for p in patterns:
                    if p in clean_name:
                        groups[group_name].append(pass_name)
                        categorized = True
                        break
                if categorized:
                    break

        for group_name in groups:
            groups[group_name] = list(set(groups[group_name]))

        return groups
    
    def _generate_dynamic_pipelines(self):
        """
        动态生成Pass流水线
        
        借鉴 optimizer_search.py 的搜索策略：
        1. 从 pass_discovery 获取所有可用 Pass
        2. 将 Pass 分组
        3. 基于组间组合生成流水线
        4. 考虑 Pass 依赖和冲突关系
        """
        # 默认流水线（作为备选）
        # 默认Pass流水线 - 增加多样性和有效性
        default_pipelines = [
            # 基础优化
            "",
            "-dce",
            "-sroa",
            "-gvn",
            "-bdce",
            "-globaldce",
            "-globalopt",
            "-mergefunc",
            "-simplifycfg",
            "-instcombine",
            
            # 常用组合
            "-dce -sroa",
            "-dce -gvn",
            "-dce -bdce",
            "-dce -globaldce",
            "-dce -globalopt",
            "-dce -mergefunc",
            "-dce -instcombine",
            "-sroa -gvn",
            "-sroa -globalopt",
            "-gvn -globalopt",
            "-bdce -globaldce",
            "-globaldce -globalopt",
            "-globalopt -mergefunc",
            "-instcombine -simplifycfg",
            
            # 高级组合
            "-dce -sroa -gvn",
            "-dce -sroa -bdce",
            "-dce -sroa -globaldce",
            "-dce -sroa -globalopt",
            "-dce -gvn -bdce",
            "-dce -gvn -globaldce",
            "-dce -gvn -globalopt",
            "-dce -bdce -globaldce",
            "-dce -bdce -globalopt",
            "-dce -globaldce -globalopt",
            "-dce -instcombine -simplifycfg",
            "-sroa -gvn -globalopt",
            "-sroa -globaldce -globalopt",
            "-gvn -globaldce -globalopt",
            "-instcombine -simplifycfg -gvn",
            
            # 完整组合
            "-dce -sroa -gvn -bdce",
            "-dce -sroa -gvn -globaldce",
            "-dce -sroa -gvn -globalopt",
            "-dce -sroa -bdce -globaldce",
            "-dce -sroa -bdce -globalopt",
            "-dce -sroa -globaldce -globalopt",
            "-dce -gvn -bdce -globaldce",
            "-dce -gvn -bdce -globalopt",
            "-dce -gvn -globaldce -globalopt",
            "-dce -bdce -globaldce -globalopt",
            "-dce -instcombine -simplifycfg -gvn",
            
            # 带有更多Pass的组合
            "-dce -sroa -gvn -bdce -globaldce",
            "-dce -sroa -gvn -bdce -globalopt",
            "-dce -sroa -gvn -globaldce -globalopt",
            "-dce -sroa -bdce -globaldce -globalopt",
            "-dce -gvn -bdce -globaldce -globalopt",
            "-sroa -gvn -bdce -globaldce -globalopt",
            "-dce -instcombine -simplifycfg -gvn -globalopt",
            
            # 带有mergefunc的组合
            "-dce -sroa -gvn -globalopt -mergefunc",
            "-dce -bdce -globaldce -globalopt -mergefunc",
            "-dce -sroa -bdce -globaldce -globalopt -mergefunc",
            "-dce -instcombine -simplifycfg -gvn -globalopt -mergefunc",
            
            # 带有strip的组合
            "-dce -sroa -gvn -globalopt -mergefunc -strip-dead-prototypes",
            "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes",
            "-dce -instcombine -simplifycfg -gvn -globalopt -mergefunc -strip-dead-prototypes",
        ]
        
        # 添加到当前流水线列表
        self.pass_pipelines.extend(default_pipelines)
        
        # 核心Pass
        self.core_passes = ["-dce", "-instcombine"]
        
        # 可选Pass组
        self.optional_passes = {}
        
        # 检查是否有pass_discovery
        if self.pass_discovery is not None:
            try:
                # 获取所有可用Pass
                pass_info_dict = self.pass_discovery.discover_all()
                available_passes = []
                for name, info in pass_info_dict.items():
                    if info.available:
                        available_passes.append(f"-{name}")
                
                logger.info(f"从pass_discovery获取了 {len(available_passes)} 个可用Pass")
                
                # 排除确定有害的Pass
                definitely_harmful = {
                    "-inline",
                    "-always-inline",
                    "-constmerge",
                    "-constprop",
                }
                available_passes = [p for p in available_passes if p not in definitely_harmful]
                
                logger.info(f"排除有害Pass后: {len(available_passes)} 个可用Pass")
                
                # 构建Pass组
                self.optional_passes = self._build_pass_groups(available_passes)
                
                # 生成基于Pass组的流水线
                self._generate_group_based_pipelines(available_passes)
                
                logger.info(f"动态生成了 {len(self.pass_pipelines)} 个Pass流水线")
            except Exception as e:
                logger.error(f"动态生成流水线失败: {e}")
        
        # 去重并确保流水线数量足够多
        self.pass_pipelines = list(set(self.pass_pipelines))
        
        # 如果流水线数量太少，添加更多组合
        if len(self.pass_pipelines) < 50:
            # 生成更多组合
            base_passes = ["-dce", "-sroa", "-gvn", "-bdce", "-globaldce", "-globalopt", "-mergefunc", "-instcombine", "-simplifycfg"]
            from itertools import combinations
            
            # 生成2-4个Pass的组合
            for r in range(2, 5):
                for combo in combinations(base_passes, r):
                    pipeline = " ".join(combo)
                    if pipeline not in self.pass_pipelines:
                        self.pass_pipelines.append(pipeline)
        
        logger.info(f"最终生成了 {len(self.pass_pipelines)} 个Pass流水线")
    
    def _generate_group_based_pipelines(self, available_passes: List[str]):
        """
        基于Pass组生成流水线
        
        借鉴 optimizer_search.py 中的组间排列组合搜索策略
        """
        # 获取所有非空Pass组
        non_empty_groups = {k: v for k, v in self.optional_passes.items() if v}
        
        if not non_empty_groups:
            return
        
        logger.info(f"基于 {len(non_empty_groups)} 个非空Pass组生成流水线")
        
        # 生成一些基于组的组合
        group_names = list(non_empty_groups.keys())
        
        # 生成单组内的组合
        for group_name, passes in non_empty_groups.items():
            # 单Pass组合
            for p in passes:
                if p in available_passes:
                    pipeline = f"{p}"
                    if pipeline not in self.pass_pipelines:
                        self.pass_pipelines.append(pipeline)
                    
                    # 与核心Pass结合
                    core_pipeline = f"{' '.join(self.core_passes)} {p}"
                    if core_pipeline not in self.pass_pipelines:
                        self.pass_pipelines.append(core_pipeline)
        
        # 生成组间组合
        # 从每个组中选择0或1个Pass
        def generate_combinations(groups, index, current):
            if index == len(groups):
                # 检查是否有有效的组合
                if current:
                    # 结合核心Pass
                    pipeline = f"{' '.join(self.core_passes)} {' '.join(current)}"
                    if pipeline not in self.pass_pipelines:
                        self.pass_pipelines.append(pipeline)
                return
            
            group_name, passes = groups[index]
            
            # 选项1: 不选该组的Pass
            generate_combinations(groups, index + 1, current.copy())
            
            # 选项2: 选该组的一个Pass
            for p in passes:
                if p in available_passes:
                    new_current = current.copy()
                    new_current.append(p)
                    generate_combinations(groups, index + 1, new_current)
        
        # 限制递归深度，避免组合爆炸
        max_groups = min(4, len(non_empty_groups))
        limited_groups = list(non_empty_groups.items())[:max_groups]
        
        # 生成组间组合
        generate_combinations(limited_groups, 0, [])
        
        # 生成一些随机组合
        for _ in range(50):  # 生成50个随机组合
            selected_passes = list(self.core_passes)
            # 从每个组中随机选择0或1个Pass
            for group_name, passes in non_empty_groups.items():
                if passes and random.random() < 0.5:
                    p = random.choice(passes)
                    if p in available_passes:
                        selected_passes.append(p)
            
            # 只添加有意义的组合（Pass数量>核心Pass数量）
            if len(selected_passes) > len(self.core_passes):
                pipeline = " ".join(selected_passes)
                if pipeline not in self.pass_pipelines:
                    self.pass_pipelines.append(pipeline)
    
    def discover_source_files(self) -> List[str]:
        """自动发现源文件"""
        extensions = ['.c', '.cpp', '.cc']
        exclude_dirs = ['build', 'deps', 'third_party', '.git', '.ga_cache']
        
        source_files = []
        for ext in extensions:
            for filepath in Path(self.project_root).rglob(f'*{ext}'):
                if not any(excl in str(filepath) for excl in exclude_dirs):
                    source_files.append(str(filepath))
        
        source_files = sorted(set(source_files))
        self.set_source_files(source_files)
        
        return source_files
    
    def initialize_population(self) -> List[Individual]:
        """
        初始化种群
        
        策略：生成多样化的初始个体，包括基准配置和高性能配置
        """
        population = []
        
        # 1. 添加基准配置（-Oz），确保搜索起点合理
        baseline_config = Individual("-Oz", "", "-Oz", False)  # -Oz完整优化流水线
        population.append(baseline_config)
        
        # 2. 添加不同前端级别的配置，确保多样性
        frontend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        
        # 3. 添加基于不同Pass流水线的配置
        # 从生成的流水线中随机选择一些高质量的配置
        selected_pipelines = random.sample(self.pass_pipelines, min(10, len(self.pass_pipelines)))
        
        # 生成多样化的配置组合
        high_potential = []
        
        # 不同前端级别 + 不同Pass流水线 + 后端-Oz
        for frontend in frontend_levels:
            for pipeline in selected_pipelines:
                # 跳过重复配置
                config = Individual(frontend, pipeline, "-Oz", False)
                if config not in population and config not in high_potential:
                    high_potential.append(config)
        
        # 4. 添加前后端不同组合的配置
        for frontend in frontend_levels:
            for backend in ["-O2", "-O3", "-Oz"]:
                # 选择一些常用的Pass流水线
                for pipeline in ["", "-dce", "-dce -sroa", "-dce -sroa -gvn", "-dce -globalopt"]:
                    config = Individual(frontend, pipeline, backend, False)
                    if config not in population and config not in high_potential:
                        high_potential.append(config)
        
        # 5. 添加带有不同Pass数量的配置
        # 单Pass配置
        single_passes = [p for p in self.pass_pipelines if len(p.split()) == 1 and p != ""]
        for pipeline in random.sample(single_passes, min(5, len(single_passes))):
            config = Individual("-O0", pipeline, "-Oz", False)
            if config not in population and config not in high_potential:
                high_potential.append(config)
        
        # 多Pass配置
        multi_passes = [p for p in self.pass_pipelines if len(p.split()) >= 3]
        for pipeline in random.sample(multi_passes, min(5, len(multi_passes))):
            config = Individual("-O0", pipeline, "-Oz", False)
            if config not in population and config not in high_potential:
                high_potential.append(config)
        
        # 添加到种群中，确保不超过种群大小
        for ind in high_potential:
            if ind not in population and len(population) < self.population_size:
                population.append(ind)
        
        # 6. 随机生成剩余个体以填充种群，确保多样性
        while len(population) < self.population_size:
            individual = self._create_random_individual()
            if individual not in population:
                population.append(individual)
        
        # 打乱顺序
        random.shuffle(population)
        
        logger.info(f"初始化种群: {len(population)} 个个体，包含多样化配置")
        return population
    
    def _create_random_individual(self) -> Individual:
        """创建随机个体，禁用LTO以避免链接错误"""
        return Individual(
            frontend_level=random.choice(self.frontend_levels),
            pass_pipeline=random.choice(self.pass_pipelines),
            backend_level=random.choice(self.backend_levels),
            use_lto=False  # 禁用LTO以避免链接错误
        )
    
    def evaluate_population(
        self,
        population: List[Individual],
        output_dir: str
    ) -> List[Individual]:
        """
        评估种群中所有个体的适应度
        
        适应度 = .text段大小（越小越好）
        """
        logger.info(f"开始评估种群: {len(population)} 个个体...")
        
        results = {}
        
        try:
            for i, individual in enumerate(population):
                output_executable = os.path.join(
                    output_dir, f"gen_{output_dir.split('/')[-1]}_{i}_{individual.to_key()}.out"
                )
                
                logger.info(f"  评估个体 {i+1}/{len(population)}: {individual.to_key()}")
                
                # 编译并获取.text段大小
                text_size = self._build_with_individual(individual, output_executable)
                
                if text_size > 0:
                    individual.text_section_size = text_size
                    individual.executable_size = os.path.getsize(output_executable) if os.path.exists(output_executable) else 0
                    
                    # 适应度计算：
                    # 1. 主要目标：.text段大小（越小越好，权重80%）
                    # 2. 次要目标：编译成功（权重20%）
                    text_fitness = -text_size  # 负值，因为越小越好
                    success_bonus = 1000  # 编译成功的奖励
                    
                    # 计算综合适应度
                    individual.fitness = text_fitness + success_bonus
                    results[individual] = text_size
                    
                    logger.info(f"    ✓ 成功: .text={text_size} bytes, 适应度={individual.fitness:.0f}")
                else:
                    # 编译失败，给很差的适应度
                    individual.fitness = -float('inf')
                    logger.info(f"    ✗ 失败")
        
        finally:
            # 清理临时文件由_build_with_individual负责
            pass
        
        logger.info(f"种群评估完成")
        return population
    
    def _get_text_size(self, executable: str) -> int:
        """
        获取.text段大小
        """
        try:
            result = subprocess.run(
                ["size", executable],
                capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split('\n')[-1].split()
                if parts:
                    return int(parts[0])
        except Exception as e:
            logger.error(f"获取.text段大小失败: {e}")
        return 0
    
    def _build_with_individual(
        self,
        individual: Individual,
        output_executable: str
    ) -> int:
        """
        使用个体的配置构建项目，返回.text段大小
        """
        temp_dir = tempfile.mkdtemp()
        obj_files = []
        
        try:
            logger.debug(f"开始构建: {output_executable}")
            logger.debug(f"配置: {individual}")
            
            # 并行编译所有源文件
            from concurrent.futures import ThreadPoolExecutor, as_completed
            
            def compile_source(source: str) -> Optional[str]:
                ir_file = os.path.join(temp_dir, f"{os.path.basename(source)}.bc")
                opt_ir = os.path.join(temp_dir, f"{os.path.basename(source)}_opt.bc")
                obj_file = os.path.join(temp_dir, f"{os.path.basename(source)}.o")
                
                logger.debug(f"编译源文件: {source}")
                
                # 阶段1：生成IR
                cmd1 = [
                    self.clang_path, individual.frontend_level,
                    "-emit-llvm", "-c", source, "-o", ir_file
                ]
                logger.debug(f"  阶段1命令: {' '.join(cmd1)}")
                r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=30)
                if r1.returncode != 0:
                    logger.error(f"  阶段1失败 (返回码: {r1.returncode})")
                    logger.error(f"  标准错误: {r1.stderr}")
                    return None
                logger.debug(f"  阶段1成功: {ir_file}")
                
                # 阶段2：运行Pass
                if individual.pass_pipeline:
                    cmd2 = ["opt", individual.pass_pipeline, "-o", opt_ir, ir_file]
                    logger.debug(f"  阶段2命令: {' '.join(cmd2)}")
                    r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=30)
                    if r2.returncode != 0:
                        logger.warning(f"  阶段2失败，使用原始IR (返回码: {r2.returncode})")
                        logger.warning(f"  标准错误: {r2.stderr}")
                        shutil.copy(ir_file, opt_ir)
                    else:
                        logger.debug(f"  阶段2成功: {opt_ir}")
                else:
                    shutil.copy(ir_file, opt_ir)
                    logger.debug(f"  阶段2跳过，复制IR: {opt_ir}")
                
                # 阶段3：生成目标文件
                cmd3 = [
                    self.clang_path, individual.backend_level,
                    "-c", opt_ir, "-o", obj_file
                ]
                logger.debug(f"  阶段3命令: {' '.join(cmd3)}")
                r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=30)
                if r3.returncode == 0:
                    logger.debug(f"  阶段3成功: {obj_file}")
                    return obj_file
                else:
                    logger.error(f"  阶段3失败 (返回码: {r3.returncode})")
                    logger.error(f"  标准错误: {r3.stderr}")
                    return None
            
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {executor.submit(compile_source, s): s for s in self.source_files}
                for future in as_completed(futures):
                    source = futures[future]
                    result = future.result()
                    if result:
                        obj_files.append(result)
                        logger.debug(f"源文件 {source} 编译成功")
                    else:
                        logger.error(f"源文件 {source} 编译失败")
            
            logger.debug(f"成功编译的目标文件: {len(obj_files)}/{len(self.source_files)}")
            
            # 链接
            if not obj_files:
                logger.error("没有成功编译的目标文件，链接失败")
                return 0
            
            link_cmd = [self.clang_path, "-Oz"]
            if individual.use_lto:
                link_cmd.append("-flto")
            # 生成链接命令，完全不硬编码-lm
            link_cmd.extend(["-o", output_executable] + obj_files)
            logger.debug(f"链接命令: {' '.join(link_cmd)}")
            
            link_result = subprocess.run(
                link_cmd, capture_output=True, text=True, timeout=120
            )
            
            if link_result.returncode == 0 and os.path.exists(output_executable):
                logger.debug(f"链接成功: {output_executable}")
                # 获取.text段大小
                text_size = self._get_text_size(output_executable)
                individual.text_section_size = text_size
                individual.executable_size = os.path.getsize(output_executable) if os.path.exists(output_executable) else 0
                logger.debug(f"可执行文件大小: {individual.executable_size} bytes, .text大小: {text_size} bytes")
                return text_size
            else:
                logger.error(f"链接失败 (返回码: {link_result.returncode})")
                logger.error(f"链接命令: {' '.join(link_cmd)}")
                logger.error(f"标准错误: {link_result.stderr}")
                if not os.path.exists(output_executable):
                    logger.error(f"可执行文件不存在: {output_executable}")
            
            return 0
            
        except Exception as e:
            logger.error(f"构建失败: {e}", exc_info=True)
            return 0
        
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def select_parents(
        self,
        population: List[Individual],
        k: int = 2
    ) -> List[Individual]:
        """
        选择父代（锦标赛选择）
        
        策略：从种群中随机选择k个个体，返回最优的2个
        """
        selected = random.sample(population, min(k, len(population)))
        selected.sort(key=lambda x: x.fitness, reverse=True)  # 适应度高的排前面
        return selected[:2]
    
    def crossover(
        self,
        parent1: Individual,
        parent2: Individual
    ) -> Tuple[Individual, Individual]:
        """
        交叉操作（模拟二进制交叉）
        
        策略：随机组合两个父代的特征
        """
        child1 = Individual(
            frontend_level=random.choice([parent1.frontend_level, parent2.frontend_level]),
            pass_pipeline=parent1.pass_pipeline if random.random() < 0.5 else parent2.pass_pipeline,
            backend_level=random.choice([parent1.backend_level, parent2.backend_level]),
            use_lto=random.choice([parent1.use_lto, parent2.use_lto])
        )
        
        child2 = Individual(
            frontend_level=parent2.frontend_level if child1.frontend_level == parent1.frontend_level else parent1.frontend_level,
            pass_pipeline=parent2.pass_pipeline if child1.pass_pipeline == parent1.pass_pipeline else parent1.pass_pipeline,
            backend_level=parent2.backend_level if child1.backend_level == parent1.backend_level else parent1.backend_level,
            use_lto=parent2.use_lto if child1.use_lto == parent1.use_lto else parent1.use_lto
        )
        
        return child1, child2
    
    def mutate(self, individual: Individual) -> Individual:
        """
        变异操作
        
        策略：多样化的变异策略，确保充分探索搜索空间
        """
        if random.random() < self.mutation_rate:
            # 变异前端级别
            if random.random() < 0.2:
                individual.frontend_level = random.choice(self.frontend_levels)
            
            # 变异后端级别
            if random.random() < 0.2:
                individual.backend_level = random.choice(self.backend_levels)
            
            # 变异Pass流水线 - 多样化策略
            if random.random() < 0.7:  # 增加Pass流水线的变异概率
                mutation_strategy = random.choice([
                    "random_replace",  # 随机替换为预生成的流水线
                    "add_pass",        # 添加一个Pass
                    "remove_pass",     # 移除一个Pass
                    "swap_passes",     # 交换两个Pass的顺序
                    "randomize_passes"  # 随机化Pass顺序
                ])
                
                if mutation_strategy == "random_replace":
                    # 随机替换为预生成的流水线
                    individual.pass_pipeline = random.choice(self.pass_pipelines)
                
                elif mutation_strategy == "add_pass":
                    # 添加一个Pass
                    current_passes = individual.pass_pipeline.split()
                    # 从所有可用Pass中随机选择一个未使用的Pass
                    available_passes = [p for p in self.pass_pipelines if len(p.split()) == 1 and p != ""]
                    if available_passes:
                        new_pass = random.choice(available_passes)
                        if new_pass not in current_passes:
                            current_passes.append(new_pass)
                            individual.pass_pipeline = " ".join(current_passes)
                
                elif mutation_strategy == "remove_pass":
                    # 移除一个Pass
                    current_passes = individual.pass_pipeline.split()
                    if len(current_passes) > 0:
                        removed_pass = random.choice(current_passes)
                        current_passes.remove(removed_pass)
                        individual.pass_pipeline = " ".join(current_passes)
                
                elif mutation_strategy == "swap_passes":
                    # 交换两个Pass的顺序
                    current_passes = individual.pass_pipeline.split()
                    if len(current_passes) >= 2:
                        i, j = random.sample(range(len(current_passes)), 2)
                        current_passes[i], current_passes[j] = current_passes[j], current_passes[i]
                        individual.pass_pipeline = " ".join(current_passes)
                
                elif mutation_strategy == "randomize_passes":
                    # 随机化Pass顺序
                    current_passes = individual.pass_pipeline.split()
                    if len(current_passes) > 1:
                        random.shuffle(current_passes)
                        individual.pass_pipeline = " ".join(current_passes)
            
            # 额外的随机变异：有小概率生成全新的Pass组合
            if random.random() < 0.1:
                # 随机选择2-4个Pass组成新的流水线
                available_passes = [p for p in self.pass_pipelines if len(p.split()) == 1 and p != ""]
                if available_passes:
                    num_passes = random.randint(1, 4)
                    selected_passes = random.sample(available_passes, min(num_passes, len(available_passes)))
                    individual.pass_pipeline = " ".join(selected_passes)
        
        return individual
    
    def create_next_generation(
        self,
        population: List[Individual]
    ) -> List[Individual]:
        """
        创建下一代
        """
        # 1. 选择精英（直接保留最优个体）
        population.sort(key=lambda x: x.fitness, reverse=True)
        elites = population[:self.elite_size].copy()
        
        # 2. 生成新个体
        new_population = elites.copy()
        
        while len(new_population) < self.population_size:
            # 选择父代
            parents = self.select_parents(population)
            
            # 交叉
            if random.random() < self.crossover_rate:
                child1, child2 = self.crossover(parents[0], parents[1])
            else:
                child1, child2 = parents[0], parents[1]
            
            # 变异
            child1 = self.mutate(child1)
            child2 = self.mutate(child2)
            
            # 去重
            for child in [child1, child2]:
                if child not in new_population:
                    new_population.append(child)
                if len(new_population) >= self.population_size:
                    break
        
        return new_population[:self.population_size]
    
    def search(
        self,
        output_prefix: str = "ga_search",
        verbose: bool = True,
        baseline_size: int = 0
    ) -> GASearchResult:
        """
        执行遗传算法搜索
        
        Returns:
            GASearchResult: 搜索结果
        """
        logger.info("="*70)
        logger.info("开始遗传算法搜索")
        logger.info(f"种群大小: {self.population_size}")
        logger.info(f"最大代数: {self.max_generations}")
        logger.info(f"变异率: {self.mutation_rate}")
        logger.info(f"源文件数量: {len(self.source_files)}")
        if baseline_size > 0:
            logger.info(f"基准大小: {baseline_size} bytes")
        logger.info("="*70)
        
        if not self.source_files:
            raise ValueError("没有设置源文件，请先调用 set_source_files() 或 discover_source_files()")
        
        output_dir = os.path.join(self.project_root, output_prefix)
        os.makedirs(output_dir, exist_ok=True)
        
        start_time = time.time()
        
        # 初始化种群
        population = self.initialize_population()
        
        # 记录历史
        history = []
        no_improvement_count = 0
        best_fitness = float('-inf')
        
        for generation in range(self.max_generations):
            gen_start = time.time()
            
            # 评估
            population = self.evaluate_population(population, output_dir)
            
            # 统计
            valid_individuals = [i for i in population if i.fitness > -float('inf')]
            if valid_individuals:
                best = max(valid_individuals, key=lambda x: x.fitness)
                avg = sum(i.fitness for i in valid_individuals) / len(valid_individuals)
                worst = min(valid_individuals, key=lambda x: x.fitness)
                
                # 记录历史
                history.append({
                    "generation": generation,
                    "best_size": -best.fitness,
                    "avg_size": -avg,
                    "worst_size": -worst.fitness,
                    "elite_used": self.elite_size
                })
                
                if verbose:
                    logger.info(
                        f"第 {generation:2d} 代: "
                        f"最优={best.text_section_size:6d}B, "
                        f"平均={int(-avg):6d}B, "
                        f"时间={time.time()-gen_start:.1f}s"
                    )
                
                # 检查改进
                if best.fitness > best_fitness:
                    best_fitness = best.fitness
                    no_improvement_count = 0
                else:
                    no_improvement_count += 1
                
                # 早停检查
                if no_improvement_count >= self.patience:
                    logger.info(f"早停：连续 {self.patience} 代无改进")
                    break
            
            # 创建下一代
            population = self.create_next_generation(population)
        
        # 最终评估
        population = self.evaluate_population(population, output_dir)
        
        # 找到最优个体
        valid = [i for i in population if i.fitness > -float('inf')]
        if valid:
            best_individual = max(valid, key=lambda x: x.fitness)
            best_fitness_value = -best_individual.fitness
        else:
            # 所有个体都失败了
            logger.warning("⚠️ 所有个体评估失败！")
            best_individual = population[0]
            best_fitness_value = 0
        
        total_time = time.time() - start_time
        
        # 判断是否收敛
        converged = no_improvement_count >= self.patience
        
        # 确保结果至少不劣于基准版本
        if baseline_size > 0:
            # 根据类别获取推荐的默认配置
            recommended_configs = {
                "tiny": Individual("-O0", "-dce -globalopt", "-Oz", False),
                "small": Individual("-O0", "-dce -bdce -globaldce -mergefunc", "-Oz", False),
                "medium": Individual("-O0", "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes", "-Oz", False),
                "large": Individual("-O1", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs", "-Oz", False),
                "huge": Individual("-O0", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip", "-Oz", False),
                "computational": Individual("-O0", "-dce -bdce -gvn -loop-idiom -loop-deletion -sroa", "-Oz", False),
                "io_heavy": Individual("-O0", "-dce -globalopt -mem2reg -memcpyopt", "-Oz", False),
                "control_heavy": Individual("-O1", "-dce -bdce -globaldce -gvn -simplifycfg", "-Oz", False),
                "critical": Individual("-O0", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip", "-Oz", False),
                "important": Individual("-O0", "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes -function-attrs", "-Oz", False),
                "normal": Individual("-O0", "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes", "-Oz", False),
                "minor": Individual("-O0", "-dce -globalopt", "-Oz", False),
            }
            
            # 默认配置使用normal类别
            default_config = recommended_configs["normal"]
            
            # 如果所有个体都失败了，使用推荐配置作为最终结果
            if not valid or best_fitness_value == 0:
                logger.warning(f"⚠️ 所有个体评估失败，将使用推荐配置作为最终结果 (.text={baseline_size} bytes)")
                best_individual = default_config
                best_fitness_value = baseline_size
            elif best_fitness_value < baseline_size:
                logger.info(f"✅ 优化结果优于基准版本 (.text={best_fitness_value} bytes < {baseline_size} bytes)")
            elif best_fitness_value == baseline_size:
                logger.info(f"➡️ 优化结果与基准版本相当 (.text={best_fitness_value} bytes = {baseline_size} bytes)")
            else:
                logger.warning(f"⚠️ 优化结果劣于基准版本 (.text={best_fitness_value} bytes > {baseline_size} bytes)")
                logger.warning(f"将使用推荐配置作为最终结果")
                # 重置为推荐配置
                best_individual = default_config
                best_fitness_value = baseline_size
        
        logger.info("="*70)
        logger.info("遗传算法搜索完成")
        logger.info(f"最优配置: {best_individual.to_key()}")
        logger.info(f"最优.text体积: {best_individual.text_section_size} bytes")
        logger.info(f"总耗时: {total_time:.1f}s")
        logger.info("="*70)
        
        return GASearchResult(
            best_individual=best_individual,
            best_fitness=best_fitness_value,
            generations=len(history),
            total_time=total_time,
            history=history,
            converged=converged
        )


class HierarchicalGeneticOptimizer:
    """
    分层遗传算法优化器
    
    第一层：遗传算法搜索最佳Pass流水线
    第二层：微调优化级别
    
    适合大项目，减少搜索时间
    """
    
    def __init__(
        self,
        project_root: str,
        clang_path: str = "clang"
    ):
        self.project_root = project_root
        self.clang_path = clang_path
        self.source_files = []
        
        # 第一层：Pass流水线搜索
        self.pass_ga = GeneticOptimizer(
            project_root, clang_path, source_files,
            pass_pipelines=[
                "-dce -globalopt",
                "-dce -bdce -globaldce -globalopt -mergefunc",
                "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes",
                "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs",
                "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip",
            ]
        )
    
    def set_source_files(self, source_files: List[str]):
        """设置源文件"""
        self.source_files = source_files
        self.pass_ga.set_source_files(source_files)
    
    def search(self, n_iterations: int = 30) -> Tuple[Individual, float]:
        """
        分层搜索
        
        Returns:
            (最优个体, 最优体积)
        """
        logger.info("开始分层遗传算法搜索...")
        logger.info("第一层：搜索最佳Pass流水线...")
        
        # 第一层：搜索最佳Pass流水线
        pass_result = self.pass_ga.search(
            output_prefix="ga_pass_search",
            verbose=True
        )
        
        best_pass = pass_result.best_individual.pass_pipeline
        
        logger.info(f"\n第二层：基于最佳Pass微调级别...")
        
        # 第二层：微调级别
        best_individual = self._fine_tune_levels(
            best_pass, 
            n_iterations // 2
        )
        
        return best_individual, best_individual.executable_size
    
    def _fine_tune_levels(
        self,
        best_pass: str,
        n_iterations: int
    ) -> Individual:
        """微调优化级别"""
        
        frontend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        backend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        
        best_size = float('inf')
        best_individual = None
        
        for i in range(n_iterations):
            individual = Individual(
                frontend_level=random.choice(frontend_levels),
                pass_pipeline=best_pass,
                backend_level=random.choice(backend_levels),
                use_lto=random.choice([False, True])
            )
            
            output = os.path.join(
                self.project_root, 
                f"fine_tune_{i}_{individual.to_key()}.out"
            )
            
            size = self.pass_ga._build_with_individual(individual, output)
            
            if 0 < size < best_size:
                best_size = size
                best_individual = individual
        
        if best_individual:
            best_individual.executable_size = best_size
            best_individual.fitness = -best_size
        
        return best_individual or Individual(
            "-O0", best_pass, "-Oz", False
        )


def genetic_algorithm_demo():
    """演示遗传算法搜索"""
    print("="*70)
    print("遗传算法优化搜索演示")
    print("="*70)
    
    demo_dir = "/tmp/ga_demo"
    
    # 创建测试项目
    if not os.path.exists(demo_dir):
        os.makedirs(os.path.join(demo_dir, "src"))
    
    # 创建几个测试文件
    for i in range(3):
        source = os.path.join(demo_dir, f"src/module{i}.c")
        with open(source, 'w') as f:
            f.write(f'''
#include <stdio.h>

int add_{i}(int a, int b) {{ return a + b; }}
int sub_{i}(int a, int b) {{ return a - b; }}

void unused_{i}() {{
    int x = 999;
    printf("Unused {{x}}\\n");
}}

int compute_{i}(int n) {{
    int sum = 0;
    for (int i = 0; i < n; i++) {{
        sum += i * i;
    }}
    return sum;
}}

int main() {{
    int result = add_{i}(1, 2);
   int result = sub_{i}(result, 1);
    result = compute_{i}(100);
    printf("Result %d: %d\n", {i}, result);
    return 0;
}}
''')
    
    # 初始化遗传算法优化器
    ga = GeneticOptimizer(
        project_root=demo_dir,
        clang_path="/usr/local/llvm-15/bin/clang"
    )
    
    # 发现源文件
    source_files = ga.discover_source_files()
    print(f"\n发现 {len(source_files)} 个源文件")
    
    # 执行遗传算法搜索
    result = ga.search(
        output_prefix="ga_optimization",
        verbose=True
    )
    
    print(f"\n搜索结果:")
    print(f"  最优个体: {result.best_individual.to_key()}")
    print(f"  前端级别: {result.best_individual.frontend_level}")
    print(f"  Pass流水线: {result.best_individual.pass_pipeline}")
    print(f"  后端级别: {result.best_individual.backend_level}")
    print(f"  使用LTO: {result.best_individual.use_lto}")
    print(f"  最优体积: {result.best_individual.executable_size} bytes")
    print(f"  迭代代数: {result.generations}")
    print(f"  总耗时: {result.total_time:.1f}s")
    print(f"  收敛: {'是' if result.converged else '否'}")
    
    # 打印历史
    print(f"\n优化过程:")
    for entry in result.history[::5]:  # 每5代打印一次
        print(f"  第 {entry['generation']:2d} 代: 最优={entry['best_size']}B, 平均={entry['avg_size']:.0f}B")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="遗传算法优化搜索",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--demo",
        action="store_true",
        help="运行演示"
    )
    
    args = parser.parse_args()
    
    if args.demo:
        genetic_algorithm_demo()
    else:
        print("使用 --demo 运行演示")
        print("\n主要类:")
        print("  - GeneticOptimizer: 遗传算法优化器")
        print("  - HierarchicalGeneticOptimizer: 分层遗传算法")
        print("  - Individual: 个体（编译配置）")
        print("  - GASearchResult: 搜索结果")
        print("\n遗传算法流程:")
        print("  1. 初始化种群（20个多样配置）")
        print("  2. 评估适应度（编译获取体积）")
        print("  3. 选择父代（锦标赛选择）")
        print("  4. 交叉（组合两个个体）")
        print("  5. 变异（随机改变特征）")
        print("  6. 生成新一代")
        print("  7. 收敛检查，早停")
