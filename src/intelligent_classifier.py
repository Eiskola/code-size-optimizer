# -*- coding: utf-8 -*-
"""
智能文件分类系统
Intelligent File Classification System

分类是差异化优化的基础，好的分类能显著提升优化效果。

分类维度考虑：
1. 代码规模维度：文件大小、行数
2. 结构复杂度维度：函数数量、循环深度
3. 代码类型维度：计算密集型、IO密集型、控制流密集型
4. 优化敏感度维度：对哪些Pass敏感

分类策略：
- 策略1：基于规则的静态分类（简单快速）
- 策略2：基于聚类的自适应分类（数据驱动）
- 策略3：基于重要性的分层分类（资源优先）
"""

import os
import sys
import subprocess
import json
import time
import random
import re
import tempfile
import numpy as np
from typing import Dict, List, Optional, Tuple, Set, Any
from dataclasses import dataclass, field
from dataclasses import dataclass
from enum import Enum
from collections import defaultdict
from pathlib import Path
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
import logging

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.feature_extractor import FeatureExtractor, ProgramFeatures

logger = logging.getLogger(__name__)


class ClassificationStrategy(Enum):
    """分类策略"""
    RULE_BASED = "rule_based"           # 基于规则
    CLUSTERING = "clustering"           # 基于聚类
    IMPORTANCE = "importance"           # 基于重要性分层
    HYBRID = "hybrid"                   # 混合策略


@dataclass
class FileFeatures:
    """文件特征向量（用于聚类）"""
    # 规模特征
    code_lines: float = 0
    function_count: float = 0
    avg_function_length: float = 0
    
    # 复杂度特征
    total_loops: float = 0
    max_loop_depth: float = 0
    total_branches: float = 0
    cyclomatic_complexity: float = 0
    
    # 类型特征
    memory_ops_ratio: float = 0  # 内存操作比例
    arithmetic_ops_ratio: float = 0  # 算术运算比例
    call_frequency: float = 0  # 函数调用频率
    
    # 优化敏感度（预估计）
    optimization_sensitivity: float = 0
    
    def to_vector(self) -> List[float]:
        return [
            self.code_lines,
            self.function_count,
            self.avg_function_length,
            self.total_loops,
            self.max_loop_depth,
            self.total_branches,
            self.cyclomatic_complexity,
            self.memory_ops_ratio,
            self.arithmetic_ops_ratio,
            self.call_frequency,
            self.optimization_sensitivity,
        ]
    
    @classmethod
    def from_program_features(cls, features: ProgramFeatures) -> 'FileFeatures':
        """从ProgramFeatures创建FileFeatures"""
        return cls(
            code_lines=features.syntax.code_lines,
            function_count=features.syntax.function_count,
            avg_function_length=features.syntax.avg_function_length,
            total_loops=features.syntax.total_loops,
            max_loop_depth=features.syntax.nested_loop_max_depth,
            total_branches=features.syntax.total_branches,
            cyclomatic_complexity=features.structural.cyclomatic_complexity,
            memory_ops_ratio=features.semantic.memory_access_ratio,
            arithmetic_ops_ratio=(features.semantic.arithmetic_instructions / 
                                  max(features.semantic.total_instructions, 1)),
            call_frequency=(features.semantic.call_instructions / 
                           max(features.semantic.total_instructions, 1)),
        )


@dataclass
class FileProfile:
    """文件画像"""
    path: str
    name: str
    features: FileFeatures
    suggested_category: str = ""
    category_confidence: float = 0.0
    
    # 优化建议
    recommended_frontend: str = "-O0"
    recommended_passes: str = ""
    recommended_backend: str = "-Oz"
    
    def to_dict(self) -> Dict:
        return {
            "path": self.path,
            "name": self.name,
            "features": {
                "code_lines": self.features.code_lines,
                "function_count": self.features.function_count,
                "total_loops": self.features.total_loops,
                "cyclomatic_complexity": self.features.cyclomatic_complexity,
            },
            "category": self.suggested_category,
            "confidence": self.category_confidence,
            "recommendation": {
                "frontend": self.recommended_frontend,
                "passes": self.recommended_passes,
                "backend": self.recommended_backend,
            }
        }


