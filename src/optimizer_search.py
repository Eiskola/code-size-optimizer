# -*- coding: utf-8 -*-
"""
优化搜索模块
Optimization Search Module

本模块实现了基于迭代编译和人工智能的代码体积优化搜索算法。
支持从所有可用 Pass 中动态搜索最优组合，而非从预定义策略中选择。
"""

import os
import random
import json
import time
from itertools import combinations, permutations
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, field
from enum import Enum
from functools import partial
import logging
import numpy as np

try:
    import optuna
    OPTUNA_AVAILABLE = True
except ImportError:
    OPTUNA_AVAILABLE = False
    logging.warning("Optuna未安装，将使用简化的搜索算法")

logger = logging.getLogger(__name__)


class SearchAlgorithm(Enum):
    """搜索算法枚举"""
    BAYESIAN = "bayesian"
    RANDOM = "random"
    GRID = "grid"
    GENETIC = "genetic"
    GROUP_PERMUTATION = "group_permutation"


class PassRelationshipDB:
    """
    Pass 关系数据库
    
    用于管理 Pass 之间的：
    - 依赖关系: Pass A 需要 Pass B 先执行
    - 冲突关系: Pass A 和 Pass B 不能同时使用
    - 调用顺序: Pass A 应该在 Pass B 之前/之后执行
    """
    
    def __init__(self):
        self.dependencies = {}  # Pass A -> [需要的前置 Pass]
        self.conflicts = {}     # Pass A -> [不能同时使用的 Pass]
        self.before = {}        # Pass A -> [应该在此之前执行的 Pass]
        self.after = {}         # Pass A -> [应该在此之后执行的 Pass]
        
        self._build_database()
    
    def _build_database(self):
        """构建 Pass 关系数据库"""
        
        # 依赖关系 (Pass A 需要 Pass B)
        self.dependencies = {
            "-bdce": ["-dce"],
            "-globaldce": ["-dce"],
            "-adce": ["-dce", "-globaldce"],
            "-prune-eh": ["-lowerinvoke"],
            "-simplifycfg": ["-instcombine"],
            "-loop-idiom": ["-instcombine", "-simplifycfg"],
            "-gvn-hoist": ["-gvn"],
            "-gvn-sink": ["-gvn"],
            "-loop-unroll": ["-loop-simplify"],
            "-loop-vectorize": ["-loop-simplify", "-indvars"],
            "-loop-fusion": ["-loop-simplify", "-indvars"],
            "-loop-versioning": ["-loop-simplify", "-indvars"],
        }
        
        # 冲突关系 (不能同时使用)
        self.conflicts = {
            "-inline": ["-always-inline"],
            "-always-inline": ["-inline"],
            "-mergefunc": ["-inline", "-always-inline"],
            "-strip": ["-strip-debug", "-strip-all"],
            "-strip-debug": ["-strip", "-strip-all"],
            "-strip-all": ["-strip", "-strip-debug"],
        }
        
        # 调用顺序建议 (软约束)
        self.before = {
            "-dce": ["-globalopt", "-globaldce", "-adce", "-bdce"],
            "-globalopt": ["-mergefunc", "-function-attrs"],
            "-instcombine": ["-simplifycfg", "-gvn"],
            "-gvn": ["-gvn-hoist", "-gvn-sink", "-mem2reg"],
            "-simplifycfg": ["-instcombine"],
            "-loop-simplify": ["-loop-unroll", "-loop-vectorize", "-loop-fusion"],
            "-indvars": ["-loop-idiom", "-loop-simplify"],
            "-mem2reg": ["-dce", "-globaldce"],
        }
        
        # 构建 after 字典（值也是列表）
        self.after = {}
        for pass_name, before_list in self.before.items():
            for before_pass in before_list:
                if before_pass not in self.after:
                    self.after[before_pass] = []
                self.after[before_pass].append(pass_name)
        
        # 为所有 Pass 初始化空列表
        all_passes = set()
        for deps in self.dependencies.values():
            all_passes.update(deps)
        all_passes.update(self.dependencies.keys())
        all_passes.update(self.conflicts.keys())
        all_passes.update(self.before.keys())
        all_passes.update(self.after.keys())
        
        for p in all_passes:
            if p not in self.dependencies:
                self.dependencies[p] = []
            if p not in self.conflicts:
                self.conflicts[p] = []
            if p not in self.before:
                self.before[p] = []
            if p not in self.after:
                self.after[p] = []
    
    def get_dependencies(self, pass_name: str) -> List[str]:
        """获取 Pass 的前置依赖"""
        return self.dependencies.get(pass_name, [])
    
    def get_conflicts(self, pass_name: str) -> List[str]:
        """获取 Pass 的冲突列表"""
        return self.conflicts.get(pass_name, [])
    
    def get_before(self, pass_name: str) -> List[str]:
        """获取应该在 Pass 之前执行的 Pass"""
        return self.before.get(pass_name, [])
    
    def get_after(self, pass_name: str) -> List[str]:
        """获取应该在 Pass 之后执行的 Pass"""
        return self.after.get(pass_name, [])
    
    def check_conflicts(self, passes: List[str]) -> Tuple[bool, str]:
        """检查 Pass 列表中是否有冲突"""
        for p1 in passes:
            for p2 in self.get_conflicts(p1):
                if p2 in passes:
                    return False, f"{p1} 与 {p2} 冲突"
        return True, ""
    
    def get_dependencies_chain(self, passes: List[str]) -> List[str]:
        """获取所有需要的前置依赖"""
        result = []
        for p in passes:
            deps = self.get_dependencies(p)
            for d in deps:
                if d not in passes and d not in result:
                    result.append(d)
        return result
    
    def topological_sort(self, passes: List[str]) -> List[str]:
        """
        对 Pass 列表进行拓扑排序（尊重依赖关系）
        
        Returns:
            排序后的 Pass 列表
        """
        if not passes:
            return []
        
        # 移除重复
        passes = list(set(passes))
        
        # 构建依赖图
        in_degree = {p: 0 for p in passes}
        graph = {p: [] for p in passes}
        
        for p in passes:
            for dep in self.get_dependencies(p):
                if dep in passes:
                    graph[dep].append(p)
                    in_degree[p] += 1
        
        # 拓扑排序
        queue = [p for p in passes if in_degree[p] == 0]
        result = []
        
        while queue:
            current = queue.pop(0)
            result.append(current)
            for neighbor in graph[current]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        # 如果有循环，保留原始顺序
        if len(result) < len(passes):
            remaining = [p for p in passes if p not in result]
            result.extend(remaining)
        
        return result
    
    def suggest_order(self, passes: List[str]) -> List[str]:
        """
        基于建议顺序对 Pass 排序
        
        优先按照 before/after 关系排序
        """
        if not passes:
            return []
        
        passes = list(set(passes))
        
        # 首先进行拓扑排序（处理硬依赖）
        sorted_passes = self.topological_sort(passes)
        
        # 然后根据 before/after 建议调整顺序
        def get_priority(p):
            before_count = sum(1 for b in self.get_before(p) if b in sorted_passes)
            after_count = sum(1 for a in self.get_after(p) if a in sorted_passes)
            return before_count - after_count
        
        # 使用稳定的排序
        sorted_passes.sort(key=get_priority, reverse=True)
        
        return sorted_passes


