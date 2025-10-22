import azure.functions as func
import json
import logging
from datetime import datetime
from azure.cosmos import CosmosClient, exceptions
import os

# Cosmos DB setup
COSMOS_ENDPOINT = os.environ.get("COSMOS_DB_ENDPOINT")
COSMOS_KEY = os.environ.get("COSMOS_DB_KEY")
DATABASE_NAME = "abide"
USERS_CONTAINER = "users"

client = CosmosClient(COSMOS_ENDPOINT, COSMOS_KEY)
database = client.get_database_client(DATABASE_NAME)
users_container = database.get_container_client(USERS_CONTAINER)


def main(req: func.HttpRequest) -> func.HttpResponse:
    logging.info('User management function triggered')
    
    try:
        body = req.get_json()
        action = body.get('action')
        
        logging.info(f'Action: {action}')
        
        if action == 'create_user':
            return handle_create_user(body)
        elif action == 'get_profile':
            return handle_get_profile(body)
        elif action == 'update_profile':
            return handle_update_profile(body)
        else:
            return func.HttpResponse(
                json.dumps({"error": "Unknown action"}),
                status_code=400,
                mimetype="application/json"
            )
    
    except Exception as e:
        logging.error(f'Error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"error": str(e)}),
            status_code=500,
            mimetype="application/json"
        )


def handle_create_user(body):
    """Create a new user"""
    try:
        user_id = body.get('user_id')
        name = body.get('name', '')
        email = body.get('email', '')
        
        if not user_id:
            return func.HttpResponse(
                json.dumps({"error": "user_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Check if user exists
        try:
            existing_user = users_container.read_item(item=user_id, partition_key=user_id)
            return func.HttpResponse(
                json.dumps({"error": "User already exists"}),
                status_code=409,
                mimetype="application/json"
            )
        except exceptions.CosmosResourceNotFoundError:
            # User doesn't exist, create new one
            pass
        
        user_doc = {
            "id": user_id,
            "user_id": user_id,
            "email": email,
            "name": name,
            "hasCompletedOnboarding": False,
            "onboardingResponses": {},
            "memories": [],
            "knowledgeFile": "",
            "chatHistory": [],
            "reminders": [],
            "created_at": datetime.utcnow().isoformat()
        }
        
        users_container.create_item(body=user_doc)
        
        logging.info(f'User created: {user_id}')
        
        return func.HttpResponse(
            json.dumps({
                "success": True,
                "user_id": user_id,
                "message": "User created successfully"
            }),
            status_code=201,
            mimetype="application/json"
        )
    
    except Exception as e:
        logging.error(f'Create user error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"error": f"User creation failed: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )


def handle_get_profile(body):
    """Get user profile"""
    try:
        user_id = body.get('user_id')
        
        if not user_id:
            return func.HttpResponse(
                json.dumps({"error": "user_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        try:
            user_doc = users_container.read_item(item=user_id, partition_key=user_id)
        except exceptions.CosmosResourceNotFoundError:
            return func.HttpResponse(
                json.dumps({"error": "User not found"}),
                status_code=404,
                mimetype="application/json"
            )
        
        # Return user profile
        profile = {
            "email": user_doc.get('email', ''),
            "name": user_doc.get('name', ''),
            "age": user_doc.get('age', ''),
            "dob": user_doc.get('dob', ''),
            "gender": user_doc.get('gender', ''),
            "hasCompletedOnboarding": user_doc.get('hasCompletedOnboarding', False),
            "onboardingResponses": user_doc.get('onboardingResponses', {}),
            "memories": user_doc.get('memories', []),
            "knowledgeFile": user_doc.get('knowledgeFile', ''),
            "chatHistory": user_doc.get('chatHistory', []),
            "reminders": user_doc.get('reminders', [])
        }
        
        return func.HttpResponse(
            json.dumps({"user": profile}),
            status_code=200,
            mimetype="application/json"
        )
    
    except Exception as e:
        logging.error(f'Get profile error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"error": f"Failed to get profile: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )


def handle_update_profile(body):
    """Update user profile"""
    try:
        user_id = body.get('user_id')
        name = body.get('name')
        email = body.get('email')
        hasCompletedOnboarding = body.get('hasCompletedOnboarding')
        onboardingResponses = body.get('onboardingResponses')
        
        if not user_id:
            return func.HttpResponse(
                json.dumps({"error": "user_id is required"}),
                status_code=400,
                mimetype="application/json"
            )
        
        # Get existing user
        try:
            user_doc = users_container.read_item(item=user_id, partition_key=user_id)
        except exceptions.CosmosResourceNotFoundError:
            return func.HttpResponse(
                json.dumps({"error": "User not found"}),
                status_code=404,
                mimetype="application/json"
            )
        
        # Update fields if provided
        if name is not None:
            user_doc['name'] = name
        if email is not None:
            user_doc['email'] = email
        if hasCompletedOnboarding is not None:
            user_doc['hasCompletedOnboarding'] = hasCompletedOnboarding
        if onboardingResponses is not None:
            user_doc['onboardingResponses'] = onboardingResponses
        
        user_doc['updated_at'] = datetime.utcnow().isoformat()
        
        # Save updated user
        users_container.upsert_item(body=user_doc)
        
        logging.info(f'User profile updated: {user_id}')
        logging.info(f'Onboarding completed: {hasCompletedOnboarding}')
        logging.info(f'Onboarding responses: {onboardingResponses}')
        
        return func.HttpResponse(
            json.dumps({
                "success": True,
                "message": "Profile updated successfully",
                "user": {
                    "user_id": user_id,
                    "name": user_doc.get('name'),
                    "email": user_doc.get('email'),
                    "hasCompletedOnboarding": user_doc.get('hasCompletedOnboarding'),
                    "onboardingResponses": user_doc.get('onboardingResponses')
                }
            }),
            status_code=200,
            mimetype="application/json"
        )
    
    except Exception as e:
        logging.error(f'Update profile error: {str(e)}')
        return func.HttpResponse(
            json.dumps({"error": f"Profile update failed: {str(e)}"}),
            status_code=500,
            mimetype="application/json"
        )