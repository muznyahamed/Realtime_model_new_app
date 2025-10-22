import json
import logging
import asyncio
import re
from typing import Dict, Any, List
from datetime import datetime
import azure.functions as func
from azure.functions import HttpRequest, HttpResponse
from azure.cosmos import CosmosClient
import os

import sys
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'modules'))

logger = logging.getLogger(__name__)

# Initialize Cosmos DB client directly
COSMOS_ENDPOINT = os.environ.get("COSMOS_DB_ENDPOINT")
COSMOS_KEY = os.environ.get("COSMOS_DB_KEY")
DATABASE_NAME = "abide"
MEMORIES_CONTAINER = "memories"

cosmos_client = None
memories_container = None

try:
    if COSMOS_ENDPOINT and COSMOS_KEY:
        cosmos_client = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
        database = cosmos_client.get_database_client(DATABASE_NAME)
        memories_container = database.get_container_client(MEMORIES_CONTAINER)
        logger.info("Cosmos DB client initialized successfully for memories")
    else:
        logger.warning("Cosmos DB credentials not found in environment")
except Exception as e:
    logger.error(f"Failed to initialize Cosmos DB client: {e}")

# Import service manager
try:
    from modules.service_manager import service_manager
except ImportError as e:
    logger.error(f"Failed to import service_manager: {e}")
    service_manager = None

async def extract_and_save_memory(user_id: str, message: str, ai_response: str) -> Dict[str, Any]:
    """
    Extract and save memories from conversation with vector embeddings
    """
    try:
        if not memories_container:
            logger.error("Memories container not available")
            return {"success": False, "error": "Database not available"}
        
        # Extract memory content using AI
        memory_content = await extract_memory_content(message, ai_response)
        
        if memory_content:
            # Generate vector embedding for semantic search
            openai_service = service_manager.get_service("openai") if service_manager else None
            embedding = None
            
            if openai_service:
                embedding = await openai_service.generate_embeddings(memory_content)
                if embedding:
                    logger.info(f"Generated embedding for memory: {len(embedding)} dimensions")
                else:
                    logger.warning("Failed to generate embedding for memory")
            
            # Save to Cosmos DB with embedding
            memory_id = f"memory_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            memory_doc = {
                "id": memory_id,
                "user_id": user_id,
                "content": memory_content,
                "source_message": message,
                "embedding": embedding,  # Store vector embedding
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "status": "active",
                "source": "chat"
            }
            
            memories_container.upsert_item(memory_doc)
            logger.info(f"Memory saved with embedding: {memory_id}")
            
            return {
                "success": True,
                "memory_id": memory_id,
                "content": memory_content
            }
        else:
            return {"success": False, "error": "No memory content extracted"}
            
    except Exception as e:
        logger.error(f"Error extracting and saving memory: {e}")
        return {"success": False, "error": str(e)}

async def extract_memory_content(message: str, ai_response: str) -> str:
    """
    Extract memory content from message and AI response
    """
    try:
        # Get OpenAI service
        openai_service = service_manager.get_service("openai") if service_manager else None
        
        if not openai_service:
            logger.error("OpenAI service not available for memory extraction")
            return None
        
        # Use AI to extract memory content
        memory_prompt = f"""Extract memorable personal information from this conversation:

User message: "{message}"
AI response: "{ai_response}"

Extract any personal information, experiences, feelings, preferences, facts, or details that should be remembered about the user. This includes:
- Daily experiences and activities
- Feelings and emotions
- General statements about their day or life
- Personal preferences and opinions
- Any information that shows their personality or current state

Return only the extracted information, or "none" if absolutely nothing memorable was mentioned.

Extracted memory:"""
        
        messages = [{"role": "user", "content": memory_prompt}]
        response = await openai_service.generate_chat_response(messages, max_tokens=200)
        
        extracted = response.strip()
        if extracted.lower() in ["none", "nothing", "no memorable information"]:
            return None
        
        return extracted
        
    except Exception as e:
        logger.error(f"Error extracting memory content: {e}")
        return None

