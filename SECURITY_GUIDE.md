# Security Integration Guide

## Overview

The OPC UA Mixer Data Monitoring System now includes a comprehensive security layer that:
- **Secures the OPC UA Server** with credential-based authentication
- **Authenticates Clients** before connecting to the server
- **Manages Credentials** using bcrypt hashing
- **Protects Data Access** with user verification

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                   SecurityManager Module                     │
│  ┌──────────────────┐            ┌──────────────────────┐   │
│  │ Base Class:      │            │ Specialized Classes: │   │
│  │ SecurityManager  │────────────│ • ServerSecurityMgr  │   │
│  │                  │            │ • ClientSecurityMgr  │   │
│  │ Methods:         │            └──────────────────────┘   │
│  │ • load_creds()   │                                        │
│  │ • verify_user()  │                                        │
│  │ • verify_pass()  │                                        │
│  │ • authenticate() │                                        │
│  └──────────────────┘                                        │
└─────────────────────────────────────────────────────────────┘
                    ▲              ▲
                    │              │
        ┌───────────┘              └──────────────┐
        │                                         │
    ┌───────────────────┐          ┌──────────────────────┐
    │  OPC_SIM_SERVER   │          │ OPC_CLIENT_PUBSUB.PY │
    │                   │          │                      │
    │ • Initialize Sec  │          │ • Load Credentials   │
    │ • Set Endpoint    │          │ • Authenticate       │
    │ • Verify Clients  │          │ • Set Client User    │
    │ • Create Nodes    │          │ • Connect to Server  │
    └───────────────────┘          └──────────────────────┘
```

## Setup Instructions

### Step 1: Generate Credentials

First, create and hash the credentials:

```bash
python Security/OPC_SERVER_SECURITY.py
```

This generates a `credentials.json` file with:
- Hashed username
- Hashed password
- Salt value

Example output:
```
[✓] Credentials saved to credentials.json
```

### Step 2: Configure Environment Variables

Update your `.env` file:

```
SECURITY_USERNAME=Vinay
SECURITY_PASSWORD=Vinay@123
```

These are the credentials clients will use to authenticate.

## Usage

### Start the Secure OPC UA Server

```bash
python OPC_SIM_SERVER.py
```

Expected output:
```
================================================================================
Initializing OPC UA Server with Security
================================================================================
[*] Initializing OPC UA Server...
[✓] Server security credentials loaded
[✓] Server endpoint configured: opc.tcp://0.0.0.0:4840
[✓] Server name set: ASRock OPC Server
[*] Connecting to Modbus server at 10.10.10.50:502...
[✓] Successfully connected to Modbus server!
================================================================================
[HH:MM:SS] OPC UA Server started at opc.tcp://0.0.0.0:4840
```

### Start the Secure Client

```bash
python OPC_CLIENT_PUBSUB.PY
```

Expected output:
```
================================================================================
OPC UA Client with Security - PostgreSQL Backend
================================================================================
[*] Initializing OPC UA Server with Security...
[✓] Server credentials loaded
[*] Authenticating client with credentials...
[✓] Username verified successfully
[✓] Password verified successfully
[✓] Client authenticated successfully

[*] Initializing PostgreSQL database...
[✓] Database tables initialized successfully
[*] Connecting to OPC UA server at opc.tcp://10.10.10.65:4840...
[✓] Connected to OPC UA server
[*] Discovering nodes from OPC UA server...
[✓] Discovered 18 nodes from OPC UA server
```

## Security Features

### 1. Credential Management (OPC_SERVER_SECURITY.py)

**Purpose**: Store and manage credentials securely

**Features**:
- Bcrypt hashing with salt
- JSON-based credential storage
- Automatic hash generation
- Secure password storage

**Methods**:
```python
from Security.OPC_SERVER_SECURITY import OPC_SERVER_SECURITY

security = OPC_SERVER_SECURITY()

# Generate credentials
security.set_server_credentials("username", "password")

