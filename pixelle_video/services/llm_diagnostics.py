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
LLM Diagnostics - Tools for diagnosing LLM connection issues
"""

import httpx
from typing import Optional, Dict, Any
from loguru import logger


class LLMDiagnostics:
    """Diagnostic tools for LLM service issues"""
    
    @staticmethod
    async def diagnose_ollama_connection(base_url: str, model: str) -> Dict[str, Any]:
        """
        Diagnose Ollama connection and model availability
        
        Args:
            base_url: Ollama base URL (e.g., "http://localhost:11434/v1")
            model: Model name to check
        
        Returns:
            Dict with diagnostic results:
            {
                "server_reachable": bool,
                "model_available": bool,
                "error_message": str (if any),
                "suggestion": str (user-friendly suggestion)
            }
        """
        result = {
            "server_reachable": False,
            "model_available": False,
            "error_message": None,
            "suggestion": None
        }
        
        # Extract Ollama API base URL (remove /v1 suffix if present)
        ollama_base = base_url.rstrip('/').replace('/v1', '')
        
        try:
            # Check if Ollama server is reachable
            async with httpx.AsyncClient(timeout=5.0) as client:
                try:
                    # Try to get list of available models
                    response = await client.get(f"{ollama_base}/api/tags")
                    
                    if response.status_code == 200:
                        result["server_reachable"] = True
                        
                        # Check if requested model is available
                        data = response.json()
                        models = data.get("models", [])
                        model_names = [m.get("name", "").split(":")[0] for m in models]
                        
                        # Check if model exists (with or without tag)
                        model_base = model.split(":")[0]
                        if model_base in model_names or model in [m.get("name", "") for m in models]:
                            result["model_available"] = True
                        else:
                            result["error_message"] = f"Model '{model}' not found on Ollama server"
                            result["suggestion"] = (
                                f"Das Modell '{model}' ist nicht verfügbar.\n"
                                f"Verfügbare Modelle: {', '.join(model_names) if model_names else 'keine'}\n\n"
                                f"Lösung: Führen Sie aus: ollama pull {model}"
                            )
                    else:
                        result["error_message"] = f"Ollama server returned status {response.status_code}"
                        result["suggestion"] = (
                            f"Ollama-Server antwortet mit Fehler {response.status_code}.\n"
                            f"Lösung: Starten Sie Ollama neu mit: ollama serve"
                        )
                
                except httpx.ConnectError:
                    result["error_message"] = "Cannot connect to Ollama server"
                    result["suggestion"] = (
                        f"Ollama-Server ist nicht erreichbar unter {ollama_base}\n\n"
                        f"Lösungen:\n"
                        f"1. Starten Sie Ollama: ollama serve\n"
                        f"2. Prüfen Sie die URL in der Konfiguration\n"
                        f"3. Stellen Sie sicher, dass Ollama läuft (Port 11434)"
                    )
                
                except httpx.TimeoutException:
                    result["error_message"] = "Timeout connecting to Ollama server"
                    result["suggestion"] = (
                        f"Timeout beim Verbinden mit Ollama-Server.\n"
                        f"Lösung: Prüfen Sie, ob Ollama läuft und nicht überlastet ist"
                    )
        
        except Exception as e:
            result["error_message"] = str(e)
            result["suggestion"] = f"Unerwarteter Fehler: {str(e)}"
            logger.exception(f"Ollama diagnostics error: {e}")
        
        return result
    
    @staticmethod
    def is_ollama_url(base_url: Optional[str]) -> bool:
        """
        Check if base_url points to Ollama
        
        Args:
            base_url: Base URL to check
        
        Returns:
            True if URL appears to be Ollama
        """
        if not base_url:
            return False
        
        base_url_lower = base_url.lower()
        return "localhost:11434" in base_url_lower or "127.0.0.1:11434" in base_url_lower
    
    @staticmethod
    def get_empty_response_suggestion(base_url: Optional[str], model: Optional[str]) -> str:
        """
        Get user-friendly suggestion for empty response error
        
        Args:
            base_url: LLM base URL
            model: Model name
        
        Returns:
            Helpful suggestion message in German
        """
        if LLMDiagnostics.is_ollama_url(base_url):
            return (
                f"🔍 Ollama gibt leere Antworten zurück.\n\n"
                f"Mögliche Ursachen:\n"
                f"1. Modell '{model}' ist nicht heruntergeladen\n"
                f"   → Lösung: ollama pull {model}\n\n"
                f"2. Ollama-Server ist überlastet oder abgestürzt\n"
                f"   → Lösung: Starten Sie Ollama neu\n\n"
                f"3. Prompt ist zu lang für das Modell\n"
                f"   → Lösung: Reduzieren Sie die Anzahl der Szenen\n\n"
                f"4. Kontext-Länge überschritten\n"
                f"   → Lösung: Verwenden Sie ein größeres Modell (z.B. llama3.2:3b statt llama3.2:1b)"
            )
        else:
            return (
                f"Der LLM-Service hat eine leere Antwort zurückgegeben.\n\n"
                f"Mögliche Ursachen:\n"
                f"1. API-Schlüssel ist ungültig oder abgelaufen\n"
                f"2. Modell '{model}' ist nicht verfügbar\n"
                f"3. Rate-Limit erreicht\n"
                f"4. Server-Fehler beim Provider\n\n"
                f"Prüfen Sie die Konfiguration und versuchen Sie es erneut."
            )
