"""汽车分析图形工作流实现

根据LangGraph最佳实践实现的汽车洞察分析系统主图。
提供标准的API接口供LangGraph服务调用。
"""

import logging

from langgraph.checkpoint.memory import InMemorySaver

from react_agent.agent.automotive_analysis_workflow import AutomotiveAnalysisWorkflow

# 配置日志
logger = logging.getLogger(__name__)


# ============ 全局实例和接口 ============

# 创建全局工作流实例（按需初始化）
automotive_workflow = None


def get_workflow() -> AutomotiveAnalysisWorkflow:
    """获取工作流实例，支持延迟初始化"""
    global automotive_workflow
    if automotive_workflow is None:
        logger.info("Initializing automotive analysis workflow")
        automotive_workflow = AutomotiveAnalysisWorkflow()
    return automotive_workflow


try:
    graph = get_workflow().build_graph()
    # draw_graph_image(graph)
    logger.info("Successfully created main graph export")
except Exception as e:
    logger.error(f"Failed to create main graph export: {e}")
    # 创建一个空图避免导入错误
    raise
