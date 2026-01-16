# -*- coding: utf-8 -*-
"""
差异化分类 + 类别遗传算法搜索 整合方案（最终版）
Differential Classification + Category-based GA Search Integration (Final)

核心改进：
1. 使用 bear 生成 compile_commands.json 获取正确的编译命令
2. 类别间并行搜索
3. .text段大小作为唯一优化指标

完整流程：
1. 执行 bear -- make 生成 compile_commands.json
2. 解析 compile_commands.json 获取每个文件的完整编译命令
3. 智能分类：使用多策略对文件进行分类
4. 类别GA搜索：每个类别独立GA搜索最优配置（并行）
5. 差异化构建：使用原始编译命令+优化Pass构建
6. 链接并计算.text段大小作为最终指标
"""

import os
import sys
import subprocess
import json
import time
import shutil
import logging
import tempfile
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from dataclasses import dataclass
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.intelligent_classifier import (
    IntelligentClassifier,
    FileProfile,
    ClassificationStrategy,
)
from src.genetic_optimizer import (
    GeneticOptimizer,
    Individual,
)
from src.compilation_db_manager import (
    CompilationDatabaseManager,
    CompileCommand,
    CompilationDatabase,
)

logger = logging.getLogger(__name__)


@dataclass
class CategoryConfig:
    """类别的最优配置"""
    category: str
    config: Dict[str, str]
    search_result: Dict[str, Any]
    confidence: float
    file_count: int
    
    def to_dict(self) -> Dict:
        return {
            "category": self.category,
            "config": self.config,
            "search_result": self.search_result,
            "confidence": self.confidence,
            "file_count": self.file_count,
        }


@dataclass
class IntegratedOptimizationResult:
    """整合优化结果"""
    project_name: str
    original_size: int = 0
    original_text_size: int = 0
    optimized_size: int = 0
    optimized_text_size: int = 0
    reduction_bytes: int = 0
    reduction_percent: float = 0.0
    text_reduction_bytes: int = 0
    text_reduction_percent: float = 0.0
    
    category_summary: Dict[str, int] = field(default_factory=dict)
    category_configs: Dict[str, CategoryConfig] = field(default_factory=dict)
    
    build_time: float = 0.0
    search_time: float = 0.0
    
    success: bool = False
    message: str = ""
    
    def to_dict(self) -> Dict:
        return {
            "project_name": self.project_name,
            "original_size": self.original_size,
            "original_text_size": self.original_text_size,
            "optimized_size": self.optimized_size,
            "optimized_text_size": self.optimized_text_size,
            "reduction_bytes": self.reduction_bytes,
            "reduction_percent": self.reduction_percent,
            "text_reduction_bytes": self.text_reduction_bytes,
            "text_reduction_percent": self.text_reduction_percent,
            "category_summary": self.category_summary,
            "category_configs": {
                cat: cfg.to_dict() 
                for cat, cfg in self.category_configs.items()
            },
            "build_time": self.build_time,
            "search_time": self.search_time,
            "success": self.success,
            "message": self.message,
        }