async def get_memories(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Get memories for a user
    """
    try:
        if not memories_container:
            logger.error("Memories container not available")
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        query = f"SELECT * FROM c WHERE c.user_id = '{user_id}' AND c.status = 'active' ORDER BY c.created_at DESC"
        items = list(memories_container.query_items(query, enable_cross_partition_query=True))
        
        logger.info(f"Retrieved {len(items)} memories for user {user_id}")
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "memories": items
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Failed to retrieve memories for user {user_id}: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to retrieve memories: {e}"}),
            status_code=500,
            mimetype="application/json"
        )

async def search_memories(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Search memories using vector-based semantic search
    """
    try:
        if not memories_container:
            logger.error("Memories container not available")
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        query = request_data.get("query", "")
        if not query:
            return HttpResponse(
                json.dumps({"error": "Query is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get OpenAI service for embedding generation
        openai_service = service_manager.get_service("openai") if service_manager else None
        if not openai_service:
            logger.error("OpenAI service not available for vector search")
            return HttpResponse(
                json.dumps({"error": "AI service not available for memory search"}),
                status_code=503,
                mimetype="application/json"
            )
        
        # Generate embedding for the query
        query_embedding = await openai_service.generate_embeddings(query)
        if not query_embedding:
            logger.error("Failed to generate query embedding")
            return HttpResponse(
                json.dumps({"error": "Failed to generate query embedding"}),
                status_code=500,
                mimetype="application/json"
            )
        
        # Search memories using vector similarity
        memories = await search_memories_vector(user_id, query_embedding, query)
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "query": query,
                "memories": memories,
                "search_type": "vector"
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Failed to search memories for user {user_id}: {e}")
        return HttpResponse(
            json.dumps({"error": f"Failed to search memories: {e}"}),
            status_code=500,
            mimetype="application/json"
        )

async def search_memories_vector(user_id: str, query_embedding: List[float], query_text: str) -> List[Dict[str, Any]]:
    """
    Search memories using vector similarity
    """
    try:
        # Get all memories for the user
        query = f"SELECT * FROM c WHERE c.user_id = '{user_id}' AND c.status = 'active' AND IS_DEFINED(c.embedding)"
        memories = list(memories_container.query_items(query, enable_cross_partition_query=True))
        
        if not memories:
            logger.info(f"No memories with embeddings found for user {user_id}")
            return []
        
        # Calculate cosine similarity for each memory
        results = []
        for memory in memories:
            if memory.get("embedding"):
                similarity = calculate_cosine_similarity(query_embedding, memory["embedding"])
                results.append({
                    "id": memory["id"],
                    "content": memory["content"],
                    "source_message": memory.get("source_message", ""),
                    "created_at": memory["created_at"],
                    "similarity": similarity
                })
        
        # Sort by similarity (highest first) and return top results
        results.sort(key=lambda x: x["similarity"], reverse=True)
        top_results = results[:10]  # Return top 10 most similar memories
        
        logger.info(f"Found {len(top_results)} similar memories for query: {query_text}")
        return top_results
        
    except Exception as e:
        logger.error(f"Error in vector memory search: {e}")
        return []


def calculate_cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """
    Calculate cosine similarity between two vectors
    """
    try:
        import math
        
        # Calculate dot product
        dot_product = sum(a * b for a, b in zip(vec1, vec2))
        
        # Calculate magnitudes
        magnitude1 = math.sqrt(sum(a * a for a in vec1))
        magnitude2 = math.sqrt(sum(a * a for a in vec2))
        
        # Avoid division by zero
        if magnitude1 == 0 or magnitude2 == 0:
            return 0.0
        
        # Calculate cosine similarity
        similarity = dot_product / (magnitude1 * magnitude2)
        return similarity
        
    except Exception as e:
        logger.error(f"Error calculating cosine similarity: {e}")
        return 0.0

async def delete_memory(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    """
    Delete a memory
    """
    try:
        if not memories_container:
            logger.error("Memories container not available")
            return HttpResponse(
                json.dumps({"error": "Database service not available"}),
                status_code=500,
                mimetype="application/json"
            )
        
        memory_id = request_data.get("memory_id")
        if not memory_id:
            return HttpResponse(
                json.dumps({"error": "memory_id is required for delete"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Mark memory as inactive instead of deleting
        existing_memory = memories_container.read_item(item=memory_id, partition_key=user_id)
        existing_memory["status"] = "inactive"
        existing_memory["updated_at"] = datetime.now().isoformat()
        
        memories_container.upsert_item(existing_memory)
        logger.info(f"Memory marked as inactive for user {user_id}: {memory_id}")
        
        return HttpResponse(
            json.dumps({
                "success": True,
                "message": "Memory deleted successfully (marked inactive)",
                "memory_id": memory_id
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Failed to delete memory {memory_id} for user {user_id}: {e}")
        return HttpResponse(
            json.dumps({"error": "Memory not found or delete failed"}),
            status_code=404,
            mimetype="application/json"
        )

async def process_memory_intent(user_id: str, message: str) -> HttpResponse:
    """
    Process memory intent - extract and save memory
    """
    try:
        # Get OpenAI service for AI response
        openai_service = service_manager.get_service("openai") if service_manager else None
        
        if not openai_service:
            return HttpResponse(
                json.dumps({
                    "success": False,
                    "error": "AI service not available"
                }),
                status_code=503,
                mimetype="application/json"
            )
        
        # Generate AI response
        ai_response = await generate_memory_response(message, openai_service)
        
        # Extract and save memory
        memory_result = await extract_and_save_memory(user_id, message, ai_response)
        
        if memory_result.get("success"):
            return HttpResponse(
                json.dumps({
                    "success": True,
                    "response": ai_response,
                    "memory_id": memory_result.get("memory_id"),
                    "memory_content": memory_result.get("content")
                }),
                status_code=200,
                mimetype="application/json"
            )
        else:
            return HttpResponse(
                json.dumps({
                    "success": False,
                    "response": ai_response,
                    "error": memory_result.get("error")
                }),
                status_code=200,
                mimetype="application/json"
            )
        
    except Exception as e:
        logger.error(f"Error processing memory intent: {e}")
        return HttpResponse(
            json.dumps({
                "success": False,
                "error": str(e)
            }),
            status_code=500,
            mimetype="application/json"
        )

async def generate_memory_response(message: str, openai_service) -> str:
    """
    Generate AI response for memory intent
    """
    try:
        memory_prompt = f"""You are Abide, a helpful AI assistant. The user is sharing personal information that should be remembered.

User message: "{message}"

Respond naturally and acknowledge that you'll remember this information. Be friendly and conversational.

Response:"""
        
        messages = [{"role": "user", "content": memory_prompt}]
        response = await openai_service.generate_chat_response(messages, max_tokens=200)
        return response.strip()
        
    except Exception as e:
        logger.error(f"Error generating memory response: {e}")
        return "I'll remember that information for you."

async def main(req: HttpRequest) -> HttpResponse:
    """
    Main entry point for the memory processing Azure Function
    """
    try:
        method = req.method
        logger.info(f"Memory processing function called with method: {req.method}")
        
        if method != "POST":
            return HttpResponse(
                json.dumps({"error": f"Method {method} not allowed. Only POST is supported."}),
                status_code=405,
                mimetype="application/json"
            )
        
        req_body = req.get_json()
        
        user_id = req_body.get("user_id")
        if not user_id:
            return HttpResponse(
                json.dumps({"error": "user_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        action = req_body.get("action")
        
        if action == "process_memory":
            message = req_body.get("message", "")
            return await process_memory_intent(user_id, message)
        elif action == "get_memories":
            return await get_memories(user_id, req_body)
        elif action == "search_memories":
            return await search_memories(user_id, req_body)
        elif action == "delete_memory":
            return await delete_memory(user_id, req_body)
        else:
            return HttpResponse(
                json.dumps({"error": f"Unknown action: {action}"}),
                status_code=400,
                mimetype="application/json"
            )
        
    except Exception as e:
        logger.error(f"Error in main function: {e}")
        return HttpResponse(
            json.dumps({"error": "Internal server error"}),
            status_code=500,
            mimetype="application/json"
        )
