# -*- coding: utf-8 -*-
"""
特征提取器测试
Feature Extractor Tests

测试程序特征提取模块的功能。
"""

import os
import sys
import pytest
import tempfile
from typing import Dict, List

# 添加src目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.feature_extractor import (
    FeatureExtractor,
    ProgramFeatures,
    SyntaxFeatures,
    SemanticFeatures,
    StructuralFeatures
)


class TestSyntaxFeatures:
    """语法特征测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.features = SyntaxFeatures()

    def test_syntax_features_initial_values(self):
        """测试初始值"""
        assert self.features.source_lines == 0
        assert self.features.function_count == 0
        assert self.features.total_variables == 0

    def test_to_vector(self):
        """测试向量转换"""
        vector = self.features.to_vector()
        assert isinstance(vector, list)
        assert len(vector) == 14  # 14个语法特征

    def test_get_feature_names(self):
        """测试特征名称获取"""
        names = self.features.get_feature_names()
        assert isinstance(names, list)
        assert len(names) == 14
        assert "source_lines" in names
        assert "function_count" in names


class TestSemanticFeatures:
    """语义特征测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.features = SemanticFeatures()

    def test_semantic_features_initial_values(self):
        """测试初始值"""
        assert self.features.total_instructions == 0
        assert self.features.branch_instructions == 0
        assert self.features.call_instructions == 0

    def test_to_vector(self):
        """测试向量转换"""
        vector = self.features.to_vector()
        assert isinstance(vector, list)
        assert len(vector) == 15  # 15个语义特征


class TestStructuralFeatures:
    """结构特征测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.features = StructuralFeatures()

    def test_structural_features_initial_values(self):
        """测试初始值"""
        assert self.features.basic_block_count == 0
        assert self.features.control_flow_edges == 0

    def test_to_vector(self):
        """测试向量转换"""
        vector = self.features.to_vector()
        assert isinstance(vector, list)
        assert len(vector) == 12  # 12个结构特征


class TestFeatureExtractor:
    """特征提取器测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.extractor = FeatureExtractor()

    def _create_temp_source(self, content: str) -> str:
        """创建临时源文件"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.c', delete=False) as f:
            f.write(content)
            return f.name

    def test_extract_simple_c_program(self):
        """测试简单C程序提取"""
        source = """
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
        source_file = self._create_temp_source(source)

        try:
            features = self.extractor.extract_from_source(source_file)

            assert isinstance(features, ProgramFeatures)
            assert features.syntax.function_count >= 2
            assert features.syntax.source_lines > 0

        finally:
            os.unlink(source_file)

    def test_extract_with_loops(self):
        """测试带循环的程序"""
        source = """
        void process(int n) {
            for (int i = 0; i < n; i++) {
                if (i % 2 == 0) {
                    continue;
                }
            }
        }
        """
        source_file = self._create_temp_source(source)

        try:
            features = self.extractor.extract_from_source(source_file)

            assert features.syntax.total_loops >= 1

        finally:
            os.unlink(source_file)

    def test_extract_nonexistent_file(self):
        """测试不存在的文件"""
        with pytest.raises(FileNotFoundError):
            self.extractor.extract_from_source("/nonexistent/file.c")

    def test_extract_batch(self):
        """测试批量提取"""
        sources = []
        try:
            for i in range(3):
                source = f"""
                void func{i}() {{ return; }}
                int main() {{ return 0; }}
                """
                sources.append(self._create_temp_source(source))

            results = self.extractor.extract_batch(sources)

            assert len(results) == 3
            assert all(isinstance(r, ProgramFeatures) for r in results)

        finally:
            for f in sources:
                if os.path.exists(f):
                    os.unlink(f)

    def test_compute_statistics(self):
        """测试统计计算"""
        features_list = []

        for i in range(3):
            source = f"""
            void func{i}() {{ return; }}
            """
            source_file = self._create_temp_source(source)

            try:
                features = self.extractor.extract_from_source(source_file)
                features_list.append(features)
            finally:
                os.unlink(source_file)

        stats = self.extractor.compute_feature_statistics(features_list)

        assert "sample_count" in stats
        assert stats["sample_count"] == 3
        assert "feature_count" in stats


class TestFeatureIntegration:
    """特征集成测试类"""

    def setup_method(self):
        """设置测试环境"""
        self.extractor = FeatureExtractor()

    def test_program_features_to_full_vector(self):
        """测试完整特征向量"""
        features = ProgramFeatures()
        vector = features.to_full_vector()

        # 总特征数 = 14 + 15 + 12 = 41
        assert len(vector) == 41

    def test_program_features_to_dict(self):
        """测试特征字典转换"""
        features = ProgramFeatures()
        features.syntax.function_count = 5

        result = features.to_dict()

        assert "function_count" in result
        assert result["function_count"] == 5
        assert isinstance(result, dict)

    def test_full_vector_includes_all_categories(self):
        """测试完整向量包含所有类别"""
        features = ProgramFeatures()

        # 设置各层面的特征
        features.syntax.source_lines = 100
        features.semantic.total_instructions = 50
        features.structural.basic_block_count = 10

        vector = features.to_full_vector()
        all_names = features.get_all_feature_names()

        assert len(vector) == len(all_names)
        assert len(vector) == 41
