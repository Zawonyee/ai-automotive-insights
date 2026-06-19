"""Application settings shared by the legacy LangGraph workflow."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class SettingsClass(BaseSettings):
    """Load runtime settings from environment variables and `.env`."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # MySQL Database Configuration
    MYSQL_HOST: str = Field(default="127.0.0.1", env="MYSQL_HOST")
    MYSQL_PORT: str = Field(default="3306", env="MYSQL_PORT")
    MYSQL_USER: str = Field(default="", env="MYSQL_USER")
    MYSQL_PASS: str = Field(default="", env="MYSQL_PASS")
    MYSQL_DB: str = Field(default="", env="MYSQL_DB")
    NODE_PATH: str = Field(default="", env="NODE_PATH")
    MYSQL_MCP_DIST_PATH: str = Field(default="", env="MYSQL_MCP_DIST_PATH")

    # MySQL MCP Server Configuration
    ALLOW_INSERT_OPERATION: str = Field(default="false", env="ALLOW_INSERT_OPERATION")
    ALLOW_UPDATE_OPERATION: str = Field(default="false", env="ALLOW_UPDATE_OPERATION")
    ALLOW_DELETE_OPERATION: str = Field(default="false", env="ALLOW_DELETE_OPERATION")
    MYSQL_ENABLE_LOGGING: str = Field(default="false", env="MYSQL_ENABLE_LOGGING")
    MYSQL_LOG_LEVEL: str = Field(default="info", env="MYSQL_LOG_LEVEL")

    # Model
    ANTHROPIC_MODEL_CLAUDE_4_1: str = "claude-opus-4.1"
    ANTHROPIC_MODEL_CLAUDE_4: str = "claude-sonnet-4-20250514"
    OPENAI_MODEL_GPT5_MINI: str = "gpt-5-mini"
    OPENAI_MODEL_GPT5: str = "gpt-5-chat"
    GROK_MODEL_GORK4: str = "grok-4"
    MODEL_TEMPERATURE: float = 0.7

    # PATH
    PROMPT_PATH: str = "core/prompt/"

    CHUNK_BATCH_SIZE: int = 10

    # llm gpts_api
    GPSAPI_KEY: str = Field(default="", env="GPSAPI_KEY")
    GPSAPI_BASE_API_URL: str = Field(default="", env="GPSAPI_BASE_API_URL")
    # llm model
    ANTHROPIC_API_KEY: str = Field(default="", env="ANTHROPIC_API_KEY")
    ANTHROPIC_BASE_API_URL: str = Field(default="", env="ANTHROPIC_BASE_API_URL")
    FIREWORKS_API_KEY: str = Field(default="", env="FIREWORKS_API_KEY")
    OPENAI_API_KEY: str = Field(default="", env="OPENAI_API_KEY")
    BASE_API_URL: str = Field(default="", env="BASE_API_URL")
    # PLAMFORT
    PLATFORM_OPENAI: str = "openai"
    PLATFORM_ANTHROPIC: str = "anthropic"
    PLATFORM_GROK: str = "grok"

    # prompt
    PROMPT_DIRECT_ROUTER: str = "direct_router"
    PROMPT_CAR_ANALYSIS: str = "car_analysis"

    # htpp
    HTTP_TIMEOUT: int = 10

    # agent
    ROUTER_AGENT_BASE: str = Field(default="通用问答")
    ROUTER_PRODUCT_ANALYSIS: str = Field(default="产品分析")
    # ROUTER_MARKET_INSIGHTS: str = Field(default="消费洞察")
    # ROUTER_DATA_AGENT: str = Field(default="数据获取")

    # Langgraph
    LANGGRAPH_DRAW_PATH: str = "./static/"

    # router_chose

    # LANGGRAPH_ROUTER_AGENT_BASE: str = "base_agent"
    # LANGGRAPH_ROUTER_AGENT_PRODUCT_INSIGHTS: str = "product_insights"

    COMMON_AGENT_RESPONSE: str = "用户输入错误，直接返回，没有数据"

    # Redis Cache Configuration
    REDIS_HOST: str = Field(default="127.0.0.1", env="REDIS_HOST")
    REDIS_PORT: int = Field(default=6379, env="REDIS_PORT")
    REDIS_PASSWORD: str = Field(default="", env="REDIS_PASSWORD")
    REDIS_DB: int = Field(default=0, env="REDIS_DB")
    REDIS_CACHE_TTL: int = Field(default=604800, env="REDIS_CACHE_TTL")  # 1周
    REDIS_KEY_AUTOMOTIVE_SEARCH_DATA: str = Field(default="caceh:automotive_search:")
    REDIS_KEY_AUTOMOTIVE_CONFIG_DETAIL: str = Field(
        default="caceh:automotive_config_detail:"
    )
    REDIS_KEY_LLM_SEARCH_KEY: str = Field(default="caceh:llm_search:")
    REDIS_KEY_LLM_AUTOMOTIVE_CONFIG_DETAIL: str = Field(
        default="caceh:llm_automotive_config_detail:"
    )

    # Autohome API Configuration
    AUTOHOME_ENABLE_CACHE: bool = Field(default=True, env="AUTOHOME_ENABLE_CACHE")
    AUTOHOME_MAX_PAGES: int = Field(default=5, env="AUTOHOME_MAX_PAGES")
    AUTOHOME_CONCURRENT_LIMIT: int = Field(default=3, env="AUTOHOME_CONCURRENT_LIMIT")

    # Stream Response Configuration
    ENABLE_STREAM_RESPONSE: bool = Field(default=True, env="ENABLE_STREAM_RESPONSE")
    STREAM_CHUNK_SIZE: int = Field(default=10, env="STREAM_CHUNK_SIZE")
    MAX_MEMORY_USAGE_MB: int = Field(default=200, env="MAX_MEMORY_USAGE_MB")

    # 路由选择，默认返回通用
    def validate_router_agents(self, agent_response: str) -> str:
        """Normalize router model output to a supported agent name."""
        match agent_response.strip():
            case self.ROUTER_AGENT_BASE:
                return self.ROUTER_AGENT_BASE
            case self.ROUTER_PRODUCT_ANALYSIS:
                return self.ROUTER_PRODUCT_ANALYSIS
            case _:
                return self.ROUTER_AGENT_BASE


@lru_cache
def get_settings():
    """Return the cached settings instance."""
    return SettingsClass()


Settings = get_settings()
