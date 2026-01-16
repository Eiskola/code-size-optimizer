# -*- coding: utf-8 -*-
"""
AI驱动代码体积优化器
AI-Driven Code Size Optimizer

模块设计原则：
- 高内聚：每个模块专注于单一功能
- 低耦合：模块间依赖最小化
- 清晰分层：核心功能 → 策略层 → 整合层

模块结构：
1. 核心层（Core）：基础功能组件
   - feature_extractor: 程序特征提取
   - compiler_executor: 编译器执行
   - llvm_pass_manager: LLVM Pass管理
   - pass_discovery: Pass发现

2. 策略层（Strategies）：优化搜索策略
   - genetic_optimizer: 遗传算法搜索
   - intelligent_classifier: 智能文件分类
   - compilation_db_manager: 编译数据库管理

3. 整合层（Integration）：端到端解决方案
   - differential_optimizer: 差异化分类+GA搜索整合（主入口）

4. 辅助层（Utilities）：可选辅助功能
   - result_evaluator: 结果评估
   - optimizer_search: 贝叶斯优化搜索
   - ml_models: 机器学习模型
   - visualization: 可视化
   - performance_monitor: 性能监控
   - cli: 命令行接口
"""

import os

__version__ = "1.0.0"
__author__ = "MiniMax Agent"


# =============================================================================
# 核心层 (Core) - 基础功能组件
# =============================================================================

from .feature_extractor import (
    FeatureExtractor,
    ProgramFeatures,
    SyntaxFeatures,
    SemanticFeatures,
    StructuralFeatures
)

from .compiler_executor import (
    CompilerExecutor,
    CompilationResult,
    PerformanceResult,
    OptimizationLevel
)

from .llvm_pass_manager import (
    LLVMPassManager,
    LLVMPass,
    PassPipeline,
    PassCategory
)

from .pass_discovery import (
    PassDiscovery,
    PassInfo
)


# =============================================================================
# 策略层 (Strategies) - 优化搜索策略
# =============================================================================

from .genetic_optimizer import (
    GeneticOptimizer,
    HierarchicalGeneticOptimizer,
    Individual,
    GASearchResult
)

from .intelligent_classifier import (
    IntelligentClassifier,
    FileFeatures,
    FileProfile,
    ClassificationStrategy,
    RuleBasedClassifier,
    ClusteringClassifier,
    ImportanceBasedClassifier,
    FeatureExtractorWithIR
)

from .compilation_db_manager import (
    CompilationDatabaseManager,
    CompilationDatabase,
    CompileCommand
)


# =============================================================================
# 整合层 (Integration) - 端到端解决方案
# =============================================================================

from .differential_optimizer import (
    DifferentialGAOptimizer,
    IntegratedOptimizationResult,
    CategoryConfig
)


# =============================================================================
# 辅助层 (Utilities) - 可选辅助功能
# =============================================================================

from .result_evaluator import (
    ResultEvaluator,
    EvaluationMetrics,
    ExperimentResult
)

try:
    from .optimizer_search import (
        OptimizationSearcher,
        SearchResult,
        SearchSpace,
        SearchAlgorithm
    )
except ImportError:
    OptimizationSearcher = None
    SearchResult = None
    SearchSpace = None
    SearchAlgorithm = None

# 注意：ml_models.py 已删除
# 当前项目使用遗传算法(GA)进行优化搜索，不需要机器学习模型

# 注意：visualization.py 已删除
# 如需可视化功能，可自行添加 matplotlib 依赖

from .performance_monitor import (
    PerformanceMonitor,
    ResourceSnapshot,
    ExecutionMetrics
)

from .cli import CLI

try:
    from .main import CodeSizeOptimizer
except ImportError:
    CodeSizeOptimizer = None


# =============================================================================
# 旧版模块（保留兼容，但标记为废弃）
# =============================================================================

# 以下模块保留用于向后兼容，但建议使用新模块
# 已废弃：makefile_parser.py, makefile_integrator.py, global_optimizer.py, intelligent_optimizer.py
# 建议使用：compilation_db_manager.py, differential_optimizer.py


def get_version() -> str:
    """获取版本号"""
    return __version__


def check_dependencies() -> dict:
    """检查依赖是否安装"""
    dependencies = {
        "numpy": False,
        "scipy": False,
        "scikit-learn": False,
        "xgboost": False,
        "optuna": False,
        "pyyaml": False,
        "matplotlib": False,
        "psutil": False
    }

    for package in dependencies:
        try:
            __import__(package.replace("-", "_"))
            dependencies[package] = True
        except ImportError:
            pass

    return dependencies


def print_info():
    """打印系统信息"""
    import sys

    print("=" * 60)
    print("AI驱动代码体积优化器信息")
    print("=" * 60)
    print(f"版本: {__version__}")
    print(f"Python版本: {sys.version}")
    print(f"工作目录: {os.getcwd()}")

    deps = check_dependencies()
    print("\n依赖检查:")
    for package, installed in deps.items():
        status = "✓" if installed else "✗"
        print(f"  {status} {package}")

    print("\n模块结构:")
    print("  [Core]      核心层: feature_extractor, compiler_executor, llvm_pass_manager, pass_discovery")
    print("  [Strategies] 策略层: genetic_optimizer, intelligent_classifier, compilation_db_manager")
    print("  [Integration] 整合层: differential_optimizer")
    print("  [Utilities] 辅助层: result_evaluator, optimizer_search, performance_monitor, cli")

    print("=" * 60)


# 便捷函数：快速开始优化
def quick_optimize(project_root: str, build_command: str = "make", **kwargs):
    """
    快速优化项目（便捷入口）
    
    Args:
        project_root: 项目根目录
        build_command: 构建命令
        **kwargs: 其他参数传递给DifferentialGAOptimizer
        
    Returns:
        IntegratedOptimizationResult: 优化结果
    """
    from .differential_optimizer import DifferentialGAOptimizer
    
    optimizer = DifferentialGAOptimizer(
        project_root=project_root,
        **kwargs
    )
    
    return optimizer.optimize(build_command=build_command)


# 便捷函数：分析项目
def analyze_project(project_root: str):
    """
    分析项目结构（便捷入口）
    
    Args:
        project_root: 项目根目录
        
    Returns:
        dict: 项目分析结果
    """
    from .compilation_db_manager import CompilationDatabaseManager
    from .intelligent_classifier import IntelligentClassifier, ClassificationStrategy
    
    # 生成编译数据库
    db_manager = CompilationDatabaseManager(project_root)
    
    # 如果没有编译数据库，提示用户生成
    if not db_manager.load():
        print("提示: 请先运行 'bear -- make' 生成编译数据库")
        return None
    
    # 分类文件
    classifier = IntelligentClassifier(strategy=ClassificationStrategy.HYBRID)
    source_files = db_manager.get_all_source_files()
    profiles = classifier.classify_project(project_root, source_files)
    
    return {
        "source_count": len(source_files),
        "categories": classifier.get_category_summary(),
        "profiles": [p.to_dict() for p in profiles]
    }
