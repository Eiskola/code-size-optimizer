# -*- coding: utf-8 -*-
"""
机器学习模型模块
Machine Learning Models Module

本模块集成了多种机器学习模型，用于预测最优的代码体积优化配置。
"""

import os
import json
import pickle
import numpy as np
from typing import Dict, List, Optional, Tuple, Any
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import logging

try:
    import xgboost as xgb
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.neural_network import MLPRegressor
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import cross_val_score
    from sklearn.metrics import mean_squared_error, r2_score, mean_absolute_error
    ML_AVAILABLE = True
except ImportError:
    ML_AVAILABLE = False
    logging.warning("机器学习库未安装，将使用简化模型")

logger = logging.getLogger(__name__)


@dataclass
class ModelConfig:
    """模型配置数据类"""
    model_type: str = "xgboost"        # 模型类型
    n_estimators: int = 100            # 树数量
    max_depth: int = 6                 # 最大深度
    learning_rate: float = 0.1         # 学习率
    hidden_layer_sizes: Tuple[int, ...] = (64, 32)  # 神经网络隐藏层
    cv_folds: int = 5                  # 交叉验证折数
    random_state: int = 42             # 随机种子

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "model_type": self.model_type,
            "n_estimators": self.n_estimators,
            "max_depth": self.max_depth,
            "learning_rate": self.learning_rate,
            "hidden_layer_sizes": self.hidden_layer_sizes,
            "cv_folds": self.cv_folds,
            "random_state": self.random_state
        }


@dataclass
class PredictionResult:
    """预测结果数据类"""
    predicted_value: float              # 预测值
    confidence: float = 0.0             # 置信度
    top_predictions: List[Dict] = field(default_factory=list)  # Top-K预测
    model_info: Dict[str, Any] = field(default_factory=dict)   # 模型信息

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "predicted_value": self.predicted_value,
            "confidence": self.confidence,
            "top_predictions": self.top_predictions,
            "model_info": self.model_info
        }


