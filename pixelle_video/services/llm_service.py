# Copyright (C) 2025 AIDC-AI
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#     http://www.apache.org/licenses/LICENSE-2.0
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""
LLM (Large Language Model) Service - Direct OpenAI SDK implementation

Supports structured output via response_type parameter (Pydantic model).
"""

import json
import re
import asyncio
from typing import Any, Optional, Type, TypeVar, Union

from openai import AsyncOpenAI
from pydantic import BaseModel
from loguru import logger

from pixelle_video.services.llm_diagnostics import LLMDiagnostics


T = TypeVar("T", bound=BaseModel)


class LLMService:
    """
    LLM (Large Language Model) service
    
    Direct implementation using OpenAI SDK. No capability layer needed.
    
    Supports all OpenAI SDK compatible providers:
    - OpenAI (gpt-4o, gpt-4o-mini, gpt-3.5-turbo)
    - Alibaba Qwen (qwen-max, qwen-plus, qwen-turbo)
    - Anthropic Claude (claude-sonnet-4-5, claude-opus-4, claude-haiku-4)
    - DeepSeek (deepseek-chat)
    - Moonshot Kimi (moonshot-v1-8k, moonshot-v1-32k, moonshot-v1-128k)
    - Ollama (llama3.2, qwen2.5, mistral, codellama) - FREE & LOCAL!
    - Any custom provider with OpenAI-compatible API
    
    Usage:
        # Direct call
        answer = await pixelle_video.llm("Explain atomic habits")
        
        # With parameters
        answer = await pixelle_video.llm(
            prompt="Explain atomic habits in 3 sentences",
            temperature=0.7,
            max_tokens=2000
        )
    """
    
    def __init__(self, config: dict):
        """
        Initialize LLM service
        
        Args:
            config: Full application config dict (kept for backward compatibility)
        """
        # Note: We no longer cache config here to support hot reload
        # Config is read dynamically from config_manager in _get_config_value()
        self._client: Optional[AsyncOpenAI] = None
    
    def _get_config_value(self, key: str, default=None):
        """
        Get config value dynamically from config_manager (supports hot reload)
        
        Args:
            key: Config key name
            default: Default value if not found
        
        Returns:
            Config value
        """
        from pixelle_video.config import config_manager
        return getattr(config_manager.config.llm, key, default)
    
    def _create_client(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> AsyncOpenAI:
        """
        Create OpenAI client
        
        Args:
            api_key: API key (optional, uses config if not provided)
            base_url: Base URL (optional, uses config if not provided)
        
        Returns:
            AsyncOpenAI client instance
        """
        # Get API key (priority: parameter > config)
        final_api_key = (
            api_key
            or self._get_config_value("api_key")
            or "dummy-key"  # Ollama doesn't need real key
        )
        
        # Get base URL (priority: parameter > config)
        final_base_url = (
            base_url
            or self._get_config_value("base_url")
        )
        
        # Create client
        client_kwargs = {"api_key": final_api_key}
        if final_base_url:
            client_kwargs["base_url"] = final_base_url
        
        return AsyncOpenAI(**client_kwargs)
    
    async def __call__(
        self,
        prompt: str,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 2000,
        response_type: Optional[Type[T]] = None,
        **kwargs
    ) -> Union[str, T]:
        """
        Generate text using LLM
        
        Args:
            prompt: The prompt to generate from
            api_key: API key (optional, uses config if not provided)
            base_url: Base URL (optional, uses config if not provided)
            model: Model name (optional, uses config if not provided)
            temperature: Sampling temperature (0.0-2.0). Lower is more deterministic.
            max_tokens: Maximum tokens to generate
            response_type: Optional Pydantic model class for structured output.
                          If provided, returns parsed model instance instead of string.
            **kwargs: Additional provider-specific parameters
        
        Returns:
            Generated text (str) or parsed Pydantic model instance (if response_type provided)
        
        Examples:
            # Basic text generation
            answer = await pixelle_video.llm("Explain atomic habits")
            
            # Structured output with Pydantic model
            class MovieReview(BaseModel):
                title: str
                rating: int
                summary: str
            
            review = await pixelle_video.llm(
                prompt="Review the movie Inception",
                response_type=MovieReview
            )
            print(review.title)  # Structured access
        """
        # Create client (new instance each time to support parameter overrides)
        client = self._create_client(api_key=api_key, base_url=base_url)
        
        # Get model (priority: parameter > config)
        final_model = (
            model
            or self._get_config_value("model")
            or "gpt-3.5-turbo"  # Default fallback
        )
        
        logger.debug(f"LLM call: model={final_model}, base_url={client.base_url}, response_type={response_type}")
        
        try:
            if response_type is not None:
                # Structured output mode - try beta.chat.completions.parse first
                return await self._call_with_structured_output(
                    client=client,
                    model=final_model,
                    prompt=prompt,
                    response_type=response_type,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )
            else:
                # Standard text output mode
                response = await client.chat.completions.create(
                    model=final_model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )
                
                result = response.choices[0].message.content or ""
                
                # Validate response is not empty
                if not result or not result.strip():
                    await self._handle_empty_response(
                        client=client,
                        model=final_model,
                        prompt=prompt,
                        response=response
                    )
                
                logger.debug(f"LLM response length: {len(result)} chars")
                
                return result
        
        except Exception as e:
            logger.error(f"LLM call error (model={final_model}, base_url={client.base_url}): {e}")
            raise
    
    async def _call_with_structured_output(
        self,
        client: AsyncOpenAI,
        model: str,
        prompt: str,
        response_type: Type[T],
        temperature: float,
        max_tokens: int,
        **kwargs
    ) -> T:
        """
        Call LLM with structured output support
        
        Uses JSON schema instruction appended to prompt for maximum compatibility
        across all OpenAI-compatible providers (Qwen, DeepSeek, etc.).
        
        Args:
            client: OpenAI client
            model: Model name
            prompt: The prompt
            response_type: Pydantic model class
            temperature: Sampling temperature
            max_tokens: Max tokens
            **kwargs: Additional parameters
        
        Returns:
            Parsed Pydantic model instance
        """
        # Build JSON schema instruction and append to prompt
        json_schema_instruction = self._get_json_schema_instruction(response_type)
        enhanced_prompt = f"{prompt}\n\n{json_schema_instruction}"
        
        last_exception = None
        
        for attempt in range(1, 4):
            try:
                # Call LLM with enhanced prompt
                response = await client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": enhanced_prompt}],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )
                content = response.choices[0].message.content or ""

                logger.debug(f"Structured output response length: {len(content)} chars (Attempt {attempt}/3)")

                if not content.strip():
                    error_msg = (
                        "Received empty JSON response from LLM. "
                        "If you are using a local model like Ollama, this often happens "
                        "due to context length limits being exceeded, Out of Memory (OOM) errors, "
                        "or the model failing to understand the JSON instruction."
                    )
                    logger.error(f"Attempt {attempt}/3: {error_msg}")
                    raise RuntimeError(error_msg)

                # Parse JSON from response content
                return self._parse_response_as_model(content, response_type)

            except (ValueError, RuntimeError) as e:
                last_exception = e
                logger.warning(f"Attempt {attempt}/3 failed with error: {e}")
                if attempt == 3:
                    raise last_exception
        
        if last_exception:
            raise last_exception
        raise RuntimeError("Failed to get structured output from LLM")
    
    def _get_json_schema_instruction(self, response_type: Type[T]) -> str:
        """
        Generate JSON schema instruction for LLM fallback mode
        
        Args:
            response_type: Pydantic model class
        
        Returns:
            Formatted instruction string with JSON schema
        """
        try:
            # Get JSON schema from Pydantic model
            schema = response_type.model_json_schema()
            schema_str = json.dumps(schema, indent=2, ensure_ascii=False)
            
            return f"""## IMPORTANT: JSON Output Format Required
