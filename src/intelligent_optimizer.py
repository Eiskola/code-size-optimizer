# -*- coding: utf-8 -*-
"""
智能文件分类优化器
Intelligent File Classification Optimizer

核心思想：根据源文件特征将其分类，为不同类别的文件分配不同配置

问题分析：
- 每个源文件特征不同（代码行数、函数数、循环复杂度等）
- 理论上应该为每个文件选择最优配置
- 但搜索空间 = M^N（指数爆炸）

解决方案：
1. 根据文件特征进行聚类分组
2. 为每个类别搜索最优配置
3. 将类别-配置映射应用到整个项目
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

from src.feature_extractor import FeatureExtractor, ProgramFeatures
from src.compiler_executor import CompilerExecutor
from src.global_optimizer import (
    SearchStrategy,
    CompileConfig,
    ProjectBuildResult,
    FileCompileResult,
    MultiFileGlobalOptimizer
)

logger = logging.getLogger(__name__)


class FileCategory(Enum):
    """文件类别"""
    TINY = "tiny"              # 极小文件（<50行）
    SMALL = "small"            # 小文件（50-200行）
    MEDIUM = "medium"          # 中等文件（200-500行）
    LARGE = "large"            # 大文件（500-1000行）
    HUGE = "huge"              # 极大文件（>1000行）
    COMPUTATIONAL = "computational"  # 计算密集型
    IO_HEAVY = "io_heavy"      # IO密集型


@dataclass
class FileInfo:
    """文件信息"""
    path: str
    category: FileCategory
    features: Dict[str, float]
    size_bytes: int = 0
    
    @property
    def name(self) -> str:
        return os.path.basename(self.path)


@dataclass
class CategoryConfig:
    """类别的最优配置"""
    category: FileCategory
    config: CompileConfig
    estimated_improvement: float
    confidence: float  # 置信度


class FileClassifier:
    """
    文件分类器
    
    根据源文件的特征将其分类到不同的类别
    """
    
    def __init__(self):
        self.extractor = FeatureExtractor()
        
        # 分类阈值
        self.thresholds = {
            FileCategory.TINY: {"code_lines": (0, 50)},
            FileCategory.SMALL: {"code_lines": (50, 200)},
            FileCategory.MEDIUM: {"code_lines": (200, 500)},
            FileCategory.LARGE: {"code_lines": (500, 1000)},
            FileCategory.HUGE: {"code_lines": (1000, float('inf'))},
        }
    
    def classify_file(self, source_path: str) -> FileInfo:
        """分类单个文件"""
        features = self.extractor.extract_from_source(source_path)
        
        code_lines = features.syntax.code_lines
        function_count = features.syntax.function_count
        total_loops = features.syntax.total_loops
        total_branches = features.syntax.total_branches
        
        # 确定类别
        category = self._determine_category(
            code_lines, function_count, total_loops, total_branches
        )
        
        return FileInfo(
            path=source_path,
            category=category,
            features={
                "code_lines": code_lines,
                "function_count": function_count,
                "total_loops": total_loops,
                "total_branches": total_branches,
                "avg_function_length": features.syntax.avg_function_length,
            },
            size_bytes=os.path.getsize(source_path)
        )
    
    def _determine_category(
        self,
        code_lines: int,
        function_count: int,
        total_loops: int,
        total_branches: int
    ) -> FileCategory:
        """根据特征确定类别"""
        
        # 计算复杂度指标
        complexity = function_count + total_loops * 2 + total_branches * 2
        
        # 极小文件
        if code_lines < 50:
            return FileCategory.TINY
        
        # 计算密集型（有大量循环）
        if total_loops > 20 and total_loops / max(code_lines, 1) > 0.05:
            return FileCategory.COMPUTATIONAL
        
        # 根据代码行数分类
        if code_lines < 200:
            return FileCategory.SMALL
        elif code_lines < 500:
            return FileCategory.MEDIUM
        elif code_lines < 1000:
            return FileCategory.LARGE
        else:
            return FileCategory.HUGE
    
    def classify_batch(self, source_paths: List[str]) -> List[FileInfo]:
        """批量分类"""
        return [self.classify_file(p) for p in source_paths]


class CategoryConfigSearcher:
    """
    类别配置搜索器
    
    为每个文件类别搜索最优配置
    """
    
    def __init__(self, clang_path: str = "clang"):
        self.clang_path = clang_path
        self.compiler = CompilerExecutor({"clang_path": clang_path})
        
        # 预定义的类别-配置映射（基于经验的初始猜测）
        self.initial_configs: Dict[FileCategory, List[CompileConfig]] = {
            FileCategory.TINY: [
                CompileConfig("-O0", "-dce -globalopt", "-Oz"),
                CompileConfig("-O1", "-dce -globalopt", "-Oz"),
            ],
            FileCategory.SMALL: [
                CompileConfig("-O0", "-dce -bdce -globaldce -globalopt -mergefunc", "-Oz"),
                CompileConfig("-O1", "-dce -bdce -globalopt -mergefunc", "-Oz"),
            ],
            FileCategory.MEDIUM: [
                CompileConfig("-O0", "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes", "-Oz"),
                CompileConfig("-O1", "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes", "-Oz"),
            ],
            FileCategory.LARGE: [
                CompileConfig("-O0", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs", "-Oz"),
                CompileConfig("-O1", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs", "-Oz"),
            ],
            FileCategory.COMPUTATIONAL: [
                CompileConfig("-O0", "-dce -bdce -globaldce -gvn -loop-idiom -sroa", "-Oz"),
                CompileConfig("-O1", "-dce -bdce -globaldce -gvn -loop-idiom -sroa", "-Oz"),
            ],
            FileCategory.HUGE: [
                CompileConfig("-O0", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip-dead-prototypes", "-Oz"),
                CompileConfig("-O1", "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip-dead-prototypes", "-Oz"),
            ],
        }
    
    def search_for_category(
        self,
        category: FileCategory,
        sample_files: List[str],
        n_iterations: int = 20
    ) -> CategoryConfig:
        """
        为特定类别搜索最优配置
        
        策略：
        1. 先用初始配置评估
        2. 根据结果微调
        3. 返回该类别的最优配置
        """
        logger.info(f"为类别 {category.value} 搜索最优配置")
        
        # 获取该类别的初始配置
        configs = self.initial_configs.get(category, [])
        
        if not configs:
            # 使用默认配置
            configs = [
                CompileConfig("-O0", "-dce -globalopt", "-Oz"),
                CompileConfig("-O0", "-dce -bdce -globaldce -globalopt -mergefunc", "-Oz"),
            ]
        
        # 评估每个配置
        results = {}
        for config in configs:
            total_size = 0
            total_text = 0
            total_time = 0
            
            for source in sample_files:
                result = self._compile_single(source, config)
                if result.success:
                    total_size += result.object_size
                    total_text += result.text_section_size
                    total_time += result.compilation_time
            
            if sample_files:  # 避免除零
                avg_size = total_size / len(sample_files)
                avg_text = total_text / len(sample_files)
                
                results[config] = {
                    "avg_size": avg_size,
                    "avg_text": avg_text,
                    "avg_time": total_time / len(sample_files)
                }
        
        # 选择最佳配置
        if results:
            best_config = min(results.keys(), key=lambda c: results[c]["avg_text"])
            
            return CategoryConfig(
                category=category,
                config=best_config,
                estimated_improvement=0.0,  # 可以计算相对于基准的改进
                confidence=0.8  # 基于样本数的置信度
            )
        
        # 回退
        return CategoryConfig(
            category=category,
            config=configs[0],
            estimated_improvement=0.0,
            confidence=0.5
        )
    
    def _compile_single(
        self,
        source: str,
        config: CompileConfig
    ) -> FileCompileResult:
        """编译单个文件"""
        result = FileCompileResult(
            source_file=source,
            config=config
        )
        
        # 三阶段编译
        with tempfile.TemporaryDirectory() as temp_dir:
            ir_file = os.path.join(temp_dir, "test.bc")
            opt_ir = os.path.join(temp_dir, "test_opt.bc")
            obj_file = os.path.join(temp_dir, "test.o")
            
            try:
                # 阶段1
                cmd1 = [self.clang_path, config.frontend_level, "-emit-llvm", "-c", source, "-o", ir_file]
                r1 = subprocess.run(cmd1, capture_output=True, text=True, timeout=30)
                if r1.returncode != 0:
                    result.error_message = r1.stderr
                    return result
                
                # 阶段2
                if config.pass_pipeline:
                    cmd2 = ["opt", config.pass_pipeline, "-o", opt_ir, ir_file]
                    r2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=30)
                    if r2.returncode != 0:
                        shutil.copy(ir_file, opt_ir)
                else:
                    shutil.copy(ir_file, opt_ir)
                
                # 阶段3
                cmd3 = [self.clang_path, config.backend_level, "-c", opt_ir, "-o", obj_file]
                r3 = subprocess.run(cmd3, capture_output=True, text=True, timeout=30)
                if r3.returncode != 0:
                    result.error_message = r3.stderr
                    return result
                
                result.success = True
                result.object_size = os.path.getsize(obj_file)
                result.text_section_size = self._get_text_size(obj_file)
                
            except Exception as e:
                result.error_message = str(e)
        
        return result
    
    def _get_text_size(self, obj_file: str) -> int:
        """获取.text段大小"""
        try:
            result = subprocess.run(
                ["size", obj_file], capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split('\n')[-1].split()
                if parts:
                    return int(parts[0])
        except Exception:
            pass
        return 0


class IntelligentOptimizer:
    """
    智能优化器
    
    根据文件特征分类，为不同类别分配不同配置
    """
    
    def __init__(
        self,
        project_root: str,
        clang_path: str = "clang"
    ):
        self.project_root = project_root
        self.clang_path = clang_path
        
        self.classifier = FileClassifier()
        self.config_searcher = CategoryConfigSearcher(clang_path)
        
        # 类别-配置映射
        self.category_configs: Dict[FileCategory, CategoryConfig] = {}
        
        # 项目源文件
        self.project_files: List[FileInfo] = []
    
    def analyze_project(self) -> Dict[FileCategory, int]:
        """分析项目，返回各类别文件数量"""
        source_files = self._discover_source_files()
        self.project_files = self.classifier.classify_batch(source_files)
        
        # 统计
        category_counts = defaultdict(int)
        for f in self.project_files:
            category_counts[f.category] += 1
        
        logger.info(f"项目分析完成:")
        for cat, count in sorted(category_counts.items()):
            logger.info(f"  {cat.value}: {count} 个文件")
        
        return dict(category_counts)
    
    def search_category_configs(
        self,
        samples_per_category: int = 3,
        n_iterations: int = 20
    ) -> Dict[FileCategory, CompileConfig]:
        """
        为每个类别搜索最优配置
        
        Args:
            samples_per_category: 每个类别采样的文件数
            n_iterations: 每个类别的搜索迭代数
        """
        logger.info("开始搜索各类别的最优配置...")
        
        # 按类别分组文件
        category_files: Dict[FileCategory, List[FileInfo]] = defaultdict(list)
        for f in self.project_files:
            category_files[f.category].append(f)
        
        # 为每个类别搜索配置
        for category, files in category_files.items():
            # 采样
            sample_files = [f.path for f in files[:samples_per_category]]
            
            if not sample_files:
                continue
            
            # 搜索该类别的最优配置
            cat_config = self.config_searcher.search_for_category(
                category, sample_files, n_iterations
            )
            
            self.category_configs[category] = cat_config
            
            logger.info(
                f"类别 {category.value}: "
                f"前端={cat_config.config.frontend_level}, "
                f"后端={cat_config.config.backend_level}, "
                f"Pass={cat_config.config.pass_pipeline[:30]}..."
            )
        
        return {cat: cfg.config for cat, cfg in self.category_configs.items()}
    
    def build_project(
        self,
        output_executable: str,
        category_configs: Dict[FileCategory, CompileConfig] = None
    ) -> ProjectBuildResult:
        """
        使用类别配置构建项目
        
        Args:
            output_executable: 输出可执行文件路径
            category_configs: 类别-配置映射，如果为None则使用搜索结果
            
        Returns:
            构建结果
        """
        if category_configs is None:
            category_configs = {cat: cfg.config for cat, cfg in self.category_configs.items()}
        
        # 如果没有配置，使用默认
        if not category_configs:
            default_config = CompileConfig("-O0", "-dce -globalopt", "-Oz")
            for f in self.project_files:
                category_configs[f.category] = default_config
        
        result = ProjectBuildResult(
            config=CompileConfig(),  # 组合配置
            executable_path=output_executable
        )
        
        temp_dir = tempfile.mkdtemp()
        obj_files = []
        
        try:
            start_time = time.time()
            
            # 并行编译每个文件
            from concurrent.futures import ThreadPoolExecutor, as_completed
            
            def compile_with_category(file_info: FileInfo) -> Tuple[str, FileCompileResult]:
                config = category_configs.get(file_info.category)
                if config is None:
                    config = CompileConfig("-O0", "-dce -globalopt", "-Oz")
                
                file_result = self.config_searcher._compile_single(file_info.path, config)
                return (file_info.path, file_result)
            
            with ThreadPoolExecutor(max_workers=4) as executor:
                futures = {
                    executor.submit(compile_with_category, f): f 
                    for f in self.project_files
                }
                
                for future in as_completed(futures):
                    source = futures[future]
                    file_result = future.result()[1]
                    result.file_results[source.path] = file_result
                    
                    if file_result.success:
                        # 获取目标文件路径
                        cache_key = f"{source.name}_{self._get_hash(source.path)}_{file_result.config.to_key()}"
                        obj_file = os.path.join(temp_dir, f"{cache_key}.o")
                        if os.path.exists(obj_file):
                            obj_files.append(obj_file)
            
            # 链接
            if obj_files:
                link_cmd = [self.clang_path, "-Oz", "-o", output_executable] + obj_files
                link_result = subprocess.run(
                    link_cmd, capture_output=True, text=True, timeout=120
                )
                
                if link_result.returncode == 0:
                    result.success = True
                    result.executable_size = os.path.getsize(output_executable)
                    result.text_section_size = self._get_text_size(output_executable)
                    result.build_time = time.time() - start_time
                    
                    logger.info(f"构建成功: {output_executable} ({result.executable_size} bytes)")
                else:
                    result.error_message = link_result.stderr
            else:
                result.error_message = "没有成功编译的源文件"
        
        except Exception as e:
            result.error_message = str(e)
            logger.error(f"构建失败: {e}")
        
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
        
        return result
    
    def _discover_source_files(self) -> List[str]:
        """发现源文件"""
        extensions = ['.c', '.cpp', '.cc']
        exclude_dirs = ['build', 'deps', 'third_party', '.git', '.optimizer_cache']
        
        source_files = []
        for ext in extensions:
            for filepath in Path(self.project_root).rglob(f'*{ext}'):
                if not any(excl in str(filepath) for excl in exclude_dirs):
                    source_files.append(str(filepath))
        
        return sorted(set(source_files))
    
    def _get_hash(self, filepath: str) -> str:
        """获取文件哈希"""
        import hashlib
        with open(filepath, 'rb') as f:
            return hashlib.md5(f.read()).hexdigest()[:8]
    
    def _get_text_size(self, filepath: str) -> int:
        """获取.text段大小"""
        try:
            result = subprocess.run(
                ["size", filepath], capture_output=True, text=True, timeout=10
            )
            if result.returncode == 0:
                parts = result.stdout.strip().split('\n')[-1].split()
                if parts:
                    return int(parts[0])
        except Exception:
            pass
        return 0
    
    def compare_strategies(
        self,
        output_dir: str
    ) -> Dict[str, Dict]:
        """
        比较不同策略的效果
        
        Returns:
            策略名称 -> 效果对比
        """
        results = {}
        
        # 策略1：统一配置
        logger.info("评估：统一配置策略")
        unified_config = CompileConfig("-O0", "-dce -globaldce -globalopt -mergefunc", "-Oz")
        unified_result = self.build_project(
            os.path.join(output_dir, "unified.out"),
            {cat: unified_config for cat in FileCategory}
        )
        results["unified"] = {
            "executable_size": unified_result.executable_size if unified_result.success else None,
            "config": "frontend=-O0, pass=standard, backend=-Oz"
        }
        
        # 策略2：智能分类配置
        logger.info("评估：智能分类策略")
        if self.category_configs:
            category_map = {cat: cfg.config for cat, cfg in self.category_configs.items()}
            intelligent_result = self.build_project(
                os.path.join(output_dir, "intelligent.out"),
                category_map
            )
            results["intelligent"] = {
                "executable_size": intelligent_result.executable_size if intelligent_result.success else None,
                "configs": {cat.value: cfg.config.to_key() for cat, cfg in self.category_configs.items()}
            }
        
        return results


def intelligent_optimization_demo():
    """演示智能分类优化"""
    print("="*70)
    print("智能文件分类优化演示")
    print("="*70)
    
    demo_dir = "/tmp/intelligent_demo"
    
    # 创建测试项目
    if not os.path.exists(demo_dir):
        os.makedirs(os.path.join(demo_dir, "src"))
    
    # 创建不同类别的文件
    test_files = [
        ("tiny.c", 30, 2, 1),       # 极小文件
        ("small.c", 100, 5, 3),     # 小文件
        ("medium.c", 300, 10, 8),   # 中等文件
        ("large.c", 700, 20, 15),   # 大文件
        ("compute.c", 400, 8, 30),  # 计算密集型
    ]
    
    source_files = []
    for name, lines, funcs, loops in test_files:
        source = os.path.join(demo_dir, "src", name)
        with open(source, 'w') as f:
            f.write(f'''/* {name} - {lines} lines, {funcs} functions, {loops} loops */

#include <stdio.h>

/* 一些辅助函数 */
int add(int a, int b) {{ return a + b; }}
int sub(int a, int b) {{ return a - b; }}
int mul(int a, int b) {{ return a * b; }}

void unused_func() {{
    printf("This is unused\\n");
}}

/* 主函数 */
int main() {{
    int result = 0;
    
    for (int i = 0; i < {loops}; i++) {{
        result += i * 2;
    }}
    
    result = add(result, 10);
    result = sub(result, 5);
    result = mul(result, 2);
    
    printf("Result: %d\\n", result);
    return 0;
}}
''')
        source_files.append(source)
    
    # 初始化优化器
    optimizer = IntelligentOptimizer(
        project_root=demo_dir,
        clang_path="/usr/local/llvm-15/bin/clang"
    )
    
    # 分析项目
    category_counts = optimizer.analyze_project()
    
    # 搜索各类别的最优配置
    category_configs = optimizer.search_category_configs(
        samples_per_category=1,
        n_iterations=10
    )
    
    # 构建项目
    result = optimizer.build_project(
        os.path.join(demo_dir, "demo_intelligent.out"),
        category_configs
    )
    
    if result.success:
        print(f"\n智能优化结果:")
        print(f"  可执行文件大小: {result.executable_size} bytes")
        print(f"  .text段大小: {result.text_section_size} bytes")
        print(f"  构建时间: {result.build_time:.2f}s")
        
        print(f"\n各类别配置:")
        for cat, config in category_configs.items():
            print(f"  {cat.value}: {config.frontend_level} + [{config.pass_pipeline[:40]}...] + {config.backend_level}")
    
    # 比较策略
    print("\n比较不同策略...")
    os.makedirs(os.path.join(demo_dir, "compare"), exist_ok=True)
    comparison = optimizer.compare_strategies(os.path.join(demo_dir, "compare"))
    
    for strategy, data in comparison.items():
        print(f"\n{strategy}:")
        if data["executable_size"]:
            print(f"  大小: {data['executable_size']} bytes")
        else:
            print(f"  构建失败")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="智能文件分类优化",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("--demo", action="store_true", help="运行演示")
    
    args = parser.parse_args()
    
    if args.demo:
        intelligent_optimization_demo()
    else:
        print("使用 --demo 运行演示")
        print("\n主要类:")
        print("  - FileClassifier: 文件分类器")
        print("  - CategoryConfigSearcher: 类别配置搜索器")
        print("  - IntelligentOptimizer: 智能优化器（整合）")
