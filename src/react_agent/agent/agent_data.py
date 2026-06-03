# ruff: noqa: D100,D107,D415
import asyncio
import logging
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Optional, Union

from langchain_anthropic import ChatAnthropic
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_openai import ChatOpenAI
from langgraph.prebuilt import create_react_agent

from core.config import Settings
from core.model import default_model
from core.prompt.prompt_index import get_data_agent_prompt
from react_agent.state import AutomotiveState
from react_agent.utils import get_message_text

logger = logging.getLogger(__name__)


class DataAgent:
    """汽车行业数据智能代理，优先通过 MySQL MCP 查询内部数据库。"""

    def __init__(self, model: Optional[Union[ChatAnthropic, ChatOpenAI]] = None):
        self.model = model or default_model()
        self._mcp_client: Optional[MultiServerMCPClient] = None
        self._mcp_enabled = False
        self._auto_init()

    def _resolve_node_command(self) -> Optional[str]:
        configured = (Settings.NODE_PATH or "").strip()
        if configured and Path(configured).exists():
            return configured

        for candidate in ("node", "node.exe"):
            resolved = shutil.which(candidate)
            if resolved:
                return resolved
        return None

    def _resolve_mcp_script_path(self) -> Optional[str]:
        configured = (Settings.MYSQL_MCP_DIST_PATH or "").strip()
        if configured and Path(configured).exists():
            return configured

        project_root = Path(__file__).resolve().parents[3]
        candidates = [
            project_root
            / "node_modules"
            / "@liangshanli"
            / "mcp-server-mysql"
            / "dist"
            / "index.js",
            project_root
            / "node_modules"
            / "@hrcli"
            / "mcp-server-mysql"
            / "dist"
            / "index.js",
            project_root
            / "node_modules"
            / "@benborla29"
            / "mcp-server-mysql"
            / "dist"
            / "index.js",
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return None

    def _resolve_mysql_command(self) -> Optional[str]:
        resolved = shutil.which("mysql")
        if resolved:
            return resolved

        candidates = [
            Path("C:/Program Files/MySQL/MySQL Server 8.0/bin/mysql.exe"),
            Path("C:/Program Files/MySQL/MySQL Server 8.4/bin/mysql.exe"),
        ]
        for candidate in candidates:
            if candidate.exists():
                return str(candidate)
        return None

    def _build_search_terms(self, user_query: str, product_detail: str) -> list[str]:
        text = f"{user_query} {product_detail}".strip()
        if not text:
            return []

        cleaned = text
        for word in (
            "请",
            "帮我",
            "分析",
            "产品",
            "优势",
            "劣势",
            "对比",
            "汽车",
            "车型",
            "的",
        ):
            cleaned = cleaned.replace(word, " ")

        terms = []
        for term in [cleaned, *re.findall(r"[\u4e00-\u9fffA-Za-z0-9_-]{2,20}", text)]:
            term = term.strip()
            if term and term not in terms:
                terms.append(term)
        return terms[:8]

    def _escape_sql_like(self, value: str) -> str:
        return (
            value.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
            .replace("'", "''")
        )

    def _query_mysql_cli(self, user_query: str, product_detail: str) -> str:
        mysql_command = self._resolve_mysql_command()
        if not mysql_command:
            logger.warning("未找到 mysql 命令，跳过数据库后备查询")
            return ""

        terms = self._build_search_terms(user_query, product_detail)
        if not terms:
            return ""

        brand_like_parts = []
        info_like_parts = []
        for term in terms:
            escaped = self._escape_sql_like(term)
            brand_like_parts.append(
                "CONCAT_WS(' ', brand, model, vehicle_level, category, seriesid) "
                f"LIKE '%{escaped}%' ESCAPE '\\\\'"
            )
            info_like_parts.append(
                "CONCAT_WS(' ', reference_link, base_config, body, motor, "
                "battery_charging, features, customization) "
                f"LIKE '%{escaped}%' ESCAPE '\\\\'"
            )

        brand_where_clause = " OR ".join(brand_like_parts)
        info_where_clause = " OR ".join(info_like_parts)
        sql = f"""
        SELECT 'car_brand' AS source, brand, model, vehicle_level, category, seriesid
        FROM car_brand
        WHERE {brand_where_clause}
        LIMIT 10;
        SELECT 'car_info' AS source, base_config, body, motor, battery_charging,
               reference_link
        FROM car_info
        WHERE {info_where_clause}
        LIMIT 10;
        """

        env = os.environ.copy()
        env["MYSQL_PWD"] = Settings.MYSQL_PASS
        command = [
            mysql_command,
            "-h",
            Settings.MYSQL_HOST,
            "-P",
            str(Settings.MYSQL_PORT),
            "-u",
            Settings.MYSQL_USER,
            "--default-character-set=utf8mb4",
            "-D",
            Settings.MYSQL_DB,
            "--batch",
            "--raw",
            "-e",
            sql,
        ]

        result = subprocess.run(
            command,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
            check=False,
        )
        if result.returncode != 0:
            logger.warning(f"MySQL 后备查询失败: {result.stderr.strip()}")
            return ""
        return result.stdout.strip()

    def _auto_init(self) -> None:
        """自动初始化 MCP 客户端，失败时降级。"""
        try:
            node_command = self._resolve_node_command()
            mcp_script_path = self._resolve_mcp_script_path()
            if not node_command or not mcp_script_path:
                logger.warning(
                    "MySQL MCP 未启用，缺少可用的 node 或 mcp-server-mysql 脚本"
                )
                return

            self._mcp_client = MultiServerMCPClient(
                {
                    "mysql": {
                        "command": node_command,
                        "args": [mcp_script_path],
                        "transport": "stdio",
                        "env": {
                            "MYSQL_HOST": Settings.MYSQL_HOST,
                            "MYSQL_PORT": Settings.MYSQL_PORT,
                            "MYSQL_USER": Settings.MYSQL_USER,
                            "MYSQL_PASS": Settings.MYSQL_PASS,
                            "MYSQL_DB": Settings.MYSQL_DB,
                            "ALLOW_INSERT_OPERATION": Settings.ALLOW_INSERT_OPERATION,
                            "ALLOW_UPDATE_OPERATION": Settings.ALLOW_UPDATE_OPERATION,
                            "ALLOW_DELETE_OPERATION": Settings.ALLOW_DELETE_OPERATION,
                            "MYSQL_ENABLE_LOGGING": Settings.MYSQL_ENABLE_LOGGING,
                            "MYSQL_LOG_LEVEL": Settings.MYSQL_LOG_LEVEL,
                            "PATH": os.environ.get("PATH", ""),
                            "NODE_PATH": os.environ.get("NODE_PATH", ""),
                        },
                    }
                }
            )
            self._mcp_enabled = True
            logger.info("MySQL MCP 客户端初始化完成")
        except Exception as e:
            self._mcp_client = None
            self._mcp_enabled = False
            logger.warning(f"MySQL MCP 初始化失败，将降级为无数据库模式: {e}")

    async def data_agent_query(self, state: AutomotiveState) -> AutomotiveState:
        """查询内部数据库信息，失败时跳过，不影响主流程。"""
        try:
            if not self._mcp_enabled or self._mcp_client is None:
                mysql_product_info = await asyncio.to_thread(
                    self._query_mysql_cli,
                    getattr(state, "user_query", ""),
                    getattr(state, "product_detail", ""),
                )
                state.update_fields(mysql_product_info=mysql_product_info)
                return state

            mysql_tools = await self._mcp_client.get_tools()
            if not mysql_tools:
                state.update_fields(mysql_product_info="")
                return state

            user_query = getattr(state, "user_query", "")
            product_detail = getattr(state, "product_detail", "")
            data_agent_sql_result = await create_react_agent(
                self.model,
                prompt=SystemMessage(content=get_data_agent_prompt()),
                tools=mysql_tools,
            ).ainvoke(
                {
                    "messages": HumanMessage(
                        content=f"""
                                        这是用户输入：{user_query}
                                        这是用户产品的详情：{product_detail}
                                        请你根据用户输入、用户产品的详情，获取数据库中同品牌、同级别的、产品信息
                                        """
                    )
                }
            )

            state.update_fields(
                mysql_product_info=get_message_text(
                    data_agent_sql_result["messages"][-1]
                ),
                messages=state.messages + data_agent_sql_result["messages"],
            )
            return state
        except Exception as e:
            logger.warning(f"DataAgent 查询失败，已降级跳过数据库信息: {e}")
            state.update_fields(mysql_product_info="")
            return state
