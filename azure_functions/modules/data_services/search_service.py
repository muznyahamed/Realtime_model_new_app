import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from azure.search.documents import SearchClient
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import SearchIndex, SimpleField, SearchableField, VectorSearch, HnswAlgorithmConfiguration, VectorSearchProfile
from azure.core.credentials import AzureKeyCredential

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), '..', '..', 'config'))
from app_config import AppConfiguration

logger = logging.getLogger(__name__)

class SearchService:
    def __init__(self):
        self.credential = AzureKeyCredential(AppConfiguration.SEARCH_KEY)
        self.index_client = SearchIndexClient(
            endpoint=AppConfiguration.SEARCH_ENDPOINT,
            credential=self.credential
        )
        self.search_client = SearchClient(
            endpoint=AppConfiguration.SEARCH_ENDPOINT,
            index_name=AppConfiguration.SEARCH_INDEX_NAME,
            credential=self.credential
        )
        self._initialize_index()
    
    def _initialize_index(self):
        try:
            index = SearchIndex(
                name=AppConfiguration.SEARCH_INDEX_NAME,
                fields=[
                    SimpleField(name="id", type="Edm.String", key=True),
                    SimpleField(name="user_id", type="Edm.String", filterable=True),
                    SearchableField(name="content", type="Edm.String", analyzer_name="en.microsoft"),
                    SearchableField(name="category", type="Edm.String", filterable=True),
                    SimpleField(name="timestamp", type="Edm.DateTimeOffset", sortable=True),
                    SimpleField(name="importance", type="Edm.Double", filterable=True),
                    SimpleField(name="embedding", type="Collection(Edm.Single)", searchable=True, vector_search_dimensions=1536)
                ],
                vector_search=VectorSearch(
                    algorithms=[
                        HnswAlgorithmConfiguration(
                            name="default",
                            parameters={
                                "m": 4,
                                "efConstruction": 400,
                                "efSearch": 500
                            }
                        )
                    ],
                    profiles=[
                        VectorSearchProfile(
                            name="default",
                            algorithm_configuration_name="default"
                        )
                    ]
                )
            )
            
            self.index_client.create_or_update_index(index)
            logger.info("Search index initialized")
        except Exception as e:
            logger.error(f"Failed to initialize search index: {e}")
    
    async def index_knowledge(self, user_id: str, knowledge_data: Dict[str, Any]) -> bool:
        try:
            documents = []
            
            for category in AppConfiguration.KNOWLEDGE_CATEGORIES:
                content = knowledge_data.get(category, "")
                if content.strip():
                    doc = {
                        "id": f"{user_id}_{category}",
                        "user_id": user_id,
                        "content": content,
                        "category": category,
                        "timestamp": datetime.now().isoformat(),
                        "importance": 0.5
                    }
                    documents.append(doc)
            
            if documents:
                self.search_client.upload_documents(documents)
                logger.info(f"Indexed {len(documents)} knowledge documents for user {user_id}")
            
            return True
        except Exception as e:
            logger.error(f"Failed to index knowledge for user {user_id}: {e}")
            return False
    
    async def search_knowledge(self, user_id: str, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        try:
            search_results = self.search_client.search(
                search_text=query,
                filter=f"user_id eq '{user_id}'",
                top=limit,
                include_total_count=True
            )
            
            results = []
            for result in search_results:
                results.append({
                    "content": result["content"],
                    "category": result["category"],
                    "score": result.get("@search.score", 0),
                    "timestamp": result["timestamp"]
                })
            
            return results
        except Exception as e:
            logger.error(f"Failed to search knowledge for user {user_id}: {e}")
            return []
    
    async def vector_search(self, user_id: str, query_embedding: List[float], limit: int = 10) -> List[Dict[str, Any]]:
        try:
            search_results = self.search_client.search(
                search_text="",
                vector_queries=[{
                    "vector": query_embedding,
                    "k_nearest_neighbors": limit,
                    "fields": "embedding"
                }],
                filter=f"user_id eq '{user_id}'",
                top=limit
            )
            
            results = []
            for result in search_results:
                results.append({
                    "content": result["content"],
                    "category": result["category"],
                    "score": result.get("@search.score", 0),
                    "timestamp": result["timestamp"]
                })
            
            return results
        except Exception as e:
            logger.error(f"Failed to perform vector search for user {user_id}: {e}")
            return []
    
    async def delete_user_knowledge(self, user_id: str) -> bool:
        try:
            query = f"user_id eq '{user_id}'"
            search_results = self.search_client.search(
                search_text="*",
                filter=query,
                include_total_count=True
            )
            
            documents_to_delete = []
            for result in search_results:
                documents_to_delete.append({"id": result["id"]})
            
            if documents_to_delete:
                self.search_client.delete_documents(documents_to_delete)
                logger.info(f"Deleted {len(documents_to_delete)} knowledge documents for user {user_id}")
            
            return True
        except Exception as e:
            logger.error(f"Failed to delete knowledge for user {user_id}: {e}")
            return False
