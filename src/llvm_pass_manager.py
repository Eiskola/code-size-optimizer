# -*- coding: utf-8 -*-
"""
LLVM Pass管理模块
LLVM Pass Management Module

本模块负责管理和组合LLVM优化Pass，为代码体积优化提供灵活的Pass配置能力。
"""

import os
import subprocess
import json
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, field
from enum import Enum
from itertools import combinations
import logging

from .pass_discovery import PassDiscovery, PassInfo

logger = logging.getLogger(__name__)


class PassCategory(Enum):
    """Pass类别枚举"""
    DEAD_CODE_ELIMINATION = "dead_code_elimination"
    FUNCTION_MERGING = "function_merging"
    CONSTANT_OPTIMIZATION = "constant_optimization"
    INLINE_CONTROL = "inline_control"
    LOOP_OPTIMIZATION = "loop_optimization"
    SYMBOL_HANDLING = "symbol_handling"
    ANALYSIS_PASS = "analysis_pass"
    TRANSFORMATION_PASS = "transformation_pass"


@dataclass
class LLVMPass:
    """LLVM优化Pass的数据类"""
    name: str                      # Pass名称（如"-dce"）
    full_name: str                 # 完整名称（如" -dce"）
    category: PassCategory         # Pass类别
    description: str = ""          # Pass描述
    is_enabled: bool = True        # 是否启用
    priority: int = 0              # 执行优先级（数值越大优先级越高）
    requires: List[str] = field(default_factory=list)   # 依赖的Pass
    conflicts: List[str] = field(default_factory=list)  # 冲突的Pass
    affects_size: bool = True      # 是否影响代码体积
    affects_performance: bool = True  # 是否影响运行性能
    risk_level: str = "low"        # 风险等级：low, medium, high

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "full_name": self.full_name,
            "category": self.category.value,
            "description": self.description,
            "is_enabled": self.is_enabled,
            "priority": self.priority,
            "requires": self.requires,
            "conflicts": self.conflicts,
            "affects_size": self.affects_size,
            "affects_performance": self.affects_performance,
            "risk_level": self.risk_level
        }


@dataclass
class PassPipeline:
    """Pass流水线配置"""
    name: str                      # 流水线名称
    passes: List[str] = field(default_factory=list)  # Pass列表
    description: str = ""          # 描述
    expected_size_reduction: float = 0.0  # 预期体积减小比例
    expected_performance_impact: float = 0.0  # 预期性能影响

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "passes": self.passes,
            "description": self.description,
            "expected_size_reduction": self.expected_size_reduction,
            "expected_performance_impact": self.expected_performance_impact
        }

    def to_cli_string(self) -> str:
        """转换为命令行字符串"""
        return " ".join(self.passes)