class FeatureExtractorWithIR:
    """增强的特征提取器（包含LLVM IR分析）"""
    
    def __init__(self, clang_path: str = "clang"):
        self.base_extractor = FeatureExtractor()
        self.clang_path = clang_path
    
    def extract_full_features(self, source_path: str) -> Tuple[ProgramFeatures, FileFeatures]:
        """提取完整特征"""
        # 基础特征
        program_features = self.base_extractor.extract_from_source(source_path)
        
        # IR特征
        ir_features = self._extract_ir_features(source_path)
        
        # 合并
        full_features = FileFeatures.from_program_features(program_features)
        full_features.memory_ops_ratio = ir_features.get("memory_ratio", 0)
        full_features.arithmetic_ops_ratio = ir_features.get("arithmetic_ratio", 0)
        
        return program_features, full_features
    
    def _extract_ir_features(self, source_path: str) -> Dict[str, float]:
        """从LLVM IR提取特征"""
        features = {
            "total_instructions": 0,
            "memory_ops": 0,
            "arithmetic_ops": 0,
            "memory_ratio": 0,
            "arithmetic_ratio": 0,
        }
        
        with tempfile.TemporaryDirectory() as temp_dir:
            ir_file = os.path.join(temp_dir, "temp.bc")
            
            # 生成IR
            cmd = [self.clang_path, "-O0", "-emit-llvm", "-c", source_path, "-o", ir_file]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode != 0:
                return features
            
            # 反汇编
            ll_file = ir_file.replace(".bc", ".ll")
            cmd = ["llvm-dis", ir_file, "-o", ll_file]
            subprocess.run(cmd, capture_output=True, timeout=30)
            
            if not os.path.exists(ll_file):
                return features
            
            # 解析IR
            with open(ll_file, 'r') as f:
                ir_content = f.read()
            
            # 统计指令
            features["total_instructions"] = len(ir_content.split('\n'))
            features["memory_ops"] = ir_content.count('load ') + ir_content.count('store ')
            features["arithmetic_ops"] = (
                ir_content.count('add ') + ir_content.count('sub ') +
                ir_content.count('mul ') + ir_content.count('div ')
            )
            
            if features["total_instructions"] > 0:
                features["memory_ratio"] = features["memory_ops"] / features["total_instructions"]
                features["arithmetic_ratio"] = features["arithmetic_ops"] / features["total_instructions"]
        
        return features


