# -*- coding: utf-8 -*-
"""
程序特征提取模块
Program Feature Extraction Module

本模块负责从源代码和LLVM IR中提取多层次的程序特征，为后续的优化决策提供基础数据支持。
"""

import os
import re
import subprocess
import json
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class FeatureCategory(Enum):
    """特征类别枚举"""
    SYNTAX_FEATURES = "syntax_features"
    SEMANTIC_FEATURES = "semantic_features"
    STRUCTURAL_FEATURES = "structural_features"


@dataclass
class SyntaxFeatures:
    """语法层面的程序特征"""
    # 基本统计特征
    source_lines: int = 0                  # 源代码总行数
    code_lines: int = 0                    # 代码行数（不含空行和注释）
    comment_lines: int = 0                 # 注释行数
    blank_lines: int = 0                   # 空行数

    # 函数相关特征
    function_count: int = 0                # 函数总数
    avg_function_length: float = 0.0       # 平均函数长度
    max_function_length: int = 0           # 最大函数长度
    min_function_length: int = 0           # 最小函数长度

    # 复杂度和结构特征
    total_variables: int = 0               # 变量总数
    total_branches: int = 0                # 分支语句总数
    total_loops: int = 0                   # 循环语句总数
    nested_loop_max_depth: int = 0         # 最大循环嵌套深度

    # 宏和预处理
    macro_definitions: int = 0             # 宏定义数量
    include_directives: int = 0            # 头文件包含数量

    def to_vector(self) -> List[float]:
        """将特征转换为向量形式"""
        return [
            self.source_lines, self.code_lines, self.comment_lines, self.blank_lines,
            self.function_count, self.avg_function_length, self.max_function_length,
            self.min_function_length, self.total_variables, self.total_branches,
            self.total_loops, self.nested_loop_max_depth, self.macro_definitions,
            self.include_directives
        ]

    def get_feature_names(self) -> List[str]:
        """获取特征名称列表"""
        return [
            "source_lines", "code_lines", "comment_lines", "blank_lines",
            "function_count", "avg_function_length", "max_function_length",
            "min_function_length", "total_variables", "total_branches",
            "total_loops", "nested_loop_max_depth", "macro_definitions",
            "include_directives"
        ]


@dataclass
class SemanticFeatures:
    """语义层面的程序特征（基于LLVM IR分析）"""
    # 指令统计
    total_instructions: int = 0            # 总指令数
    branch_instructions: int = 0           # 分支指令数
    load_instructions: int = 0             # 加载指令数
    store_instructions: int = 0            # 存储指令数
    call_instructions: int = 0             # 调用指令数
    phi_instructions: int = 0              # PHI指令数

    # 计算特征
    arithmetic_instructions: int = 0       # 算术指令数
    bitwise_instructions: int = 0          # 位操作指令数
    memory_access_ratio: float = 0.0       # 内存访问比例

    # 函数调用特征
    direct_calls: int = 0                  # 直接调用数
    indirect_calls: int = 0                # 间接调用数
    call_graph_depth: int = 0              # 调用图深度

    # 循环特征
    loop_count: int = 0                    # 循环数量
    loops_with_induction: int = 0          # 包含归纳变量的循环数
    avg_loop_length: float = 0.0           # 平均循环长度

    def to_vector(self) -> List[float]:
        """将特征转换为向量形式"""
        return [
            self.total_instructions, self.branch_instructions, self.load_instructions,
            self.store_instructions, self.call_instructions, self.phi_instructions,
            self.arithmetic_instructions, self.bitwise_instructions, self.memory_access_ratio,
            self.direct_calls, self.indirect_calls, self.call_graph_depth,
            self.loop_count, self.loops_with_induction, self.avg_loop_length
        ]

    def get_feature_names(self) -> List[str]:
        """获取特征名称列表"""
        return [
            "total_instructions", "branch_instructions", "load_instructions",
            "store_instructions", "call_instructions", "phi_instructions",
            "arithmetic_instructions", "bitwise_instructions", "memory_access_ratio",
            "direct_calls", "indirect_calls", "call_graph_depth",
            "loop_count", "loops_with_induction", "avg_loop_length"
        ]


