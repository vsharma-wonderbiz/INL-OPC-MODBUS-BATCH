"""
Security Manager Module - Handles authentication for OPC UA Server and Clients
Provides credential management and authentication utilities
"""

import json
import bcrypt
import os
from pathlib import Path


class SecurityManager:
    """Manages security operations for OPC UA applications"""
    
    def __init__(self, credentials_path="Security/credentials.json"):
        self.credentials_path = credentials_path
        self.credentials = None
        self.load_credentials()
    
    def load_credentials(self):
        """Load credentials from JSON file"""
        try:
            if os.path.exists(self.credentials_path):
                with open(self.credentials_path, "r") as f:
                    self.credentials = json.load(f)
                print(f" Credentials loaded from {self.credentials_path}")
                return True
            else:
                print(f" Credentials file not found at {self.credentials_path}")
                return False
        except Exception as e:
            print(f" Error loading credentials: {e}")
            return False
    
    def verify_username(self, input_username):
        """
        Verify if the provided username matches the stored hash
        
        Args:
            input_username (str): Username to verify
            
        Returns:
            bool: True if username is correct, False otherwise
        """
        if not self.credentials:
            print(" No credentials loaded")
            return False
        
        try:
            stored_hash = self.credentials["Username"].encode()
            input_bytes = input_username.encode('utf-8')
            
            result = bcrypt.checkpw(input_bytes, stored_hash)
            if result:
                print(f" Username verified successfully")
            else:
                print(f" Username verification failed")
            return result
        except Exception as e:
            print(f" Error during username verification: {e}")
            return False
    
    def verify_password(self, input_password):
        """
        Verify if the provided password matches the stored hash
        
        Args:
            input_password (str): Password to verify
            
        Returns:
            bool: True if password is correct, False otherwise
        """
        if not self.credentials:
            print(" No credentials loaded")
            return False
        
        try:
            stored_hash = self.credentials["Password"].encode()
            input_bytes = input_password.encode('utf-8')
            
            result = bcrypt.checkpw(input_bytes, stored_hash)
            if result:
                print(f" Password verified successfully")
            else:
                print(f" Password verification failed")
            return result
        except Exception as e:
            print(f" Error during password verification: {e}")
            return False
    
    def authenticate(self, username, password):
        """
        Authenticate user with both username and password
        
        Args:
            username (str): Username to authenticate
            password (str): Password to authenticate
            
        Returns:
            bool: True if both credentials are correct, False otherwise
        """
        username_ok = self.verify_username(username)
        password_ok = self.verify_password(password)
        
        if username_ok and password_ok:
            print(" User authenticated successfully")
            return True
        else:
            print(" Authentication failed")
            return False
    
    def get_security_policy(self):
        """
        Get recommended security policy for OPC UA
        
        Returns:
            dict: Security policy configuration
        """
        return {
            "enabled": True,
            "policy": "Basic256Sha256",
            "mode": "SignAndEncrypt",
            "message_security": True,
            "user_authentication": True
        }
    
    def get_endpoint_url(self):
        """Get the OPC UA endpoint URL"""
        try:
            return os.getenv("ENDPOINT", "opc.tcp://0.0.0.0:4840")
        except Exception as e:
            print(f" Error getting endpoint URL: {e}")
            return "opc.tcp://0.0.0.0:4840"
    
    def is_credentials_configured(self):
        """Check if credentials are properly configured"""
        return self.credentials is not None and \
               "Username" in self.credentials and \
               "Password" in self.credentials and \
               "Salt" in self.credentials


class ServerSecurityManager(SecurityManager):
    """Extended manager for OPC UA Server security"""
    
    def __init__(self, credentials_path="Security/credentials.json"):
        super().__init__(credentials_path)
    
    def configure_server_security(self, server):
        """
        Configure security settings for OPC UA server
        
        Args:
            server: OPC UA Server object
            
        Returns:
            bool: True if configuration successful
        """
        try:
            # Set server endpoint
            endpoint = self.get_endpoint_url()
            server.set_endpoint(endpoint)
            print(f" Server endpoint configured: {endpoint}")
            
            # Set server name
            server_name = os.getenv("SERVER_NAME", "ASRock OPC Server")
            server.set_server_name(server_name)
            print(f" Server name set: {server_name}")
            
            return True
        except Exception as e:
            print(f" Error configuring server security: {e}")
            return False
    
    def is_client_authorized(self, client_username, client_password):
        """
        Check if client credentials are authorized
        
        Args:
            client_username (str): Client username
            client_password (str): Client password
            
        Returns:
            bool: True if authorized, False otherwise
        """
        return self.authenticate(client_username, client_password)


class ClientSecurityManager(SecurityManager):
    """Extended manager for OPC UA Client security"""
    
    def __init__(self, credentials_path="Security/credentials.json"):
        super().__init__(credentials_path)
    
    def prepare_client_connection(self, client, username, password):
        """
        Prepare client with authentication credentials
        
        Args:
            client: OPC UA Client object
            username (str): Username for authentication
            password (str): Password for authentication
            
        Returns:
            bool: True if prepared successfully
        """
        try:
            # Verify credentials exist
            if not self.is_credentials_configured():
                print(" Server credentials not configured")
                return False
            
            # Verify provided credentials
            if not self.authenticate(username, password):
                print(" Authentication failed with provided credentials")
                return False
            
            # Set client authentication
            client.set_user(username)
            print(f" Client prepared with user: {username}")
            
            return True
        except Exception as e:
            print(f" Error preparing client connection: {e}")
            return False
    
    def get_connection_info(self):
        """Get OPC UA connection information"""
        return {
            "url": os.getenv("OPC_URL", "opc.tcp://127.0.0.1:4840"),
            "timeout": 10,
            "retry_count": 3,
            "authentication": self.is_credentials_configured()
        }


# Convenience functions for quick access
def verify_server_credentials(username, password):
    """Quick function to verify server credentials"""
    manager = ServerSecurityManager()
    return manager.authenticate(username, password)


def get_client_manager():
    """Get a client security manager instance"""
    return ClientSecurityManager()


def get_server_manager():
    """Get a server security manager instance"""
    return ServerSecurityManager()
