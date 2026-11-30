import os
import time
from typing import Any, List, Optional
from llama_index.core.llms import CustomLLM, CompletionResponse, CompletionResponseGen, LLMMetadata
from llama_index.core.llms.callbacks import llm_completion_callback
from google import genai
from .config import GEMINI_API_KEY, LLM_MODEL

FALLBACK_MODELS = ("gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3.1-flash-lite")


def _is_transient_error(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(
        token in msg
        for token in (
            "503",
            "429",
            "500",
            "unavailable",
            "resource_exhausted",
            "overloaded",
            "rate limit",
            "deadline",
            "timed out",
            "timeout",
            "connection",
        )
    )


def _is_model_not_found(exc: Exception) -> bool:
    msg = str(exc).lower()
    return "not_found" in msg or "404" in msg or "is not found" in msg


class GeminiGenAILLM(CustomLLM):
    """
    LLM tích hợp cho LlamaIndex sử dụng Google GenAI SDK chính thức (v1/v1beta).
    Hỗ trợ retry với exponential backoff và fallback model khi gặp lỗi 503/429/404.
    """
    model_name: str = "gemini-3.1-flash-lite"
    api_key: str = ""
    temperature: float = 0.1
    max_tokens: int = 4096

    def __init__(self, model_name: str = None, api_key: str = None, **kwargs):
        super().__init__(**kwargs)
        self.model_name = (
            model_name
            or os.getenv("LLM_MODEL")
            or os.getenv("LIGHTRAG_LLM_MODEL")
            or LLM_MODEL
            or "gemini-3.1-flash-lite"
        )
        self.api_key = api_key or GEMINI_API_KEY

    @property
    def metadata(self) -> LLMMetadata:
        return LLMMetadata(
            context_window=1000000,
            num_output=self.max_tokens,
            model_name=self.model_name,
            is_chat_model=True
        )

    def _candidate_models(self) -> List[str]:
        return list(dict.fromkeys([self.model_name, *FALLBACK_MODELS]))

    def _generate_with_retry(self, client: genai.Client, contents: str, max_attempts: int = 4) -> str:
        last_exc: Optional[Exception] = None
        for model in self._candidate_models():
            for attempt in range(max_attempts):
                try:
                    response = client.models.generate_content(
                        model=model,
                        contents=contents,
                    )
                    return response.text or ""
                except Exception as exc:
                    last_exc = exc
                    if _is_model_not_found(exc):
                        break
                    if _is_transient_error(exc) and attempt < max_attempts - 1:
                        time.sleep(min(2.0 * (2 ** attempt), 20.0))
                        continue
                    if _is_transient_error(exc):
                        break
                    raise
        if last_exc is not None:
            raise last_exc
        raise RuntimeError("No candidate Gemini model succeeded")

    @llm_completion_callback()
    def complete(self, prompt: str, **kwargs: Any) -> CompletionResponse:
        client = genai.Client(api_key=self.api_key)
        text = self._generate_with_retry(client, prompt)
        return CompletionResponse(text=text)

    @llm_completion_callback()
    def stream_complete(self, prompt: str, **kwargs: Any) -> CompletionResponseGen:
        client = genai.Client(api_key=self.api_key)
        response_stream = client.models.generate_content_stream(
            model=self.model_name,
            contents=prompt,
        )
        current_text = ""
        for chunk in response_stream:
            delta = chunk.text or ""
            current_text += delta
            yield CompletionResponse(text=current_text, delta=delta)
