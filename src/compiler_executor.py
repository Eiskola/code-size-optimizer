# -*- coding: utf-8 -*-
"""
编译器执行模块
Compiler Execution Module

本模块负责执行LLVM编译器命令并收集编译结果。
"""

import os
import subprocess
import time
import shutil
import tempfile
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from enum import Enum
import logging

logger = logging.getLogger(__name__)


def pass_name_to_flag(pass_name: str) -> str:
    """
    将Pass名称转换为opt命令行参数

    Args:
        pass_name: Pass名称（如"-dce"）

    Returns:
        转换后的参数（如"--dce"）
    """
    # 移除前导短横线
    if pass_name.startswith("-"):
        pass_name = pass_name[1:]
    # 添加长横线
    return f"-{pass_name}"


class OptimizationLevel(Enum):
    """优化级别枚举"""
    O0 = "-O0"      # 无优化
    O1 = "-O1"      # 基本优化
    O2 = "-O2"      # 标准优化（速度优先）
    O3 = "-O3"      # 激进优化（速度优先）
    Oz = "-Oz"      # 激进优化（体积优先）
    Os = "-Os"      # 平衡优化（体积和速度）


@dataclass
class CompilationResult:
    """编译结果数据类"""
    success: bool                     # 是否成功
    output_file: str = ""             # 输出文件路径
    compilation_time: float = 0.0     # 编译时间（秒）
    error_message: str = ""           # 错误信息
    return_code: int = 0              # 返回码
    stdout: str = ""                  # 标准输出
    stderr: str = ""                  # 标准错误

    # 编译产物信息
    file_size: int = 0                # 文件大小（字节）
    text_section_size: int = 0        # .text段大小
    data_section_size: int = 0        # .data段大小
    bss_section_size: int = 0         # .bss段大小
    stripped_file_size: int = 0       # strip 后的文件大小（字节）

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "success": self.success,
            "output_file": self.output_file,
            "compilation_time": self.compilation_time,
            "error_message": self.error_message,
            "return_code": self.return_code,
            "file_size": self.file_size,
            "text_section_size": self.text_section_size,
            "data_section_size": self.data_section_size,
            "bss_section_size": self.bss_section_size
        }


@dataclass
class PerformanceResult:
    """性能测试结果数据类"""
    execution_time: float = 0.0           # 执行时间（秒）
    execution_time_std: float = 0.0       # 执行时间标准差
    memory_usage: float = 0.0             # 内存使用（MB）
    cpu_usage: float = 0.0                # CPU使用率（%）
    exit_code: int = 0                    # 退出码
    stdout: str = ""                      # 标准输出
    stderr: str = ""                      # 标准错误
    timeout: bool = False                 # 是否超时
    iterations: int = 0                   # 执行迭代次数

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "execution_time": self.execution_time,
            "execution_time_std": self.execution_time_std,
            "memory_usage": self.memory_usage,
            "cpu_usage": self.cpu_usage,
            "exit_code": self.exit_code,
            "timeout": self.timeout,
            "iterations": self.iterations
        }


