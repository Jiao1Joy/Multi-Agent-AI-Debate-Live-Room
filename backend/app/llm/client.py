from langchain_openai import ChatOpenAI
from app.config import settings


class LLMClient:
    """LLM 统一接口，默认 DeepSeek，可替换为 Claude/GPT"""

    def __init__(self, model: str | None = None, temperature: float = 0.7):
        self.model = model or settings.llm_model
        self.temperature = temperature
        self._llm = ChatOpenAI(
            model=self.model,
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
            temperature=self.temperature,
            streaming=True,
        )

    def get_llm(self, temperature: float | None = None):
        if temperature is not None and temperature != self.temperature:
            return ChatOpenAI(
                model=self.model,
                api_key=settings.llm_api_key,
                base_url=settings.llm_base_url,
                temperature=temperature,
                streaming=True,
            )
        return self._llm


llm_client = LLMClient()
