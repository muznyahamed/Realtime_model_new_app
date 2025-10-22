import json
import logging
import asyncio
import re
from typing import Dict, Any
from datetime import datetime
import azure.functions as func
from azure.functions import HttpRequest, HttpResponse

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'modules'))

logger = logging.getLogger(__name__)

# Import only the service manager to avoid import issues
try:
    from modules.service_manager import service_manager
except ImportError as e:
    logger.error(f"Failed to import service_manager: {e}")
    service_manager = None

def clean_ai_response(raw_response: str) -> str:
    """
    Clean AI response to remove system prompts, internal messages, and technical details.
    Returns only user-facing content.
    """
    if not raw_response:
        return "I'm sorry, I couldn't process that properly."
    
    # Remove common system prompt patterns
    system_patterns = [
        r'^.*?(?=User:|Assistant:|Response:)',  # Remove everything before User/Assistant/Response
        r'System:.*?(?=User:|Assistant:|Response:)',  # Remove System: sections
        r'Here\'s.*?(?=User:|Assistant:|Response:)',  # Remove "Here's..." explanations
        r'Based on.*?(?=User:|Assistant:|Response:)',  # Remove "Based on..." explanations
        r'I\'ll.*?(?=User:|Assistant:|Response:)',  # Remove "I'll..." explanations
        r'Let me.*?(?=User:|Assistant:|Response:)',  # Remove "Let me..." explanations
        r'JSON Response:.*',  # Remove JSON Response: markers
        r'```json.*?```',  # Remove JSON code blocks
        r'```.*?```',  # Remove any code blocks
        r'\{.*?\}',  # Remove JSON objects
        r'\[.*?\]',  # Remove JSON arrays
        r'Intent:.*',  # Remove Intent: markers
        r'Response:.*',  # Remove Response: markers
        r'Assistant:.*',  # Remove Assistant: markers
        r'User:.*',  # Remove User: markers
    ]
    
    cleaned = raw_response
    for pattern in system_patterns:
        cleaned = re.sub(pattern, '', cleaned, flags=re.IGNORECASE | re.DOTALL)
    
    # Clean up whitespace and common artifacts
    cleaned = re.sub(r'\s+', ' ', cleaned)  # Normalize whitespace
    cleaned = cleaned.strip()
    
    # If the cleaned response is too short or contains technical terms, provide fallback
    if len(cleaned) < 10 or any(term in cleaned.lower() for term in ['json', 'parse', 'error', 'system', 'prompt']):
        return "I'm sorry, I couldn't process that properly. Please try rephrasing your request."
    
    return cleaned

# Initialize services with error handling - never fail
try:
    if service_manager:
        # Initialize service manager
        service_manager.initialize_services()
        health_status = service_manager.get_health_status()
        logger.info(f"Knowledge processing function initialized. Health: {health_status.get('overall_health', 'unknown')}")
    else:
        logger.warning("Service manager not available - running in degraded mode")
except Exception as e:
    logger.warning(f"Service manager initialization had issues but continuing: {e}")
    # Continue with degraded functionality