class CompilerExecutor:
    """
    编译器执行器

    负责执行LLVM/Clang编译器命令，收集编译结果和性能数据。

    特性：
    1. 支持多种优化级别
    2. 支持自定义Pass流水线
    3. 自动收集编译产物信息
    4. 支持性能基准测试
    5. 提供详细的编译日志

    使用示例：
        executor = CompilerExecutor(clang_path="/usr/bin/clang")
        result = executor.compile("program.c", "-Oz")
        print(f"编译产物大小: {result.file_size} bytes")
    """

    def __init__(self, config: Optional[Dict] = None):
        """
        初始化编译器执行器

        Args:
            config: 配置字典
        """
        self.config = config or {}
        self._setup_logging()
        self._detect_compiler()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _detect_compiler(self):
        """检测可用的编译器"""
        self.clang_path = self.config.get("clang_path", "clang")
        self.clangxx_path = self.config.get("clangxx_path", "clang++")

        # 验证编译器可用性
        for path, name in [(self.clang_path, "clang"), (self.clangxx_path, "clang++")]:
            try:
                result = subprocess.run(
                    [path, "--version"],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                if result.returncode == 0:
                    version_info = result.stdout.split('\n')[0]
                    self.logger.info(f"检测到{name}: {version_info}")
                else:
                    self.logger.warning(f"无法执行{name}: {result.stderr}")
            except FileNotFoundError:
                self.logger.warning(f"未找到{name}: {path}")
            except Exception as e:
                self.logger.error(f"检测{name}时出错: {e}")

    def compile(
        self,
        source_file: str,
        optimization_level: str = "-Oz",
        output_file: Optional[str] = None,
        extra_flags: Optional[List[str]] = None,
        timeout: int = 300
    ) -> CompilationResult:
        """
        编译源文件

        Args:
            source_file: 源文件路径
            optimization_level: 优化级别（-O0, -O1, -O2, -O3, -Oz）
            output_file: 输出文件路径（可选，自动生成）
            extra_flags: 额外编译参数
            timeout: 超时时间（秒）

        Returns:
            CompilationResult: 编译结果
        """
        if not os.path.exists(source_file):
            return CompilationResult(
                success=False,
                error_message=f"源文件不存在: {source_file}"
            )

        # 确定输出文件路径
        if output_file is None:
            output_file = source_file.replace(".c", "").replace(".cpp", "")
            if source_file.endswith(".c"):
                output_file += "_opt"
            elif source_file.endswith(".cpp"):
                output_file += "_opt"
            else:
                output_file += "_opt"
            output_file = os.path.basename(output_file)

        # 确保输出目录存在
        output_dir = os.path.dirname(output_file)
        if output_dir and not os.path.exists(output_dir):
            os.makedirs(output_dir)

        # 构建编译命令
        cmd = [
            self.clang_path,
            optimization_level,
            "-o", output_file
        ]

        if extra_flags:
            cmd.extend(extra_flags)

        cmd.append(source_file)

        self.logger.info(f"开始编译: {source_file} -> {output_file}")
        self.logger.debug(f"编译命令: {' '.join(cmd)}")

        start_time = time.time()

        try:
            result = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                timeout=timeout
            )

            compilation_time = time.time() - start_time

            compilation_result = CompilationResult(
                success=result.returncode == 0,
                output_file=output_file,
                compilation_time=compilation_time,
                return_code=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr
            )

            if result.returncode == 0:
                self.logger.info(f"编译成功，耗时: {compilation_time:.2f}秒")
                # 收集编译产物信息
                self._collect_artifact_info(compilation_result)
            else:
                compilation_result.error_message = result.stderr
                self.logger.error(f"编译失败: {result.stderr}")

            return compilation_result

        except subprocess.TimeoutExpired:
            compilation_time = time.time() - start_time
            self.logger.error(f"编译超时（{timeout}秒）")
            return CompilationResult(
                success=False,
                error_message=f"编译超时（{timeout}秒）",
                compilation_time=compilation_time
            )
        except Exception as e:
            compilation_time = time.time() - start_time
            self.logger.error(f"编译时出错: {e}")
            return CompilationResult(
                success=False,
                error_message=str(e),
                compilation_time=compilation_time
            )

    def compile_with_passes(
        self,
        source_file: str,
        pass_pipeline: str,
        output_file: Optional[str] = None,
        base_optimization: str = "-Oz",
        frontend_optimization: str = "-Oz",
        timeout: int = 300
    ) -> CompilationResult:
        """
        使用自定义Pass流水线编译源文件

        正确的LLVM Pass调用流程：
        1. clang -emit-llvm -c 生成LLVM IR (.bc/.ll)
        2. opt 工具运行Pass
        3. clang 链接生成最终可执行文件

        Args:
            source_file: 源文件路径
            pass_pipeline: Pass流水线字符串（如"-dce -mergefunc"）
            output_file: 输出文件路径
            base_optimization: 基础优化级别（用于最终链接阶段）
            frontend_optimization: 前端优化级别（用于生成IR）
            timeout: 超时时间

        Returns:
            CompilationResult: 编译结果
        """
        if not os.path.exists(source_file):
            return CompilationResult(
                success=False,
                error_message=f"源文件不存在: {source_file}"
            )

        # 确定输出文件路径
        if output_file is None:
            output_file = source_file.replace(".c", "").replace(".cpp", "")
            output_file = os.path.basename(output_file) + "_opt"

        # 创建临时文件
        temp_dir = tempfile.mkdtemp()
        try:
            # 第一阶段：生成LLVM IR
            # 前端优化级别可调，用于生成不同优化程度的IR
            ir_file = os.path.join(temp_dir, "input.bc")
            cmd_compile = [
                self.clang_path,
                "-emit-llvm",
                "-c",
                frontend_optimization,
                "-o", ir_file,
                source_file
            ]

            self.logger.debug(f"生成LLVM IR: {' '.join(cmd_compile)}")

            result = subprocess.run(
                cmd_compile,
                capture_output=True,
                text=True,
                timeout=timeout
            )

            if result.returncode != 0:
                return CompilationResult(
                    success=False,
                    error_message=f"生成LLVM IR失败: {result.stderr}",
                    return_code=result.returncode,
                    stdout=result.stdout,
                    stderr=result.stderr
                )

            # 第二阶段：使用opt运行Pass
            optimized_ir = ir_file
            if pass_pipeline:
                # 获取opt工具路径
                clang_dir = os.path.dirname(self.clang_path)
                opt_path = os.path.join(clang_dir, "opt")
                
                # 如果opt不在clang同目录，尝试直接使用"opt"
                if not os.path.exists(opt_path):
                    opt_path = "opt"
                
                # 检查opt是否可用
                try:
                    test_result = subprocess.run(
                        [opt_path, "--version"],
                        capture_output=True,
                        timeout=5
                    )
                    opt_available = (test_result.returncode == 0)
                except:
                    opt_available = False
                
                if opt_available:
                    optimized_ir = os.path.join(temp_dir, "optimized.bc")
                    pass_list = pass_pipeline.strip().split()

                    # LLVM 15 pass名称映射（移除已废弃的pass）
                    pass_filter_map = {
                        "constmerge": None,  # 已废弃，移除
                        "constprop": None,   # 已废弃，移除
                    }

                    # 过滤和标准化pass名称
                    normalized_passes = []
                    for p in pass_list:
                        p_clean = p.lstrip("-")
                        # 如果在过滤映射中且值为None，跳过
                        if p_clean in pass_filter_map:
                            if pass_filter_map[p_clean] is None:
                                continue
                            p_clean = pass_filter_map[p_clean]
                        normalized_passes.append(p_clean)

                    if not normalized_passes:
                        self.logger.warning("所有pass都被过滤，跳过opt步骤")
                    else:
                        # 使用legacy pass manager（LLVM 15更稳定）
                        legacy_passes = ["-" + p for p in normalized_passes]
                        cmd_opt = [opt_path] + legacy_passes + ["-o", optimized_ir, ir_file]

                        self.logger.debug(f"运行opt: {' '.join(cmd_opt)}")

                        result = subprocess.run(
                            cmd_opt,
                            capture_output=True,
                            text=True,
                            timeout=timeout
                        )

                        if result.returncode != 0:
                            self.logger.warning(f"opt运行Pass失败: {result.stderr}")
                            optimized_ir = ir_file
                else:
                    self.logger.warning(f"opt工具不可用（路径: {opt_path}），仅使用-Oz优化")

            # 第三阶段：链接生成最终可执行文件（使用-Oz保证代码生成质量）
            cmd_link = [
                self.clang_path,
                "-Oz",  # 关键：后端使用-Oz保证代码生成质量
                "-o", output_file,
                optimized_ir
            ]

            self.logger.debug(f"链接: {' '.join(cmd_link)}")

            start_time = time.time()

            result = subprocess.run(
                cmd_link,
                capture_output=True,
                text=True,
                timeout=timeout
            )

            compilation_time = time.time() - start_time

            compilation_result = CompilationResult(
                success=result.returncode == 0,
                output_file=output_file,
                compilation_time=compilation_time,
                return_code=result.returncode,
                stdout=result.stdout,
                stderr=result.stderr
            )

            if result.returncode == 0:
                self.logger.info(f"编译成功，耗时: {compilation_time:.2f}秒")
                self._collect_artifact_info(compilation_result)
            else:
                compilation_result.error_message = result.stderr
                self.logger.error(f"编译失败: {result.stderr}")

            return compilation_result

        except subprocess.TimeoutExpired:
            compilation_time = time.time() - start_time
            return CompilationResult(
                success=False,
                error_message=f"编译超时（{timeout}秒）",
                compilation_time=compilation_time
            )
        except Exception as e:
            compilation_time = time.time() - start_time
            return CompilationResult(
                success=False,
                error_message=str(e),
                compilation_time=compilation_time
            )
        finally:
            # 清理临时文件
            try:
                shutil.rmtree(temp_dir)
            except Exception:
                pass

    def _collect_artifact_info(self, result: CompilationResult):
        """
        收集编译产物信息

        Args:
            result: 编译结果对象
        """
        output_file = result.output_file

        if not os.path.exists(output_file):
            self.logger.warning(f"输出文件不存在: {output_file}")
            return

        try:
            # 获取文件大小
            result.file_size = os.path.getsize(output_file)

            # 使用size命令获取段信息
            size_output = self._get_size_info(output_file)
            if size_output:
                sections = self._parse_size_output(size_output)
                result.text_section_size = sections.get(".text", 0)
                result.data_section_size = sections.get(".data", 0)
                result.bss_section_size = sections.get(".bss", 0)

            # 计算 strip 后的文件大小（在临时副本上运行strip，避免修改原文件）
            try:
                temp_stripped = output_file + ".stripped_tmp"
                shutil.copy2(output_file, temp_stripped)
                strip_cmd = ["strip", "--strip-all", temp_stripped]
                subprocess.run(strip_cmd, capture_output=True, timeout=10)
                if os.path.exists(temp_stripped):
                    result.stripped_file_size = os.path.getsize(temp_stripped)
                try:
                    os.remove(temp_stripped)
                except Exception:
                    pass
            except Exception as e:
                self.logger.debug(f"计算strip后大小失败: {e}")

            self.logger.debug(
                f"文件大小: {result.file_size} bytes, "
                f".text: {result.text_section_size} bytes, "
                f"stripped: {result.stripped_file_size} bytes"
            )

        except Exception as e:
            self.logger.warning(f"收集产物信息时出错: {e}")

    def _get_size_info(self, file_path: str) -> str:
        """
        获取文件段大小信息

        Args:
            file_path: 文件路径

        Returns:
            size命令输出
        """
        try:
            result = subprocess.run(
                ["size", file_path],
                capture_output=True,
                text=True,
                timeout=10
            )
            return result.stdout
        except Exception as e:
            self.logger.debug(f"获取size信息失败: {e}")
            return ""

    def _parse_size_output(self, output: str) -> Dict[str, int]:
        """
        解析size命令输出

        Args:
            output: size命令输出

        Returns:
            段大小字典
        """
        sections = {}
        lines = output.strip().split('\n')

        if len(lines) >= 2:
            # 第二行是数据行
            data_line = lines[-1]
            parts = data_line.split()

            if len(parts) >= 4:
                try:
                    sections[".text"] = int(parts[0])
                    sections[".data"] = int(parts[1])
                    sections[".bss"] = int(parts[2])
                    # total = int(parts[3])
                except ValueError:
                    pass

        return sections

    def run_benchmark(
        self,
        executable_path: str,
        input_data: Optional[str] = None,
        timeout: int = 60,
        iterations: int = 3
    ) -> PerformanceResult:
        """
        运行性能基准测试

        Args:
            executable_path: 可执行文件路径
            input_data: 输入数据（可选）
            timeout: 单次运行超时时间
            iterations: 运行迭代次数

        Returns:
            PerformanceResult: 性能测试结果
        """
        if not os.path.exists(executable_path):
            return PerformanceResult(exit_code=-1, error_message="可执行文件不存在")

        if not os.access(executable_path, os.X_OK):
            os.chmod(executable_path, 0o755)

        execution_times = []

        self.logger.info(f"开始性能测试: {executable_path} ({iterations}次迭代)")

        for i in range(iterations):
            try:
                start_time = time.time()

                if input_data:
                    result = subprocess.run(
                        [executable_path],
                        capture_output=True,
                        text=True,
                        input=input_data,
                        timeout=timeout
                    )
                else:
                    result = subprocess.run(
                        [executable_path],
                        capture_output=True,
                        text=True,
                        timeout=timeout
                    )

                exec_time = time.time() - start_time
                execution_times.append(exec_time)

                self.logger.debug(f"第{i+1}次执行: {exec_time:.4f}秒")

                if result.returncode != 0:
                    self.logger.warning(f"程序执行返回非零退出码: {result.returncode}")

            except subprocess.TimeoutExpired:
                self.logger.warning(f"第{i+1}次执行超时")
                return PerformanceResult(
                    timeout=True,
                    iterations=i + 1
                )
            except Exception as e:
                self.logger.error(f"执行时出错: {e}")
                return PerformanceResult(
                    exit_code=-1,
                    error_message=str(e),
                    iterations=i + 1
                )

        if execution_times:
            import statistics
            perf_result = PerformanceResult(
                execution_time=statistics.mean(execution_times),
                execution_time_std=statistics.stdev(execution_times) if len(execution_times) > 1 else 0,
                exit_code=0,
                iterations=iterations
            )
            self.logger.info(
                f"性能测试完成: "
                f"平均时间: {perf_result.execution_time:.4f}秒, "
                f"标准差: {perf_result.execution_time_std:.4f}秒"
            )

        return PerformanceResult()

    def compile_and_benchmark(
        self,
        source_file: str,
        optimization_level: str = "-Oz",
        input_data: Optional[str] = None,
        benchmark_iterations: int = 3,
        timeout: int = 300
    ) -> Tuple[CompilationResult, PerformanceResult]:
        """
        编译并运行基准测试

        Args:
            source_file: 源文件路径
            optimization_level: 优化级别
            input_data: 输入数据
            benchmark_iterations: 性能测试迭代次数
            timeout: 编译超时时间

        Returns:
            (CompilationResult, PerformanceResult): 编译结果和性能结果
        """
        # 编译
        compile_result = self.compile(
            source_file,
            optimization_level,
            timeout=timeout
        )

        if not compile_result.success:
            return compile_result, PerformanceResult()

        # 运行性能测试
        perf_result = self.run_benchmark(
            compile_result.output_file,
            input_data,
            iterations=benchmark_iterations
        )

        return compile_result, perf_result

    def generate_baseline(
        self,
        source_files: List[str],
        output_dir: str,
        optimization_levels: Optional[List[str]] = None
    ) -> Dict[str, Dict[str, CompilationResult]]:
        """
        生成基准测试数据

        Args:
            source_files: 源文件列表
            output_dir: 输出目录
            optimization_levels: 优化级别列表

        Returns:
            基准测试结果字典
        """
        if optimization_levels is None:
            optimization_levels = ["-O0", "-O2", "-O3", "-Oz"]

        if not os.path.exists(output_dir):
            os.makedirs(output_dir)

        baselines = {}

        for source_file in source_files:
            source_name = os.path.basename(source_file).split('.')[0]
            baselines[source_name] = {}

            for opt_level in optimization_levels:
                output_file = os.path.join(
                    output_dir,
                    f"{source_name}_{opt_level.replace('-', '')}"
                )

                self.logger.info(f"编译基准: {source_name} @ {opt_level}")

                result = self.compile(
                    source_file,
                    opt_level,
                    output_file
                )

                baselines[source_name][opt_level] = result

        return baselines

    def cleanup(self, file_path: str):
        """
        清理临时文件

        Args:
            file_path: 要清理的文件路径
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                self.logger.debug(f"已清理: {file_path}")
        except Exception as e:
            self.logger.warning(f"清理文件时出错: {e}")

    def get_compiler_info(self) -> Dict[str, Any]:
        """
        获取编译器信息

        Returns:
            编译器信息字典
        """
        info = {
            "clang_path": self.clang_path,
            "clangxx_path": self.clangxx_path,
            "config": self.config
        }

        try:
            result = subprocess.run(
                [self.clang_path, "--version"],
                capture_output=True,
                text=True,
                timeout=10
            )
            info["version"] = result.stdout.split('\n')[0] if result.stdout else "Unknown"
        except Exception as e:
            info["version"] = f"Error: {e}"

        return info