class RuleBasedClassifier:
    """
    基于规则的分类器
    
    根据预定义的规则进行分类
    """
    
    def __init__(self):
        # 分类阈值
        self.thresholds = {
            "code_lines": {
                "tiny": 50,
                "small": 200,
                "medium": 500,
                "large": 1000,
            },
            "loops": {
                "computational": 15,  # 循环密度阈值
            },
        }
        
        # 分类规则
        self.rules = [
            ("computational", self._is_computational),
            ("io_heavy", self._is_io_heavy),
            ("control_heavy", self._is_control_heavy),
            ("tiny", self._is_tiny),
            ("small", self._is_small),
            ("medium", self._is_medium),
            ("large", self._is_large),
            ("huge", self._is_huge),
        ]
    
    def classify(self, features: FileFeatures) -> Tuple[str, float]:
        """分类并返回类别和置信度"""
        for category, rule_func in self.rules:
            is_category, confidence = rule_func(features)
            if is_category:
                return category, confidence
        
        return "medium", 0.8
    
    def _is_computational(self, f: FileFeatures) -> Tuple[bool, float]:
        """计算密集型：有大量循环"""
        loop_density = f.total_loops / max(f.code_lines, 1)
        if f.total_loops > 20 and loop_density > 0.05:
            confidence = min(0.95, 0.6 + loop_density * 5)
            return True, confidence
        return False, 0.0
    
    def _is_io_heavy(self, f: FileFeatures) -> Tuple[bool, float]:
        """IO密集型：内存操作比例高"""
        if f.memory_ops_ratio > 0.3:
            confidence = min(0.9, 0.5 + f.memory_ops_ratio)
            return True, confidence
        return False, 0.0
    
    def _is_control_heavy(self, f: FileFeatures) -> Tuple[bool, float]:
        """控制流密集型：分支多"""
        branch_density = f.total_branches / max(f.code_lines, 1)
        if f.total_branches > 15 and branch_density > 0.05:
            return True, min(0.9, 0.5 + branch_density * 5)
        return False, 0.0
    
    def _is_tiny(self, f: FileFeatures) -> Tuple[bool, float]:
        """极小文件"""
        if f.code_lines < 50:
            confidence = min(0.95, 0.7 + (50 - f.code_lines) / 100)
            return True, confidence
        return False, 0.0
    
    def _is_small(self, f: FileFeatures) -> Tuple[bool, float]:
        """小文件"""
        if 50 <= f.code_lines < 200:
            confidence = 0.8
            return True, confidence
        return False, 0.0
    
    def _is_medium(self, f: FileFeatures) -> Tuple[bool, float]:
        """中等文件"""
        if 200 <= f.code_lines < 500:
            confidence = 0.8
            return True, confidence
        return False, 0.0
    
    def _is_large(self, f: FileFeatures) -> Tuple[bool, float]:
        """大文件"""
        if 500 <= f.code_lines < 1000:
            confidence = 0.8
            return True, confidence
        return False, 0.0
    
    def _is_huge(self, f: FileFeatures) -> Tuple[bool, float]:
        """极大文件"""
        if f.code_lines >= 1000:
            confidence = min(0.95, 0.7 + min(f.code_lines, 5000) / 2500)
            return True, confidence
        return False, 0.0


class ClusteringClassifier:
    """
    基于聚类的分类器
    
    使用K-Means等算法自动发现文件的自然分组
    """
    
    def __init__(self, n_clusters: int = 6):
        self.n_clusters = n_clusters
        self.scaler = StandardScaler()
        self.kmeans = KMeans(
            n_clusters=n_clusters,
            random_state=42,
            n_init=10
        )
        self.is_fitted = False
        self.cluster_labels: List[int] = []
        
        # 聚类结果解释
        self.cluster_profiles: Dict[int, Dict] = {}
    
    def fit(self, features_list: List[FileFeatures]):
        """使用文件特征训练聚类模型"""
        if len(features_list) < self.n_clusters:
            logger.warning(f"样本数量 ({len(features_list)}) 小于聚类数 ({self.n_clusters})")
            self.n_clusters = max(2, len(features_list))
        
        # 准备数据
        vectors = [f.to_vector() for f in features_list]
        vectors = np.array(vectors)
        
        # 标准化
        scaled = self.scaler.fit_transform(vectors)
        
        # 聚类
        self.cluster_labels = self.kmeans.fit_predict(scaled)
        self.is_fitted = True
        
        # 分析每个聚类的特征
        self._analyze_clusters(vectors, features_list)
        
        logger.info(f"聚类完成: {self.n_clusters} 个聚类")
    
    def _analyze_clusters(self, vectors: np.ndarray, features_list: List[FileFeatures]):
        """分析每个聚类的特征"""
        for cluster_id in range(self.n_clusters):
            mask = self.cluster_labels == cluster_id
            cluster_features = vectors[mask]
            
            if len(cluster_features) == 0:
                continue
            
            # 计算统计量
            self.cluster_profiles[cluster_id] = {
                "avg_code_lines": float(np.mean(cluster_features[:, 0])),
                "avg_loops": float(np.mean(cluster_features[:, 3])),
                "avg_complexity": float(np.mean(cluster_features[:, 6])),
                "count": int(np.sum(mask)),
                "suggested_category": self._infer_category(cluster_features),
            }
    
    def _infer_category(self, cluster_features: np.ndarray) -> str:
        """根据聚类特征推断类别"""
        avg_lines = np.mean(cluster_features[:, 0])
        avg_loops = np.mean(cluster_features[:, 3])
        avg_complexity = np.mean(cluster_features[:, 6])
        
        # 基于特征推断
        if avg_loops > 15 and avg_loops / max(avg_lines, 1) > 0.05:
            return "computational"
        elif avg_complexity > 20:
            return "control_heavy"
        elif avg_lines < 100:
            return "tiny"
        elif avg_lines < 300:
            return "small"
        elif avg_lines < 800:
            return "medium"
        else:
            return "large"
    
    def classify(self, features: FileFeatures) -> Tuple[str, float]:
        """对单个文件分类"""
        if not self.is_fitted:
            raise ValueError("Classifier not fitted. Call fit() first.")
        
        vector = np.array(features.to_vector()).reshape(1, -1)
        scaled = self.scaler.transform(vector)
        cluster_id = self.kmeans.predict(scaled)[0]
        
        # 计算到聚类中心的距离作为置信度
        center = self.kmeans.cluster_centers_[cluster_id]
        distance = np.linalg.norm(scaled[0] - center)
        confidence = max(0.5, 1.0 / (1.0 + distance))
        
        category = self.cluster_profiles[cluster_id]["suggested_category"]
        
        return category, float(confidence)