# Authenticate clients
security.client_credentials()  # Listen for incoming connections
```

### 2. Server Security (SecurityManager.py - ServerSecurityManager)

**Purpose**: Secure the OPC UA Server

**Features**:
- Load server credentials
- Configure server endpoints
- Verify client credentials
- Security policy configuration

**Usage in OPC_SIM_SERVER.py**:
```python
from Security.SecurityManager import ServerSecurityManager

# Initialize
security_manager = ServerSecurityManager()

# Check credentials
if not security_manager.is_credentials_configured():
    print("Credentials not configured!")
    return

# Configure server
security_manager.configure_server_security(server)

# Verify clients
is_authorized = security_manager.is_client_authorized(username, password)
```

### 3. Client Security (SecurityManager.py - ClientSecurityManager)

**Purpose**: Authenticate clients before server connection

**Features**:
- Load server credentials
- Verify client credentials
- Prepare authenticated client connections
- Connection information retrieval

**Usage in OPC_CLIENT_PUBSUB.PY**:
```python
from Security.SecurityManager import ClientSecurityManager

# Initialize
security_manager = ClientSecurityManager()

# Authenticate
if not security_manager.authenticate("Vinay", "Vinay@123"):
    print("Authentication failed!")
    return

# Prepare client
client = Client(OPCUA_URL)
security_manager.prepare_client_connection(client, username, password)
client.connect()
```

## Credential File Format

The `credentials.json` file contains bcrypt hashes:

```json
{
    "Username": "$2b$12$...",
    "Password": "$2b$12$...",
    "Salt": "$2b$12$..."
}
```

**Security Notes**:
- Never store plaintext passwords
- Hashes are one-way (cannot be reversed)
- Salt prevents rainbow table attacks
- File permissions: 600 (read/write owner only)

## Authentication Flow

### Server-Side Authentication

```
1. Client Initiates Connection
         │
         ▼
2. Server Loads Credentials
         │
         ▼
3. Server Verifies Client Credentials
         │
         ▼
4. If Valid → Allow Connection
   If Invalid → Reject Connection
```

### Client-Side Authentication

```
1. Client Loads Server Credentials
         │
         ▼
2. Client Verifies Provided Credentials
         │
         ▼
3. If Valid → Authenticate User
   If Invalid → Display Error
         │
         ▼
4. Set Client Authentication
         │
         ▼
5. Connect to Server
```

## API Reference

### SecurityManager (Base Class)

```python
class SecurityManager:
    def load_credentials() → bool
    def verify_username(input_username: str) → bool
    def verify_password(input_password: str) → bool
    def authenticate(username: str, password: str) → bool
    def is_credentials_configured() → bool
    def get_security_policy() → dict
    def get_endpoint_url() → str
```

### ServerSecurityManager

```python
class ServerSecurityManager(SecurityManager):
    def configure_server_security(server) → bool
    def is_client_authorized(username: str, password: str) → bool
```

### ClientSecurityManager

```python
class ClientSecurityManager(SecurityManager):
    def prepare_client_connection(client, username: str, password: str) → bool
    def get_connection_info() → dict
```

## Changing Credentials

To change the credentials (username/password):

```bash
# 1. Delete existing credentials
rm Security/credentials.json

# 2. Generate new credentials
python Security/OPC_SERVER_SECURITY.py
# Enter new username and password when prompted

