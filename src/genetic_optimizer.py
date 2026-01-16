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

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.global_optimizer import (
    CompileConfig,
    ProjectBuildResult,
    FileCompileResult,
)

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
    
    def to_config(self) -> CompileConfig:
        """转换为CompileConfig"""
        return CompileConfig(
            frontend_level=self.frontend_level,
            pass_pipeline=self.pass_pipeline,
            backend_level=self.backend_level,
            use_lto=self.use_lto
        )
    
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
    - Pass流水线：预定义组合
    - 后端级别：5种
    - LTO模式：3种
    """
    
    def __init__(
        self,
        project_root: str,
        clang_path: str = "clang",
        source_files: List[str] = None
    ):
        self.project_root = project_root
        self.clang_path = clang_path
        self.source_files = source_files or []
        
        # 遗传算法参数
        self.population_size = 20          # 种群大小
        self.elite_size = 5                # 精英个体数量
        self.mutation_rate = 0.3           # 变异率
        self.crossover_rate = 0.7          # 交叉率
        self.max_generations = 50          # 最大代数
        self.convergence_threshold = 0.01  # 收敛阈值（适应度改进）
        self.patience = 10                 # 早停耐心
        
        # 搜索空间定义
        self.frontend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        self.backend_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        self.lto_modes = [False, True]     # 不使用/使用LTO
        
        # Pass流水线定义
        self.pass_pipelines = [
            "-dce -globalopt",
            "-dce -bdce -globaldce -globalopt -mergefunc",
            "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes",
            "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs",
            "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip",
            "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes -function-attrs",
        ]
        
        # 缓存目录
        self.cache_dir = os.path.join(project_root, ".ga_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def set_source_files(self, source_files: List[str]):
        """设置要优化的源文件"""
        self.source_files = source_files
        logger.info(f"设置 {len(source_files)} 个源文件")
    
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
        
        策略：生成多样化的初始个体
        """
        population = []
        
        # 1. 添加一些基于规则的高潜力配置
        high_potential = [
            Individual("-O0", "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes", "-Oz", False),
            Individual("-O0", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa", "-Oz", True),
            Individual("-O1", "-dce -bdce -globaldce -globalopt -mergefunc", "-Oz", False),
            Individual("-O0", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip", "-Oz", True),
            Individual("-O2", "-dce -globalopt", "-Oz", False),
        ]
        population.extend(high_potential)
        
        # 2. 随机生成剩余个体以填充种群
        while len(population) < self.population_size:
            individual = self._create_random_individual()
            if individual not in population:
                population.append(individual)
        
        # 打乱顺序
        random.shuffle(population)
        
        logger.info(f"初始化种群: {len(population)} 个个体")
        return population
    
    def _create_random_individual(self) -> Individual:
        """创建随机个体"""
        return Individual(
            frontend_level=random.choice(self.frontend_levels),
            pass_pipeline=random.choice(self.pass_pipelines),
            backend_level=random.choice(self.backend_levels),
            use_lto=random.choice(self.lto_modes)
        )
    
    def evaluate_population(
        self,
        population: List[Individual],
        output_dir: str
    ) -> List[Individual]:
        """
        评估种群中所有个体的适应度
        
        适应度 = 可执行文件大小（越小越好）
        """
        logger.info(f"评估种群 ({len(population)} 个个体)...")
        
        results = {}
        temp_dir = tempfile.mkdtemp()
        
        try:
            for i, individual in enumerate(population):
                output_executable = os.path.join(
                    output_dir, f"gen_{output_dir.split('/')[-1]}_{i}_{individual.to_key()}.out"
                )
                
                # 编译并获取体积
                size = self._build_with_individual(individual, output_executable)
                
                if size > 0:
                    individual.executable_size = size
                    individual.fitness = -size  # 负值，因为越小越好
                    results[individual] = size
                    
                    logger.debug(f"  个体 {i}: {individual.to_key()} -> {size} bytes")
                else:
                    # 编译失败，给很差的适应度
                    individual.fitness = -float('inf')
        
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
        
        return population
    
    def _build_with_individual(
        self,
        individual: Individual,
        output_executable: str
    ) -> int:
        """
        使用个体的配置构建项目，返回可执行文件体积
        """
        temp_dir = tempfile.mkdtemp()
        obj_files = []
        
        try:
            # 并行编译所有源文件
            from concurrent.futures import ThreadPoolExecutor, as_completed
            
            def compile_source(source: str) -> Optional[str]:
                ir_file = os.path.join(temp_dir, f"{os.path.basename(source)}.bc")
                opt_ir = os.path.join(temp_dir, f"{os.path.basename(source)}_opt.bc")
                obj_file = os.path.join(temp_dir, f"{os.path.basename(source)}.o")
                
                # 阶段1：生成IR
                cmd1 = [
                    self.clang_path, individual.frontend_level,
                    "-emit-llvm", "-c", source, "-o", ir_file
                ]
                r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=30)
                if r1.returncode != 0:
                    return None
                
                # 阶段2：运行Pass
                if individual.pass_pipeline:
                    cmd2 = ["opt", individual.pass_pipeline, "-o", opt_ir, ir_file]
                    r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=30)
                    if r2.returncode != 0:
                        shutil.copy(ir_file, opt_ir)
                else:
                    shutil.copy(ir_file, opt_ir)
                
                # 阶段3：生成目标文件
                cmd3 = [
                    self.clang_path, individual.backend_level,
                    "-c", opt_ir, "-o", obj_file
                ]
                r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=30)
                if r3.returncode == 0:
                    return obj_file
                return None
            
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {executor.submit(compile_source, s): s for s in self.source_files}
                for future in as_completed(futures):
                    result = future.result()
                    if result:
                        obj_files.append(result)
            
            # 链接
            if not obj_files:
                return 0
            
            link_cmd = [self.clang_path, "-Oz"]
            if individual.use_lto:
                link_cmd.append("-flto")
            link_cmd.extend(["-o", output_executable] + obj_files)
            
            link_result = subprocess.run(
                link_cmd, capture_output=True, text=True, timeout=120
            )
            
            if link_result.returncode == 0 and os.path.exists(output_executable):
                return os.path.getsize(output_executable)
            
            return 0
            
        except Exception as e:
            logger.error(f"构建失败: {e}")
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
        
        策略：以一定概率随机改变个体的某个特征
        """
        if random.random() < self.mutation_rate:
            # 变异前端级别
            if random.random() < 0.3:
                individual.frontend_level = random.choice(self.frontend_levels)
            
            # 变异Pass流水线
            if random.random() < 0.3:
                individual.pass_pipeline = random.choice(self.pass_pipelines)
            
            # 变异后端级别
            if random.random() < 0.3:
                individual.backend_level = random.choice(self.backend_levels)
            
            # 变异LTO
            if random.random() < 0.2:
                individual.use_lto = not individual.use_lto
        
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
        verbose: bool = True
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
                        f"最优={best.executable_size:6d}B, "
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
            # 使用第一个个体
            best_individual = population[0]
            best_fitness_value = 0
        
        total_time = time.time() - start_time
        
        # 判断是否收敛
        converged = no_improvement_count >= self.patience
        
        logger.info("="*70)
        logger.info("遗传算法搜索完成")
        logger.info(f"最优配置: {best_individual.to_key()}")
        logger.info(f"最优体积: {best_individual.executable_size} bytes")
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
    int result = add_{i}}(1, 2);
    result = sub_{i}}(result, 1);
    result = compute_{i}}(100);
    printf("Result {{i}}: %d\\n", result);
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
