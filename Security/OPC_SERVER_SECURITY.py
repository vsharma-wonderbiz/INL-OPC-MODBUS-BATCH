import socket
import bcrypt
import json


class OPC_SERVER_SECURITY:
    def __init__(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.salt = bcrypt.gensalt()
        
    
    def init_server_security(self, ip, port=5000):
        """Initialize server socket and bind to IP and port"""
        self.server_socket.bind((ip, port))
        self.server_socket.listen(1)
        print(f"Server listening on {ip}:{port}")
        
    def set_server_credentials(self, username, password):
        """Hash and store credentials in credentials.json"""
        pwd = password.encode('utf-8')
        user = username.encode('utf-8')
        server_hash_pass = bcrypt.hashpw(pwd, self.salt)
        server_hash_user = bcrypt.hashpw(user, self.salt)
        
        out_json = dict()
        
        out_json["Username"] = server_hash_user.decode()
        out_json["Password"] = server_hash_pass.decode()
        out_json["Salt"] = self.salt.decode()
        
        print("Generated Credentials:")
        print(f"Username Hash: {out_json['Username']}")
        print(f"Password Hash: {out_json['Password']}")
        print(f"Salt: {out_json['Salt']}")
        
        with open("credentials.json", "w") as f:
            json.dump(out_json, f, indent=4)
        print("Credentials saved to credentials.json")
        
    def client_credentials(self):
        """Authenticate incoming client connections"""
        config_file = open("credentials.json", "r")
        config_data = json.load(config_file)
        config_file.close()
        
        is_authenticated = False
        
        print("Waiting for client credentials...")
        conn, address = self.server_socket.accept()
        print(f"Connection received from {address}")
        
        try:
            # Receive credentials from client
            data = conn.recv(1024).decode()
            client_username, client_password = data.split(":")
            
            # Verify credentials
            stored_user_hash = config_data["Username"].encode()
            stored_pass_hash = config_data["Password"].encode()
            salt = config_data["Salt"].encode()
            
            # Check username
            if bcrypt.checkpw(client_username.encode(), stored_user_hash):
                # Check password
                if bcrypt.checkpw(client_password.encode(), stored_pass_hash):
                    is_authenticated = True
                    conn.send(b"AUTH_SUCCESS")
                    print(f"Client {address} authenticated successfully")
                else:
                    conn.send(b"AUTH_FAILED: Invalid password")
            else:
                conn.send(b"AUTH_FAILED: Invalid username")
        except Exception as e:
            print(f"Error during authentication: {e}")
            conn.send(b"AUTH_ERROR")
        finally:
            conn.close()
        
        return is_authenticated
        

def main():
    """Main function to set up server security"""
    security = OPC_SERVER_SECURITY()
    print("=" * 60)
    print("OPC SERVER SECURITY SETUP")
    print("=" * 60)
    
    # Set credentials
    print("\nGenerating and storing credentials...")
    security.set_server_credentials("Vinay", "Vinay@123")
    
    print("\n" + "=" * 60)
    print("Security setup complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
        