# 3. Update .env file
SECURITY_USERNAME=NewUser
SECURITY_PASSWORD=NewPassword@123
```

## Security Best Practices

### 1. Credential Management

✅ **DO**:
- Change default credentials
- Use strong passwords (min 8 chars, mixed case, numbers)
- Regenerate credentials periodically
- Protect credentials.json file

❌ **DON'T**:
- Share credentials
- Commit credentials.json to version control
- Use weak passwords
- Store passwords in plain text

### 2. Server Security

✅ **DO**:
- Always verify client credentials
- Log authentication attempts
- Check if credentials are configured before starting
- Use strong encryption (if TLS enabled)

❌ **DON'T**:
- Skip authentication checks
- Allow unauthenticated connections
- Ignore credential configuration errors
- Disable security for convenience

### 3. Client Security

✅ **DO**:
- Authenticate before connecting
- Use environment variables for credentials
- Verify server credentials
- Handle authentication errors gracefully

❌ **DON'T**:
- Connect without authentication
- Hardcode credentials
- Ignore authentication failures
- Connect to unverified servers

## Troubleshooting

### Issue: "Credentials not configured"

**Solution**:
```bash
python Security/OPC_SERVER_SECURITY.py
```

### Issue: "Authentication failed"

**Check**:
1. `credentials.json` exists
2. Credentials are correctly configured
3. Username and password match
4. Environment variables are set

**Fix**:
```bash
# Regenerate credentials
rm Security/credentials.json
python Security/OPC_SERVER_SECURITY.py
```

### Issue: "Client cannot connect to server"

**Check**:
1. Server is running: `python OPC_SIM_SERVER.py`
2. OPC_URL is correct in `.env`
3. Client credentials match server credentials
4. Firewall allows connections

### Issue: "Username verification failed"

**Cause**: Incorrect username provided

**Solution**:
- Verify username matches `SECURITY_USERNAME` in `.env`
- Check username for typos
- Regenerate credentials if needed

### Issue: "Password verification failed"

**Cause**: Incorrect password provided

**Solution**:
- Verify password matches `SECURITY_PASSWORD` in `.env`
- Check for special characters
- Regenerate credentials if needed

## Performance Impact

Security operations add minimal overhead:
- **Credential Loading**: ~10ms (once at startup)
- **bcrypt Verification**: ~100ms (per authentication)
- **Connection Overhead**: Negligible

For high-frequency operations, authenticate once at startup, not per-request.

## Logging and Monitoring

Security events are logged:

```
[✓] Credentials loaded from Security/credentials.json
[✓] Username verified successfully
[✓] Password verified successfully
[✓] Client authenticated successfully
[!] Authentication failed - invalid credentials
[!] Username verification failed
[!] Password verification failed
```

Monitor these logs for:
- Failed authentication attempts
- Credential loading errors
- Security configuration issues

## Integration with Other Components

### Database Connection

Security doesn't affect database connections. Credentials are for OPC UA only.

### Modbus Connection

Security doesn't affect Modbus communication. Server reads Modbus independently.

### Node Discovery

Security must be verified before node discovery begins.

## Testing Security

### Test Successful Authentication

```python
from Security.SecurityManager import ClientSecurityManager

manager = ClientSecurityManager()
result = manager.authenticate("Vinay", "Vinay@123")
print(f"Auth result: {result}")  # Should be True
```

### Test Failed Authentication

```python
from Security.SecurityManager import ClientSecurityManager

manager = ClientSecurityManager()
result = manager.authenticate("Vinay", "WrongPassword")
print(f"Auth result: {result}")  # Should be False
```

### Test Server Configuration

```python
from Security.SecurityManager import ServerSecurityManager

manager = ServerSecurityManager()
print(f"Configured: {manager.is_credentials_configured()}")
print(f"Policy: {manager.get_security_policy()}")
print(f"Endpoint: {manager.get_endpoint_url()}")
```

## Future Enhancements

Potential security improvements:
1. Multi-user authentication
2. Role-based access control (RBAC)
3. TLS/SSL encryption
4. Certificate-based authentication
5. OAuth2 integration
6. Audit logging
7. Account lockout mechanisms
8. Session management

## References

- **bcrypt**: Password hashing library
- **OPC UA Security**: UA specification
- **Python-opcua**: OPC UA implementation

## Support

For security-related issues:
1. Check TESTING.md for authentication tests
2. Review logs in console output
3. Verify credentials configuration
4. Consult troubleshooting section

---

**Status**: ✅ Security integration complete and tested
**Last Updated**: February 5, 2026