class ImportanceBasedClassifier:
    """
    基于重要性的分层分类器
    
    根据文件在项目中的重要性进行分层，优化资源分配
    """
    
    def __init__(self):
        self.importance_factors = {
            "entry_point": 2.0,      # 入口点文件最重要
            "frequently_called": 1.5,  # 被频繁调用的文件
            "large_file": 1.2,       # 大文件影响大
            "core_logic": 1.3,       # 核心逻辑文件
        }
        
        self.file_importance: Dict[str, float] = {}
        self.file_categories: Dict[str, str] = {}
    
    def analyze_importance(
        self,
        project_root: str,
        source_files: List[str],
        entry_point: str = "main.c"
    ) -> Dict[str, float]:
        """分析文件重要性"""
        self.file_importance = {}
        
        # 1. 入口点文件最高优先级
        entry_file = os.path.join(project_root, entry_point)
        if entry_file in source_files:
            self.file_importance[entry_file] = self.importance_factors["entry_point"]
        
        # 2. 分析文件大小
        file_sizes = {}
        for f in source_files:
            size = os.path.getsize(f)
            file_sizes[f] = size
        
        max_size = max(file_sizes.values()) if file_sizes else 1
        for f, size in file_sizes.items():
            if f not in self.file_importance:
                self.file_importance[f] = 1.0
            self.file_importance[f] *= (1.0 + 0.5 * size / max_size)
        
        # 3. 分析函数调用关系（简化版）
        call_counts = self._analyze_call_counts(source_files)
        for f, count in call_counts.items():
            if f in self.file_importance:
                self.file_importance[f] *= (1.0 + min(1.0, count / 10) * 0.3)
        
        return self.file_importance
    
    def _analyze_call_counts(self, source_files: List[str]) -> Dict[str, int]:
        """分析函数被调用的次数"""
        call_counts = defaultdict(int)
        
        # 统计每个文件中定义的函数被调用的次数
        for source in source_files:
            with open(source, 'r') as f:
                content = f.read()
            
            # 查找函数定义
            func_pattern = r'(?:void|int|float|double|char|bool|long)\s+\*?\s*(\w+)\s*\('
            functions = re.findall(func_pattern, content)
            
            for func in functions:
                if not func.startswith('main'):
                    for other in source_files:
                        if other != source:
                            with open(other, 'r') as f:
                                other_content = f.read()
                            if f'{func}(' in other_content:
                                call_counts[source] += 1
        
        return dict(call_counts)
    
    def classify_by_importance(
        self,
        features_list: List[Tuple[str, FileFeatures]]
    ) -> Dict[str, Tuple[str, float]]:
        """根据重要性分类"""
        results = {}
        
        # 获取重要性分数
        importance_scores = []
        for path, _ in features_list:
            score = self.file_importance.get(path, 1.0)
            importance_scores.append((path, score))
        
        # 根据重要性分层
        scores = [s for _, s in importance_scores]
        p25 = np.percentile(scores, 25)
        p50 = np.percentile(scores, 50)
        p75 = np.percentile(scores, 75)
        
        for path, features in features_list:
            importance = self.file_importance.get(path, 1.0)
            
            if importance >= p75:
                category = "critical"  # 关键文件，精细优化
                confidence = 0.9
            elif importance >= p50:
                category = "important"  # 重要文件
                confidence = 0.8
            elif importance >= p25:
                category = "normal"  # 普通文件
                confidence = 0.7
            else:
                category = "minor"  # 次要文件
                confidence = 0.6
            
            results[path] = (category, confidence)
        
        return results