class DifferentialGAOptimizer:
    """
    差异化遗传算法优化器（最终版）
    
    使用 compile_commands.json 作为编译命令来源
    """
    
    def __init__(
        self,
        project_root: str,
        clang_path: str = "clang",
        project_name: str = None,
        classification_strategy: ClassificationStrategy = ClassificationStrategy.HYBRID,
        parallel_search: bool = True,
    ):
        self.project_root = project_root
        self.clang_path = clang_path
        self.project_name = project_name or os.path.basename(project_root)
        self.parallel_search = parallel_search
        
        self.classifier = IntelligentClassifier(strategy=classification_strategy)
        
        # 编译数据库管理器
        self.db_manager = CompilationDatabaseManager(project_root, clang_path)
        self.database: Optional[CompilationDatabase] = None
        
        self.file_profiles: List[FileProfile] = []
        self.category_files: Dict[str, List[FileProfile]] = {}
        self.category_best_configs: Dict[str, Individual] = {}
        
        self.cache_dir = os.path.join(project_root, ".optimizer_cache")
        os.makedirs(self.cache_dir, exist_ok=True)
    
    def generate_compilation_database(self, build_command: str = "make") -> bool:
        """
        使用 bear 生成 compile_commands.json
        
        Args:
            build_command: 构建命令
            
        Returns:
            是否成功
        """
        logger.info("="*70)
        logger.info("步骤0: 生成编译数据库")
        logger.info("="*70)
        
        # 检查 bear
        result = subprocess.run(
            ["which", "bear"], 
            capture_output=True, 
            text=True
        )
        
        if result.returncode != 0:
            logger.error("bear 未安装，请先安装: sudo apt install bear")
            return False
        
        logger.info(f"执行构建命令: {build_command}")
        
        # 生成编译数据库
        success = self.db_manager.generate_with_bear(build_command)
        
        if success:
            self.database = self.db_manager.database
            logger.info(f"成功加载 {len(self.database.commands)} 个编译命令")
        else:
            logger.error("生成编译数据库失败")
        
        return success
    
    def load_compilation_database(self) -> bool:
        """
        加载已有的 compile_commands.json
        
        Returns:
            是否成功
        """
        if self.db_manager.load():
            self.database = self.db_manager.database
            logger.info(f"加载了 {len(self.database.commands)} 个编译命令")
            return True
        return False
    
    def classify_files(self) -> Dict[str, List[FileProfile]]:
        """对源文件进行分类"""
        if not self.database:
            raise ValueError("编译数据库未加载，请先调用 generate_compilation_database() 或 load_compilation_database()")
        
        source_files = self.database.get_all_source_files()
        
        logger.info(f"开始分类 {len(source_files)} 个源文件...")
        
        self.file_profiles = self.classifier.classify_project(
            project_root=self.project_root,
            source_files=source_files,
            entry_point="main.c"
        )
        
        self.category_files = {}
        for profile in self.file_profiles:
            cat = profile.suggested_category
            if cat not in self.category_files:
                self.category_files[cat] = []
            self.category_files[cat].append(profile)
        
        logger.info("分类完成:")
        for cat, profiles in sorted(self.category_files.items()):
            logger.info(f"  {cat}: {len(profiles)} 个文件")
        
        return self.category_files
    
    def _search_category_worker(
        self,
        category: str,
        profiles: List[FileProfile],
        n_iterations: int,
        population_size: int
    ) -> Tuple[str, CategoryConfig, Individual]:
        """搜索类别的最优配置（工作函数，用于并行）"""
        logger.info(f"搜索类别 '{category}' 的最优配置...")
        
        # 获取该类别的编译命令
        source_files = [p.path for p in profiles]
        
        # 获取对应的编译命令
        category_cmds = []
        for source in source_files:
            cmd = self.database.get_command_for_file(source)
            if cmd:
                category_cmds.append((source, cmd))
        
        if not category_cmds:
            logger.warning(f"类别 '{category}' 没有找到编译命令")
            return None
        
        # 初始化GA
        ga = GeneticOptimizer(
            project_root=self.project_root,
            clang_path=self.clang_path,
            source_files=source_files
        )
        ga.population_size = population_size
        ga.max_generations = n_iterations // 3
        ga.mutation_rate = 0.3
        ga.crossover_rate = 0.7
        ga.elite_size = 3
        
        # 自定义编译函数（使用原始编译命令）
        def compile_with_original_commands(individual: Individual, output: str) -> int:
            temp_dir = tempfile.mkdtemp()
            try:
                obj_files = []
                
                for source, compile_cmd in category_cmds:
                    success, size = self._compile_with_config(
                        source, compile_cmd, individual, temp_dir
                    )
                    if success:
                        obj_file = os.path.join(
                            temp_dir, 
                            os.path.basename(source).replace('.c', '.o').replace('.cpp', '.o')
                        )
                        if os.path.exists(obj_file):
                            obj_files.append(obj_file)
                
                if not obj_files:
                    return 0
                
                # 链接
                link_cmd = [self.clang_path, "-Oz", "-o", output] + obj_files
                r = subprocess.run(link_cmd, capture_output=True, text=True, timeout=60)
                if r.returncode != 0:
                    return 0
                
                # 获取.text段大小
                return self._get_text_size(output)
                
            finally:
                shutil.rmtree(temp_dir, ignore_errors=True)
        
        # 使用自定义编译函数
        ga._build_with_individual = compile_with_original_commands
        
        # 执行搜索
        result = ga.search(output_prefix=f"ga_search_{category}", verbose=False)
        
        config = CategoryConfig(
            category=category,
            config={
                "frontend_level": result.best_individual.frontend_level,
                "pass_pipeline": result.best_individual.pass_pipeline,
                "backend_level": result.best_individual.backend_level,
                "use_lto": str(result.best_individual.use_lto),
            },
            search_result={
                "executable_size": result.best_individual.executable_size,
                "generations": result.generations,
                "search_time": result.total_time,
                "converged": result.converged,
                "history": result.history,
            },
            confidence=sum(p.category_confidence for p in profiles) / len(profiles),
            file_count=len(source_files),
        )
        
        return (category, config, result.best_individual)
    
    def _compile_with_config(
        self,
        source: str,
        compile_cmd: CompileCommand,
        individual: Individual,
        temp_dir: str
    ) -> Tuple[bool, int]:
        """使用指定配置编译单个文件"""
        try:
            # 解析原始命令
            original_args = compile_cmd.arguments
            compiler = original_args[0] if original_args else self.clang_path
            original_flags = original_args[1:] if len(original_args) > 1 else []
            
            # 过滤冲突标志
            filtered_flags = [
                f for f in original_flags 
                if not f.startswith("-O") 
                and f != "-c" 
                and not f.startswith("-emit-llvm")
            ]
            flags_str = " ".join(filtered_flags)
            
            # 文件路径
            source_name = os.path.basename(source)
            ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
            opt_ir = os.path.join(temp_dir, f"opt_{source_name}.bc")
            obj_file = os.path.join(temp_dir, f"{source_name}.o")
            
            # 阶段1: 生成IR
            cmd1 = f"{compiler} {individual.frontend_level} {flags_str} -emit-llvm -c {source} -o {ir_file}"
            r1 = subprocess.run(cmd1, shell=True, capture_output=True, text=True, timeout=30)
            if r1.returncode != 0:
                return False, 0
            
            # 阶段2: 运行Pass
            if individual.pass_pipeline:
                cmd2 = f"opt {individual.pass_pipeline} {ir_file} -o {opt_ir}"
                r2 = subprocess.run(cmd2, shell=True, capture_output=True, text=True, timeout=30)
                if r2.returncode != 0:
                    shutil.copy(ir_file, opt_ir)
            else:
                shutil.copy(ir_file, opt_ir)
            
            # 阶段3: 生成目标文件
            cmd3 = f"{compiler} {individual.backend_level} -c {opt_ir} -o {obj_file}"
            r3 = subprocess.run(cmd3, shell=True, capture_output=True, text=True, timeout=30)
            if r3.returncode != 0:
                return False, 0
            
            return True, os.path.getsize(obj_file)
            
        except Exception as e:
            logger.error(f"编译失败 {source}: {e}")
            return False, 0
    
    def _get_text_size(self, executable: str) -> int:
        """获取.text段大小"""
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
    
    def search_all_categories(
        self,
        n_iterations_per_category: int = 30,
        population_size: int = 15
    ) -> Dict[str, CategoryConfig]:
        """为所有类别搜索最优配置（并行化）"""
        logger.info("="*70)
        logger.info("开始为所有类别搜索最优配置")
        logger.info(f"并行搜索: {'是' if self.parallel_search else '否'}")
        logger.info("="*70)
        
        search_start = time.time()
        results: Dict[str, CategoryConfig] = {}
        
        # 准备搜索任务
        tasks = []
        for category, profiles in self.category_files.items():
            if profiles:
                tasks.append((category, profiles))
        
        if self.parallel_search and len(tasks) > 1:
            # 并行搜索
            with ThreadPoolExecutor(max_workers=len(tasks)) as executor:
                futures = {
                    executor.submit(
                        self._search_category_worker,
                        cat, profs, n_iterations_per_category, population_size
                    ): cat 
                    for cat, profs in tasks
                }
                
                for future in as_completed(futures):
                    cat = futures[future]
                    try:
                        result = future.result()
                        if result:
                            category, config, individual = result
                            results[category] = config
                            self.category_best_configs[category] = individual
                            logger.info(f"类别 '{cat}' 搜索完成")
                    except Exception as e:
                        logger.error(f"类别 '{cat}' 搜索失败: {e}")
        else:
            # 顺序搜索
            for category, profiles in tasks:
                try:
                    result = self._search_category_worker(
                        category, profiles, n_iterations_per_category, population_size
                    )
                    if result:
                        category, config, individual = result
                        results[category] = config
                        self.category_best_configs[category] = individual
                except Exception as e:
                    logger.error(f"类别 '{category}' 搜索失败: {e}")
        
        search_time = time.time() - search_start
        logger.info(f"所有类别搜索完成，耗时: {search_time:.1f}s")
        
        return results
    
    def build_baseline(self, output_executable: str) -> Tuple[int, int]:
        """构建基准版本（使用标准编译命令 + -Oz后端）"""
        logger.info("构建基准版本...")
        
        temp_dir = tempfile.mkdtemp()
        try:
            obj_files = []
            
            for cmd in self.database.commands:
                # 使用原始编译命令但替换后端为-Oz
                original_args = cmd.arguments
                compiler = original_args[0] if original_args else self.clang_path
                original_flags = original_args[1:] if len(original_args) > 1 else []
                
                filtered_flags = [
                    f for f in original_flags 
                    if not f.startswith("-O") and f != "-c" and not f.startswith("-emit-llvm")
                ]
                flags_str = " ".join(filtered_flags)
                
                source_name = os.path.basename(cmd.file)
                ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
                obj_file = os.path.join(temp_dir, f"{source_name}.o")
                
                # 阶段1: 生成IR
                cmd1 = f"{compiler} -O0 {flags_str} -emit-llvm -c {cmd.file} -o {ir_file}"
                r1 = subprocess.run(cmd1, shell=True, capture_output=True, text=True, timeout=30)
                if r1.returncode != 0:
                    continue
                
                # 阶段2: 无Pass
                opt_ir = ir_file.replace('.bc', '_opt.bc')
                shutil.copy(ir_file, opt_ir)
                
                # 阶段3: -Oz
                cmd3 = f"{compiler} -Oz -c {opt_ir} -o {obj_file}"
                r3 = subprocess.run(cmd3, shell=True, capture_output=True, text=True, timeout=30)
                if r3.returncode == 0:
                    obj_files.append(obj_file)
            
            if not obj_files:
                return 0, 0
            
            link_cmd = [self.clang_path, "-Oz", "-o", output_executable] + obj_files
            r_link = subprocess.run(link_cmd, capture_output=True, text=True, timeout=120)
            if r_link.returncode != 0:
                return 0, 0
            
            text_size = self._get_text_size(output_executable)
            file_size = os.path.getsize(output_executable)
            
            logger.info(f"基准构建成功: {file_size} bytes, .text={text_size}")
            
            return file_size, text_size
            
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def build_with_differential_configs(
        self,
        output_executable: str,
        category_configs: Dict[str, CategoryConfig] = None
    ) -> Tuple[int, int]:
        """使用差异化配置构建"""
        if category_configs is None:
            category_configs = self.category_best_configs
        
        logger.info("开始差异化构建...")
        
        temp_dir = tempfile.mkdtemp()
        try:
            obj_files = []
            
            # 文件路径到类别的映射
            file_to_category = {p.path: p.suggested_category for p in self.file_profiles}
            
            def compile_file(cmd: CompileCommand) -> Tuple[str, bool]:
                category = file_to_category.get(cmd.file, "medium")
                
                if category in category_configs:
                    cat_cfg = category_configs[category]
                    if isinstance(cat_cfg, CategoryConfig):
                        cfg = cat_cfg.config
                    else:
                        cfg = cat_cfg
                else:
                    cfg = {"frontend_level": "-O0", "pass_pipeline": "", "backend_level": "-Oz"}
                
                # 解析原始命令
                original_args = cmd.arguments
                compiler = original_args[0] if original_args else self.clang_path
                original_flags = original_args[1:] if len(original_args) > 1 else []
                
                filtered_flags = [
                    f for f in original_flags 
                    if not f.startswith("-O") and f != "-c" and not f.startswith("-emit-llvm")
                ]
                flags_str = " ".join(filtered_flags)
                
                source_name = os.path.basename(cmd.file)
                ir_file = os.path.join(temp_dir, f"temp_{source_name}.bc")
                opt_ir = os.path.join(temp_dir, f"opt_{source_name}.bc")
                obj_file = os.path.join(temp_dir, f"{source_name}.o")
                
                # 阶段1: 生成IR
                cmd1 = f"{compiler} {cfg['frontend_level']} {flags_str} -emit-llvm -c {cmd.file} -o {ir_file}"
                r1 = subprocess.run(cmd1, shell=True, capture_output=True, text=True, timeout=30)
                if r1.returncode != 0:
                    return cmd.file, False
                
                # 阶段2: 运行Pass
                passes = cfg.get('pass_pipeline', '')
                if passes:
                    cmd2 = f"opt {passes} {ir_file} -o {opt_ir}"
                    r2 = subprocess.run(cmd2, shell=True, capture_output=True, text=True, timeout=30)
                    if r2.returncode != 0:
                        shutil.copy(ir_file, opt_ir)
                else:
                    shutil.copy(ir_file, opt_ir)
                
                # 阶段3: 生成目标文件
                cmd3 = f"{compiler} {cfg['backend_level']} -c {opt_ir} -o {obj_file}"
                r3 = subprocess.run(cmd3, shell=True, capture_output=True, text=True, timeout=30)
                if r3.returncode != 0:
                    return cmd.file, False
                
                obj_files.append(obj_file)
                return cmd.file, True
            
            with ThreadPoolExecutor(max_workers=8) as executor:
                futures = {
                    executor.submit(compile_file, cmd): cmd.file
                    for cmd in self.database.commands
                }
                
                for future in as_completed(futures):
                    source, success = future.result()
                    if not success:
                        logger.warning(f"编译失败: {source}")
            
            if not obj_files:
                logger.error("没有成功编译的文件")
                return 0, 0
            
            link_cmd = [self.clang_path, "-Oz", "-o", output_executable] + obj_files
            r_link = subprocess.run(link_cmd, capture_output=True, text=True, timeout=120)
            if r_link.returncode != 0:
                logger.error(f"链接失败: {r_link.stderr}")
                return 0, 0
            
            text_size = self._get_text_size(output_executable)
            file_size = os.path.getsize(output_executable)
            
            logger.info(f"差异化构建成功: {file_size} bytes, .text={text_size}")
            
            return file_size, text_size
            
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)
    
    def optimize(
        self,
        output_dir: str = None,
        build_command: str = "make",
        n_iterations_per_category: int = 30,
        build_baseline: bool = True
    ) -> IntegratedOptimizationResult:
        """
        执行完整的差异化优化流程
        
        流程：
        1. bear -- make 生成 compile_commands.json
        2. 解析编译数据库获取每个文件的完整编译命令
        3. 智能分类
        4. 类别GA搜索（并行）
        5. 差异化构建
        6. 计算.text段大小
        """
        result = IntegratedOptimizationResult(project_name=self.project_name)
        total_start = time.time()
        output_dir = output_dir or self.cache_dir
        
        # 1. 生成编译数据库
        logger.info("="*70)
        logger.info("步骤1: 生成编译数据库")
        logger.info("="*70)
        
        if not self.generate_compilation_database(build_command):
            result.message = "生成编译数据库失败"
            return result
        
        # 2. 分类
        logger.info("="*70)
        logger.info("步骤2: 智能分类")
        logger.info("="*70)
        
        self.classify_files()
        result.category_summary = self.classifier.get_category_summary()
        
        # 3. 搜索每个类别的最优配置
        logger.info("="*70)
        logger.info("步骤3: 类别遗传算法搜索（并行）")
        logger.info("="*70)
        
        category_results = self.search_all_categories(n_iterations_per_category)
        
        for cat, cat_config in category_results.items():
            self.category_best_configs[cat] = cat_config
        
        result.category_configs = category_results
        result.search_time = sum(
            cat.search_result.get("search_time", 0) 
            for cat in category_results.values()
        )
        
        # 4. 构建基准版本
        if build_baseline:
            logger.info("="*70)
            logger.info("步骤4: 构建基准版本")
            logger.info("="*70)
            
            baseline_path = os.path.join(output_dir, "baseline.out")
            baseline_size, baseline_text = self.build_baseline(baseline_path)
            result.original_size = baseline_size
            result.original_text_size = baseline_text
            logger.info(f"基准版本: size={baseline_size}, .text={baseline_text}")
        
        # 5. 构建优化版本
        logger.info("="*70)
        logger.info("步骤5: 差异化构建优化版本")
        logger.info("="*70)
        
        optimized_path = os.path.join(output_dir, "optimized.out")
        optimized_size, optimized_text = self.build_with_differential_configs(optimized_path)
        result.optimized_size = optimized_size
        result.optimized_text_size = optimized_text
        
        # 6. 计算优化效果
        if result.original_text_size > 0 and optimized_text > 0:
            result.text_reduction_bytes = result.original_text_size - optimized_text
            result.text_reduction_percent = (
                result.text_reduction_bytes / result.original_text_size * 100
            )
            result.reduction_bytes = result.original_size - optimized_size
            result.reduction_percent = (
                result.reduction_bytes / result.original_size * 100
            )
            result.success = True
            result.message = f"优化成功！.text段减小 {result.text_reduction_percent:.2f}%"
        elif optimized_text > 0:
            result.success = True
            result.message = "优化构建成功（无基准对比）"
        
        result.build_time = time.time() - total_start
        
        # 7. 打印结果
        logger.info("="*70)
        logger.info("优化完成！")
        logger.info("="*70)
        logger.info(f"总耗时: {result.build_time:.1f}s")
        logger.info(f"基准 .text: {result.original_text_size} bytes")
        logger.info(f"优化 .text: {result.optimized_text_size} bytes")
        logger.info(f"体积减小: {result.text_reduction_bytes} bytes ({result.text_reduction_percent:.2f}%)")
        
        return result
    
    def export_config(self, output_path: str):
        """导出配置"""
        config = {
            "project": self.project_name,
            "category_configs": {
                cat: {
                    "frontend_level": ind.frontend_level,
                    "pass_pipeline": ind.pass_pipeline,
                    "backend_level": ind.backend_level,
                    "use_lto": ind.use_lto,
                }
                for cat, ind in self.category_best_configs.items()
            },
            "file_profiles": [p.to_dict() for p in self.file_profiles],
        }
        
        with open(output_path, 'w') as f:
            json.dump(config, f, indent=2)
        
        logger.info(f"配置已导出: {output_path}")


