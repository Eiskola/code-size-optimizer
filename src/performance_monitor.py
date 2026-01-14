# -*- coding: utf-8 -*-
"""
性能监控模块
Performance Monitoring Module

本模块提供系统资源和程序执行性能的实时监控功能。
"""

import os
import sys
import time
import psutil
import threading
from typing import Dict, List, Optional, Callable, Any
from dataclasses import dataclass, field
from enum import Enum
from contextlib import contextmanager
import logging

logger = logging.getLogger(__name__)


class ResourceType(Enum):
    """资源类型枚举"""
    CPU = "cpu"
    MEMORY = "memory"
    DISK = "disk"
    NETWORK = "network"


@dataclass
class ResourceSnapshot:
    """资源快照数据类"""
    timestamp: float                      # 时间戳
    cpu_percent: float = 0.0              # CPU使用率
    memory_percent: float = 0.0           # 内存使用率
    memory_used: int = 0                  # 已用内存（字节）
    memory_available: int = 0             # 可用内存（字节）
    disk_read: int = 0                    # 磁盘读取（字节）
    disk_write: int = 0                   # 磁盘写入（字节）
    disk_usage_percent: float = 0.0       # 磁盘使用率

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "timestamp": self.timestamp,
            "cpu_percent": self.cpu_percent,
            "memory_percent": self.memory_percent,
            "memory_used": self.memory_used,
            "memory_available": self.memory_available,
            "disk_read": self.disk_read,
            "disk_write": self.disk_write,
            "disk_usage_percent": self.disk_usage_percent
        }


@dataclass
class ExecutionMetrics:
    """执行指标数据类"""
    start_time: float = 0.0               # 开始时间
    end_time: float = 0.0                 # 结束时间
    duration: float = 0.0                 # 总耗时
    peak_memory: int = 0                  # 峰值内存
    avg_cpu_percent: float = 0.0          # 平均CPU使用率
    peak_cpu_percent: float = 0.0         # 峰值CPU使用率
    disk_read_total: int = 0              # 总磁盘读取
    disk_write_total: int = 0             # 总磁盘写入
    return_code: int = 0                  # 返回码
    success: bool = True                  # 是否成功
    error_message: str = ""               # 错误信息

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "start_time": self.start_time,
            "end_time": self.end_time,
            "duration": self.duration,
            "peak_memory": self.peak_memory,
            "avg_cpu_percent": self.avg_cpu_percent,
            "peak_cpu_percent": self.peak_cpu_percent,
            "disk_read_total": self.disk_read_total,
            "disk_write_total": self.disk_write_total,
            "return_code": self.return_code,
            "success": self.success,
            "error_message": self.error_message
        }


