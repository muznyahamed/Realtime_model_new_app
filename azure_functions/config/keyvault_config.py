import os
import logging
from typing import Optional

logger = logging.getLogger(__name__)

class KeyVaultConfig:
    def __init__(self):
        self.keyvault_url = os.getenv("KEYVAULT_URL")
        self.client = None
        self._secrets_cache = {}
        
        if self.keyvault_url:
            try:
                from azure.keyvault.secrets import SecretClient
                from azure.identity import DefaultAzureCredential
                
                credential = DefaultAzureCredential()
                self.client = SecretClient(vault_url=self.keyvault_url, credential=credential)
                logger.info("Key Vault client initialized successfully")
            except ImportError as e:
                logger.warning(f"Key Vault dependencies not available: {e}")
                self.client = None
            except Exception as e:
                logger.error(f"Failed to initialize Key Vault client: {e}")
                self.client = None
        else:
            logger.warning("KEYVAULT_URL not found, using environment variables")
    
    def get_secret(self, secret_name: str, fallback_env_var: str = None) -> Optional[str]:
        """
        Get secret from Key Vault with fallback to environment variable
        """
        try:
            # Try Key Vault first
            if self.client and secret_name in self._secrets_cache:
                return self._secrets_cache[secret_name]
            
            if self.client:
                secret = self.client.get_secret(secret_name)
                self._secrets_cache[secret_name] = secret.value
                logger.info(f"Retrieved secret {secret_name} from Key Vault")
                return secret.value
            
            # Fallback to environment variable
            if fallback_env_var:
                value = os.getenv(fallback_env_var)
                if value:
                    logger.info(f"Using environment variable {fallback_env_var} for {secret_name}")
                    return value
            
            logger.warning(f"Secret {secret_name} not found in Key Vault or environment")
            return None
            
        except Exception as e:
            logger.error(f"Error retrieving secret {secret_name}: {e}")
            # Fallback to environment variable
            if fallback_env_var:
                return os.getenv(fallback_env_var)
            return None

# Global instance
keyvault_config = KeyVaultConfig()