async def main(req: HttpRequest) -> HttpResponse:
    try:
        method = req.method
        
        # Parse JSON with error handling
        try:
            if req.get_body():
                req_body = req.get_json()
            else:
                req_body = {}
        except Exception as e:
            logger.error(f"Invalid JSON in request: {e}")
            return HttpResponse(
                json.dumps({"error": "Invalid JSON format"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Ensure req_body is a dictionary
        if not isinstance(req_body, dict):
            logger.error(f"Request body is not a dictionary: {type(req_body)}")
            return HttpResponse(
                json.dumps({"error": "Request body must be a JSON object"}),
                status_code=400,
                mimetype="application/json"
            )
        
        user_id = req_body.get("user_id")
        if not user_id:
            return HttpResponse(
                json.dumps({"error": "user_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        if method == "POST":
            action = req_body.get("action")
            
            if action == "process_knowledge":
                message = req_body.get("message", "")
                return await process_knowledge_intent(user_id, message)
            elif action == "update_knowledge":
                return await update_knowledge(user_id, req_body)
            elif action == "search_knowledge":
                return await search_knowledge(user_id, req_body)
            elif action == "get_knowledge":
                return await get_knowledge(user_id, req_body)
            elif action == "delete_knowledge":
                return await delete_knowledge(user_id, req_body)
            else:
                return HttpResponse(
                    json.dumps({"error": f"Unknown action: {action}"}),
                    status_code=400,
                    mimetype="application/json"
                )
        
        return HttpResponse(
            json.dumps({"error": f"Method {method} not supported"}),
            status_code=405,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error in knowledge processing function: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Knowledge processing error: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def process_knowledge_intent(user_id: str, message: str) -> HttpResponse:
    """
    Process knowledge intent - extract and save knowledge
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
        ai_response = await generate_knowledge_response(message, openai_service)
        
        # Extract and save knowledge
        knowledge_result = await extract_and_save_knowledge(user_id, message, ai_response)
        
        if knowledge_result.get("success"):
            return HttpResponse(
                json.dumps({
                    "success": True,
                    "response": ai_response,
                    "knowledge_id": knowledge_result.get("knowledge_id"),
                    "knowledge_content": knowledge_result.get("content")
                }),
                status_code=200,
                mimetype="application/json"
            )
        else:
            return HttpResponse(
                json.dumps({
                    "success": False,
                    "response": ai_response,
                    "error": knowledge_result.get("error")
                }),
                status_code=200,
                mimetype="application/json"
            )
        
    except Exception as e:
        logger.error(f"Error processing knowledge intent: {e}")
        return HttpResponse(
            json.dumps({
                "success": False,
                "error": str(e)
            }),
            status_code=500,
            mimetype="application/json"
        )

async def extract_and_save_knowledge(user_id: str, message: str, ai_response: str) -> Dict[str, Any]:
    """
    Extract and save knowledge from conversation
    """
    try:
        # Get cosmos service
        cosmos_service = service_manager.get_service("cosmos") if service_manager else None
        
        if not cosmos_service:
            logger.error("Cosmos service not available")
            return {"success": False, "error": "Database not available"}
        
        # Extract knowledge content using AI
        knowledge_content = await extract_knowledge_content(message, ai_response)
        
        if knowledge_content:
            # Save to Cosmos DB using the existing knowledge system
            knowledge_id = f"knowledge_{user_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            
            knowledge_doc = {
                "id": knowledge_id,
                "user_id": user_id,
                "content": knowledge_content,
                "source_message": message,
                "created_at": datetime.now().isoformat(),
                "updated_at": datetime.now().isoformat(),
                "status": "active",
                "source": "chat",
                "category": "general"  # Default category
            }
            
            # Use the existing cosmos service to save
            await cosmos_service.save_document("knowledge", knowledge_doc, user_id)
            logger.info(f"Knowledge saved: {knowledge_id}")
            
            return {
                "success": True,
                "knowledge_id": knowledge_id,
                "content": knowledge_content
            }
        else:
            return {"success": False, "error": "No knowledge content extracted"}
            
    except Exception as e:
        logger.error(f"Error extracting and saving knowledge: {e}")
        return {"success": False, "error": str(e)}

async def extract_knowledge_content(message: str, ai_response: str) -> str:
    """
    Extract knowledge content from message and AI response
    """
    try:
        # Get OpenAI service
        openai_service = service_manager.get_service("openai") if service_manager else None
        
        if not openai_service:
            # Fallback: simple extraction
            return extract_simple_knowledge(message)
        
        # Use AI to extract knowledge content
        knowledge_prompt = f"""Extract important factual information, notes, or knowledge from this conversation:

User message: "{message}"
AI response: "{ai_response}"

Extract any important information, facts, notes, or knowledge that should be saved for future reference.
Return only the extracted information, or "none" if nothing important was mentioned.

Extracted knowledge:"""
        
        messages = [{"role": "user", "content": knowledge_prompt}]
        response = await openai_service.generate_chat_response(messages, max_tokens=300)
        
        extracted = response.strip()
        if extracted.lower() in ["none", "nothing", "no important information"]:
            return None
        
        return extracted
        
    except Exception as e:
        logger.error(f"Error extracting knowledge content: {e}")
        return extract_simple_knowledge(message)

def extract_simple_knowledge(message: str) -> str:
    """
    Simple fallback knowledge extraction
    """
    # Look for common knowledge patterns
    knowledge_patterns = [
        r"note that (.+)",
        r"remember that (.+)",
        r"important: (.+)",
        r"fact: (.+)",
        r"information: (.+)",
        r"save this: (.+)",
    ]
    
    message_lower = message.lower()
    for pattern in knowledge_patterns:
        match = re.search(pattern, message_lower)
        if match:
            return match.group(1)
    
    return None

async def generate_knowledge_response(message: str, openai_service) -> str:
    """
    Generate AI response for knowledge intent
    """
    try:
        knowledge_prompt = f"""You are Abide, a helpful AI assistant. The user is sharing important information that should be saved.

User message: "{message}"

Respond naturally and acknowledge that you'll save this information. Be friendly and conversational.

Response:"""
        
        messages = [{"role": "user", "content": knowledge_prompt}]
        response = await openai_service.generate_chat_response(messages, max_tokens=200)
        return response.strip()
        
    except Exception as e:
        logger.error(f"Error generating knowledge response: {e}")
        return "I'll save that information for you."

async def update_knowledge(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        knowledge_data = request_data.get("knowledge_data")
        knowledge_type = request_data.get("type", "general")
        
        if not knowledge_data:
            return HttpResponse(
                json.dumps({"error": "knowledge_data is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get required services
        cosmos_service = service_manager.get_service("cosmos")
        search_service = service_manager.get_service("search")
        openai_service = service_manager.get_service("openai")
        
        # Process knowledge with AI if available
        processed_knowledge = knowledge_data
        if openai_service:
            try:
                # Use AI to enhance and structure the knowledge
                ai_response = await openai_service.generate_chat_response([
                    {
                        "role": "system",
                        "content": "Process and enhance the following knowledge data. Extract key information, create summaries, and identify important topics. Return structured JSON with fields: summary, key_topics, importance_score (1-10), and enhanced_content."
                    },
                    {
                        "role": "user",
                        "content": str(knowledge_data)
                    }
                ])
                
                # Parse AI response and clean it to remove system prompts
                try:
                    # Try to parse as JSON first
                    parsed_ai_response = json.loads(ai_response)
                    processed_knowledge = {
                        "original": knowledge_data,
                        "summary": parsed_ai_response.get("summary", f"Knowledge processed: {str(knowledge_data)[:100]}..."),
                        "key_topics": parsed_ai_response.get("key_topics", ["general"]),
                        "importance_score": parsed_ai_response.get("importance_score", 5),
                        "enhanced_content": parsed_ai_response.get("enhanced_content", knowledge_data)
                    }
                except json.JSONDecodeError:
                    # If not JSON, clean the response and use it as summary
                    cleaned_response = clean_ai_response(ai_response)
                    processed_knowledge = {
                        "original": knowledge_data,
                        "summary": cleaned_response if cleaned_response else f"Knowledge processed: {str(knowledge_data)[:100]}...",
                        "key_topics": ["general"],
                        "importance_score": 5,
                        "enhanced_content": knowledge_data
                    }
            except Exception as e:
                logger.warning(f"Failed to process knowledge with AI: {e}")
                processed_knowledge = {
                    "original": knowledge_data,
                    "summary": f"Knowledge: {str(knowledge_data)[:100]}...",
                    "key_topics": ["general"],
                    "importance_score": 5,
                    "enhanced_content": knowledge_data
                }
        
        # Store in database
        knowledge_item = {
            "id": f"{user_id}_{datetime.now().timestamp()}",
            "user_id": user_id,
            "type": knowledge_type,
            "data": processed_knowledge,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat()
        }
        
        if cosmos_service:
            try:
                await cosmos_service.save_knowledge_file(user_id, knowledge_item)
            except Exception as e:
                logger.warning(f"Failed to save knowledge to Cosmos: {e}")
        
        # Index in search service (optional)
        if search_service and hasattr(search_service, 'index_knowledge'):
            try:
                await search_service.index_knowledge(user_id, knowledge_item)
            except Exception as e:
                logger.warning(f"Failed to index knowledge in search: {e}")
        else:
            logger.info("Search service doesn't support knowledge indexing - skipping")
        
        return HttpResponse(
            json.dumps({
                "message": "Knowledge updated successfully",
                "knowledge_id": knowledge_item["id"],
                "type": knowledge_type,
                "summary": processed_knowledge.get("summary", ""),
                "key_topics": processed_knowledge.get("key_topics", []),
                "importance_score": processed_knowledge.get("importance_score", 5),
                "timestamp": knowledge_item["created_at"],
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error updating knowledge: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to update knowledge: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def search_knowledge(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        query = request_data.get("query")
        knowledge_type = request_data.get("type", "all")
        limit = request_data.get("limit", 10)
        
        if not query:
            return HttpResponse(
                json.dumps({"error": "query is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Search in database and search service
        cosmos_service = service_manager.get_service("cosmos")
        search_service = service_manager.get_service("search")
        
        results = []
        
        # Search in Cosmos DB
        if cosmos_service:
            try:
                cosmos_results = await cosmos_service.search_knowledge(user_id, query, knowledge_type, limit)
                results.extend(cosmos_results)
            except Exception as e:
                logger.warning(f"Failed to search knowledge in Cosmos: {e}")
        
        # Search in search service (optional)
        if search_service and hasattr(search_service, 'search_knowledge'):
            try:
                search_results = await search_service.search_knowledge(user_id, query, limit)
                results.extend(search_results)
            except Exception as e:
                logger.warning(f"Failed to search knowledge in search service: {e}")
        else:
            logger.info("Search service doesn't support knowledge search - using cosmos results only")
        
        # Remove duplicates and sort by relevance
        unique_results = []
        seen_ids = set()
        for result in results:
            if result.get("id") not in seen_ids:
                unique_results.append(result)
                seen_ids.add(result.get("id"))
        
        # Sort by importance score if available
        unique_results.sort(key=lambda x: x.get("importance_score", 0), reverse=True)
        
        return HttpResponse(
            json.dumps({
                "results": unique_results[:limit],
                "query": query,
                "type": knowledge_type,
                "count": len(unique_results),
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error searching knowledge: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to search knowledge: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def get_knowledge(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        knowledge_id = request_data.get("knowledge_id")
        knowledge_type = request_data.get("type", "all")
        limit = request_data.get("limit", 50)
        
        # Get knowledge from database
        cosmos_service = service_manager.get_service("cosmos")
        
        if cosmos_service:
            try:
                if knowledge_id:
                    # Get specific knowledge item
                    knowledge = await cosmos_service.get_knowledge_item(user_id, knowledge_id)
                    results = [knowledge] if knowledge else []
                else:
                    # Get all knowledge for user
                    results = await cosmos_service.get_user_knowledge(user_id, knowledge_type, limit)
            except Exception as e:
                logger.warning(f"Failed to get knowledge from Cosmos: {e}")
                results = []
        else:
            results = []
        
        return HttpResponse(
            json.dumps({
                "knowledge": results,
                "knowledge_id": knowledge_id,
                "type": knowledge_type,
                "count": len(results),
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error getting knowledge: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to get knowledge: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

async def delete_knowledge(user_id: str, request_data: Dict[str, Any]) -> HttpResponse:
    try:
        knowledge_id = request_data.get("knowledge_id")
        
        if not knowledge_id:
            return HttpResponse(
                json.dumps({"error": "knowledge_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Delete from database and search service
        cosmos_service = service_manager.get_service("cosmos")
        search_service = service_manager.get_service("search")
        
        success = False
        
        if cosmos_service:
            try:
                await cosmos_service.delete_knowledge_item(user_id, knowledge_id)
                success = True
            except Exception as e:
                logger.warning(f"Failed to delete knowledge from Cosmos: {e}")
        
        if search_service and hasattr(search_service, 'delete_user_knowledge'):
            try:
                await search_service.delete_user_knowledge(user_id)
            except Exception as e:
                logger.warning(f"Failed to delete knowledge from search service: {e}")
        else:
            logger.info("Search service doesn't support knowledge deletion - skipping")
        
        if not success:
            return HttpResponse(
                json.dumps({"error": "Failed to delete knowledge"}),
                status_code=500,
                mimetype="application/json"
            )
        
        return HttpResponse(
            json.dumps({
                "message": "Knowledge deleted successfully",
                "knowledge_id": knowledge_id,
                "user_id": user_id,
                "timestamp": datetime.now().isoformat(),
                "service_health": service_manager.get_health_status()
            }),
            status_code=200,
            mimetype="application/json"
        )
        
    except Exception as e:
        logger.error(f"Error deleting knowledge: {e}")
        return HttpResponse(
            json.dumps({
                "error": f"Failed to delete knowledge: {str(e)}",
                "service_health": service_manager.get_health_status()
            }),
            status_code=500,
            mimetype="application/json"
        )

# Service Bus trigger function removed - using HTTP trigger only