class BaseMLModel(ABC):
    """机器学习模型基类"""

    def __init__(self, config: ModelConfig):
        """
        初始化模型

        Args:
            config: 模型配置
        """
        self.config = config
        self.model = None
        self.scaler = None
        self.is_trained = False
        self.feature_names: List[str] = []

    @abstractmethod
    def _create_model(self):
        """创建模型（由子类实现）"""
        pass

    @abstractmethod
    def _get_model_name(self) -> str:
        """获取模型名称"""
        pass

    def prepare_features(
        self,
        features: List[float],
        fit: bool = False
    ) -> np.ndarray:
        """
        准备特征数据

        Args:
            features: 特征列表
            fit: 是否拟合scaler

        Returns:
            标准化后的特征数组
        """
        features_array = np.array(features).reshape(1, -1)

        if self.scaler is None:
            self.scaler = StandardScaler()

        if fit:
            return self.scaler.fit_transform(features_array)
        else:
            return self.scaler.transform(features_array)

    def train(
        self,
        X: List[List[float]],
        y: List[float]
    ) -> Dict[str, float]:
        """
        训练模型

        Args:
            X: 特征数据
            y: 目标值

        Returns:
            训练指标
        """
        if not ML_AVAILABLE:
            return {"error": "机器学习库未安装"}

        self.logger.info(f"开始训练{self._get_model_name()}模型")

        # 准备数据
        X_array = np.array(X)
        y_array = np.array(y)

        if len(X_array.shape) == 1:
            X_array = X_array.reshape(-1, 1)

        # 标准化特征
        if self.scaler is None:
            self.scaler = StandardScaler()
        X_scaled = self.scaler.fit_transform(X_array)

        # 创建并训练模型
        self._create_model()
        self.model.fit(X_scaled, y_array)

        self.is_trained = True

        # 评估模型
        y_pred = self.model.predict(X_scaled)
        metrics = {
            "r2_score": r2_score(y_array, y_pred),
            "mse": mean_squared_error(y_array, y_pred),
            "rmse": np.sqrt(mean_squared_error(y_array, y_pred)),
            "mae": mean_absolute_error(y_array, y_pred)
        }

        # 交叉验证
        if self.config.cv_folds > 1:
            cv_scores = cross_val_score(
                self.model, X_scaled, y_array,
                cv=self.config.cv_folds, scoring='r2'
            )
            metrics["cv_r2_mean"] = np.mean(cv_scores)
            metrics["cv_r2_std"] = np.std(cv_scores)

        self.logger.info(f"{self._get_model_name()}训练完成")
        self.logger.info(f"  R² Score: {metrics['r2_score']:.4f}")
        self.logger.info(f"  RMSE: {metrics['rmse']:.4f}")

        return metrics

    def predict(
        self,
        features: List[float],
        top_k: int = 1
    ) -> PredictionResult:
        """
        预测

        Args:
            features: 特征列表
            top_k: 返回Top-K预测

        Returns:
            PredictionResult: 预测结果
        """
        if not self.is_trained:
            return PredictionResult(
                predicted_value=0,
                confidence=0,
                model_info={"error": "模型未训练"}
            )

        # 准备特征
        X_scaled = self.prepare_features(features, fit=False)
        X_scaled = X_scaled.reshape(1, -1)

        # 预测
        prediction = self.model.predict(X_scaled)[0]

        # 计算置信度（基于训练数据的方差）
        confidence = min(1.0, max(0.0, 1.0 - abs(prediction) / 100))

        return PredictionResult(
            predicted_value=prediction,
            confidence=confidence,
            model_info={
                "model_type": self._get_model_name(),
                "is_trained": self.is_trained
            }
        )

    def save(self, filepath: str):
        """
        保存模型

        Args:
            filepath: 保存路径
        """
        if self.model is None:
            logger.warning("模型不存在，无法保存")
            return

        save_data = {
            "config": self.config.to_dict(),
            "model": pickle.dumps(self.model),
            "scaler": pickle.dumps(self.scaler) if self.scaler else None,
            "feature_names": self.feature_names,
            "is_trained": self.is_trained
        }

        with open(filepath, 'wb') as f:
            pickle.dump(save_data, f)

        self.logger.info(f"模型已保存到: {filepath}")

    def load(self, filepath: str):
        """
        加载模型

        Args:
            filepath: 模型路径
        """
        if not os.path.exists(filepath):
            self.logger.error(f"模型文件不存在: {filepath}")
            return

        with open(filepath, 'rb') as f:
            save_data = pickle.load(f)

        self.config = ModelConfig(**save_data["config"])
        self.model = pickle.loads(save_data["model"])
        self.scaler = pickle.loads(save_data["scaler"]) if save_data["scaler"] else None
        self.feature_names = save_data.get("feature_names", [])
        self.is_trained = save_data.get("is_trained", False)

        self.logger.info(f"模型已从{filepath}加载")

    def get_feature_importance(self) -> Dict[str, float]:
        """
        获取特征重要性

        Returns:
            特征名称到重要性的映射
        """
        if not hasattr(self.model, 'feature_importances_'):
            return {}

        importances = self.model.feature_importances_
        return dict(zip(self.feature_names, importances.tolist()))


class XGBoostModel(BaseMLModel):
    """XGBoost模型"""

    def _create_model(self):
        """创建XGBoost模型"""
        self.model = xgb.XGBRegressor(
            n_estimators=self.config.n_estimators,
            max_depth=self.config.max_depth,
            learning_rate=self.config.learning_rate,
            random_state=self.config.random_state,
            verbosity=0
        )

    def _get_model_name(self) -> str:
        """获取模型名称"""
        return "XGBoost"


class RandomForestModel(BaseMLModel):
    """随机森林模型"""

    def _create_model(self):
        """创建随机森林模型"""
        self.model = RandomForestRegressor(
            n_estimators=self.config.n_estimators,
            max_depth=self.config.max_depth,
            random_state=self.config.random_state
        )

    def _get_model_name(self) -> str:
        """获取模型名称"""
        return "RandomForest"


