"""🎯 精简智能日志系统 - 汽车洞察分析专用

设计原则:
1. 业务优先 - 重点记录业务流程决策，不是技术细节
2. 精简高效 - 一个业务操作一条核心日志
3. 完整链路 - 用户请求的完整生命周期追踪
4. 真正按日期轮转 - 动态检查日期变化
"""

import asyncio
import logging
import sys
from datetime import date, datetime
from functools import wraps
from pathlib import Path
from threading import Lock
from typing import Any, Dict


class SmartAutomotiveLogger:
    """精简智能汽车日志系统"""

    def __init__(self):
        self._current_date = None
        self._file_handler = None
        self._setup_lock = Lock()
        self._setup_logging()

    def _get_log_file_path(self) -> Path:
        """获取当前日期的日志文件路径"""
        log_dir = Path(__file__).parent.parent / "logs"
        # 只在目录不存在时才创建，避免不必要的同步调用
        if not log_dir.exists():
            log_dir.mkdir(exist_ok=True)

        today = date.today().strftime("%Y-%m-%d")
        return log_dir / f"automotive_insights_{today}.log"

    def _setup_logging(self):
        """动态设置日志配置，支持日期轮转"""
        with self._setup_lock:
            today = date.today()

            # 检查是否需要轮转日志文件
            if self._current_date != today:
                # 清理旧的处理器
                root_logger = logging.getLogger()
                if self._file_handler:
                    root_logger.removeHandler(self._file_handler)
                    self._file_handler.close()

                # 创建新的文件处理器
                log_file = self._get_log_file_path()
                self._file_handler = logging.FileHandler(log_file, encoding="utf-8")

                # 精简的日志格式 - 突出业务信息
                formatter = logging.Formatter(
                    "%(asctime)s | %(levelname)-5s | %(name)-12s | %(message)s",
                    datefmt="%H:%M:%S",
                )
                self._file_handler.setFormatter(formatter)
                self._file_handler.setLevel(logging.INFO)

                # 控制台处理器
                if not any(
                    isinstance(h, logging.StreamHandler) for h in root_logger.handlers
                ):
                    console_handler = logging.StreamHandler(sys.stdout)
                    console_handler.setLevel(logging.INFO)
                    console_handler.setFormatter(formatter)
                    root_logger.addHandler(console_handler)

                # 添加文件处理器
                root_logger.addHandler(self._file_handler)
                root_logger.setLevel(logging.INFO)

                # 静音第三方库
                logging.getLogger("httpx").setLevel(logging.WARNING)
                logging.getLogger("httpcore").setLevel(logging.WARNING)
                logging.getLogger("openai").setLevel(logging.WARNING)

                self._current_date = today

    def _ensure_current_log(self):
        """确保使用当前日期的日志文件"""
        if self._current_date != date.today():
            self._setup_logging()

    def log_request_start(self, user_query: str, request_id: str):
        """记录请求开始"""
        self._ensure_current_log()
        logger = logging.getLogger("REQUEST")
        logger.info(f"[{request_id}] 🚀 用户请求: {user_query[:100]}...")

    def log_data_query(
        self,
        request_id: str,
        query_type: str,
        success: bool,
        result_count: int = 0,
        error: str = "",
    ):
        """记录数据查询结果 - 归并SQL+MCP细节"""
        self._ensure_current_log()
        logger = logging.getLogger("DATA")

        if success:
            logger.info(f"[{request_id}] 🔗 {query_type}: 成功 | 结果{result_count}条")
        else:
            logger.error(f"[{request_id}] 🔗 {query_type}: 失败 | {error}")

    def log_ai_call(
        self, request_id: str, agent_name: str, success: bool, response_length: int = 0
    ):
        """记录AI调用 - 归并LLM细节"""
        self._ensure_current_log()
        logger = logging.getLogger("AI")

        if success:
            logger.info(
                f"[{request_id}] 🤖 {agent_name}: 成功 | 响应{response_length}字符"
            )
        else:
            logger.error(f"[{request_id}] 🤖 {agent_name}: 失败")

    def log_request_complete(
        self, request_id: str, success: bool, total_time: float, final_step: str
    ):
        """记录请求完成"""
        self._ensure_current_log()
        logger = logging.getLogger("REQUEST")

        status = "✅成功" if success else "❌失败"
        logger.info(
            f"[{request_id}] 🏁 请求完成: {status} | 耗时{total_time:.2f}s | 结束于{final_step}"
        )

    def log_error(
        self, request_id: str, component: str, error: Exception, context: str = ""
    ):
        """记录错误 - 精简格式"""
        self._ensure_current_log()
        logger = logging.getLogger("ERROR")

        error_msg = str(error)[:200] + "..." if len(str(error)) > 200 else str(error)
        logger.error(f"[{request_id}] ❌ {component}: {error_msg}")

        if context:
            logger.error(f"[{request_id}] 📋 上下文: {context}")


# 全局实例
smart_logger = SmartAutomotiveLogger()


class LoggedRequest:
    """请求上下文管理器 - 自动管理request_id和日志生命周期"""

    def __init__(self, user_query: str):
        self.user_query = user_query
        self.request_id = datetime.now().strftime("%m%d_%H%M%S_%f")[:15]
        self.start_time = datetime.now()
        self.current_step = "starting"

    async def __aenter__(self):
        smart_logger.log_request_start(self.user_query, self.request_id)
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        total_time = (datetime.now() - self.start_time).total_seconds()
        success = exc_type is None


    def log_step(self, step: str, result: Dict[str, Any]):
        """记录工作流步骤"""
        self.current_step = step
        smart_logger.log_workflow_step(self.request_id, step, result)

    def log_data(
        self, query_type: str, success: bool, result_count: int = 0, error: str = ""
    ):
        """记录数据查询"""
        smart_logger.log_data_query(
            self.request_id, query_type, success, result_count, error
        )

    def log_ai(self, agent_name: str, success: bool, response_length: int = 0):
        """记录AI调用"""
        smart_logger.log_ai_call(self.request_id, agent_name, success, response_length)

    def log_error(self, component: str, error: Exception, context: str = ""):
        """记录错误"""
        smart_logger.log_error(self.request_id, component, error, context)


def with_smart_logging(step_name: str):
    """智能日志装饰器 - 自动记录函数执行"""

    def decorator(func):
        @wraps(func)
        async def async_wrapper(self, *args, **kwargs):
            # 尝试从参数中获取request_context
            request_context = getattr(self, "_request_context", None)

            if not request_context:
                # 如果没有context，创建一个临时的
                user_query = str(args[0]) if args else "unknown"
                request_context = LoggedRequest(user_query)

            try:
                result = await func(self, *args, **kwargs)

                if hasattr(request_context, "log_step"):
                    request_context.log_step(step_name, result)

                return result

            except Exception as e:
                if hasattr(request_context, "log_error"):
                    request_context.log_error(f"{func.__name__}", e, step_name)
                raise

        @wraps(func)
        def sync_wrapper(self, *args, **kwargs):
            # 同步版本
            try:
                result = func(self, *args, **kwargs)
                return result
            except Exception as e:
                # 创建临时request_id记录错误
                temp_id = datetime.now().strftime("%m%d_%H%M%S")
                smart_logger.log_error(temp_id, f"{func.__name__}", e, step_name)
                raise

        # 根据函数类型返回相应包装器
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        else:
            return sync_wrapper

    return decorator


# 便捷函数
def create_request_context(user_query: str) -> LoggedRequest:
    """创建请求上下文"""
    return LoggedRequest(user_query)
