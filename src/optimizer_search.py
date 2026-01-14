# -*- coding: utf-8 -*-
"""
优化搜索模块
Optimization Search Module

本模块实现了基于迭代编译和机器学习的代码体积优化搜索算法。
"""

import os
import random
import json
import time
from typing import Dict, List, Optional, Tuple, Any, Callable
from dataclasses import dataclass, field
from enum import Enum
from functools import partial
import logging
import numpy as np

# 尝试导入优化库
try:
    import optuna
    OPTUNA_AVAILABLE = True
except ImportError:
    OPTUNA_AVAILABLE = False
    logging.warning("Optuna未安装，将使用简化的搜索算法")

logger = logging.getLogger(__name__)


class SearchAlgorithm(Enum):
    """搜索算法枚举"""
    BAYESIAN = "bayesian"           # 贝叶斯优化
    RANDOM = "random"               # 随机搜索
    GRID = "grid"                   # 网格搜索
    GENETIC = "genetic"             # 遗传算法
    CUSTOM = "custom"               # 自定义算法


@dataclass
class SearchSpace:
    """搜索空间定义"""
    pass_combinations: List[str] = field(default_factory=list)
    inline_thresholds: Tuple[int, int] = (0, 500)
    enable_merging: bool = True
    enable_strip: bool = True
    custom_params: Dict[str, Any] = field(default_factory=dict)

    def to_optuna_space(self) -> Dict[str, Any]:
        """转换为Optuna搜索空间"""
        space = {}

        if self.pass_combinations:
            space["passes"] = optuna.distributions.CategoricalDistribution(
                self.pass_combinations
            )

        space["inline_threshold"] = optuna.distributions.IntUniformDistribution(
            self.inline_thresholds[0],
            self.inline_thresholds[1]
        )

        space["enable_merging"] = optuna.distributions.CategoricalDistribution(
            [True, False]
        )

        space["enable_strip"] = optuna.distributions.CategoricalDistribution(
            [True, False]
        )

        return space


@dataclass
class SearchResult:
    """搜索结果数据类"""
    best_config: Dict[str, Any]      # 最佳配置
    best_value: float                # 最佳值（体积减小百分比）
    best_metrics: Dict[str, Any]     # 最佳配置的评估指标
    search_history: List[Dict]       # 搜索历史
    total_iterations: int            # 总迭代次数
    total_time: float                # 总搜索时间
    converged: bool                  # 是否收敛

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "best_config": self.best_config,
            "best_value": self.best_value,
            "best_metrics": self.best_metrics,
            "search_history": self.search_history,
            "total_iterations": self.total_iterations,
            "total_time": self.total_time,
            "converged": self.converged
        }