class GradientBoostingModel(BaseMLModel):
    """梯度提升模型"""

    def _create_model(self):
        """创建梯度提升模型"""
        self.model = GradientBoostingRegressor(
            n_estimators=self.config.n_estimators,
            max_depth=self.config.max_depth,
            learning_rate=self.config.learning_rate,
            random_state=self.config.random_state
        )

    def _get_model_name(self) -> str:
        """获取模型名称"""
        return "GradientBoosting"


class NeuralNetworkModel(BaseMLModel):
    """神经网络模型"""

    def _create_model(self):
        """创建神经网络模型"""
        self.model = MLPRegressor(
            hidden_layer_sizes=self.config.hidden_layer_sizes,
            max_iter=500,
            random_state=self.config.random_state,
            early_stopping=True
        )

    def _get_model_name(self) -> str:
        """获取模型名称"""
        return "NeuralNetwork"


class MLModelManager:
    """
    机器学习模型管理器

    负责管理多个机器学习模型，提供模型选择、训练、预测等功能。

    特性：
    1. 支持多种模型类型
    2. 自动选择最佳模型
    3. 集成模型训练和预测
    4. 支持模型持久化
    5. 提供特征重要性分析

    使用示例：
        manager = MLModelManager()
        manager.train_all(training_data)
        prediction = manager.predict(features)
    """

    def __init__(self, config: Optional[ModelConfig] = None):
        """
        初始化模型管理器

        Args:
            config: 模型配置
        """
        self.config = config or ModelConfig()
        self._setup_logging()
        self._init_models()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _init_models(self):
        """初始化模型字典"""
        self.models: Dict[str, BaseMLModel] = {}

        if ML_AVAILABLE:
            self.models = {
                "xgboost": XGBoostModel(self.config),
                "random_forest": RandomForestModel(self.config),
                "gradient_boosting": GradientBoostingModel(self.config),
                "neural_network": NeuralNetworkModel(self.config)
            }

    def train_all(
        self,
        X: List[List[float]],
        y: List[float],
        feature_names: Optional[List[str]] = None
    ) -> Dict[str, Dict[str, float]]:
        """
        训练所有模型

        Args:
            X: 特征数据
            y: 目标值
            feature_names: 特征名称

        Returns:
            各模型的训练指标
        """
        if not ML_AVAILABLE:
            return {"error": "机器学习库未安装"}

        results = {}

        for name, model in self.models.items():
            try:
                if feature_names:
                    model.feature_names = feature_names

                metrics = model.train(X, y)
                results[name] = metrics

            except Exception as e:
                self.logger.error(f"训练{name}模型失败: {e}")
                results[name] = {"error": str(e)}

        return results

    def train_ensemble(
        self,
        X: List[List[float]],
        y: List[float],
        feature_names: Optional[List[str]] = None
    ) -> Dict[str, float]:
        """
        训练集成模型（平均所有模型预测）

        Args:
            X: 特征数据
            y: 目标值
            feature_names: 特征名称

        Returns:
            集成模型的训练指标
        """
        if not ML_AVAILABLE:
            return {"error": "机器学习库未安装"}

        # 训练所有模型
        train_results = self.train_all(X, y, feature_names)

        # 计算集成预测
        X_array = np.array(X)
        predictions = []

        for name, model in self.models.items():
            if model.is_trained:
                scaled_X = model.scaler.transform(X_array)
                predictions.append(model.model.predict(scaled_X))

        if predictions:
            ensemble_pred = np.mean(predictions, axis=0)
            metrics = {
                "r2_score": r2_score(y, ensemble_pred),
                "mse": mean_squared_error(y, ensemble_pred),
                "rmse": np.sqrt(mean_squared_error(y, ensemble_pred))
            }
            return metrics

        return {"error": "没有可用的模型"}

    def predict(
        self,
        features: List[float],
        model_name: Optional[str] = None,
        ensemble: bool = False
    ) -> PredictionResult:
        """
        预测

        Args:
            features: 特征列表
            model_name: 指定模型名称
            ensemble: 是否使用集成预测

        Returns:
            PredictionResult: 预测结果
        """
        if ensemble:
            return self._predict_ensemble(features)

        if model_name and model_name in self.models:
            return self.models[model_name].predict(features)

        # 使用默认模型
        default_model = self.models.get("xgboost")
        if default_model:
            return default_model.predict(features)

        return PredictionResult(
            predicted_value=0,
            confidence=0,
            model_info={"error": "没有可用的模型"}
        )

    def _predict_ensemble(self, features: List[float]) -> PredictionResult:
        """集成预测"""
        predictions = []
        confidences = []

        for name, model in self.models.items():
            if model.is_trained:
                result = model.predict(features)
                predictions.append(result.predicted_value)
                confidences.append(result.confidence)

        if predictions:
            avg_prediction = np.mean(predictions)
            avg_confidence = np.mean(confidences)

            return PredictionResult(
                predicted_value=avg_prediction,
                confidence=avg_confidence,
                top_predictions=[
                    {"model": name, "prediction": p}
                    for name, p in zip(self.models.keys(), predictions)
                ],
                model_info={"method": "ensemble", "n_models": len(predictions)}
            )

        return PredictionResult(
            predicted_value=0,
            confidence=0,
            model_info={"error": "没有可用的模型进行集成"}
        )

    def get_best_model(
        self,
        X: List[List[float]],
        y: List[float]
    ) -> Tuple[str, BaseMLModel]:
        """
        获取最佳模型

        Args:
            X: 特征数据
            y: 目标值

        Returns:
            (最佳模型名称, 模型对象)
        """
        if not ML_AVAILABLE:
            return ("", None)

        best_name = ""
        best_score = float('-inf')
        best_model = None

        for name, model in self.models.items():
            try:
                model.train(X, y)
                X_scaled = model.scaler.transform(np.array(X))
                y_pred = model.model.predict(X_scaled)
                score = r2_score(y, y_pred)

                if score > best_score:
                    best_score = score
                    best_name = name
                    best_model = model

            except Exception as e:
                self.logger.warning(f"评估{name}模型失败: {e}")

        return best_name, best_model

    def save_all(self, directory: str):
        """
        保存所有模型

        Args:
            directory: 保存目录
        """
        if not os.path.exists(directory):
            os.makedirs(directory)

        for name, model in self.models.items():
            filepath = os.path.join(directory, f"{name}.pkl")
            model.save(filepath)

        self.logger.info(f"所有模型已保存到: {directory}")

    def load_all(self, directory: str):
        """
        加载所有模型

        Args:
            directory: 模型目录
        """
        for name, model in self.models.items():
            filepath = os.path.join(directory, f"{name}.pkl")
            if os.path.exists(filepath):
                model.load(filepath)

        self.logger.info(f"模型已从{directory}加载")

    def get_feature_importance(
        self,
        model_name: Optional[str] = None
    ) -> Dict[str, float]:
        """
        获取特征重要性

        Args:
            model_name: 指定模型名称

        Returns:
            特征重要性字典
        """
        if model_name and model_name in self.models:
            return self.models[model_name].get_feature_importance()

        # 汇总所有模型的重要性
        all_importances = {}
        for name, model in self.models.items():
            importances = model.get_feature_importance()
            for feature, importance in importances.items():
                if feature not in all_importances:
                    all_importances[feature] = []
                all_importances[feature].append(importance)

        # 计算平均重要性
        avg_importances = {}
        for feature, importances in all_importances.items():
            avg_importances[feature] = np.mean(importances)

        return avg_importances

    def compare_models(
        self,
        X: List[List[float]],
        y: List[float]
    ) -> Dict[str, Dict[str, float]]:
        """
        比较所有模型

        Args:
            X: 特征数据
            y: 目标值

        Returns:
            各模型的评估指标
        """
        if not ML_AVAILABLE:
            return {"error": "机器学习库未安装"}

        results = {}

        for name, model in self.models.items():
            try:
                # 训练
                metrics = model.train(X, y)

                # 预测
                X_scaled = model.scaler.transform(np.array(X))
                y_pred = model.model.predict(X_scaled)

                # 计算额外指标
                metrics["r2_score"] = r2_score(y, y_pred)
                metrics["mae"] = mean_absolute_error(y, y_pred)

                results[name] = metrics

            except Exception as e:
                self.logger.error(f"评估{name}模型失败: {e}")
                results[name] = {"error": str(e)}

        return results