def demo_differential_optimization():
    """演示差异化优化流程"""
    print("="*70)
    print("差异化分类 + 类别遗传算法搜索（最终版）")
    print("="*70)
    print("使用 bear 生成 compile_commands.json 获取正确的编译命令")
    print("="*70)
    
    # 检查 bear
    result = subprocess.run(["which", "bear"], capture_output=True, text=True)
    if result.returncode != 0:
        print("错误: bear 未安装")
        print("请安装: sudo apt install bear")
        return
    
    print("bear 已安装")
    print("\\n演示流程:")
    print("  1. bear -- make    # 生成 compile_commands.json")
    print("  2. 解析编译数据库   # 获取每个文件的完整编译命令")
    print("  3. 智能分类         # 按文件特征分类")
    print("  4. 类别GA搜索       # 为每个类别搜索最优配置")
    print("  5. 差异化构建       # 使用最优配置构建")
    print("  6. 计算.text段大小  # 作为最终优化指标")
    
    print("\\n使用方法:")
    print("  optimizer = DifferentialGAOptimizer('/path/to/project')")
    print("  result = optimizer.optimize(build_command='make -j4')")


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(
        description="差异化分类 + 类别GA搜索（最终版）",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument("--demo", action="store_true", help="运行演示")
    parser.add_argument("--build", type=str, default="make", help="构建命令", metavar="CMD")
    
    args = parser.parse_args()
    
    if args.demo:
        demo_differential_optimization()
    else:
        print("使用 --demo 运行演示")
        print("\\n使用方法:")
        print("  1. 在项目目录中执行: bear -- make")
        print("  2. 然后运行优化器")
        print("\\n或者直接运行:")
        print("  python -m src.differential_optimizer --build 'make -j4'")