class OptimizationSearcher:
    """
    优化搜索器

    实现了多种搜索算法，用于寻找最优的代码体积优化配置。

    特性：
    1. 支持多种搜索算法（贝叶斯、随机、网格、遗传）
    2. 基于Optuna框架实现高效的参数优化
    3. 支持自定义目标函数
    4. 自动记录搜索历史
    5. 支持早停和收敛检测

    使用示例：
        searcher = OptimizationSearcher()
        result = searcher.search(
            objective_func=my_objective,
            search_space=search_space,
            n_iterations=100
        )
        print(f"最佳配置: {result.best_config}")
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化优化搜索器

        Args:
            config: 配置字典
        """
        self.config = config or {}
        self._setup_logging()
        self._load_config()
        self._setup_search_space()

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
        self.max_iterations = self.config.get("max_iterations", 200)
        self.n_workers = self.config.get("n_workers", 4)
        self.n_startup_trials = self.config.get("n_startup_trials", 20)
        self.random_seed = self.config.get("random_seed", 42)

        # 早停配置
        early_stopping = self.config.get("early_stopping", {})
        self.early_stopping_enabled = early_stopping.get("enabled", True)
        self.patience = early_stopping.get("patience", 30)
        self.min_delta = early_stopping.get("min_delta", 0.001)

        # 设置随机种子
        random.seed(self.random_seed)
        np.random.seed(self.random_seed)

    def _setup_search_space(self):
        """设置搜索空间"""
        self.search_space = SearchSpace()

        # 定义可用的Pass组合
        self.pass_combinations = [
            "minimal",      # 最小优化
            "standard",     # 标准优化
            "aggressive",   # 激进优化
            "balanced"      # 平衡优化
        ]

        # 从配置加载可能的Pass组合
        pass_config = self.config.get("pass_combinations", [])
        if pass_config:
            self.pass_combinations.extend(pass_config)

        self.search_space.pass_combinations = self.pass_combinations

    def _default_objective(
        self,
        trial: optuna.trial.Trial,
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> float:
        """
        默认目标函数

        Args:
            trial: Optuna试次
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: 基准结果

        Returns:
            float: 目标值（效率得分）
        """
        # 采样配置
        passes = trial.suggest_categorical(
            "passes",
            self.pass_combinations
        )

        inline_threshold = trial.suggest_int(
            "inline_threshold",
            0,
            500
        )

        enable_merging = trial.suggest_categorical(
            "enable_merging",
            [True, False]
        )

        enable_strip = trial.suggest_categorical(
            "enable_strip",
            [True, False]
        )

        # 构建Pass字符串
        pass_list = self._build_pass_list(
            passes,
            inline_threshold,
            enable_merging,
            enable_strip
        )

        pass_string = " ".join(pass_list)

        self.logger.debug(f"试次 {trial.number}: 使用Pass配置 {pass_string}")

        # 编译
        output_file = f"/tmp/optimized_{trial.number}.out"

        result = compiler_executor.compile_with_passes(
            source_file,
            pass_string,
            output_file,
            base_optimization="-Oz"
        )

        if not result.success:
            self.logger.warning(f"试次 {trial.number} 编译失败")
            return -100.0  # 返回很低的分数

        # 计算体积减小
        optimized_size = result.file_size
        baseline_size = baseline_result.get("file_size", 0)

        if baseline_size > 0:
            size_reduction = (baseline_size - optimized_size) / baseline_size * 100
        else:
            size_reduction = 0

        # 性能惩罚（简化处理，使用编译产物大小作为代理）
        perf_penalty = 0
        if result.compilation_time > 60:  # 编译时间过长
            perf_penalty = 5

        # 综合得分
        score = size_reduction - perf_penalty

        return score

    def _build_pass_list(
        self,
        strategy: str,
        inline_threshold: int,
        enable_merging: bool,
        enable_strip: bool
    ) -> List[str]:
        """
        构建Pass列表

        Args:
            strategy: 优化策略
            inline_threshold: 内联阈值
            enable_merging: 是否启用合并
            enable_strip: 是否启用符号剥离

        Returns:
            List[str]: Pass列表
        """
        pass_list = []

        # 基础Pass
        base_passes = [
            "-dce",
            "-bdce",
            "-globaldce",
            "-strip-dead-prototypes"
        ]
        pass_list.extend(base_passes)

        # 合并优化
        if enable_merging:
            pass_list.extend([
                "-constmerge",
                "-globalopt",
                "-mergefunc"
            ])

        # 内联控制
        if inline_threshold < 100:
            pass_list.append(f"-inline-threshold={inline_threshold}")

        # 符号处理
        if enable_strip:
            pass_list.extend([
                "-internalize",
                "-strip"
            ])

        return pass_list

    def search(
        self,
        objective_func: Optional[Callable] = None,
        search_space: Optional[SearchSpace] = None,
        compiler_executor: Optional[Any] = None,
        source_file: Optional[str] = None,
        baseline_result: Optional[Dict[str, Any]] = None,
        **kwargs
    ) -> SearchResult:
        """
        执行优化搜索

        Args:
            objective_func: 自定义目标函数
            search_space: 搜索空间
            compiler_executor: 编译器执行器（用于默认目标函数）
            source_file: 源文件路径（用于默认目标函数）
            baseline_result: 基准结果（用于默认目标函数）
            **kwargs: 其他参数

        Returns:
            SearchResult: 搜索结果
        """
        self.logger.info(f"开始优化搜索，算法: {self.algorithm.value}")

        start_time = time.time()

        if self.algorithm == SearchAlgorithm.BAYESIAN and OPTUNA_AVAILABLE:
            result = self._bayesian_search(
                objective_func,
                search_space,
                compiler_executor,
                source_file,
                baseline_result
            )
        elif self.algorithm == SearchAlgorithm.RANDOM:
            result = self._random_search(
                objective_func,
                search_space,
                compiler_executor,
                source_file,
                baseline_result
            )
        elif self.algorithm == SearchAlgorithm.GRID:
            result = self._grid_search(
                objective_func,
                search_space,
                compiler_executor,
                source_file,
                baseline_result
            )
        else:
            self.logger.warning(f"算法 {self.algorithm} 不可用，回退到随机搜索")
            result = self._random_search(
                objective_func,
                search_space,
                compiler_executor,
                source_file,
                baseline_result
            )

        result.total_time = time.time() - start_time
        self.logger.info(
            f"搜索完成，总迭代: {result.total_iterations}, "
            f"总时间: {result.total_time:.2f}秒, "
            f"最佳值: {result.best_value:.4f}"
        )

        return result

    def _bayesian_search(
        self,
        objective_func: Optional[Callable],
        search_space: Optional[SearchSpace],
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """
        贝叶斯优化搜索

        Args:
            objective_func: 目标函数
            search_space: 搜索空间
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: 基准结果

        Returns:
            SearchResult: 搜索结果
        """
        # 创建目标函数
        if objective_func is None:
            objective = partial(
                self._default_objective,
                compiler_executor=compiler_executor,
                source_file=source_file,
                baseline_result=baseline_result
            )
        else:
            objective = partial(
                objective_func,
                compiler_executor=compiler_executor,
                source_file=source_file,
                baseline_result=baseline_result
            )

        # 创建研究
        study = optuna.create_study(
            direction="maximize",
            sampler=optuna.samplers.TPESampler(
                seed=self.random_seed,
                n_startup_trials=self.n_startup_trials
            )
        )

        # 执行优化
        try:
            study.optimize(
                objective,
                n_trials=self.max_iterations,
                show_progress_bar=False,
                n_jobs=1
            )
        except Exception as e:
            self.logger.error(f"优化过程出错: {e}")

        # 提取结果
        best_trial = study.best_trial

        # 构建搜索历史
        search_history = []
        for trial in study.trials:
            search_history.append({
                "number": trial.number,
                "value": trial.value,
                "params": trial.params,
                "duration": trial.duration.total_seconds() if trial.duration else 0
            })

        return SearchResult(
            best_config=best_trial.params,
            best_value=best_trial.value if best_trial.value else 0,
            best_metrics={},
            search_history=search_history,
            total_iterations=len(study.trials),
            total_time=0,
            converged=self._check_convergence(study)
        )

    def _random_search(
        self,
        objective_func: Optional[Callable],
        search_space: Optional[SearchSpace],
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """
        随机搜索

        Args:
            objective_func: 目标函数
            search_space: 搜索空间
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: 基准结果

        Returns:
            SearchResult: 搜索结果
        """
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}

        # 早停追踪
        no_improvement_count = 0
        last_best = best_value

        for i in range(self.max_iterations):
            # 随机采样配置
            config = self._sample_random_config()

            # 评估配置
            if objective_func:
                value = objective_func(config)
            else:
                value = self._evaluate_config(
                    config,
                    compiler_executor,
                    source_file,
                    baseline_result
                )

            search_history.append({
                "number": i,
                "value": value,
                "params": config
            })

            # 更新最佳
            if value > best_value:
                best_value = value
                best_config = config
                no_improvement_count = 0
                self.logger.info(f"迭代 {i}: 发现新最佳值 {value:.4f}")
            else:
                no_improvement_count += 1

            # 早停检查
            if (self.early_stopping_enabled and
                no_improvement_count >= self.patience):
                self.logger.info(f"早停触发，在迭代 {i}")
                break

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=0,
            converged=no_improvement_count >= self.patience
        )

    def _grid_search(
        self,
        objective_func: Optional[Callable],
        search_space: Optional[SearchSpace],
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> SearchResult:
        """
        网格搜索

        Args:
            objective_func: 目标函数
            search_space: 搜索空间
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: 基准结果

        Returns:
            SearchResult: 搜索结果
        """
        search_history = []
        best_value = float('-inf')
        best_config = {}
        best_metrics = {}

        # 生成网格
        grid = self._generate_grid(search_space)

        for i, config in enumerate(grid):
            if i >= self.max_iterations:
                break

            # 评估配置
            if objective_func:
                value = objective_func(config)
            else:
                value = self._evaluate_config(
                    config,
                    compiler_executor,
                    source_file,
                    baseline_result
                )

            search_history.append({
                "number": i,
                "value": value,
                "params": config
            })

            # 更新最佳
            if value > best_value:
                best_value = value
                best_config = config
                self.logger.info(f"网格 {i}: 发现最佳值 {value:.4f}")

        return SearchResult(
            best_config=best_config,
            best_value=best_value,
            best_metrics=best_metrics,
            search_history=search_history,
            total_iterations=len(search_history),
            total_time=0,
            converged=True
        )

    def _sample_random_config(self) -> Dict[str, Any]:
        """随机采样配置"""
        config = {
            "passes": random.choice(self.pass_combinations),
            "inline_threshold": random.randint(0, 500),
            "enable_merging": random.choice([True, False]),
            "enable_strip": random.choice([True, False])
        }
        return config

    def _evaluate_config(
        self,
        config: Dict[str, Any],
        compiler_executor: Any,
        source_file: str,
        baseline_result: Dict[str, Any]
    ) -> float:
        """
        评估配置

        Args:
            config: 配置字典
            compiler_executor: 编译器执行器
            source_file: 源文件路径
            baseline_result: 基准结果

        Returns:
            float: 评估值
        """
        pass_list = self._build_pass_list(
            config["passes"],
            config["inline_threshold"],
            config["enable_merging"],
            config["enable_strip"]
        )

        pass_string = " ".join(pass_list)
        output_file = "/tmp/optimized_temp.out"

        result = compiler_executor.compile_with_passes(
            source_file,
            pass_string,
            output_file,
            base_optimization="-Oz"
        )

        if not result.success:
            return -100.0

        baseline_size = baseline_result.get("file_size", 0)
        if baseline_size > 0:
            size_reduction = (baseline_size - result.file_size) / baseline_size * 100
        else:
            size_reduction = 0

        return size_reduction

    def _generate_grid(
        self,
        search_space: Optional[SearchSpace]
    ) -> List[Dict[str, Any]]:
        """
        生成网格点

        Args:
            search_space: 搜索空间

        Returns:
            配置列表
        """
        grid = []

        # 简化的网格生成
        for passes in self.pass_combinations[:4]:  # 限制组合数
            for inline in [0, 100, 250, 500]:
                for merging in [True, False]:
                    for strip in [True, False]:
                        grid.append({
                            "passes": passes,
                            "inline_threshold": inline,
                            "enable_merging": merging,
                            "enable_strip": strip
                        })

        random.shuffle(grid)
        return grid

    def _check_convergence(self, study: optuna.Study) -> bool:
        """
        检查是否收敛

        Args:
            study: Optuna学习对象

        Returns:
            bool: 是否收敛
        """
        if len(study.trials) < self.patience:
            return False

        # 检查最近几次试验的最佳值是否有显著变化
        recent_trials = study.trials[-self.patience:]
        recent_values = [t.value for t in recent_trials if t.value is not None]

        if len(recent_values) < 2:
            return False

        return max(recent_values) - min(recent_values) < self.min_delta

    def get_search_suggestions(
        self,
        n_suggestions: int = 5
    ) -> List[Dict[str, Any]]:
        """
        获取搜索建议

        Args:
            n_suggestions: 建议数量

        Returns:
            配置建议列表
        """
        suggestions = []

        for strategy in self.pass_combinations:
            for inline_threshold in [0, 50, 200]:
                for enable_merging in [True, False]:
                    for enable_strip in [True, False]:
                        suggestions.append({
                            "passes": strategy,
                            "inline_threshold": inline_threshold,
                            "enable_merging": enable_merging,
                            "enable_strip": enable_strip
                        })

        return suggestions[:n_suggestions]

    def export_search_history(
        self,
        search_result: SearchResult,
        output_path: str
    ):
        """
        导出搜索历史

        Args:
            search_result: 搜索结果
            output_path: 输出文件路径
        """
        export_data = search_result.to_dict()

        try:
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(export_data, f, ensure_ascii=False, indent=2)
            self.logger.info(f"搜索历史已导出: {output_path}")
        except Exception as e:
            self.logger.error(f"导出搜索历史时出错: {e}")

    def load_search_history(self, input_path: str) -> List[Dict]:
        """
        加载搜索历史

        Args:
            input_path: 输入文件路径

        Returns:
            搜索历史列表
        """
        try:
            with open(input_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return data.get("search_history", [])
        except Exception as e:
            self.logger.error(f"加载搜索历史时出错: {e}")
            return []
