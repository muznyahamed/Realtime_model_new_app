import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from azure.cosmos import CosmosClient, PartitionKey
from azure.cosmos.exceptions import CosmosResourceNotFoundError, CosmosResourceExistsError

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class CosmosService:
    def __init__(self):
        try:
            # Check if we have valid configuration
            if (not hasattr(AppConfiguration, 'COSMOS_DB_ENDPOINT') or 
                not hasattr(AppConfiguration, 'COSMOS_DB_KEY') or
                AppConfiguration.COSMOS_DB_KEY == "your_cosmos_key" or
                not AppConfiguration.COSMOS_DB_ENDPOINT or
                not AppConfiguration.COSMOS_DB_KEY):
                logger.warning("Cosmos DB configuration is missing or invalid. Service will be disabled.")
                self.client = None
                self.database = None
                return
            
            self.client = CosmosClient(
                AppConfiguration.COSMOS_DB_ENDPOINT,
                AppConfiguration.COSMOS_DB_KEY
            )
            self.database = self.client.get_database_client(AppConfiguration.COSMOS_DB_DATABASE)
            self._initialize_containers()
        except Exception as e:
            logger.error(f"Failed to initialize Cosmos DB: {e}")
            self.client = None
            self.database = None
    
    def _initialize_containers(self):
        try:
            self.users_container = self.database.create_container_if_not_exists(
                id="users",
                partition_key=PartitionKey(path="/id")
            )
            self.knowledge_container = self.database.create_container_if_not_exists(
                id="knowledge",
                partition_key=PartitionKey(path="/user_id")
            )
            self.reminders_container = self.database.create_container_if_not_exists(
                id="reminders",
                partition_key=PartitionKey(path="/user_id")
            )
            self.chat_container = self.database.create_container_if_not_exists(
                id="chat_history",
                partition_key=PartitionKey(path="/user_id")
            )
            self.memories_container = self.database.create_container_if_not_exists(
                id="memories",
                partition_key=PartitionKey(path="/user_id")
            )
            self.engagements_container = self.database.create_container_if_not_exists(
                id="engagements",
                partition_key=PartitionKey(path="/user_id")
            )
            self.notifications_container = self.database.create_container_if_not_exists(
                id="notifications",
                partition_key=PartitionKey(path="/user_id")
            )
            
            # Add containers for follow-ups and configuration
            self.follow_ups_container = self.database.create_container_if_not_exists(
                id="follow_ups",
                partition_key=PartitionKey(path="/user_id")
            )
            
            self.config_container = self.database.create_container_if_not_exists(
                id="config",
                partition_key=PartitionKey(path="/id")
            )
        except Exception as e:
            logger.error(f"Failed to initialize Cosmos DB containers: {e}")
            raise
    
    # Essential methods for chat_processing
    async def create_user(self, user_data: Dict[str, Any]) -> str:
        if not self.client:
            logger.warning("Cosmos DB not available - skipping user creation")
            return user_data.get("id", str(datetime.now().timestamp()))
        
        try:
            user_data["id"] = user_data.get("id", str(datetime.now().timestamp()))
            user_data["created_at"] = datetime.now().isoformat()
            user_data["updated_at"] = datetime.now().isoformat()
            
            self.users_container.create_item(user_data)
            logger.info(f"User created: {user_data['id']}")
            return user_data["id"]
        except Exception as e:
            logger.error(f"Failed to create user: {e}")
            raise
    
    async def get_user(self, user_id: str) -> Optional[Dict[str, Any]]:
        if not self.client:
            logger.warning("Cosmos DB not available - returning None for user")
            return None
        
        try:
            # First try to get from users container (original location)
            user = self.users_container.read_item(item=user_id, partition_key=user_id)
            return user
        except CosmosResourceNotFoundError:
            # Fallback to knowledge container if not found in users
            try:
                user = self.knowledge_container.read_item(item=user_id, partition_key=user_id)
                return user
            except CosmosResourceNotFoundError:
                return None
        except Exception as e:
            logger.error(f"Failed to get user {user_id}: {e}")
            return None
    
    async def get_user_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        if not self.client:
            logger.warning("Cosmos DB not available - returning None for user by email")
            return None
        
        try:
            query = "SELECT * FROM c WHERE c.email = @email"
            parameters = [{"name": "@email", "value": email}]
            
            items = list(self.users_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            
            if items:
                return items[0]
            return None
        except Exception as e:
            logger.error(f"Failed to get user by email {email}: {e}")
            return None
    
    async def update_user(self, user_id: str, user_data: Dict[str, Any]) -> bool:
        try:
            user_data["id"] = user_id
            user_data["updated_at"] = datetime.now().isoformat()
            
            self.users_container.upsert_item(user_data)
            logger.info(f"User {user_id} updated")
            return True
        except Exception as e:
            logger.error(f"Failed to update user {user_id}: {e}")
            return False
    
    async def save_knowledge_file(self, user_id: str, knowledge_data: Dict[str, Any]) -> bool:
        try:
            knowledge_data["user_id"] = user_id
            knowledge_data["id"] = f"{user_id}_knowledge"
            knowledge_data["updated_at"] = datetime.now().isoformat()
            
            self.knowledge_container.upsert_item(knowledge_data)
            logger.info(f"Knowledge file saved for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to save knowledge file for user {user_id}: {e}")
            return False
    
    async def load_knowledge_file(self, user_id: str) -> Optional[Dict[str, Any]]:
        """Load knowledge file from user document's knowledgeFile field"""
        try:
            # Read user document from users container
            user = self.users_container.read_item(
                item=user_id,
                partition_key=user_id
            )
            
            # Extract knowledge file text
            knowledge_text = user.get('knowledgeFile', '')
            
            if knowledge_text:
                logger.info(f"Loaded knowledge file for user {user_id}: {len(knowledge_text)} characters")
                return {
                    "user_id": user_id,
                    "text_content": knowledge_text,
                    "loaded_from": "user_document"
                }
            else:
                logger.warning(f"No knowledge file found for user {user_id}")
                return None
                
        except CosmosResourceNotFoundError:
            logger.warning(f"User {user_id} not found when loading knowledge file")
            return None
        except Exception as e:
            logger.error(f"Failed to load knowledge file for user {user_id}: {e}")
            return None
    
    async def search_knowledge(self, user_id: str, query: str, knowledge_type: str = "all", limit: int = 10) -> List[Dict[str, Any]]:
        """Search knowledge items for a user"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - returning empty results")
                return []
            
            # Build query based on type
            if knowledge_type == "all":
                query_sql = "SELECT * FROM c WHERE c.user_id = @user_id AND (CONTAINS(c.data, @query) OR CONTAINS(c.data.original, @query) OR CONTAINS(c.data.enhanced_content, @query))"
            else:
                query_sql = "SELECT * FROM c WHERE c.user_id = @user_id AND c.type = @type AND (CONTAINS(c.data, @query) OR CONTAINS(c.data.original, @query) OR CONTAINS(c.data.enhanced_content, @query))"
            
            parameters = [
                {"name": "@user_id", "value": user_id},
                {"name": "@query", "value": query}
            ]
            
            if knowledge_type != "all":
                parameters.append({"name": "@type", "value": knowledge_type})
            
            items = list(self.knowledge_container.query_items(
                query=query_sql,
                parameters=parameters,
                enable_cross_partition_query=True,
                max_item_count=limit
            ))
            
            logger.info(f"Found {len(items)} knowledge items for query: {query}")
            return items
            
        except Exception as e:
            logger.error(f"Failed to search knowledge for user {user_id}: {e}")
            return []
    
    async def get_knowledge_item(self, user_id: str, knowledge_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific knowledge item by ID"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - returning None")
                return None
            
            item = self.knowledge_container.read_item(
                item=knowledge_id,
                partition_key=user_id
            )
            return item
            
        except CosmosResourceNotFoundError:
            return None
        except Exception as e:
            logger.error(f"Failed to get knowledge item {knowledge_id} for user {user_id}: {e}")
            return None
    
    async def get_user_knowledge(self, user_id: str, knowledge_type: str = "all", limit: int = 50) -> List[Dict[str, Any]]:
        """Get all knowledge items for a user"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - returning empty results")
                return []
            
            if knowledge_type == "all":
                query_sql = "SELECT * FROM c WHERE c.user_id = @user_id ORDER BY c.created_at DESC"
                parameters = [{"name": "@user_id", "value": user_id}]
            else:
                query_sql = "SELECT * FROM c WHERE c.user_id = @user_id AND c.type = @type ORDER BY c.created_at DESC"
                parameters = [
                    {"name": "@user_id", "value": user_id},
                    {"name": "@type", "value": knowledge_type}
                ]
            
            items = list(self.knowledge_container.query_items(
                query=query_sql,
                parameters=parameters,
                enable_cross_partition_query=True,
                max_item_count=limit
            ))
            
            return items
            
        except Exception as e:
            logger.error(f"Failed to get user knowledge for user {user_id}: {e}")
            return []
    
    async def delete_knowledge_item(self, user_id: str, knowledge_id: str) -> bool:
        """Delete a specific knowledge item"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - cannot delete")
                return False
            
            self.knowledge_container.delete_item(
                item=knowledge_id,
                partition_key=user_id
            )
            logger.info(f"Knowledge item {knowledge_id} deleted for user {user_id}")
            return True
            
        except CosmosResourceNotFoundError:
            logger.warning(f"Knowledge item {knowledge_id} not found for user {user_id}")
            return False
        except Exception as e:
            logger.error(f"Failed to delete knowledge item {knowledge_id} for user {user_id}: {e}")
            return False
    
    async def save_reminder(self, user_id: str, reminder_data: Dict[str, Any]) -> bool:
        try:
            reminder_data["user_id"] = user_id
            reminder_data["updated_at"] = datetime.now().isoformat()
            
            self.reminders_container.upsert_item(reminder_data)
            logger.info(f"Reminder saved for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to save reminder for user {user_id}: {e}")
            return False
    
    async def load_reminders(self, user_id: str) -> List[Dict[str, Any]]:
        try:
            query = "SELECT * FROM c WHERE c.user_id = @user_id"
            parameters = [{"name": "@user_id", "value": user_id}]
            
            items = list(self.reminders_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            return items
        except Exception as e:
            logger.error(f"Failed to load reminders for user {user_id}: {e}")
            return []
    
    async def delete_reminder(self, user_id: str, reminder_id: str) -> bool:
        try:
            self.reminders_container.delete_item(
                item=reminder_id,
                partition_key=user_id
            )
            logger.info(f"Reminder {reminder_id} deleted for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to delete reminder {reminder_id} for user {user_id}: {e}")
            return False
    
    async def save_chat_message(self, user_id: str, message_data: Dict[str, Any]) -> bool:
        try:
            message_data["user_id"] = user_id
            message_data["id"] = f"{user_id}_{datetime.now().timestamp()}"
            message_data["created_at"] = datetime.now().isoformat()
            
            self.chat_container.create_item(message_data)
            logger.info(f"Chat message saved for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to save chat message for user {user_id}: {e}")
            return False
    
    async def load_chat_history(self, user_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        try:
            query = "SELECT * FROM c WHERE c.user_id = @user_id ORDER BY c.created_at DESC"
            parameters = [{"name": "@user_id", "value": user_id}]
            
            items = list(self.chat_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True,
                max_item_count=limit
            ))
            return items
        except Exception as e:
            logger.error(f"Failed to load chat history for user {user_id}: {e}")
            return []
    
    async def save_memories(self, user_id: str, memories: List[Dict[str, Any]]) -> bool:
        try:
            memories_data = {
                "id": f"{user_id}_memories",
                "user_id": user_id,
                "memories": memories,
                "updated_at": datetime.now().isoformat()
            }
            
            self.memories_container.upsert_item(memories_data)
            logger.info(f"Memories saved for user {user_id}")
            return True
        except Exception as e:
            logger.error(f"Failed to save memories for user {user_id}: {e}")
            return False
    
    async def save_engagement(self, user_id: str, engagement_data: Dict[str, Any]) -> bool:
        if not self.client:
            logger.warning("Cosmos DB not available - skipping engagement save")
            return False
            
        try:
            engagement_data["user_id"] = user_id
            engagement_data["created_at"] = datetime.now().isoformat()
            engagement_data["updated_at"] = datetime.now().isoformat()
            
            self.engagements_container.create_item(engagement_data)
            logger.info(f"Engagement saved for user {user_id}: {engagement_data.get('id', 'unknown')}")
            return True
        except Exception as e:
            logger.error(f"Failed to save engagement for user {user_id}: {e}")
            return False
    
    async def save_notification(self, user_id: str, notification_data: Dict[str, Any]) -> bool:
        if not self.client:
            logger.warning("Cosmos DB not available - skipping notification save")
            return False
            
        try:
            notification_data["user_id"] = user_id
            notification_data["created_at"] = datetime.now().isoformat()
            notification_data["updated_at"] = datetime.now().isoformat()
            
            self.notifications_container.create_item(notification_data)
            logger.info(f"Notification saved for user {user_id}: {notification_data.get('id', 'unknown')}")
            return True
        except Exception as e:
            logger.error(f"Failed to save notification for user {user_id}: {e}")
            return False
    
    async def cancel_notification(self, user_id: str, notification_id: str) -> bool:
        """Cancel a notification by updating its status to 'cancelled'"""
        if not self.client:
            logger.warning("Cosmos DB not available - skipping notification cancellation")
            return False
            
        try:
            # Try to read the notification first
            notification = self.notifications_container.read_item(
                item=notification_id, 
                partition_key=user_id
            )
            
            # Update the notification status to cancelled
            notification["status"] = "cancelled"
            notification["cancelled_at"] = datetime.now().isoformat()
            notification["updated_at"] = datetime.now().isoformat()
            
            # Replace the item with updated status
            self.notifications_container.replace_item(
                item=notification_id, 
                body=notification
            )
            
            logger.info(f"Notification cancelled for user {user_id}: {notification_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to cancel notification {notification_id} for user {user_id}: {e}")
            return False
    
    async def get_user_notifications(self, user_id: str, status: str = "all", limit: int = 100) -> List[Dict[str, Any]]:
        """Get user notifications with optional status filter and limit"""
        if not self.client:
            logger.warning("Cosmos DB not available - skipping notification retrieval")
            return []
            
        try:
            # Build query based on status filter
            if status == "all":
                query = "SELECT * FROM c WHERE c.user_id = @user_id ORDER BY c.created_at DESC"
                parameters = [{"name": "@user_id", "value": user_id}]
            else:
                query = "SELECT * FROM c WHERE c.user_id = @user_id AND c.status = @status ORDER BY c.created_at DESC"
                parameters = [
                    {"name": "@user_id", "value": user_id},
                    {"name": "@status", "value": status}
                ]
            
            # Execute query with limit
            items = list(self.notifications_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True,
                max_item_count=limit
            ))
            
            logger.info(f"Retrieved {len(items)} notifications for user {user_id} with status '{status}'")
            return items
            
        except Exception as e:
            logger.error(f"Failed to get notifications for user {user_id}: {e}")
            return []
    
    async def get_engagement_stats(self, user_id: str, time_period: str = "7d") -> Dict[str, Any]:
        """Get engagement statistics for a user within a specified time period"""
        if not self.client:
            logger.warning("Cosmos DB not available - skipping engagement stats retrieval")
            return {"total_engagements": 0, "types": {}}
            
        try:
            # Calculate date range based on time_period
            from datetime import timedelta
            end_date = datetime.now()
            
            if time_period == "1d":
                start_date = end_date - timedelta(days=1)
            elif time_period == "7d":
                start_date = end_date - timedelta(days=7)
            elif time_period == "30d":
                start_date = end_date - timedelta(days=30)
            else:
                start_date = end_date - timedelta(days=7)  # Default to 7 days
            
            # Query engagements within the time period
            query = """
                SELECT * FROM c 
                WHERE c.user_id = @user_id 
                AND c.created_at >= @start_date 
                AND c.created_at <= @end_date
            """
            
            parameters = [
                {"name": "@user_id", "value": user_id},
                {"name": "@start_date", "value": start_date.isoformat()},
                {"name": "@end_date", "value": end_date.isoformat()}
            ]
            
            # Execute query
            items = list(self.engagements_container.query_items(
                query=query,
                parameters=parameters,
                enable_cross_partition_query=True
            ))
            
            # Process statistics
            total_engagements = len(items)
            types = {}
            
            for item in items:
                engagement_type = item.get("type", "unknown")
                if engagement_type in types:
                    types[engagement_type] += 1
                else:
                    types[engagement_type] = 1
            
            stats = {
                "total_engagements": total_engagements,
                "types": types,
                "time_period": time_period,
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat()
            }
            
            logger.info(f"Retrieved engagement stats for user {user_id}: {total_engagements} total, {len(types)} types")
            return stats
            
        except Exception as e:
            logger.error(f"Failed to get engagement stats for user {user_id}: {e}")
            return {"total_engagements": 0, "types": {}}
    
    async def update_user_preferences(self, preference_data: Dict[str, Any]) -> bool:
        """Update user preferences in Cosmos DB"""
        if not self.client:
            logger.warning("Cosmos DB not available - skipping preferences update")
            return False
            
        try:
            # Create or update preferences document
            preferences_doc = {
                "id": f"{preference_data['user_id']}_preferences",
                "user_id": preference_data["user_id"],
                "preferences": preference_data["preferences"],
                "created_at": preference_data.get("created_at", datetime.now().isoformat()),
                "updated_at": preference_data.get("updated_at", datetime.now().isoformat())
            }
            
            # Try to upsert the preferences document
            self.users_container.upsert_item(preferences_doc)
            
            logger.info(f"Preferences updated for user {preference_data['user_id']}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to update preferences for user {preference_data.get('user_id', 'unknown')}: {e}")
            return False
    
    async def load_memories(self, user_id: str) -> List[Dict[str, Any]]:
        try:
            memories_doc = self.memories_container.read_item(
                item=f"{user_id}_memories",
                partition_key=user_id
            )
            return memories_doc.get("memories", [])
        except CosmosResourceNotFoundError:
            return []
        except Exception as e:
            logger.error(f"Failed to load memories for user {user_id}: {e}")
            return []
    
    async def get_user_memories(self, user_id: str) -> List[Dict[str, Any]]:
        """Get user memories (alias for load_memories for compatibility)"""
        return await self.load_memories(user_id)
    
    # Follow-up and configuration methods
    
    async def save_document(self, container_name: str, document: Dict[str, Any], partition_key: str) -> bool:
        """Save a document to any container"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - cannot save document")
                return False
            
            container = getattr(self, f"{container_name}_container", None)
            if not container:
                logger.error(f"Container {container_name} not found")
                return False
            
            container.upsert_item(document)
            logger.info(f"Document saved to {container_name}: {document.get('id', 'unknown')}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save document to {container_name}: {e}")
            return False
    
    async def get_document(self, container_name: str, document_id: str, partition_key: str) -> Optional[Dict[str, Any]]:
        """Get a document from any container"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - cannot get document")
                return None
            
            container = getattr(self, f"{container_name}_container", None)
            if not container:
                logger.error(f"Container {container_name} not found")
                return None
            
            document = container.read_item(item=document_id, partition_key=partition_key)
            return document
            
        except CosmosResourceNotFoundError:
            return None
        except Exception as e:
            logger.error(f"Failed to get document from {container_name}: {e}")
            return None
    
    async def get_documents(self, container_name: str, query_filter: Dict[str, Any] = None) -> List[Dict[str, Any]]:
        """Get documents from any container with optional filter"""
        try:
            if not self.client:
                logger.warning("Cosmos DB not available - cannot get documents")
                return []
            
            container = getattr(self, f"{container_name}_container", None)
            if not container:
                logger.error(f"Container {container_name} not found")
                return []
            
            if query_filter:
                # Build query from filter
                where_clauses = []
                parameters = []
                for key, value in query_filter.items():
                    if isinstance(value, dict) and "$exists" in value:
                        if value["$exists"]:
                            where_clauses.append(f"IS_DEFINED(c.{key})")
                        else:
                            where_clauses.append(f"NOT IS_DEFINED(c.{key})")
                    else:
                        where_clauses.append(f"c.{key} = @{key}")
                        parameters.append({"name": f"@{key}", "value": value})
                
                query_sql = f"SELECT * FROM c WHERE {' AND '.join(where_clauses)}"
                items = list(container.query_items(
                    query=query_sql,
                    parameters=parameters,
                    enable_cross_partition_query=True
                ))
            else:
                # Get all documents
                items = list(container.query_items(
                    query="SELECT * FROM c",
                    enable_cross_partition_query=True
                ))
            
            return items
            
        except Exception as e:
            logger.error(f"Failed to get documents from {container_name}: {e}")
            return []
