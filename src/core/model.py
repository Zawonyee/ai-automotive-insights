from langchain.chat_models import init_chat_model
from langchain.chat_models.base import BaseChatModel
from langchain_anthropic import ChatAnthropic
from langchain_openai import ChatOpenAI

from core.config import Settings


def default_model(
    platform: str = Settings.PLATFORM_OPENAI,
    temperature: float = Settings.MODEL_TEMPERATURE,
) -> BaseChatModel:
    if platform == Settings.PLATFORM_OPENAI:
        return openai_model(temperature=temperature)
    elif platform == Settings.PLATFORM_ANTHROPIC:
        return anthropic_model(temperature=temperature)
    return openai_model()

    # elif platform == Settings.PLATFORM_GROK:
    #     return grok_model()
    # else:
    #     raise ValueError(f"Invalid platform: {platform}")


def anthropic_model(
    model_name: str = Settings.ANTHROPIC_MODEL_CLAUDE_4,
    temperature: float = Settings.MODEL_TEMPERATURE,
) -> BaseChatModel:

    return init_chat_model(
        model_name,
        model_provider="anthropic",
        api_key=Settings.ANTHROPIC_API_KEY,
        base_url=Settings.ANTHROPIC_BASE_API_URL,
        temperature=temperature,
        max_tokens=32768,
    )


def openai_model(
    model_name: str = Settings.OPENAI_MODEL_GPT5,
    temperature: float = Settings.MODEL_TEMPERATURE,
) -> BaseChatModel:
    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        api_key=Settings.GPSAPI_KEY,
        base_url=Settings.GPSAPI_BASE_API_URL + "v1",
        max_tokens=32768,
    )