class IntelligentClassifier:
    """
    智能分类器（整合所有策略）
    
    提供多种分类策略，可根据需求选择
    """
    
    def __init__(self, strategy: ClassificationStrategy = ClassificationStrategy.HYBRID):
        self.strategy = strategy
        
        # 初始化各分类器
        self.rule_classifier = RuleBasedClassifier()
        self.clustering_classifier = ClusteringClassifier(n_clusters=6)
        self.importance_classifier = ImportanceBasedClassifier()
        
        # 特征提取
        self.feature_extractor = FeatureExtractorWithIR()
        
        # 结果
        self.file_profiles: List[FileProfile] = []
    
    def classify_project(
        self,
        project_root: str,
        source_files: List[str],
        entry_point: str = "main.c"
    ) -> List[FileProfile]:
        """对项目中的所有文件进行分类"""
        logger.info(f"开始分类 {len(source_files)} 个源文件...")
        
        # 1. 提取所有文件的特征
        features_list = []
        for source in source_files:
            try:
                _, full_features = self.feature_extractor.extract_full_features(source)
                features_list.append((source, full_features))
            except Exception as e:
                logger.warning(f"提取特征失败: {source}, {e}")
                features_list.append((source, FileFeatures()))
        
        # 2. 根据策略选择分类方法
        if self.strategy == ClassificationStrategy.RULE_BASED:
            profiles = self._rule_based_classify(features_list)
        elif self.strategy == ClassificationStrategy.CLUSTERING:
            profiles = self._clustering_classify(features_list)
        elif self.strategy == ClassificationStrategy.IMPORTANCE:
            profiles = self._importance_classify(
                features_list, project_root, entry_point
            )
        else:  # HYBRID
            profiles = self._hybrid_classify(
                features_list, project_root, entry_point
            )
        
        self.file_profiles = profiles
        return profiles
    
    def _rule_based_classify(
        self,
        features_list: List[Tuple[str, FileFeatures]]
    ) -> List[FileProfile]:
        """基于规则的分类"""
        profiles = []
        
        for path, features in features_list:
            category, confidence = self.rule_classifier.classify(features)
            
            profile = FileProfile(
                path=path,
                name=os.path.basename(path),
                features=features,
                suggested_category=category,
                category_confidence=confidence,
            )
            
            self._set_recommendations(profile)
            profiles.append(profile)
        
        return profiles
    
    def _clustering_classify(
        self,
        features_list: List[Tuple[str, FileFeatures]]
    ) -> List[FileProfile]:
        """基于聚类的分类"""
        features_objects = [f for _, f in features_list]
        
        # 训练聚类模型
        self.clustering_classifier.fit(features_objects)
        
        # 分类
        profiles = []
        for path, features in features_list:
            category, confidence = self.clustering_classifier.classify(features)
            
            profile = FileProfile(
                path=path,
                name=os.path.basename(path),
                features=features,
                suggested_category=category,
                category_confidence=confidence,
            )
            
            self._set_recommendations(profile)
            profiles.append(profile)
        
        return profiles
    
    def _importance_classify(
        self,
        features_list: List[Tuple[str, FileFeatures]],
        project_root: str,
        entry_point: str
    ) -> List[FileProfile]:
        """基于重要性的分类"""
        # 分析重要性
        self.importance_classifier.analyze_importance(
            project_root,
            [p for p, _ in features_list],
            entry_point
        )
        
        # 获取重要性分类
        importance分类 = self.importance_classifier.classify_by_importance(features_list)
        
        # 分类
        profiles = []
        for path, features in features_list:
            category, confidence = importance分类.get(path, ("normal", 0.7))
            
            profile = FileProfile(
                path=path,
                name=os.path.basename(path),
                features=features,
                suggested_category=category,
                category_confidence=confidence,
            )
            
            self._set_recommendations(profile)
            profiles.append(profile)
        
        return profiles
    
    def _hybrid_classify(
        self,
        features_list: List[Tuple[str, FileFeatures]],
        project_root: str,
        entry_point: str
    ) -> List[FileProfile]:
        """混合分类：综合多种策略"""
        # 1. 规则分类
        rule_results = {}
        for path, features in features_list:
            category, confidence = self.rule_classifier.classify(features)
            rule_results[path] = (category, confidence, features)
        
        # 2. 重要性分类
        self.importance_classifier.analyze_importance(
            project_root,
            [p for p, _ in features_list],
            entry_point
        )
        importance_results = self.importance_classifier.classify_by_importance(features_list)
        
        # 3. 聚类分类
        features_objects = [f for _, f in features_list]
        self.clustering_classifier.fit(features_objects)
        
        # 4. 综合决策
        profiles = []
        for path, features in features_list:
            rule_cat, rule_conf, _ = rule_results.get(path, ("medium", 0.5, features))
            imp_cat, imp_conf = importance_results.get(path, ("normal", 0.5))
            cluster_cat, cluster_conf = self.clustering_classifier.classify(features)
            
            # 加权投票
            votes = {
                rule_cat: rule_conf * 0.4,
                imp_cat: imp_conf * 0.3,
                cluster_cat: cluster_conf * 0.3,
            }
            
            # 选择最高票
            final_category = max(votes.keys(), key=lambda k: votes[k])
            final_confidence = votes[final_category]
            
            profile = FileProfile(
                path=path,
                name=os.path.basename(path),
                features=features,
                suggested_category=final_category,
                category_confidence=final_confidence,
            )
            
            self._set_recommendations(profile)
            profiles.append(profile)
        
        return profiles
    
    def _set_recommendations(self, profile: FileProfile):
        """根据分类设置优化建议"""
        recommendations = {
            "tiny": {
                "frontend": "-O0",
                "passes": "-dce -globalopt",
                "backend": "-Oz",
            },
            "small": {
                "frontend": "-O0",
                "passes": "-dce -bdce -globaldce -mergefunc",
                "backend": "-Oz",
            },
            "medium": {
                "frontend": "-O0",
                "passes": "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes",
                "backend": "-Oz",
            },
            "large": {
                "frontend": "-O1",
                "passes": "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs",
                "backend": "-Oz",
            },
            "huge": {
                "frontend": "-O0",
                "passes": "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip",
                "backend": "-Oz",
            },
            "computational": {
                "frontend": "-O0",
                "passes": "-dce -bdce -gvn -loop-idiom -loop-deletion -sroa",
                "backend": "-Oz",
            },
            "io_heavy": {
                "frontend": "-O0",
                "passes": "-dce -globalopt -mem2reg -memcpyopt",
                "backend": "-Oz",
            },
            "control_heavy": {
                "frontend": "-O1",
                "passes": "-dce -bdce -globaldce -gvn -simplifycfg",
                "backend": "-Oz",
            },
            "critical": {
                "frontend": "-O0",
                "passes": "-dce -bdce -globaldce -gvn -globalopt -mergefunc -sroa -function-attrs -strip",
                "backend": "-Oz",
            },
            "important": {
                "frontend": "-O0",
                "passes": "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes -function-attrs",
                "backend": "-Oz",
            },
            "normal": {
                "frontend": "-O0",
                "passes": "-dce -bdce -globaldce -globalopt -mergefunc -strip-dead-prototypes",
                "backend": "-Oz",
            },
            "minor": {
                "frontend": "-O0",
                "passes": "-dce -globalopt",
                "backend": "-Oz",
            },
        }
        
        rec = recommendations.get(profile.suggested_category, recommendations["normal"])
        profile.recommended_frontend = rec["frontend"]
        profile.recommended_passes = rec["passes"]
        profile.recommended_backend = rec["backend"]
    
    def get_category_summary(self) -> Dict[str, int]:
        """获取分类汇总"""
        summary = defaultdict(int)
        for profile in self.file_profiles:
            summary[profile.suggested_category] += 1
        return dict(summary)
    
    def export_classification(self, output_path: str):
        """导出分类结果"""
        results = {
            "summary": self.get_category_summary(),
            "files": [p.to_dict() for p in self.file_profiles],
        }
        
        with open(output_path, 'w') as f:
            json.dump(results, f, indent=2)
        
        logger.info(f"分类结果已导出: {output_path}")


