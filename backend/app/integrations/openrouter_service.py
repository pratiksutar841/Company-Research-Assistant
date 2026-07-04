import json
import httpx
from typing import AsyncGenerator, List, Dict, Optional
from ..config import settings
from ..logging.logger import logger

class OpenRouterService:
    def __init__(self):
        self.api_key = settings.openrouter_api_key
        self.base_url = "https://openrouter.ai/api/v1/chat/completions"
        self.default_model = "meta-llama/llama-3.1-70b-instruct"
        
        # A curated list of popular models for easy selection
        self.popular_models = [
            {"id": "meta-llama/llama-3.1-70b-instruct", "name": "Llama 3.1 70B (Recommended)"},
            {"id": "meta-llama/llama-3.1-8b-instruct", "name": "Llama 3.1 8B (Fast)"},
            {"id": "google/gemini-2.5-flash", "name": "Gemini 2.5 Flash"},
            {"id": "google/gemini-2.5-pro", "name": "Gemini 2.5 Pro"},
            {"id": "openai/gpt-4o-mini", "name": "GPT-4o Mini"},
            {"id": "openai/gpt-4o", "name": "GPT-4o"},
            {"id": "anthropic/claude-3.5-sonnet", "name": "Claude 3.5 Sonnet"}
        ]

    async def get_available_models(self) -> List[Dict[str, str]]:
        """Return the curated list of popular models."""
        return self.popular_models

    async def stream_completion(
        self, 
        messages: List[Dict[str, str]], 
        model: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """Stream chat completions from OpenRouter."""
        if not self.api_key:
            logger.warning("OpenRouter API key is missing. Streaming will return mock response.")
            yield "### API Key Configuration Missing\n\nPlease add your `OPENROUTER_API_KEY` to the environment variables or backend settings to enable live AI research."
            return

        model_name = model or self.default_model
        logger.info(f"Initiating OpenRouter stream using model: {model_name}")

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "http://localhost:3000",
            "X-Title": "AI Company Research Assistant"
        }
        
        payload = {
            "model": model_name,
            "messages": messages,
            "stream": True,
            "temperature": 0.2  # Lower temperature for objective, fact-based reports
        }

        # Attempt to stream with retry/fallback logic
        async with httpx.AsyncClient() as client:
            try:
                async with client.stream("POST", self.base_url, headers=headers, json=payload, timeout=60.0) as response:
                    if response.status_code != 200:
                        error_body = await response.aread()
                        error_msg = error_body.decode()
                        logger.error(f"OpenRouter API error (HTTP {response.status_code}): {error_msg}")
                        yield f"\n\n**OpenRouter Error (HTTP {response.status_code}):** {error_msg}"
                        return
                    
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                break
                            try:
                                data_json = json.loads(data_str)
                                choices = data_json.get("choices", [])
                                if choices:
                                    delta = choices[0].get("delta", {})
                                    content = delta.get("content", "")
                                    if content:
                                        yield content
                            except Exception:
                                # Gracefully skip partial/corrupted chunk rows
                                pass
            except Exception as e:
                logger.error(f"Connection error to OpenRouter: {str(e)}")
                yield f"\n\n**Connection error to OpenRouter:** {str(e)}"