@dataclass
class SearchSpace:
    """搜索空间定义"""
    available_passes: List[str] = field(default_factory=list)
    max_passes: int = 10
    min_passes: int = 2
    enable_params: bool = True
    custom_params: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SearchResult:
    """搜索结果数据类"""
    best_config: Dict[str, Any]
    best_value: float
    best_metrics: Dict[str, Any]
    search_history: List[Dict]
    total_iterations: int
    total_time: float
    converged: bool

    def to_dict(self) -> Dict[str, Any]:
        return {
            "best_config": self.best_config,
            "best_value": self.best_value,
            "best_metrics": self.best_metrics,
            "search_history": self.search_history,
            "total_iterations": self.total_iterations,
            "total_time": self.total_time,
            "converged": self.converged
        }


class DynamicPassSearcher:
    """
    动态Pass搜索器

    实现了真正的动态 Pass 组合搜索，从所有可用 Pass 中智能选择最优组合。

    特性：
    1. 从所有可用 Pass 中动态选择子集
    2. 支持多种搜索算法（贝叶斯、随机、遗传）
    3. 自动处理 Pass 之间的依赖关系
    4. 优化目标：.text 段体积减小百分比
    5. 记录完整的搜索历史
    """

    def __init__(self, config: Optional[Dict] = None, pass_manager: Any = None, pass_discovery: Any = None):
        """
        初始化动态Pass搜索器

        Args:
            config: 配置字典
            pass_manager: LLVMPassManager 实例
            pass_discovery: PassDiscovery 实例（优先使用）
        """
        self.config = config or {}
        self.pass_manager = pass_manager
        self.pass_discovery = pass_discovery
        self._setup_logging()
        self._load_config()

        self.available_passes: List[str] = []
        self.pass_dependencies: Dict[str, List[str]] = {}
        self.pass_conflicts: Dict[str, List[str]] = {}
        
        # Pass 关系数据库
        self.pass_db = PassRelationshipDB()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _load_config(self):
        """加载配置"""
        self.algorithm = SearchAlgorithm(
            self.config.get("algorithm", "bayesian")
        )
        self.max_iterations = self.config.get("max_iterations", 100)
        self.n_workers = self.config.get("n_workers", 1)
        self.n_startup_trials = self.config.get("n_startup_trials", 10)
        self.random_seed = self.config.get("random_seed", 42)
        self.objective_name = self.config.get("objective_name", "text_size_reduction")

        early_stopping = self.config.get("early_stopping", {})
        self.early_stopping_enabled = early_stopping.get("enabled", True)
        self.patience = early_stopping.get("patience", 20)
        self.min_delta = early_stopping.get("min_delta", 0.0001)

        random.seed(self.random_seed)
        np.random.seed(self.random_seed)

        self._initialize_pass_info()

    def _initialize_pass_info(self):
        """
        初始化 Pass 信息（从 pass_discovery 获取）

        搜索策略：以 -Oz 为基准，搜索所有可能有效的 Pass 组合
        - 从 pass_discovery 加载全部可用 Pass
        - 排除确定有害的 Pass（内联、废弃）
        - 动态扩展搜索空间
        """
        all_passes = []

        if self.pass_discovery is not None:
            pass_info_dict = self.pass_discovery.discover_all()
            for name, info in pass_info_dict.items():
                if info.available:
                    all_passes.append(f"-{name}")

            self.logger.info(f"从 pass_discovery 加载了 {len(all_passes)} 个可用 Pass")
        elif self.pass_manager is not None and hasattr(self.pass_manager, 'pass_discovery'):
            pass_info_dict = self.pass_manager.pass_discovery.discover_all()
            for name, info in pass_info_dict.items():
                if info.available:
                    all_passes.append(f"-{name}")

            self.logger.info(f"从 pass_manager.pass_discovery 加载了 {len(all_passes)} 个可用 Pass")
        else:
            self.logger.warning("未提供 pass_discovery，使用默认 Pass 列表")
            all_passes = [
                "-dce", "-bdce", "-globaldce", "-adce",
                "-strip-dead-prototypes", "-mergefunc", "-globalopt",
                "-function-attrs", "-sroa", "-gvn",
                "-loop-deletion", "-loop-simplify", "-loop-unroll", "-loop-idiom",
                "-simplifycfg", "-instsimplify", "-instcombine",
                "-strip", "-strip-debug", "-strip-all",
                "-loweratomic", "-lowerinvoke",
                "-prune-eh",
            ]

        definitely_harmful = {
            "-inline",
            "-always-inline",
            "-constmerge",
            "-constprop",
        }
        all_passes = [p for p in all_passes if p.lstrip("-") not in 
                     {x.lstrip("-") for x in definitely_harmful}]

        self.available_passes = all_passes
        self.logger.info(f"排除有害 Pass 后: {len(self.available_passes)} 个可用 Pass")

        self.pass_dependencies = {
            "-bdce": ["-dce"],
            "-globaldce": ["-dce"],
            "-adce": ["-dce", "-globaldce"],
        }

        self.pass_conflicts = {}

        self.core_passes = []

        self.optional_passes = self._build_pass_groups(all_passes)

        self.extra_passes = []
        for group_passes in self.optional_passes.values():
            for p in group_passes:
                if p in self.available_passes:
                    self.extra_passes.append(p)

        self.logger.info(f"搜索空间: {len(self.optional_passes)} 组, {len(self.extra_passes)} 个可选 Pass")

    def _build_pass_groups(self, all_passes: List[str]) -> Dict[str, List[str]]:
        """根据 Pass 名称模式动态构建 Pass 组"""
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

    def _check_dependencies(self, selected_passes: List[str]) -> List[str]:
        """检查并添加缺失的依赖"""
        added = []
        for pass_name in selected_passes:
            if pass_name in self.pass_dependencies:
                for dep in self.pass_dependencies[pass_name]:
                    if dep not in selected_passes and dep in self.available_passes:
                        selected_passes.append(dep)
                        added.append(dep)
        return selected_passes

    def _check_conflicts(self, selected_passes: List[str]) -> List[str]:
        """检查并解决冲突，返回无冲突的 Pass 列表"""
        result = []
        for pass_name in selected_passes:
            if pass_name in self.pass_conflicts:
                has_conflict = False
                for conflict in self.pass_conflicts[pass_name]:
                    if conflict in result:
                        has_conflict = True
                        self.logger.debug(f"移除冲突 Pass: {pass_name} vs {conflict}")
                        break
                if not has_conflict:
                    result.append(pass_name)
            else:
                result.append(pass_name)
        return result

    def _build_pass_string(self, selected_passes: List[str]) -> str:
        """构建 Pass 字符串"""
        selected_passes = self._check_dependencies(selected_passes)
        selected_passes = self._check_conflicts(selected_passes)
        return " ".join(selected_passes)

    def _sample_random_passes(self) -> List[str]:
        """随机采样 Pass 组合"""
        n_passes = random.randint(3, min(8, len(self.available_passes)))
        selected = random.sample(self.available_passes, n_passes)
        selected = self._check_dependencies(selected)
        return self._check_conflicts(selected)

    def _evaluate_config(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any],
        pass_list: List[str]
    ) -> Tuple[float, Dict[str, Any]]:
        """
        评估 Pass 配置

        Returns:
            (优化目标值, 评估指标)
        """
        pass_string = " ".join(pass_list)
        output_file = "/tmp/dynamic_search_temp.out"

        result = compiler_executor.compile_with_passes(
            source_file,
            pass_string,
            output_file,
            base_optimization="-Oz"
        )

        if not result.success:
            self.logger.warning(f"编译失败: {result.error_message}")
            return -1000.0, {}

        baseline_text_size = baseline_result.get("text_section_size", 0)
        optimized_text_size = result.text_section_size

        if baseline_text_size <= 0:
            self.logger.warning("基准 .text 段大小为 0，无法计算优化效果")
            return 0.0, {}

        text_reduction = baseline_text_size - optimized_text_size
        text_reduction_percent = (text_reduction / baseline_text_size) * 100

        metrics = {
            "text_section_reduction": text_reduction,
            "text_section_reduction_percent": text_reduction_percent,
            "original_text_size": baseline_text_size,
            "optimized_text_size": optimized_text_size,
            "file_size": result.file_size,
            "compilation_time": result.compilation_time,
            "passes": pass_string
        }

        return text_reduction_percent, metrics

    def _evaluate_config_with_levels(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any],
        pass_list: List[str],
        frontend_level: str = "-Oz",
        backend_level: str = "-Oz"
    ) -> Tuple[float, Dict[str, Any]]:
        """
        评估 Pass 配置（指定前后端优化级别）

        Args:
            pass_list: Pass 列表
            frontend_level: 前端优化级别 (-O0, -O1, -O2, -O3, -Oz)
            backend_level: 后端优化级别 (-O0, -O1, -O2, -O3, -Oz)

        Returns:
            (优化目标值, 评估指标)
        """
        pass_string = " ".join(pass_list)
        output_file = "/tmp/dynamic_search_temp.out"

        result = compiler_executor.compile_with_passes(
            source_file,
            pass_string,
            output_file,
            base_optimization=backend_level,
            frontend_optimization=frontend_level
        )

        if not result.success:
            self.logger.warning(f"编译失败: {result.error_message}")
            return -1000.0, {}

        baseline_text_size = baseline_result.get("text_section_size", 0)
        optimized_text_size = result.text_section_size

        if baseline_text_size <= 0:
            self.logger.warning("基准 .text 段大小为 0，无法计算优化效果")
            return 0.0, {}

        text_reduction = baseline_text_size - optimized_text_size
        text_reduction_percent = (text_reduction / baseline_text_size) * 100

        metrics = {
            "text_section_reduction": text_reduction,
            "text_section_reduction_percent": text_reduction_percent,
            "original_text_size": baseline_text_size,
            "optimized_text_size": optimized_text_size,
            "file_size": result.file_size,
            "compilation_time": result.compilation_time,
            "passes": pass_string,
            "frontend_level": frontend_level,
            "backend_level": backend_level
        }

        return text_reduction_percent, metrics

    def _bayesian_search(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """贝叶斯优化搜索 - 搜索完整配置（前后端级别 + Pass 组合）"""
        if not OPTUNA_AVAILABLE:
            return self._random_search(compiler_executor, source_file, baseline_result)

        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}
        no_improvement_count = 0

        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        pass_groups = list(self.optional_passes.keys())

        def objective(trial):
            nonlocal best_value, best_config, best_metrics, no_improvement_count

            frontend_level = trial.suggest_categorical("frontend_level", optimization_levels)
            backend_level = trial.suggest_categorical("backend_level", optimization_levels)

            selected_passes = list(self.core_passes)

            for group_name in pass_groups:
                group_passes = self.optional_passes[group_name]
                available_in_group = [p for p in group_passes if p in self.available_passes]
                if available_in_group:
                    choice = trial.suggest_categorical(
                        f"group_{group_name}",
                        ["none"] + available_in_group
                    )
                    if choice != "none":
                        selected_passes.append(choice)

            selected_passes = self._check_dependencies(selected_passes)
            selected_passes = self._check_conflicts(selected_passes)

            value, metrics = self._evaluate_config_with_levels(
                compiler_executor, source_file, baseline_result, selected_passes,
                frontend_level, backend_level
            )

            search_history.append({
                "number": trial.number,
                "value": value,
                "passes": selected_passes.copy(),
                "pass_count": len(selected_passes),
                "frontend": frontend_level,
                "backend": backend_level
            })

            if value > best_value:
                best_value = value
                best_config = {
                    "passes": selected_passes.copy(),
                    "frontend_level": frontend_level,
                    "backend_level": backend_level
                }
                best_metrics = metrics
                no_improvement_count = 0
                self.logger.info(f"迭代 {trial.number}: 发现新最佳值 {value:.4f}% (F:{frontend_level} B:{backend_level})")
            else:
                no_improvement_count += 1

            if self.early_stopping_enabled and no_improvement_count >= self.patience:
                trial.set_user_attr("stop", True)

            return value

        study = optuna.create_study(
            direction="maximize",
            sampler=optuna.samplers.TPESampler(seed=self.random_seed)
        )

        try:
            study.optimize(
                objective,
                n_trials=self.max_iterations,
                show_progress_bar=False
            )
        except Exception as e:
            self.logger.warning(f"Optuna 优化中断: {e}")

        converged = (
            self.early_stopping_enabled and 
            no_improvement_count >= self.patience
        )

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=converged
        )

    def _random_search(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """随机搜索 - 搜索完整配置（前后端级别 + Pass 组合）"""
        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}

        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        pass_groups = list(self.optional_passes.keys())

        for i in range(self.max_iterations):
            frontend_level = random.choice(optimization_levels)
            backend_level = random.choice(optimization_levels)

            selected_passes = list(self.core_passes)

            for group_name in pass_groups:
                group_passes = self.optional_passes[group_name]
                available_in_group = [p for p in group_passes if p in self.available_passes]
                if available_in_group:
                    if random.random() < 0.5:
                        choice = random.choice(available_in_group)
                        selected_passes.append(choice)

            selected_passes = self._check_dependencies(selected_passes)
            selected_passes = self._check_conflicts(selected_passes)

            value, metrics = self._evaluate_config_with_levels(
                compiler_executor, source_file, baseline_result, selected_passes,
                frontend_level, backend_level
            )

            search_history.append({
                "number": i,
                "value": value,
                "passes": selected_passes.copy(),
                "pass_count": len(selected_passes),
                "frontend": frontend_level,
                "backend": backend_level
            })

            if value > best_value:
                best_value = value
                best_config = {
                    "passes": selected_passes.copy(),
                    "frontend_level": frontend_level,
                    "backend_level": backend_level
                }
                best_metrics = metrics
                self.logger.info(f"迭代 {i}: 发现新最佳值 {value:.4f}% (F:{frontend_level} B:{backend_level})")

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=False
        )

    def _genetic_search(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """遗传算法搜索 - 搜索完整的 Pass 组合"""
        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}

        population_size = 20
        mutation_rate = 0.3
        crossover_rate = 0.7
        elite_size = 5
        pass_groups = list(self.optional_passes.keys())

        def create_individual():
            passes = list(self.core_passes)
            for group_name in pass_groups:
                group_passes = self.optional_passes[group_name]
                available_in_group = [p for p in group_passes if p in self.available_passes]
                if available_in_group and random.random() < 0.5:
                    passes.append(random.choice(available_in_group))
            return self._check_dependencies(passes.copy())

        population = [create_individual() for _ in range(population_size)]

        for generation in range(self.max_iterations // population_size):
            fitness_scores = []
            for ind in population:
                value, metrics = self._evaluate_config(
                    compiler_executor, source_file, baseline_result, ind
                )
                fitness_scores.append((ind, value, metrics))

            fitness_scores.sort(key=lambda x: x[1], reverse=True)

            if fitness_scores[0][1] > best_value:
                best_value = fitness_scores[0][1]
                best_config = {"passes": fitness_scores[0][0].copy()}
                best_metrics = fitness_scores[0][2]

            search_history.append({
                "generation": generation,
                "best_value": best_value,
                "avg_value": np.mean([s[1] for s in fitness_scores])
            })

            elites = [ind[0] for ind in fitness_scores[:elite_size]]

            new_population = elites.copy()

            while len(new_population) < population_size:
                if random.random() < crossover_rate:
                    parent1, parent2 = random.sample(fitness_scores[:population_size//2], 2)
                    child = self._crossover(parent1[0], parent2[0])
                else:
                    child = random.choice(fitness_scores[:population_size//2])[0]

                if random.random() < mutation_rate:
                    child = self._mutate(child)

                child = self._check_dependencies(child.copy())
                child = self._check_conflicts(child)
                new_population.append(child)

            population = new_population[:population_size]

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=False
        )

    def _crossover(self, parent1: List[str], parent2: List[str]) -> List[str]:
        """交叉操作"""
        child = []
        for p in self.available_passes:
            if (p in parent1 and p in parent2) or (p not in parent1 and p not in parent2):
                if random.random() < 0.5:
                    child.append(p)
            elif p in parent1:
                child.append(p)
            else:
                child.append(p)
        return child

    def _mutate(self, individual: List[str]) -> List[str]:
        """变异操作"""
        if random.random() < 0.5 and len(individual) > 2:
            if random.random() < 0.5 and len(individual) < len(self.available_passes):
                available = [p for p in self.available_passes if p not in individual]
                if available:
                    individual.append(random.choice(available))
            else:
                individual.pop(random.randrange(len(individual)))
        return individual

    def _evaluate_config_with_baseline(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_text_size: int,
        pass_list: List[str],
        frontend_level: str,
        backend_level: str
    ) -> Tuple[float, Dict[str, Any]]:
        """
        评估配置（与 -Oz 基准比较）

        Returns:
            (相对于 -Oz 基准的优化效果, 评估指标)
            正值表示比 -Oz 更好，负值表示比 -Oz 差
        """
        pass_string = " ".join(pass_list)
        output_file = "/tmp/dynamic_search_temp.out"

        result = compiler_executor.compile_with_passes(
            source_file,
            pass_string,
            output_file,
            base_optimization=backend_level,
            frontend_optimization=frontend_level
        )

        if not result.success:
            self.logger.warning(f"编译失败: {result.error_message}")
            return -1000.0, {}

        optimized_text_size = result.text_section_size

        if optimized_text_size <= 0:
            self.logger.warning("优化后 .text 段大小为 0")
            return 0.0, {}

        text_diff = baseline_text_size - optimized_text_size
        text_diff_percent = (text_diff / baseline_text_size) * 100

        metrics = {
            "text_section_diff": text_diff,
            "text_section_diff_percent": text_diff_percent,
            "baseline_text_size": baseline_text_size,
            "optimized_text_size": optimized_text_size,
            "file_size": result.file_size,
            "compilation_time": result.compilation_time,
            "passes": pass_string,
            "frontend_level": frontend_level,
            "backend_level": backend_level
        }

        return text_diff_percent, metrics

    def _bayesian_search_with_baseline(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """贝叶斯优化搜索（与 -Oz 基准比较）"""
        if not OPTUNA_AVAILABLE:
            return self._random_search_with_baseline(compiler_executor, source_file, baseline_result)

        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}
        no_improvement_count = 0

        baseline_text_size = baseline_result.get('text_section_size', 0)
        if baseline_text_size <= 0:
            self.logger.warning("基准 .text 段大小无效，使用 1")
            baseline_text_size = 1

        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        pass_groups = list(self.optional_passes.keys())

        def objective(trial):
            nonlocal best_value, best_config, best_metrics, no_improvement_count

            frontend_level = trial.suggest_categorical("frontend_level", optimization_levels)
            backend_level = trial.suggest_categorical("backend_level", optimization_levels)

            selected_passes = list(self.core_passes)

            for group_name in pass_groups:
                group_passes = self.optional_passes[group_name]
                available_in_group = [p for p in group_passes if p in self.available_passes]
                if available_in_group:
                    choice = trial.suggest_categorical(
                        f"group_{group_name}",
                        ["none"] + available_in_group
                    )
                    if choice != "none":
                        selected_passes.append(choice)

            selected_passes = self._check_dependencies(selected_passes)
            selected_passes = self._check_conflicts(selected_passes)

            value, metrics = self._evaluate_config_with_baseline(
                compiler_executor, source_file, baseline_text_size, selected_passes,
                frontend_level, backend_level
            )

            search_history.append({
                "number": trial.number,
                "value": value,
                "passes": selected_passes.copy(),
                "pass_count": len(selected_passes),
                "frontend": frontend_level,
                "backend": backend_level
            })

            if value > best_value:
                best_value = value
                best_config = {
                    "passes": selected_passes.copy(),
                    "frontend_level": frontend_level,
                    "backend_level": backend_level
                }
                best_metrics = metrics
                no_improvement_count = 0
                self.logger.info(f"迭代 {trial.number}: 发现新最佳值 {value:.4f}% (F:{frontend_level} B:{backend_level})")
            else:
                no_improvement_count += 1

            if self.early_stopping_enabled and no_improvement_count >= self.patience:
                trial.set_user_attr("stop", True)

            return value

        study = optuna.create_study(
            direction="maximize",
            sampler=optuna.samplers.TPESampler(seed=self.random_seed)
        )

        try:
            study.optimize(
                objective,
                n_trials=self.max_iterations,
                show_progress_bar=False
            )
        except Exception as e:
            self.logger.warning(f"Optuna 优化中断: {e}")

        converged = (
            self.early_stopping_enabled and 
            no_improvement_count >= self.patience
        )

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=converged
        )

    def _random_search_with_baseline(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """随机搜索（与 -Oz 基准比较）"""
        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}

        baseline_text_size = baseline_result.get('text_section_size', 0)
        if baseline_text_size <= 0:
            baseline_text_size = 1

        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        pass_groups = list(self.optional_passes.keys())

        for i in range(self.max_iterations):
            frontend_level = random.choice(optimization_levels)
            backend_level = random.choice(optimization_levels)

            selected_passes = list(self.core_passes)

            for group_name in pass_groups:
                group_passes = self.optional_passes[group_name]
                available_in_group = [p for p in group_passes if p in self.available_passes]
                if available_in_group:
                    if random.random() < 0.5:
                        choice = random.choice(available_in_group)
                        selected_passes.append(choice)

            selected_passes = self._check_dependencies(selected_passes)
            selected_passes = self._check_conflicts(selected_passes)

            value, metrics = self._evaluate_config_with_baseline(
                compiler_executor, source_file, baseline_text_size, selected_passes,
                frontend_level, backend_level
            )

            search_history.append({
                "number": i,
                "value": value,
                "passes": selected_passes.copy(),
                "pass_count": len(selected_passes),
                "frontend": frontend_level,
                "backend": backend_level
            })

            if value > best_value:
                best_value = value
                best_config = {
                    "passes": selected_passes.copy(),
                    "frontend_level": frontend_level,
                    "backend_level": backend_level
                }
                best_metrics = metrics
                self.logger.info(f"迭代 {i}: 发现新最佳值 {value:.4f}% (F:{frontend_level} B:{backend_level})")

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=False
        )

    def _genetic_search_with_baseline(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """遗传算法搜索（与 -Oz 基准比较）"""
        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}

        baseline_text_size = baseline_result.get('text_section_size', 0)
        if baseline_text_size <= 0:
            baseline_text_size = 1

        population_size = 20
        mutation_rate = 0.3
        crossover_rate = 0.7
        elite_size = 5
        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        pass_groups = list(self.optional_passes.keys())

        def create_individual():
            frontend = random.choice(optimization_levels)
            backend = random.choice(optimization_levels)
            passes = list(self.core_passes)
            for group_name in pass_groups:
                group_passes = self.optional_passes[group_name]
                available_in_group = [p for p in group_passes if p in self.available_passes]
                if available_in_group and random.random() < 0.5:
                    passes.append(random.choice(available_in_group))
            passes = self._check_dependencies(passes.copy())
            passes = self._check_conflicts(passes)
            return {"frontend": frontend, "backend": backend, "passes": passes}

        def evaluate_individual(individual):
            return self._evaluate_config_with_baseline(
                compiler_executor, source_file, baseline_text_size,
                individual["passes"], individual["frontend"], individual["backend"]
            )

        def crossover(parent1, parent2):
            child = {
                "frontend": parent1["frontend"] if random.random() < 0.5 else parent2["frontend"],
                "backend": parent1["backend"] if random.random() < 0.5 else parent2["backend"],
                "passes": parent1["passes"] if random.random() < 0.5 else parent2["passes"]
            }
            return child

        def mutate(individual):
            if random.random() < 0.3:
                individual["frontend"] = random.choice(optimization_levels)
            if random.random() < 0.3:
                individual["backend"] = random.choice(optimization_levels)
            if random.random() < 0.5:
                passes = list(individual["passes"])
                for group_name in pass_groups:
                    group_passes = self.optional_passes[group_name]
                    available_in_group = [p for p in group_passes if p in self.available_passes]
                    if available_in_group and random.random() < 0.3:
                        if random.random() < 0.5 and random.choice(available_in_group) not in passes:
                            passes.append(random.choice(available_in_group))
                individual["passes"] = self._check_dependencies(passes.copy())
                individual["passes"] = self._check_conflicts(individual["passes"])
            return individual

        population = [create_individual() for _ in range(population_size)]

        for generation in range(self.max_iterations // population_size):
            fitness_scores = []
            for ind in population:
                value, metrics = evaluate_individual(ind)
                fitness_scores.append((ind, value, metrics))

            fitness_scores.sort(key=lambda x: x[1], reverse=True)

            if fitness_scores[0][1] > best_value:
                best_value = fitness_scores[0][1]
                best_config = {
                    "passes": fitness_scores[0][0]["passes"].copy(),
                    "frontend_level": fitness_scores[0][0]["frontend"],
                    "backend_level": fitness_scores[0][0]["backend"]
                }
                best_metrics = fitness_scores[0][2]

            search_history.append({
                "generation": generation,
                "best_value": best_value,
                "avg_value": np.mean([s[1] for s in fitness_scores])
            })

            elites = [ind[0] for ind in fitness_scores[:elite_size]]
            new_population = elites.copy()

            while len(new_population) < population_size:
                if random.random() < crossover_rate:
                    parent1, parent2 = random.sample(fitness_scores[:population_size//2], 2)
                    child = crossover(parent1[0], parent2[0])
                else:
                    child = random.choice(fitness_scores[:population_size//2])[0]

                if random.random() < mutation_rate:
                    child = mutate(child)

                new_population.append(child)

            population = new_population[:population_size]

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=False
        )

    def search(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any],
        algorithm: str = "bayesian"
    ) -> SearchResult:
        """
        执行优化搜索

        Args:
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: 基准编译结果
            algorithm: 搜索算法

        Returns:
            SearchResult: 搜索结果
        """
        self.logger.info(f"开始动态 Pass 搜索，算法: {algorithm}")
        self.logger.info(f"可用 Pass 数量: {len(self.available_passes)}")
        self.logger.info(f"最大迭代次数: {self.max_iterations}")

        if algorithm == "bayesian":
            result = self._bayesian_search(compiler_executor, source_file, baseline_result)
        elif algorithm == "random":
            result = self._random_search(compiler_executor, source_file, baseline_result)
        elif algorithm == "genetic":
            result = self._genetic_search(compiler_executor, source_file, baseline_result)
        elif algorithm == "group_permutation":
            result = self._group_permutation_search(compiler_executor, source_file, baseline_result)
        else:
            result = self._random_search(compiler_executor, source_file, baseline_result)

        self.logger.info(f"搜索完成:")
        self.logger.info(f"  最佳 .text 段减小: {result.best_value:.4f}%")
        self.logger.info(f"  最佳 Pass 数量: {len(result.best_config.get('passes', []))}")
        self.logger.info(f"  搜索耗时: {result.total_time:.2f}s")

        return result

    def search_with_baseline(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any],
        algorithm: str = "bayesian"
    ) -> SearchResult:
        """
        执行优化搜索（与 -Oz 基准比较）

        搜索策略：
        - 基准：固定使用 -Oz 编译
        - 搜索空间：前端级别 × 后端级别 × Pass 组合
        - 目标：找到比 -Oz 更好的配置

        Args:
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: -Oz 基准编译结果
            algorithm: 搜索算法

        Returns:
            SearchResult: 搜索结果（与 -Oz 比较的优化效果）
        """
        self.logger.info(f"开始动态 Pass 搜索（与 -Oz 基准比较）")
        self.logger.info(f"基准 .text 大小: {baseline_result.get('text_section_size', 0)} bytes")
        self.logger.info(f"可用 Pass 数量: {len(self.available_passes)}")
        self.logger.info(f"最大迭代次数: {self.max_iterations}")

        self.baseline_text_size = baseline_result.get('text_section_size', 0)

        if algorithm == "bayesian":
            result = self._bayesian_search_with_baseline(compiler_executor, source_file, baseline_result)
        elif algorithm == "random":
            result = self._random_search_with_baseline(compiler_executor, source_file, baseline_result)
        elif algorithm == "genetic":
            result = self._genetic_search_with_baseline(compiler_executor, source_file, baseline_result)
        elif algorithm == "group_permutation":
            result = self._group_permutation_search_with_baseline(compiler_executor, source_file, baseline_result)
        else:
            result = self._bayesian_search_with_baseline(compiler_executor, source_file, baseline_result)

        self.logger.info(f"搜索完成:")
        self.logger.info(f"  最佳 .text 段减小: {result.best_value:.4f}%")
        self.logger.info(f"  最佳配置: F:{result.best_config.get('frontend_level', 'N/A')} B:{result.best_config.get('backend_level', 'N/A')}")
        self.logger.info(f"  最佳 Pass 数量: {len(result.best_config.get('passes', []))}")
        self.logger.info(f"  搜索耗时: {result.total_time:.2f}s")

        return result
    
    def _group_permutation_search(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """
        组间排列组合搜索
        
        搜索策略：
        - 8个 Pass 组的排列组合
        - 每组可选多个 Pass
        - 考虑 Pass 之间的依赖和冲突关系
        """
        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}
        
        group_names = list(self.optional_passes.keys())
        non_empty_groups = {k: v for k, v in self.optional_passes.items() if v}
        
        if not non_empty_groups:
            self.logger.warning("没有可用的 Pass 组，切换到随机搜索")
            return self._random_search(compiler_executor, source_file, baseline_result)
        
        self.logger.info(f"开始组间排列组合搜索: {len(non_empty_groups)} 个非空组")
        
        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        
        # 获取每组可用的 Pass
        group_passes = {}
        for group_name, passes in non_empty_groups.items():
            available = [p for p in passes if p in self.available_passes]
            if available:
                group_passes[group_name] = available
        
        def generate_pass_combinations():
            """生成 Pass 组合迭代器"""
            if not group_passes:
                yield [], []
                return
            
            group_list = list(group_passes.items())
            
            # 递归生成所有组合
            def recurse(idx, selected_passes, selected_groups):
                if idx == len(group_list):
                    yield selected_passes.copy(), selected_groups.copy()
                    return
                
                group_name, passes = group_list[idx]
                
                # 选项：选择 0 个、1 个、或多个 Pass
                # 使用幂集生成所有可能的 Pass 子集
                from itertools import chain, combinations
                
                # 空选择
                yield from recurse(idx + 1, selected_passes, selected_groups)
                
                # 非空子集（最多 3 个 Pass）
                for r in range(1, min(4, len(passes) + 1)):
                    for combo in combinations(passes, r):
                        selected_passes.extend(list(combo))
                        selected_groups.append((group_name, list(combo)))
                        yield from recurse(idx + 1, selected_passes, selected_groups)
                        selected_passes.pop()
                        selected_groups.pop()
            
            yield from recurse(0, [], [])
        
        def sort_passes_by_relationship(passes: List[str]) -> List[str]:
            """根据 Pass 关系对 Pass 进行排序"""
            if not passes:
                return passes
            
            # 添加依赖
            passes = passes.copy()
            for p in passes:
                deps = self.pass_db.get_dependencies(p)
                for d in deps:
                    if d not in passes and d in self.available_passes:
                        passes.append(d)
            
            # 使用拓扑排序
            sorted_passes = self.pass_db.topological_sort(passes)
            
            # 使用建议顺序调整
            sorted_passes = self.pass_db.suggest_order(sorted_passes)
            
            return sorted_passes
        
        # 生成所有组合
        all_combinations = list(generate_pass_combinations())
        self.logger.info(f"生成 {len(all_combinations)} 个 Pass 组合")
        
        max_combinations = min(len(all_combinations), 10000)  # 限制总数
        
        iteration = 0
        for pass_list, group_selection in all_combinations:
            if iteration >= max_combinations:
                break
            
            # 排序 Pass
            sorted_passes = sort_passes_by_relationship(pass_list)
            
            # 检查冲突
            has_conflict, conflict_msg = self.pass_db.check_conflicts(sorted_passes)
            if not has_conflict:
                self.logger.debug(f"跳过冲突组合: {conflict_msg}")
                continue
            
            # 评估
            for frontend_level in random.sample(optimization_levels, min(3, len(optimization_levels))):
                for backend_level in random.sample(optimization_levels, min(3, len(optimization_levels))):
                    value, metrics = self._evaluate_config_with_levels(
                        compiler_executor, source_file, baseline_result, sorted_passes,
                        frontend_level, backend_level
                    )
                    
                    search_history.append({
                        "number": iteration,
                        "value": value,
                        "passes": sorted_passes.copy(),
                        "pass_count": len(sorted_passes),
                        "frontend": frontend_level,
                        "backend": backend_level,
                        "groups": group_selection.copy()
                    })
                    
                    if value > best_value:
                        best_value = value
                        best_config = {
                            "passes": sorted_passes.copy(),
                            "frontend_level": frontend_level,
                            "backend_level": backend_level,
                            "group_selection": group_selection
                        }
                        best_metrics = metrics
                        self.logger.info(f"迭代 {iteration}: 发现新最佳值 {value:.4f}% (F:{frontend_level} B:{backend_level})")
                    
                    iteration += 1
                    if iteration >= max_combinations:
                        break
            
            if iteration % 100 == 0:
                self.logger.info(f"进度: {iteration}/{max_combinations}")
        
        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=False
        )
    
    def _group_permutation_search_with_baseline(
        self,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """
        组间排列组合搜索（与 -Oz 基准比较）
        
        搜索策略：
        - 8个 Pass 组的排列组合
        - 每组可选多个 Pass
        - 考虑 Pass 之间的依赖和冲突关系
        """
        start_time = time.time()
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}
        
        baseline_text_size = baseline_result.get('text_section_size', 0)
        if baseline_text_size <= 0:
            baseline_text_size = 1
        
        group_names = list(self.optional_passes.keys())
        non_empty_groups = {k: v for k, v in self.optional_passes.items() if v}
        
        if not non_empty_groups:
            self.logger.warning("没有可用的 Pass 组，切换到随机搜索")
            return self._random_search_with_baseline(compiler_executor, source_file, baseline_result)
        
        self.logger.info(f"开始组间排列组合搜索（与 -Oz 基准比较）: {len(non_empty_groups)} 个非空组")
        
        optimization_levels = ["-O0", "-O1", "-O2", "-O3", "-Oz"]
        
        # 获取每组可用的 Pass
        group_passes = {}
        for group_name, passes in non_empty_groups.items():
            available = [p for p in passes if p in self.available_passes]
            if available:
                group_passes[group_name] = available
        
        def generate_pass_combinations():
            """生成 Pass 组合迭代器"""
            if not group_passes:
                yield [], []
                return
            
            group_list = list(group_passes.items())
            
            # 递归生成所有组合
            def recurse(idx, selected_passes, selected_groups):
                if idx == len(group_list):
                    yield selected_passes.copy(), selected_groups.copy()
                    return
                
                group_name, passes = group_list[idx]
                
                # 选项：选择 0 个、1 个、或多个 Pass
                from itertools import chain, combinations
                
                # 空选择
                yield from recurse(idx + 1, selected_passes, selected_groups)
                
                # 非空子集（最多 3 个 Pass）
                for r in range(1, min(4, len(passes) + 1)):
                    for combo in combinations(passes, r):
                        selected_passes.extend(list(combo))
                        selected_groups.append((group_name, list(combo)))
                        yield from recurse(idx + 1, selected_passes, selected_groups)
                        selected_passes.pop()
                        selected_groups.pop()
            
            yield from recurse(0, [], [])
        
        def sort_passes_by_relationship(passes: List[str]) -> List[str]:
            """根据 Pass 关系对 Pass 进行排序"""
            if not passes:
                return passes
            
            # 添加依赖
            passes = passes.copy()
            for p in passes:
                deps = self.pass_db.get_dependencies(p)
                for d in deps:
                    if d not in passes and d in self.available_passes:
                        passes.append(d)
            
            # 使用拓扑排序
            sorted_passes = self.pass_db.topological_sort(passes)
            
            # 使用建议顺序调整
            sorted_passes = self.pass_db.suggest_order(sorted_passes)
            
            return sorted_passes
        
        # 生成所有组合
        all_combinations = list(generate_pass_combinations())
        self.logger.info(f"生成 {len(all_combinations)} 个 Pass 组合")
        
        max_combinations = min(len(all_combinations), 10000)
        
        iteration = 0
        for pass_list, group_selection in all_combinations:
            if iteration >= max_combinations:
                break
            
            # 排序 Pass
            sorted_passes = sort_passes_by_relationship(pass_list)
            
            # 检查冲突
            has_conflict, conflict_msg = self.pass_db.check_conflicts(sorted_passes)
            if not has_conflict:
                self.logger.debug(f"跳过冲突组合: {conflict_msg}")
                continue
            
            # 评估
            for frontend_level in random.sample(optimization_levels, min(3, len(optimization_levels))):
                for backend_level in random.sample(optimization_levels, min(3, len(optimization_levels))):
                    value, metrics = self._evaluate_config_with_baseline(
                        compiler_executor, source_file, baseline_text_size, sorted_passes,
                        frontend_level, backend_level
                    )
                    
                    search_history.append({
                        "number": iteration,
                        "value": value,
                        "passes": sorted_passes.copy(),
                        "pass_count": len(sorted_passes),
                        "frontend": frontend_level,
                        "backend": backend_level,
                        "groups": group_selection.copy()
                    })
                    
                    if value > best_value:
                        best_value = value
                        best_config = {
                            "passes": sorted_passes.copy(),
                            "frontend_level": frontend_level,
                            "backend_level": backend_level,
                            "group_selection": group_selection
                        }
                        best_metrics = metrics
                        self.logger.info(f"迭代 {iteration}: 发现新最佳值 {value:.4f}% (F:{frontend_level} B:{backend_level})")
                    
                    iteration += 1
                    if iteration >= max_combinations:
                        break
            
            if iteration % 100 == 0:
                self.logger.info(f"进度: {iteration}/{max_combinations}")
        
        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=time.time() - start_time,
            converged=False
        )

    def build_final_pipeline(self, search_result: SearchResult) -> str:
        """根据搜索结果构建最终 Pass 流水线"""
        passes = search_result.best_config.get("passes", [])
        if not passes:
            passes = ["-dce", "-globalopt", "-mergefunc"]
        return " ".join(passes)


def optimize_with_dynamic_search(
    optimizer: Any,
    source_file: str,
    n_iterations: int = 100,
    algorithm: str = "bayesian"
) -> Tuple[Any, SearchResult]:
    """
    使用动态搜索进行优化的便捷函数

    搜索策略：
    - 基准：固定使用 -Oz 编译
    - 搜索空间：前端级别 × 后端级别 × Pass 组合
    - 目标：找到比 -Oz 更好的配置

    Args:
        optimizer: CodeSizeOptimizer 实例
        source_file: 源文件路径
        n_iterations: 搜索迭代次数
        algorithm: 搜索算法

    Returns:
        (优化结果, 搜索结果)
    """
    from src import ExperimentResult

    print(f"\n{'='*70}")
    print(f"动态 Pass 搜索优化")
    print(f"{'='*70}")
    print(f"迭代次数: {n_iterations}")
    print(f"搜索算法: {algorithm}")
    print(f"优化目标: 超越标准 -Oz 优化效果")
    print(f"{'='*70}\n")

    optimizer.logger.info(f"开始动态 Pass 搜索优化")

    baseline_result = optimizer.compiler.compile(
        source_file,
        "-Oz",  # 基准固定使用 -Oz
        os.path.join(optimizer.results_dir, "dynamic_search_baseline")
    )

    if not baseline_result.success:
        raise RuntimeError(f"基准编译失败: {baseline_result.error_message}")

    optimizer.logger.info(f"基准编译完成 (-Oz): .text = {baseline_result.text_section_size} bytes")

    optimizer.searcher.config["max_iterations"] = n_iterations
    optimizer.searcher.config["algorithm"] = algorithm
    optimizer.searcher._load_config()

    search_result = optimizer.searcher.search_with_baseline(
        compiler_executor=optimizer.compiler,
        source_file=source_file,
        baseline_result=baseline_result.to_dict(),
        algorithm=algorithm
    )

    pass_string = optimizer.searcher.build_final_pipeline(search_result)
    frontend_level = search_result.best_config.get("frontend_level", "-Oz")
    backend_level = search_result.best_config.get("backend_level", "-Oz")
    optimizer.logger.info(f"最佳配置: F:{frontend_level} B:{backend_level} Pass:{pass_string}")

    optimized_result = optimizer.compiler.compile_with_passes(
        source_file,
        pass_string,
        os.path.join(optimizer.results_dir, "dynamic_search_optimized"),
        base_optimization=backend_level,
        frontend_optimization=frontend_level
    )

    optimized_metrics = optimizer.evaluator.evaluate(
        baseline_size=baseline_result.file_size,
        optimized_size=optimized_result.file_size,
        baseline_time=0,
        optimized_time=0,
        baseline_text_size=baseline_result.text_section_size,
        optimized_text_size=optimized_result.text_section_size,
        baseline_stripped_size=baseline_result.stripped_file_size,
        optimized_stripped_size=optimized_result.stripped_file_size,
        optimization_config=pass_string,
        compilation_time=optimized_result.compilation_time
    )

    experiment_result = ExperimentResult(
        program_name=os.path.basename(source_file),
        source_file=source_file,
        timestamp=time.strftime("%Y-%m-%d %H:%M:%S"),
        optimization_config=pass_string,
        baseline_result=optimizer.evaluator.evaluate(
            baseline_size=baseline_result.file_size,
            optimized_size=baseline_result.file_size,
            baseline_time=0,
            optimized_time=0,
            baseline_text_size=baseline_result.text_section_size,
            optimized_text_size=baseline_result.text_section_size,
            baseline_stripped_size=baseline_result.stripped_file_size,
            optimized_stripped_size=baseline_result.stripped_file_size
        ),
        optimized_result=optimized_metrics
    )

    return experiment_result, search_result