class LLVMPassManager:
    """
    LLVM Pass管理器

    负责管理LLVM优化Pass的定义、组合和执行。

    特性：
    1. 维护完整的Pass数据库
    2. 支持按类别管理Pass
    3. 提供预定义的Pass组合策略
    4. 自动处理Pass之间的依赖和冲突
    5. 支持自定义Pass组合

    使用示例：
        manager = LLVMPassManager()
        pipeline = manager.create_pipeline(["-dce", "-mergefunc", "-Oz"])
        passes = pipeline.to_cli_string()
    """

    # 所有已知Pass的预定义数据库
    PASS_DATABASE: Dict[str, LLVMPass] = {}

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化Pass管理器

        Args:
            config: 配置字典
        """
        self.config = config or {}
        self._setup_logging()
        
        # 初始化动态 Pass 发现器
        opt_path = self.config.get("opt_path", "opt")
        self.pass_discovery = PassDiscovery(opt_path)
        
        # 发现可用的 pass
        self.pass_discovery.discover_all()
        
        # 初始化 Pass 数据库（现在作为元数据，不再是唯一来源）
        self._initialize_pass_database()
        self._load_config_settings()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _initialize_pass_database(self):
        """初始化Pass数据库"""
        self.PASS_DATABASE = {
            # 死代码消除Pass
            "-dce": LLVMPass(
                name="-dce",
                full_name="-dce",
                category=PassCategory.DEAD_CODE_ELIMINATION,
                description="死代码消除（Dead Code Elimination）",
                priority=10,
                affects_size=True,
                risk_level="low"
            ),
            "-bdce": LLVMPass(
                name="-bdce",
                full_name="-bdce",
                category=PassCategory.DEAD_CODE_ELIMINATION,
                description="位跟踪死代码消除（Bit-Tracking Dead Code Elimination）",
                priority=10,
                requires=["-dce"],
                affects_size=True,
                risk_level="low"
            ),
            "-globaldce": LLVMPass(
                name="-globaldce",
                full_name="-globaldce",
                category=PassCategory.DEAD_CODE_ELIMINATION,
                description="全局死代码消除（Global Dead Code Elimination）",
                priority=15,
                requires=["-dce"],
                affects_size=True,
                risk_level="low"
            ),
            "-strip-dead-prototypes": LLVMPass(
                name="-strip-dead-prototypes",
                full_name="-strip-dead-prototypes",
                category=PassCategory.DEAD_CODE_ELIMINATION,
                description="删除未使用的函数声明",
                priority=5,
                affects_size=True,
                risk_level="low"
            ),

            # 函数合并Pass
            "-mergefunc": LLVMPass(
                name="-mergefunc",
                full_name="-mergefunc",
                category=PassCategory.FUNCTION_MERGING,
                description="合并相同函数（Merging Identical Functions）",
                priority=20,
                affects_size=True,
                affects_performance=True,
                risk_level="medium"
            ),
            "-constmerge": LLVMPass(
                name="-constmerge",
                full_name="-constmerge",
                category=PassCategory.FUNCTION_MERGING,
                description="合并重复常量（Merge Duplicate Global Constants）[LLVM 15已废弃]",
                priority=20,
                is_enabled=False,  # LLVM 15中已废弃
                affects_size=True,
                risk_level="low"
            ),
            "-globalopt": LLVMPass(
                name="-globalopt",
                full_name="-globalopt",
                category=PassCategory.FUNCTION_MERGING,
                description="全局变量优化（Global Variable Optimization）",
                priority=15,
                affects_size=True,
                risk_level="medium"
            ),

            # 常量优化Pass
            "-constprop": LLVMPass(
                name="-constprop",
                full_name="-constprop",
                category=PassCategory.CONSTANT_OPTIMIZATION,
                description="常量传播（Constant Propagation）[LLVM 15已废弃]",
                priority=10,
                is_enabled=False,  # LLVM 15中已废弃
                affects_size=True,
                affects_performance=True,
                risk_level="low"
            ),
            "-gvn": LLVMPass(
                name="-gvn",
                full_name="-gvn",
                category=PassCategory.CONSTANT_OPTIMIZATION,
                description="全局值编号（Global Value Numbering）",
                priority=15,
                requires=["-constprop"],
                affects_size=True,
                affects_performance=True,
                risk_level="medium"
            ),

            # 内联控制Pass
            "-inline": LLVMPass(
                name="-inline",
                full_name="-inline",
                category=PassCategory.INLINE_CONTROL,
                description="函数内联（Function Inlining）",
                priority=12,
                affects_size=True,
                affects_performance=True,
                risk_level="medium"
            ),
            "-always-inline": LLVMPass(
                name="-always-inline",
                full_name="-always-inline",
                category=PassCategory.INLINE_CONTROL,
                description="强制内联（Always Inline Functions）",
                priority=12,
                conflicts=["-inline"],
                affects_size=True,
                affects_performance=True,
                risk_level="high"
            ),

            # 循环优化Pass（谨慎使用）
            "-loop-deletion": LLVMPass(
                name="-loop-deletion",
                full_name="-loop-deletion",
                category=PassCategory.LOOP_OPTIMIZATION,
                description="删除无用循环（Delete Dead Loops）",
                priority=10,
                affects_size=True,
                risk_level="low"
            ),
            "-loop-idiom": LLVMPass(
                name="-loop-idiom",
                full_name="-loop-idiom",
                category=PassCategory.LOOP_OPTIMIZATION,
                description="循环 idiom 识别（Loop Idiom Recognition）",
                priority=8,
                affects_size=True,
                risk_level="low"
            ),

            # 符号处理Pass
            "-internalize": LLVMPass(
                name="-internalize",
                full_name="-internalize",
                category=PassCategory.SYMBOL_HANDLING,
                description="符号内部化（Internalize Symbols）",
                priority=5,
                affects_size=True,
                risk_level="medium"
            ),
            "-strip": LLVMPass(
                name="-strip",
                full_name="-strip",
                category=PassCategory.SYMBOL_HANDLING,
                description="符号剥离（Strip All Symbols）",
                priority=3,
                affects_size=True,
                risk_level="medium"
            ),
            "-strip-debug": LLVMPass(
                name="-strip-debug",
                full_name="-strip-debug",
                category=PassCategory.SYMBOL_HANDLING,
                description="调试符号剥离（Strip Debug Info）",
                priority=3,
                affects_size=True,
                risk_level="low"
            ),

            # 额外有用的Pass
            "-sroa": LLVMPass(
                name="-sroa",
                full_name="-sroa",
                category=PassCategory.TRANSFORMATION_PASS,
                description="标量替换（Scalar Replacement of Aggregates）",
                priority=12,
                affects_size=True,
                affects_performance=True,
                risk_level="low"
            ),
            "-simplify-libcalls": LLVMPass(
                name="-simplify-libcalls",
                full_name="-simplify-libcalls",
                category=PassCategory.TRANSFORMATION_PASS,
                description="简化库调用（Simplify Libcalls）",
                priority=10,
                affects_size=True,
                risk_level="low"
            ),
            "-function-attrs": LLVMPass(
                name="-function-attrs",
                full_name="-function-attrs",
                category=PassCategory.ANALYSIS_PASS,
                description="函数属性推断（Function Attribute Inference）",
                priority=8,
                affects_size=True,
                risk_level="low"
            ),
        }

    def _load_config_settings(self):
        """从配置加载设置"""
        self.enabled_categories = self.config.get("enabled_categories", list(PassCategory))
        self.disabled_passes = self.config.get("disabled_passes", [])

    def get_pass(self, pass_name: str) -> Optional[LLVMPass]:
        """
        获取指定名称的Pass

        Args:
            pass_name: Pass名称（支持简短名称如"-dce"）

        Returns:
            LLVMPass对象，不存在返回None
        """
        return self.PASS_DATABASE.get(pass_name)

    def get_passes_by_category(self, category: PassCategory) -> List[LLVMPass]:
        """
        获取指定类别的所有Pass

        Args:
            category: Pass类别

        Returns:
            该类别的Pass列表
        """
        return [
            p for p in self.PASS_DATABASE.values()
            if p.category == category and p.name not in self.disabled_passes
        ]

    def get_enabled_passes(self) -> List[LLVMPass]:
        """
        获取所有启用的Pass

        Returns:
            启用的Pass列表
        """
        return [
            p for p in self.PASS_DATABASE.values()
            if p.is_enabled and p.name not in self.disabled_passes
        ]

    def create_pipeline(
        self,
        pass_list: List[str],
        optimization_level: str = "-Oz"
    ) -> PassPipeline:
        """
        创建Pass流水线（自动过滤不可用的pass）

        Args:
            pass_list: Pass名称列表
            optimization_level: 基础优化级别（默认-Oz）

        Returns:
            PassPipeline对象
        """
        # 使用动态发现器过滤不可用的 pass
        validated_passes = self.pass_discovery.filter_passes(pass_list)
        
        # 去重
        seen_passes: Set[str] = set()
        unique_passes = []
        for p in validated_passes:
            if p not in seen_passes:
                unique_passes.append(p)
                seen_passes.add(p)

        pipeline = PassPipeline(
            name="custom_pipeline",
            passes=unique_passes,
            description="自定义优化Pass流水线"
        )

        return pipeline

    def create_size_optimization_pipeline(
        self,
        strategy: str = "standard"
    ) -> PassPipeline:
        """
        创建代码体积优化Pass流水线

        Args:
            strategy: 优化策略，可选值：
                - "minimal": 最小优化，仅基础Pass
                - "standard": 标准优化，平衡体积和风险
                - "aggressive": 激进优化，最大体积压缩
                - "balanced": 平衡优化，兼顾体积和性能

        Returns:
            配置好的PassPipeline对象
        """
        strategies = {
            "minimal": self._create_minimal_pipeline,
            "standard": self._create_standard_pipeline,
            "aggressive": self._create_aggressive_pipeline,
            "balanced": self._create_balanced_pipeline
        }

        if strategy not in strategies:
            raise ValueError(f"未知的优化策略: {strategy}，可选值: {list(strategies.keys())}")

        return strategies[strategy]()

    def _create_minimal_pipeline(self) -> PassPipeline:
        """创建最小优化流水线"""
        passes = [
            "-dce",
            "-globalopt"
        ]

        return PassPipeline(
            name="minimal_size_optimization",
            passes=passes,
            description="最小代码体积优化，低风险",
            expected_size_reduction=0.05,
            expected_performance_impact=0.0
        )

    def _create_standard_pipeline(self) -> PassPipeline:
        """创建标准优化流水线"""
        passes = [
            "-dce",
            "-bdce",
            "-globaldce",
            "-globalopt",
            "-mergefunc",
            "-strip-dead-prototypes"
        ]

        return PassPipeline(
            name="standard_size_optimization",
            passes=passes,
            description="标准代码体积优化，中等风险",
            expected_size_reduction=0.10,
            expected_performance_impact=-0.01
        )

    def _create_aggressive_pipeline(self) -> PassPipeline:
        """创建激进优化流水线"""
        passes = [
            "-dce",
            "-bdce",
            "-globaldce",
            "-gvn",
            "-globalopt",
            "-mergefunc",
            "-sroa",
            "-function-attrs",
            "-strip-dead-prototypes",
            "-strip"  # 移除-internalize，避免把main函数内部化
        ]

        return PassPipeline(
            name="aggressive_size_optimization",
            passes=passes,
            description="激进代码体积优化，高风险",
            expected_size_reduction=0.18,
            expected_performance_impact=-0.03
        )

    def _create_balanced_pipeline(self) -> PassPipeline:
        """创建平衡优化流水线（体积和性能）"""
        passes = [
            "-dce",
            "-bdce",
            "-globaldce",
            "-globalopt",
            "-mergefunc",
            "-strip-dead-prototypes",
            "-function-attrs"
        ]

        return PassPipeline(
            name="balanced_optimization",
            passes=passes,
            description="平衡优化，兼顾体积和性能",
            expected_size_reduction=0.12,
            expected_performance_impact=0.0
        )

    def generate_pass_combinations(
        self,
        base_passes: List[str],
        optional_passes: List[str],
        max_combination_size: int = 5
    ) -> List[List[str]]:
        """
        生成Pass组合

        Args:
            base_passes: 基础Pass列表（必须包含）
            optional_passes: 可选Pass列表
            max_combination_size: 组合中可选Pass的最大数量

        Returns:
            Pass组合列表
        """
        combinations_list = [base_passes.copy()]

        for i in range(1, min(len(optional_passes), max_combination_size) + 1):
            for combo in combinations(optional_passes, i):
                new_combo = base_passes.copy()
                new_combo.extend(list(combo))
                combinations_list.append(new_combo)

        return combinations_list

    def resolve_dependencies(
        self,
        pass_list: List[str],
        pass_objects: Optional[List[LLVMPass]] = None
    ) -> List[str]:
        """
        解析Pass依赖，返回满足所有依赖的Pass列表

        Args:
            pass_list: Pass名称列表
            pass_objects: Pass对象列表（可选）

        Returns:
            按依赖顺序排列的Pass列表
        """
        if pass_objects is None:
            pass_objects = [
                self.get_pass(p) for p in pass_list
                if self.get_pass(p) is not None
            ]

        resolved: List[str] = []
        remaining = {p.name: p for p in pass_objects}

        while remaining:
            progress_made = False

            for name, pass_obj in list(remaining.items()):
                # 检查依赖是否都已满足
                deps_satisfied = all(
                    dep.replace("-", "") in [r.replace("-", "") for r in resolved]
                    for dep in pass_obj.requires
                )

                if deps_satisfied:
                    resolved.append(name)
                    del remaining[name]
                    progress_made = True

            if not progress_made:
                # 有循环依赖或缺失依赖，添加剩余的
                resolved.extend(remaining.keys())
                break

        return resolved

    def check_conflicts(self, pass_list: List[str]) -> List[Tuple[str, str]]:
        """
        检查Pass组合中的冲突

        Args:
            pass_list: Pass名称列表

        Returns:
            冲突对列表
        """
        conflicts = []
        pass_objects = [
            self.get_pass(p) for p in pass_list
            if self.get_pass(p) is not None
        ]

        for i, p1 in enumerate(pass_objects):
            for p2 in pass_objects[i + 1:]:
                # 检查显式声明的冲突
                if p2.name in p1.conflicts or p1.name in p2.conflicts:
                    conflicts.append((p1.name, p2.name))
                # 检查隐式冲突（同类Pass通常冲突）
                elif p1.category == p2.category and p1.name != p2.name:
                    # 同类Pass可能有冲突
                    if p1.category in [
                        PassCategory.INLINE_CONTROL,
                        PassCategory.LOOP_OPTIMIZATION
                    ]:
                        conflicts.append((p1.name, p2.name))

        return conflicts

    def apply_passes_to_clang(
        self,
        source_file: str,
        output_file: str,
        pass_pipeline: PassPipeline,
        clang_path: str = "clang"
    ) -> Tuple[bool, str]:
        """
        应用Pass流水线编译源文件

        Args:
            source_file: 源文件路径
            output_file: 输出文件路径
            pass_pipeline: Pass流水线配置
            clang_path: Clang编译器路径

        Returns:
            (是否成功, 消息/错误信息)
        """
        try:
            pass_string = pass_pipeline.to_cli_string()

            # 构建编译命令
            cmd = [
                clang_path,
                "-Oz",  # 从-Oz开始
                pass_string,
                "-o", output_file,
                source_file
            ]

            self.logger.info(f"执行编译命令: {' '.join(cmd)}")

            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=300
            )

            if result.returncode == 0:
                self.logger.info(f"编译成功: {output_file}")
                return True, "编译成功"
            else:
                error_msg = f"编译失败: {result.stderr}"
                self.logger.error(error_msg)
                return False, error_msg

        except subprocess.TimeoutExpired:
            error_msg = "编译超时"
            self.logger.error(error_msg)
            return False, error_msg
        except Exception as e:
            error_msg = f"编译时出错: {str(e)}"
            self.logger.error(error_msg)
            return False, error_msg

    def get_pass_statistics(self) -> Dict[str, Any]:
        """
        获取Pass统计信息

        Returns:
            统计信息字典
        """
        total_passes = len(self.PASS_DATABASE)
        enabled_passes = len(self.get_enabled_passes())

        category_counts = {}
        for category in PassCategory:
            count = len(self.get_passes_by_category(category))
            if count > 0:
                category_counts[category.value] = count

        return {
            "total_passes": total_passes,
            "enabled_passes": enabled_passes,
            "disabled_passes": total_passes - enabled_passes,
            "category_distribution": category_counts,
            "enabled_categories": [c.value for c in self.enabled_categories]
        }

    def export_pass_database(self, output_path: str):
        """
        导出Pass数据库到JSON文件

        Args:
            output_path: 输出文件路径
        """
        database = {
            name: pass_obj.to_dict()
            for name, pass_obj in self.PASS_DATABASE.items()
        }

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(database, f, ensure_ascii=False, indent=2)

        self.logger.info(f"Pass数据库已导出到: {output_path}")

    def get_optimization_suggestions(
        self,
        program_features: Dict[str, float],
        current_size: int,
        perf_constraint: float = 0.05
    ) -> List[Dict[str, Any]]:
        """
        基于程序特征生成优化建议

        Args:
            program_features: 程序特征字典
            current_size: 当前代码大小
            perf_constraint: 允许的性能下降比例

        Returns:
            优化建议列表
        """
        suggestions = []

        # 基于函数数量建议
        if program_features.get('function_count', 0) > 20:
            suggestions.append({
                "type": "function_merge",
                "passes": ["-mergefunc", "-globalopt"],
                "reason": "程序包含较多函数，建议使用函数合并优化",
                "expected_reduction": "5-10%"
            })

        # 基于循环数量建议
        if program_features.get('total_loops', 0) > 10:
            suggestions.append({
                "type": "loop_optimization",
                "passes": ["-loop-deletion", "-loop-idiom"],
                "reason": "程序包含较多循环，建议优化循环处理",
                "expected_reduction": "2-5%"
            })

        # 基于代码行数建议
        if program_features.get('source_lines', 0) > 5000:
            suggestions.append({
                "type": "aggressive_optimization",
                "passes": ["-aggressive"],
                "reason": "程序规模较大，建议使用更激进的优化策略",
                "expected_reduction": "10-15%"
            })

        # 基于常量数量建议
        if program_features.get('const_definitions', 0) > 50:
            suggestions.append({
                "type": "constant_optimization",
                "passes": ["-gvn"],
                "reason": "程序包含较多常量，建议使用全局值编号优化",
                "expected_reduction": "3-8%"
            })

        return suggestions