You MUST respond with ONLY a valid JSON object (no markdown, no extra text).
The JSON must strictly follow this schema:

```json
{schema_str}
```

Output ONLY the JSON object, nothing else."""
        except Exception as e:
            logger.warning(f"Failed to generate JSON schema: {e}")
            return """## IMPORTANT: JSON Output Format Required
You MUST respond with ONLY a valid JSON object (no markdown, no extra text)."""
    
    def _parse_response_as_model(self, content: str, response_type: Type[T]) -> T:
        """
        Parse LLM response content as Pydantic model
        
        Args:
            content: Raw LLM response text
            response_type: Target Pydantic model class
        
        Returns:
            Parsed model instance
        """
        # Try direct JSON parsing first
        try:
            data = json.loads(content)
            return response_type.model_validate(data)
        except json.JSONDecodeError:
            pass
        
        # Try extracting from markdown code block
        json_pattern = r'```(?:json)?\s*([\s\S]+?)\s*```'
        match = re.search(json_pattern, content, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                return response_type.model_validate(data)
            except json.JSONDecodeError:
                pass
        
        # Try to find any JSON object in the text
        brace_start = content.find('{')
        brace_end = content.rfind('}')
        if brace_start != -1 and brace_end > brace_start:
            try:
                json_str = content[brace_start:brace_end + 1]
                data = json.loads(json_str)
                return response_type.model_validate(data)
            except json.JSONDecodeError:
                pass
        
        raise ValueError(f"Failed to parse LLM response as {response_type.__name__} (Length: {len(content)}): {content[:200]}...")
    
    @property
    def active(self) -> str:
        """
        Get active model name
        
        Returns:
            Active model name
        
        Example:
            print(f"Using model: {pixelle_video.llm.active}")
        """
        return self._get_config_value("model", "gpt-3.5-turbo")
    
    async def _handle_empty_response(
        self,
        client: AsyncOpenAI,
        model: str,
        prompt: str,
        response: Any
    ):
        """
        Handle empty response from LLM with diagnostics and helpful error message
        
        Args:
            client: OpenAI client
            model: Model name
            prompt: The prompt that was sent
            response: The response object from the API
        
        Raises:
            ValueError: With detailed diagnostic information
        """
        base_url = str(client.base_url) if client.base_url else None
        
        # Log detailed information for debugging
        logger.warning(f"Empty response from LLM (model={model}, base_url={base_url})")
        logger.debug(f"Prompt length: {len(prompt)} chars")
        logger.debug(f"Response object: {response}")
        
        # Run diagnostics if this is Ollama
        error_message = "LLM returned empty response"
        suggestion = None
        
        if LLMDiagnostics.is_ollama_url(base_url):
            logger.info("Running Ollama diagnostics...")
            try:
                diagnostics = await LLMDiagnostics.diagnose_ollama_connection(base_url, model)
                
                if not diagnostics["server_reachable"]:
                    error_message = diagnostics["error_message"]
                    suggestion = diagnostics["suggestion"]
                elif not diagnostics["model_available"]:
                    error_message = diagnostics["error_message"]
                    suggestion = diagnostics["suggestion"]
                else:
                    # Server and model are OK, but response is empty
                    suggestion = LLMDiagnostics.get_empty_response_suggestion(base_url, model)
            except Exception as diag_error:
                logger.warning(f"Diagnostics failed: {diag_error}")
                suggestion = LLMDiagnostics.get_empty_response_suggestion(base_url, model)
        else:
            suggestion = LLMDiagnostics.get_empty_response_suggestion(base_url, model)
        
        # Build comprehensive error message
        full_error = f"{error_message}\n\n{suggestion}" if suggestion else error_message
        
        raise ValueError(full_error)
    
    async def _call_with_retry(
        self,
        client: AsyncOpenAI,
        model: str,
        prompt: str,
        temperature: float,
        max_tokens: int,
        max_retries: int = 3,
        **kwargs
    ) -> str:
        """
        Call LLM with retry logic for transient failures
        
        Args:
            client: OpenAI client
            model: Model name
            prompt: The prompt
            temperature: Sampling temperature
            max_tokens: Max tokens
            max_retries: Maximum number of retry attempts
            **kwargs: Additional parameters
        
        Returns:
            LLM response text
        
        Raises:
            Exception: If all retries fail
        """
        last_exception = None
        
        for attempt in range(1, max_retries + 1):
            try:
                response = await client.chat.completions.create(
                    model=model,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs
                )
                
                result = response.choices[0].message.content or ""
                
                # Validate response is not empty
                if not result or not result.strip():
                    if attempt < max_retries:
                        logger.warning(f"Empty response on attempt {attempt}/{max_retries}, retrying...")
                        await asyncio.sleep(2 ** attempt)  # Exponential backoff: 2s, 4s, 8s
                        continue
                    else:
                        # Last attempt, run diagnostics
                        await self._handle_empty_response(client, model, prompt, response)
                
                logger.debug(f"LLM response length: {len(result)} chars (attempt {attempt})")
                return result
            
            except Exception as e:
                last_exception = e
                if attempt < max_retries:
                    logger.warning(f"LLM call failed on attempt {attempt}/{max_retries}: {e}")
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                else:
                    logger.error(f"LLM call failed after {max_retries} attempts")
                    raise
        
        # Should not reach here, but just in case
        if last_exception:
            raise last_exception
        raise ValueError("LLM call failed with unknown error")
    
    def __repr__(self) -> str:
        """String representation"""
        model = self.active
        base_url = self._get_config_value("base_url", "default")
        return f"<LLMService model={model!r} base_url={base_url!r}>"