def classification_demo():
    """演示分类系统"""
    print("="*70)
    print("智能文件分类系统演示")
    print("="*70)
    
    demo_dir = "/tmp/classification_demo"
    
    # 创建测试项目
    if not os.path.exists(demo_dir):
        os.makedirs(os.path.join(demo_dir, "src"))
    
    # 创建不同类型的测试文件
    test_cases = [
        ("tiny.c", 30, 2, 1),        # 极小文件
        ("small.c", 150, 5, 3),      # 小文件
        ("medium.c", 350, 10, 8),    # 中等文件
        ("large.c", 700, 20, 15),    # 大文件
        ("compute.c", 400, 8, 35),   # 计算密集型（多循环）
        ("control.c", 300, 12, 25),  # 控制流密集型
    ]
    
    source_files = []
    for name, lines, funcs, loops in test_cases:
        source = os.path.join(demo_dir, "src", name)
        with open(source, 'w') as f:
            f.write(f'''/* {name} - 测试文件 */

#include <stdio.h>

/* 辅助函数 */
int add(int a, int b) {{ return a + b; }}
int sub(int a, int b) {{ return a - b; }}

void unused() {{
    int x = 999;
    printf("Unused: %d\\n", x);
}}

/* 主函数 */
int main() {{
    int result = 0;
    
    for (int i = 0; i < {loops}; i++) {{
        result += i * 2;
        if (result > 100) {{
            result = 0;
        }}
    }}
    
    result = add(result, 10);
    result = sub(result, 5);
    
    printf("Result: %d\\n", result);
    return 0;
}}
''')
        source_files.append(source)
    
    # 测试不同分类策略
    strategies = [
        ("基于规则", ClassificationStrategy.RULE_BASED),
        ("基于聚类", ClassificationStrategy.CLUSTERING),
        ("混合策略", ClassificationStrategy.HYBRID),
    ]
    
    for strategy_name, strategy in strategies:
        print(f"\n{'='*50}")
        print(f"策略: {strategy_name}")
        print(f"{'='*50}")
        
        classifier = IntelligentClassifier(strategy=strategy)
        profiles = classifier.classify_project(demo_dir, source_files)
        
        print("\n分类结果:")
        for profile in profiles:
            print(f"\n  {profile.name}:")
            print(f"    类别: {profile.suggested_category}")
            print(f"    置信度: {profile.category_confidence:.2f}")
            print(f"    代码行数: {profile.features.code_lines}")
            print(f"    循环数: {profile.features.total_loops}")
            print(f"    推荐配置:")
            print(f"      前端: {profile.recommended_frontend}")
            print(f"      Pass: {profile.recommended_passes[:40]}...")
            print(f"      后端: {profile.recommended_backend}")
        
        print(f"\n分类汇总:")
        for cat, count in classifier.get_category_summary().items():
            print(f"  {cat}: {count} 个文件")


if __name__ == "__main__":
    import argparse
    import re
    
    parser = argparse.ArgumentParser(
        description="智能文件分类系统",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument(
        "--demo",
        action="store_true",
        help="运行演示"
    )
    
    args = parser.parse_args()
    
    if args.demo:
        classification_demo()
    else:
        print("使用 --demo 运行演示")
        print("\n分类策略:")
        print("  - RULE_BASED: 基于预定义规则")
        print("  - CLUSTERING: 基于K-Means聚类")
        print("  - IMPORTANCE: 基于文件重要性")
        print("  - HYBRID: 综合多种策略（推荐）")
