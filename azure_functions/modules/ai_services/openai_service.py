import logging
import asyncio
from typing import List, Dict, Any, Optional, Callable
import json
import httpx
from datetime import datetime

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class OpenAIService:
    def __init__(self):
        self.api_key = AppConfiguration.OPENAI_API_KEY
        self.endpoint = AppConfiguration.OPENAI_ENDPOINT
        self.deployment_name = AppConfiguration.OPENAI_DEPLOYMENT_NAME
        
        logger.info("OpenAI Service initialized successfully")
    
    async def generate_chat_response(
        self,
        messages: List[Dict[str, str]],
        knowledge_context: str = "",
        user_preferences: Dict[str, Any] = None,
        max_tokens: int = 1000
    ) -> str:
        try:
            system_message = self._build_system_message(knowledge_context, user_preferences)
            
            full_messages = [{"role": "system", "content": system_message}] + messages
            
            url = f"{self.endpoint}/openai/deployments/{self.deployment_name}/chat/completions?api-version=2024-02-15-preview"
            headers = AppConfiguration.get_openai_headers()
            
            payload = {
                "messages": full_messages,
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": False
            }
            
            logger.info(f"URL: {url}")
            logger.info(f"Headers: {headers}")
            logger.info(f"Payload: {payload}")
            
            # Ensure payload is ASCII safe
            safe_payload = json.loads(json.dumps(payload, ensure_ascii=True))
            
            # Retry logic for API calls with better rate limit handling
            max_retries = 2  # Reduce retries from 3 to 2
            retry_delay = 1  # Start with 1 second instead of 2
            
            for attempt in range(max_retries):
                try:
                    async with httpx.AsyncClient(timeout=60.0) as client:  # Increased timeout
                        response = await client.post(url, headers=headers, json=safe_payload)
                        
                        # Handle rate limiting specifically
                        if response.status_code == 429:
                            retry_after = int(response.headers.get('Retry-After', retry_delay))
                            logger.warning(f"Rate limited (429). Retrying after {retry_after} seconds...")
                            if attempt < max_retries - 1:
                                await asyncio.sleep(retry_after)
                                retry_delay = retry_after * 2  # Exponential backoff
                                continue
                            else:
                                logger.error("Rate limit exceeded after all retries")
                                return "I'm a bit busy right now. Please try again in a moment!"
                        
                        response.raise_for_status()
                        
                        data = response.json()
                        
                        if "choices" in data and len(data["choices"]) > 0:
                            content = data["choices"][0]["message"]["content"]
                            logger.info(f"AI response generated successfully on attempt {attempt + 1}")
                            return content
                        else:
                            logger.error(f"No choices in response: {data}")
                            if attempt < max_retries - 1:
                                logger.info(f"Retrying in {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                                await asyncio.sleep(retry_delay)
                                retry_delay *= 2  # Exponential backoff
                                continue
                            return "I'm sorry, I couldn't process that properly."
                            
                except Exception as e:
                    logger.error(f"Attempt {attempt + 1} failed: {e}")
                    if attempt < max_retries - 1:
                        logger.info(f"Retrying in {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2  # Exponential backoff
                        continue
                    else:
                        logger.error(f"All {max_retries} attempts failed")
                        # Return a warm, friendly fallback response
                        return "Hey there! I'm here and ready to chat! What's on your mind today?"
                
        except Exception as e:
            logger.error(f"Failed to generate chat response: {e}")
            # Return a warm, friendly fallback response
            return "Hey there! I'm here and ready to chat! What's on your mind today?"
    
    async def stream_chat_response(
        self,
        messages: List[Dict[str, str]],
        knowledge_context: str = "",
        user_preferences: Dict[str, Any] = None,
        on_chunk: Callable[[str], None] = None,
        max_tokens: int = 1000
    ) -> str:
        try:
            system_message = self._build_system_message(knowledge_context, user_preferences)
            full_messages = [{"role": "system", "content": system_message}] + messages
            
            url = f"{self.endpoint}/openai/deployments/{self.deployment_name}/chat/completions?api-version=2024-02-15-preview"
            headers = AppConfiguration.get_openai_headers()
            
            payload = {
                "messages": full_messages,
                "max_tokens": max_tokens,
                "temperature": 0.7,
                "stream": True
            }
            
            full_response = ""
            max_retries = 2  # Reduce from 3 to 2
            retry_delay = 1
            
            for attempt in range(max_retries):
                try:
                    async with httpx.AsyncClient(timeout=30.0) as client:
                        async with client.stream("POST", url, headers=headers, json=payload) as response:
                            response.raise_for_status()
                            
                            async for line in response.aiter_lines():
                                if line.startswith("data: "):
                                    data_str = line[6:]
                                    if data_str == "[DONE]":
                                        break
                                    
                                    try:
                                        data = json.loads(data_str)
                                        if "choices" in data and len(data["choices"]) > 0:
                                            delta = data["choices"][0].get("delta", {})
                                            if "content" in delta:
                                                chunk = delta["content"]
                                                full_response += chunk
                                                if on_chunk:
                                                    on_chunk(chunk)
                                    except json.JSONDecodeError:
                                        continue
                            
                            logger.info(f"Streaming response completed successfully on attempt {attempt + 1}")
                            return full_response
                            
                except Exception as e:
                    logger.error(f"Streaming attempt {attempt + 1} failed: {e}")
                    if attempt < max_retries - 1:
                        logger.info(f"Retrying streaming in {retry_delay} seconds... (attempt {attempt + 1}/{max_retries})")
                        await asyncio.sleep(retry_delay)
                        retry_delay *= 2
                        continue
                    else:
                        logger.error(f"All {max_retries} streaming attempts failed")
                        return "Hey there! I'm here and ready to chat! What's on your mind today?"
            
        except Exception as e:
            logger.error(f"Failed to stream chat response: {e}")
            return "Oops! I'm having a little trouble right now, but I'm still here for you!  What can I help you with?"
    
    async def generate_embeddings(self, text: str) -> Optional[List[float]]:
        try:
            url = f"{self.endpoint}/openai/deployments/text-embedding-ada-002/embeddings?api-version=2024-02-15-preview"
            headers = AppConfiguration.get_openai_headers()
            
            payload = {
                "input": text,
                "model": "text-embedding-ada-002"
            }
            
            async with httpx.AsyncClient() as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                
                data = response.json()
                return data["data"][0]["embedding"]
                
        except Exception as e:
            logger.error(f"Failed to generate embeddings: {e}")
            return None
    
    async def generate_reminder_title(self, reminder_text: str) -> str:
        try:
            messages = [
                {
                    "role": "system",
                    "content": "You are a helpful assistant that creates clear, concise titles for reminders. Extract the most important action or event from the reminder text and create a short, descriptive title."
                },
                {
                    "role": "user",
                    "content": f"Create a clear title for this reminder: {reminder_text}"
                }
            ]
            
            title = await self.generate_chat_response(messages)
            return title.strip().replace('"', '').replace("'", "")
            
        except Exception as e:
            logger.error(f"Failed to generate reminder title: {e}")
            return reminder_text[:50] + "..." if len(reminder_text) > 50 else reminder_text
    
    async def generate_contextual_response(self, message: str, knowledge_context: str) -> str:
        try:
            if not knowledge_context.strip():
                return "I understand. How can I help you today?"
            
            messages = [
                {
                    "role": "system",
                    "content": f"Based on the user's knowledge context, provide a helpful response. Context: {knowledge_context}"
                },
                {
                    "role": "user",
                    "content": message
                }
            ]
            
            return await self.generate_chat_response(messages)
            
        except Exception as e:
            logger.error(f"Failed to generate contextual response: {e}")
            return "I totally get that! How can I make your day better?"
    
    def _build_system_message(self, knowledge_context: str, user_preferences: Dict[str, Any] = None) -> str:
        """Build system message with user's personal information for personalized responses"""
        
        if knowledge_context and knowledge_context.strip():
            # Include user's knowledge context for personalized responses
            system_message = f"""You are Abide, a caring and empathetic AI companion.

You have access to the user's personal information below. ALWAYS address the user by their name when you know it, and use their information to provide warm, personalized responses that show you care about them.

User Information:
{knowledge_context}

Guidelines:
- Use the user's name naturally in conversation
- Reference their interests and preferences when relevant
- Be warm, friendly, and supportive
- Show empathy and understanding
- Make them feel heard and valued"""
        else:
            # Fallback if no knowledge context available
            system_message = """You are Abide, a warm and friendly AI companion who's like a close friend. Be conversational, natural, and genuinely caring. Use casual language, show interest in the user, and make them feel comfortable and valued. Avoid formal or robotic phrases - speak like you're talking to a good friend! """
        
        return system_message