class PerformanceMonitor:
    """
    性能监控器

    提供系统资源和程序执行性能的实时监控功能。

    特性：
    1. 实时监控CPU、内存、磁盘使用情况
    2. 支持进程级监控
    3. 提供执行指标统计
    4. 支持自定义监控回调
    5. 线程安全

    使用示例：
        monitor = PerformanceMonitor()
        metrics = monitor.measure_execution(lambda: run_compilation())
        print(f"执行时间: {metrics.duration:.2f}s")
        print(f"峰值内存: {metrics.peak_memory / 1024 / 1024:.2f}MB")
    """

    def __init__(self, sample_interval: float = 0.1):
        """
        初始化性能监控器

        Args:
            sample_interval: 采样间隔（秒）
        """
        self.sample_interval = sample_interval
        self._setup_logging()
        self._init_system_info()

    def _setup_logging(self):
        """配置日志"""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _init_system_info(self):
        """初始化系统信息"""
        self.system_info = {
            "cpu_count": psutil.cpu_count(),
            "total_memory": psutil.virtual_memory().total,
            "disk_partitions": self._get_disk_info()
        }

    def _get_disk_info(self) -> Dict[str, Dict]:
        """获取磁盘信息"""
        partitions = {}
        for partition in psutil.disk_partitions():
            if partition.mountpoint.startswith('/'):
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    partitions[partition.mountpoint] = {
                        "total": usage.total,
                        "used": usage.used,
                        "free": usage.free,
                        "percent": usage.percent
                    }
                except Exception:
                    pass
        return partitions

    def get_current_snapshot(self) -> ResourceSnapshot:
        """
        获取当前资源快照

        Returns:
            ResourceSnapshot: 资源快照
        """
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')

        return ResourceSnapshot(
            timestamp=time.time(),
            cpu_percent=psutil.cpu_percent(interval=None),
            memory_percent=memory.percent,
            memory_used=memory.used,
            memory_available=memory.available,
            disk_usage_percent=disk.percent
        )

    def get_process_snapshot(self, pid: int) -> Dict[str, Any]:
        """
        获取进程资源快照

        Args:
            pid: 进程ID

        Returns:
            进程资源信息字典
        """
        try:
            process = psutil.Process(pid)
            cpu_times = process.cpu_times()
            memory_info = process.memory_info()

            return {
                "pid": pid,
                "name": process.name(),
                "status": process.status(),
                "cpu_user": cpu_times.user,
                "cpu_system": cpu_times.system,
                "memory_rss": memory_info.rss,
                "memory_vms": memory_info.vms,
                "num_threads": process.num_threads(),
                "num_files": process.num_files()
            }

        except Exception as e:
            self.logger.warning(f"获取进程{pid}信息失败: {e}")
            return {"error": str(e)}

    def measure_execution(
        self,
        func: Callable,
        timeout: Optional[float] = None
    ) -> ExecutionMetrics:
        """
        测量函数执行指标

        Args:
            func: 要执行的函数
            timeout: 超时时间（秒）

        Returns:
            ExecutionMetrics: 执行指标
        """
        metrics = ExecutionMetrics()
        metrics.start_time = time.time()

        # 收集资源的标志
        collect_resources = True
        resource_samples: List[ResourceSnapshot] = []
        stop_event = threading.Event()

        def resource_collector():
            """资源收集线程"""
            process = psutil.Process(os.getpid())
            while not stop_event.is_set():
                try:
                    snapshot = self.get_current_snapshot()
                    # 添加进程特定信息
                    cpu_times = process.cpu_times()
                    snapshot.cpu_percent = psutil.cpu_percent(interval=None)
                    resource_samples.append(snapshot)
                    time.sleep(self.sample_interval)
                except Exception:
                    pass

        # 启动资源收集线程
        collector_thread = threading.Thread(target=resource_collector)
        collector_thread.start()

        try:
            # 执行目标函数
            if timeout:
                import concurrent.futures
                with concurrent.futures.ThreadPoolExecutor() as executor:
                    future = executor.submit(func)
                    try:
                        result = future.result(timeout=timeout)
                        metrics.return_code = 0
                        metrics.success = True
                    except concurrent.futures.TimeoutExpired:
                        metrics.success = False
                        metrics.error_message = "执行超时"
                        metrics.return_code = -1
                    except Exception as e:
                        metrics.success = False
                        metrics.error_message = str(e)
                        metrics.return_code = -1
            else:
                result = func()
                metrics.return_code = 0
                metrics.success = True

        except Exception as e:
            metrics.success = False
            metrics.error_message = str(e)
            metrics.return_code = -1

        finally:
            # 停止资源收集
            stop_event.set()
            collector_thread.join(timeout=5)

        metrics.end_time = time.time()
        metrics.duration = metrics.end_time - metrics.start_time

        # 计算统计指标
        if resource_samples:
            cpu_values = [s.cpu_percent for s in resource_samples]
            memory_values = [s.memory_used for s in resource_samples]

            metrics.peak_memory = max(memory_values) if memory_values else 0
            metrics.avg_cpu_percent = sum(cpu_values) / len(cpu_values) if cpu_values else 0
            metrics.peak_cpu_percent = max(cpu_values) if cpu_values else 0

        return metrics

    def monitor_process(
        self,
        pid: int,
        duration: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        监控指定进程

        Args:
            pid: 进程ID
            duration: 监控时长（秒），None表示无限

        Returns:
            监控数据列表
        """
        snapshots = []
        start_time = time.time()

        try:
            process = psutil.Process(pid)

            while True:
                snapshot = self.get_process_snapshot(pid)
                snapshot["timestamp"] = time.time()
                snapshot["elapsed"] = time.time() - start_time
                snapshots.append(snapshot)

                if duration and (time.time() - start_time) >= duration:
                    break

                time.sleep(self.sample_interval)

        except Exception as e:
            self.logger.error(f"监控进程{pid}失败: {e}")

        return snapshots

    def check_system_health(self) -> Dict[str, Any]:
        """
        检查系统健康状态

        Returns:
            系统健康状态信息
        """
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')

        health_status = {
            "status": "healthy",
            "cpu": {
                "usage_percent": psutil.cpu_percent(interval=1),
                "count": psutil.cpu_count(),
                "load_average": os.getloadavg() if hasattr(os, 'getloadavg') else None
            },
            "memory": {
                "total_gb": memory.total / (1024**3),
                "used_percent": memory.percent,
                "available_gb": memory.available / (1024**3)
            },
            "disk": {
                "total_gb": disk.total / (1024**3),
                "used_percent": disk.percent,
                "free_gb": disk.free / (1024**3)
            },
            "warnings": []
        }

        # 检查警告条件
        if memory.percent > 90:
            health_status["warnings"].append("内存使用率过高")
            health_status["status"] = "warning"

        if disk.percent > 90:
            health_status["warnings"].append("磁盘空间不足")
            health_status["status"] = "warning"

        return health_status

    def estimate_available_resources(self) -> Dict[str, float]:
        """
        估算可用资源

        Returns:
            可用资源估算
        """
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')

        # 建议的最大并行任务数
        max_parallel = max(1, psutil.cpu_count() - 1)

        return {
            "available_memory_gb": memory.available / (1024**3),
            "available_disk_gb": disk.free / (1024**3),
            "available_cpu_cores": max_parallel,
            "suggested_parallel_compiles": min(max_parallel, 4)
        }

    def format_bytes(self, bytes_value: int) -> str:
        """
        格式化字节显示

        Args:
            bytes_value: 字节值

        Returns:
            格式化后的字符串
        """
        for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
            if abs(bytes_value) < 1024.0:
                return f"{bytes_value:.2f} {unit}"
            bytes_value /= 1024.0
        return f"{bytes_value:.2f} PB"

    def format_duration(self, seconds: float) -> str:
        """
        格式化时间显示

        Args:
            seconds: 秒数

        Returns:
            格式化后的字符串
        """
        if seconds < 60:
            return f"{seconds:.2f}s"
        elif seconds < 3600:
            minutes = seconds // 60
            secs = seconds % 60
            return f"{int(minutes)}m {int(secs)}s"
        else:
            hours = seconds // 3600
            minutes = (seconds % 3600) // 60
            return f"{int(hours)}h {int(minutes)}m"

    def get_compilation_recommendations(self) -> Dict[str, Any]:
        """
        获取编译建议

        Returns:
            编译建议
        """
        resources = self.estimate_available_resources()

        recommendations = {
            "parallel_compiles": resources["suggested_parallel_compiles"],
            "memory_buffer_gb": max(0.5, resources["available_memory_gb"] * 0.2),
            "disk_buffer_gb": max(1.0, resources["available_disk_gb"] * 0.1),
            "max_compilation_time_seconds": 300,
            "warnings": []
        }

        if resources["available_memory_gb"] < 2:
            recommendations["warnings"].append("可用内存较低，建议减少并行编译数")

        if resources["available_disk_gb"] < 5:
            recommendations["warnings"].append("可用磁盘空间较少，请确保有足够空间")

        return recommendations
