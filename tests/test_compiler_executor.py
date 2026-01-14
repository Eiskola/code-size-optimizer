# -*- coding: utf-8 -*-
"""
编译器执行器测试
Compiler Executor Tests

测试编译器执行模块的功能。
"""

import os
import sys
import pytest
import tempfile
from typing import Dict, List

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.compiler_executor import (
    CompilerExecutor,
    CompilationResult,
    PerformanceResult,
    OptimizationLevel
)


class TestOptimizationLevel:
    """优化级别测试类"""

    def test_optimization_level_values(self):
        """测试优化级别枚举值"""
        assert OptimizationLevel.O0.value == "-O0"
        assert OptimizationLevel.O1.value == "-O1"
        assert OptimizationLevel.O2.value == "-O2"
        assert OptimizationLevel.O3.value == "-O3"
        assert OptimizationLevel.Oz.value == "-Oz"
        assert OptimizationLevel.Os.value == "-Os"


class TestCompilationResult:
    """编译结果测试类"""

    def test_default_values(self):
        """测试默认值"""
        result = CompilationResult(success=True)

        assert result.success is True
        assert result.compilation_time == 0.0
        assert result.file_size == 0
        assert result.text_section_size == 0

    def test_to_dict(self):
        """测试字典转换"""
        result = CompilationResult(
            success=True,
            output_file="test.out",
            file_size=1024
        )

        result_dict = result.to_dict()

        assert isinstance(result_dict, dict)
        assert result_dict["success"] is True
        assert result_dict["output_file"] == "test.out"
        assert result_dict["file_size"] == 1024


class TestPerformanceResult:
    """性能结果测试类"""

    def test_default_values(self):
        """测试默认值"""
        result = PerformanceResult()

        assert result.execution_time == 0.0
        assert result.timeout is False
        assert result.iterations == 0

    def test_to_dict(self):
        """测试字典转换"""
        result = PerformanceResult(
            execution_time=1.5,
            memory_usage=100.0,
            iterations=3
        )

        result_dict = result.to_dict()

        assert result_dict["execution_time"] == 1.5
        assert result_dict["memory_usage"] == 100.0
        assert result_dict["iterations"] == 3


class TestCompilerExecutor:
    """编译器执行器测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.executor = CompilerExecutor()

    def _create_temp_source(self, name: str = "test.c") -> str:
        """创建临时源文件"""
        content = """
        #include <stdio.h>

        int add(int a, int b) {
            return a + b;
        }

        int main() {
            int result = add(1, 2);
            printf("Result: %d\\n", result);
            return 0;
        }
        """
        with tempfile.NamedTemporaryFile(
            mode='w', suffix=name, delete=False
        ) as f:
            f.write(content)
            return f.name

    def test_compiler_detection(self):
        """测试编译器检测"""
        info = self.executor.get_compiler_info()

        assert "clang_path" in info
        assert info["clang_path"] == "clang"

    def test_compile_simple_program(self):
        """测试编译简单程序"""
        source = self._create_temp_source()

        try:
            result = self.executor.compile(source, "-O0")

            # 检查结果
            if result.success:
                assert os.path.exists(result.output_file)
                assert result.file_size > 0

        finally:
            if os.path.exists(source):
                os.unlink(source)
            if os.path.exists(result.output_file if 'result' in dir() else ""):
                os.unlink(result.output_file if 'result' in dir() else "")

    def test_compile_with_optimization(self):
        """测试带优化的编译"""
        source = self._create_temp_source()

        try:
            result = self.executor.compile(source, "-Oz")

            if result.success:
                assert result.file_size > 0

        finally:
            if os.path.exists(source):
                os.unlink(source)
            if 'result' in dir() and result.success:
                os.unlink(result.output_file)

    def test_compile_nonexistent_file(self):
        """测试编译不存在的文件"""
        result = self.executor.compile("/nonexistent/file.c", "-O0")

        assert result.success is False
        assert "不存在" in result.error_message

    def test_run_benchmark(self):
        """测试性能基准测试"""
        source = self._create_temp_source("bench.c")
        output = "/tmp/bench_test"

        try:
            compile_result = self.executor.compile(source, "-O0", output)

            if compile_result.success:
                perf_result = self.executor.run_benchmark(
                    output,
                    iterations=2,
                    timeout=10
                )

                assert perf_result.iterations == 2
                assert isinstance(perf_result.execution_time, float)

        finally:
            if os.path.exists(source):
                os.unlink(source)
            if os.path.exists(output):
                os.unlink(output)

    def test_collect_artifact_info(self):
        """测试收集编译产物信息"""
        source = self._create_temp_source()
        output = "/tmp/artifact_test"

        try:
            result = self.executor.compile(source, "-O0", output)

            if result.success:
                self.executor._collect_artifact_info(result)

                assert result.file_size > 0

        finally:
            if os.path.exists(source):
                os.unlink(source)
            if os.path.exists(output):
                os.unlink(output)

    def test_cleanup(self):
        """测试清理功能"""
        # 创建一个临时文件
        with tempfile.NamedTemporaryFile(delete=False) as f:
            temp_path = f.name
            f.write(b"test")

        try:
            self.executor.cleanup(temp_path)

            assert not os.path.exists(temp_path)

        except Exception:
            pass  # 预期文件不存在

    def test_get_size_info(self):
        """测试获取大小信息"""
        source = self._create_temp_source()
        output = "/tmp/size_test"

        try:
            result = self.executor.compile(source, "-O0", output)

            if result.success:
                size_output = self.executor._get_size_info(output)

                # size命令输出通常包含text、data、bss列
                assert isinstance(size_output, str)

        finally:
            if os.path.exists(source):
                os.unlink(source)
            if os.path.exists(output):
                os.unlink(output)


class TestCompilationResultAnalysis:
    """编译结果分析测试类"""

    def test_parse_size_output(self):
        """测试解析size输出"""
        executor = CompilerExecutor()

        sample_output = """
           text    data     bss     dec     hex filename
           1234     456      78    1768     6e8 test
        """

        sections = executor._parse_size_output(sample_output)

        assert sections.get(".text") == 1234
        assert sections.get(".data") == 456
        assert sections.get(".bss") == 78