@dataclass
class StructuralFeatures:
    """结构层面的程序特征"""
    # 控制流图特征
    basic_block_count: int = 0             # 基本块数量
    avg_basic_blocks_per_function: float = 0.0  # 每个函数的平均基本块数
    max_basic_blocks_in_function: int = 0  # 单个函数的最大基本块数

    # 边和连接特征
    control_flow_edges: int = 0            # 控制流边数
    control_flow_density: float = 0.0      # 控制流密度

    # 数据依赖特征
    data_dependencies: int = 0             # 数据依赖边数
    dependency_depth: int = 0              # 依赖深度

    # 函数间调用特征
    public_functions: int = 0              # 公共函数数量
    static_functions: int = 0              # 静态函数数量
    external_calls: int = 0                # 外部函数调用数

    # 复杂度指标
    cyclomatic_complexity: float = 0.0     # 圈复杂度
    halstead_complexity: float = 0.0       # Halstead复杂度

    def to_vector(self) -> List[float]:
        """将特征转换为向量形式"""
        return [
            self.basic_block_count, self.avg_basic_blocks_per_function,
            self.max_basic_blocks_in_function, self.control_flow_edges,
            self.control_flow_density, self.data_dependencies, self.dependency_depth,
            self.public_functions, self.static_functions, self.external_calls,
            self.cyclomatic_complexity, self.halstead_complexity
        ]

    def get_feature_names(self) -> List[str]:
        """获取特征名称列表"""
        return [
            "basic_block_count", "avg_basic_blocks_per_function",
            "max_basic_blocks_in_function", "control_flow_edges",
            "control_flow_density", "data_dependencies", "dependency_depth",
            "public_functions", "static_functions", "external_calls",
            "cyclomatic_complexity", "halstead_complexity"
        ]


@dataclass
class ProgramFeatures:
    """完整的程序特征集合"""
    syntax: SyntaxFeatures = field(default_factory=SyntaxFeatures)
    semantic: SemanticFeatures = field(default_factory=SemanticFeatures)
    structural: StructuralFeatures = field(default_factory=StructuralFeatures)

    def to_full_vector(self) -> List[float]:
        """获取完整的特征向量"""
        return (
            self.syntax.to_vector() +
            self.semantic.to_vector() +
            self.structural.to_vector()
        )

    def get_all_feature_names(self) -> List[str]:
        """获取所有特征名称"""
        return (
            self.syntax.get_feature_names() +
            self.semantic.get_feature_names() +
            self.structural.get_feature_names()
        )

    def to_dict(self) -> Dict[str, Any]:
        """将特征转换为字典形式"""
        result = {}
        for feature in [self.syntax, self.semantic, self.structural]:
            for name, value in zip(feature.get_feature_names(), feature.to_vector()):
                result[name] = value
        return result


class FeatureExtractor:
    """
    程序特征提取器

    负责从源代码和LLVM IR中提取多层次的程序特征。

    特性：
    1. 支持多种特征类别：语法特征、语义特征、结构特征
    2. 可以从源代码直接提取，也可以从LLVM IR提取
    3. 提供了便捷的特征向量生成方法
    4. 支持批量处理多个源文件

    使用示例：
        extractor = FeatureExtractor()
        features = extractor.extract_from_source("program.c")
        vector = features.to_full_vector()
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化特征提取器

        Args:
            config: 配置字典，包含特征提取的各项参数
        """
        self.config = config or {}
        self._setup_logging()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def extract_from_source(self, source_path: str) -> ProgramFeatures:
        """
        从源代码文件提取特征

        Args:
            source_path: 源代码文件路径

        Returns:
            ProgramFeatures: 提取的程序特征

        Raises:
            FileNotFoundError: 如果源文件不存在
            ValueError: 如果源文件格式不支持
        """
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"源文件不存在: {source_path}")

        self.logger.info(f"开始从 {source_path} 提取特征")

        features = ProgramFeatures()

        # 提取语法特征
        if self._is_enabled("syntax_features"):
            features.syntax = self._extract_syntax_features(source_path)

        # 如果需要语义和结构特征，需要先编译为LLVM IR
        ir_path = self._compile_to_ir(source_path)
        if ir_path and self._is_enabled("semantic_features"):
            features.semantic = self._extract_semantic_features(ir_path)

        if ir_path and self._is_enabled("structural_features"):
            features.structural = self._extract_structural_features(ir_path)

        # 清理临时IR文件
        if ir_path and os.path.exists(ir_path):
            try:
                os.remove(ir_path)
            except OSError:
                pass

        self.logger.info(f"特征提取完成，共 {len(features.to_full_vector())} 个特征")

        return features

    def extract_from_ir(self, ir_path: str) -> ProgramFeatures:
        """
        从LLVM IR文件提取特征

        Args:
            ir_path: LLVM IR文件路径

        Returns:
            ProgramFeatures: 提取的程序特征
        """
        if not os.path.exists(ir_path):
            raise FileNotFoundError(f"IR文件不存在: {ir_path}")

        features = ProgramFeatures()

        if self._is_enabled("semantic_features"):
            features.semantic = self._extract_semantic_features(ir_path)

        if self._is_enabled("structural_features"):
            features.structural = self._extract_structural_features(ir_path)

        return features

    def _is_enabled(self, category: str) -> bool:
        """检查特征类别是否启用"""
        enabled = self.config.get("enabled_categories", [])
        return category in enabled or not enabled

    def _compile_to_ir(self, source_path: str) -> Optional[str]:
        """
        将源代码编译为LLVM IR

        Args:
            source_path: 源代码路径

        Returns:
            IR文件路径，失败返回None
        """
        try:
            ir_path = source_path.replace(".c", ".bc").replace(".cpp", ".bc")
            cmd = [
                "clang", "-S", "-emit-llvm", "-O0", "-o", ir_path, source_path
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

            if result.returncode == 0 and os.path.exists(ir_path):
                return ir_path
            else:
                self.logger.warning(f"编译到IR失败: {result.stderr}")
                return None

        except subprocess.TimeoutExpired:
            self.logger.error("编译到IR超时")
            return None
        except Exception as e:
            self.logger.error(f"编译到IR时出错: {e}")
            return None

    def _extract_syntax_features(self, source_path: str) -> SyntaxFeatures:
        """提取语法特征"""
        features = SyntaxFeatures()

        try:
            with open(source_path, 'r', encoding='utf-8') as f:
                content = f.read()
                lines = content.split('\n')

            features.source_lines = len(lines)
            features.blank_lines = sum(1 for line in lines if line.strip() == '')

            # 统计注释行
            in_multiline_comment = False
            for line in lines:
                stripped = line.strip()

                # 检查多行注释开始/结束
                if '/*' in stripped and '*/' in stripped:
                    features.comment_lines += 1
                    continue
                if '/*' in stripped:
                    in_multiline_comment = True
                    features.comment_lines += 1
                    continue
                if '*/' in stripped:
                    in_multiline_comment = False
                    features.comment_lines += 1
                    continue
                if in_multiline_comment:
                    features.comment_lines += 1
                    continue

                # 检查单行注释
                if '//' in stripped:
                    features.comment_lines += 1
                    continue

                # 统计代码行
                if stripped and not stripped.startswith('#'):
                    features.code_lines += 1

            # 统计函数
            functions = self._extract_functions(content)
            features.function_count = len(functions)

            if functions:
                lengths = [len(f.split('\n')) for f in functions]
                features.avg_function_length = sum(lengths) / len(lengths)
                features.max_function_length = max(lengths)
                features.min_function_length = min(lengths)

            # 统计变量
            features.total_variables = len(re.findall(r'\b(int|float|double|char|void|bool|long)\s+\*?\s*\w+\s*[;=]', content))

            # 统计分支
            features.total_branches = (
                len(re.findall(r'\bif\s*\(', content)) +
                len(re.findall(r'\bswitch\s*\(', content)) +
                len(re.findall(r'\belse\b', content))
            )

            # 统计循环
            loop_patterns = [r'\bfor\s*\(', r'\bwhile\s*\(', r'\bdo\b']
            for pattern in loop_patterns:
                features.total_loops += len(re.findall(pattern, content))

            features.nested_loop_max_depth = self._calculate_nesting_depth(content)

            # 统计宏和头文件
            features.macro_definitions = len(re.findall(r'^#define\s+\w+', content, re.MULTILINE))
            features.include_directives = len(re.findall(r'^#include', content, re.MULTILINE))

        except Exception as e:
            self.logger.error(f"提取语法特征时出错: {e}")

        return features

    def _extract_functions(self, content: str) -> List[str]:
        """提取函数列表"""
        functions = []
        pattern = r'(?:void|int|float|double|char|bool|long|short|unsigned|auto|static)\s*\*?\s*(\w+)\s*\([^)]*\)\s*\{'

        for match in re.finditer(pattern, content):
            func_name = match.group(1)
            start = match.start()

            # 找到函数体的开始和结束
            brace_count = 0
            end = start
            found_start = False

            for i, char in enumerate(content[start:]):
                if char == '{':
                    if not found_start:
                        found_start = True
                        brace_count = 1
                    else:
                        brace_count += 1
                elif char == '}':
                    brace_count -= 1
                    if brace_count == 0 and found_start:
                        end = start + i + 1
                        break

            if found_start:
                functions.append(content[start:end])

        return functions

    def _calculate_nesting_depth(self, content: str) -> int:
        """计算最大嵌套深度"""
        max_depth = 0
        current_depth = 0

        for char in content:
            if char == '{':
                current_depth += 1
                max_depth = max(max_depth, current_depth)
            elif char == '}':
                current_depth = max(0, current_depth - 1)

        return max_depth

    def _extract_semantic_features(self, ir_path: str) -> SemanticFeatures:
        """从LLVM IR提取语义特征"""
        features = SemanticFeatures()

        try:
            # 使用llvm-as将.bc转换为.ll（如果需要）
            ll_path = ir_path.replace(".bc", ".ll")
            if ir_path.endswith(".bc"):
                cmd = ["llvm-dis", ir_path, "-o", ll_path]
                subprocess.run(cmd, capture_output=True, timeout=30)
                ir_path = ll_path

            if not os.path.exists(ir_path):
                return features

            with open(ir_path, 'r', encoding='utf-8') as f:
                ir_content = f.read()

            # 统计各种指令
            features.total_instructions = len(re.findall(r'\s+\w+\s+', ir_content))

            # 统计分支指令
            branch_patterns = [
                r'\bbr\s+i\d+\s',      # 条件分支
                r'\bunreachable\b'     # 不可达
            ]
            for pattern in branch_patterns:
                features.branch_instructions += len(re.findall(pattern, ir_content))

            # 统计内存访问指令
            features.load_instructions = len(re.findall(r'\bload\s', ir_content))
            features.store_instructions = len(re.findall(r'\bstore\s', ir_content))

            # 统计调用指令
            features.call_instructions = len(re.findall(r'\bcall\s', ir_content))

            # 统计PHI指令
            features.phi_instructions = len(re.findall(r'\bphi\b', ir_content))

            # 计算内存访问比例
            total_memory_ops = features.load_instructions + features.store_instructions
            if features.total_instructions > 0:
                features.memory_access_ratio = total_memory_ops / features.total_instructions

            # 统计计算指令
            features.arithmetic_instructions = (
                len(re.findall(r'\badd\b', ir_content)) +
                len(re.findall(r'\bsub\b', ir_content)) +
                len(re.findall(r'\bmul\b', ir_content)) +
                len(re.findall(r'\bsdiv\b', ir_content)) +
                len(re.findall(r'\bfadd\b', ir_content)) +
                len(re.findall(r'\bfmul\b', ir_content))
            )

            features.bitwise_instructions = (
                len(re.findall(r'\band\b', ir_content)) +
                len(re.findall(r'\bor\b', ir_content)) +
                len(re.findall(r'\bxor\b', ir_content))
            )

            # 统计循环
            features.loop_count = len(re.findall(r'\bbr\b.*label\s+\w+\s*.*\bbackedge\b', ir_content))
            if features.loop_count == 0:
                # 备用方法：查找循环头
                features.loop_count = len(re.findall(r'\b%for\.\b', ir_content))

            # 清理临时文件
            if os.path.exists(ll_path):
                try:
                    os.remove(ll_path)
                except OSError:
                    pass

        except Exception as e:
            self.logger.error(f"提取语义特征时出错: {e}")

        return features

    def _extract_structural_features(self, ir_path: str) -> StructuralFeatures:
        """从LLVM IR提取结构特征"""
        features = StructuralFeatures()

        try:
            # 使用llvm-as将.bc转换为.ll（如果需要）
            ll_path = ir_path.replace(".bc", ".ll")
            if ir_path.endswith(".bc"):
                cmd = ["llvm-dis", ir_path, "-o", ll_path]
                subprocess.run(cmd, capture_output=True, timeout=30)
                ir_path = ll_path

            if not os.path.exists(ir_path):
                return features

            with open(ir_path, 'r', encoding='utf-8') as f:
                ir_content = f.read()

            # 统计基本块
            features.basic_block_count = len(re.findall(r'^\s*[\w.]+:\s*$', ir_content, re.MULTILINE))

            # 统计函数
            functions = re.findall(r'^define\s+(?:internal\s+)?(?:dllexport\s+)?(?:\w+\s+)?@(\w+)\s*\([^)]*\)\s*\{', ir_content, re.MULTILINE)
            features.public_functions = len([f for f in functions if not f.startswith('llvm.')])
            features.static_functions = len(re.findall(r'^define\s+internal\s+@', ir_content, re.MULTILINE))

            # 计算控制流边数
            features.control_flow_edges = len(re.findall(r'\bbr\b', ir_content))

            # 计算控制流密度
            if features.basic_block_count > 0:
                features.control_flow_density = features.control_flow_edges / features.basic_block_count

            # 计算圈复杂度
            features.cyclomatic_complexity = features.branch_instructions + 1 if hasattr(features, 'branch_instructions') else 1

            # 清理临时文件
            if os.path.exists(ll_path):
                try:
                    os.remove(ll_path)
                except OSError:
                    pass

        except Exception as e:
            self.logger.error(f"提取结构特征时出错: {e}")

        return features

    def extract_batch(self, source_paths: List[str]) -> List[ProgramFeatures]:
        """
        批量提取多个源文件的特征

        Args:
            source_paths: 源文件路径列表

        Returns:
            特征列表
        """
        features_list = []

        for path in source_paths:
            try:
                features = self.extract_from_source(path)
                features_list.append(features)
            except Exception as e:
                self.logger.error(f"处理 {path} 时出错: {e}")
                continue

        return features_list

    def compute_feature_statistics(self, features_list: List[ProgramFeatures]) -> Dict[str, Any]:
        """
        计算特征统计信息

        Args:
            features_list: 特征列表

        Returns:
            统计信息字典
        """
        if not features_list:
            return {}

        all_vectors = [f.to_full_vector() for f in features_list]
        all_names = features_list[0].get_all_feature_names()

        import numpy as np
        vectors_array = np.array(all_vectors)

        statistics = {
            "sample_count": len(features_list),
            "feature_count": len(all_names),
        }

        for i, name in enumerate(all_names):
            col = vectors_array[:, i]
            statistics[name] = {
                "mean": float(np.mean(col)),
                "std": float(np.std(col)),
                "min": float(np.min(col)),
                "max": float(np.max(col)),
                "median": float(np.median(col))
            }

        return statistics
