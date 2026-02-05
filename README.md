# OPC UA Mixer Data Monitoring System

A comprehensive Python-based OPC UA server and client system for monitoring Modbus-based mixer equipment with data persistence to SQLite or PostgreSQL databases.

## Project Overview

This project implements:
- **OPC UA Server**: Reads data from Modbus registers and exposes it via OPC UA protocol
- **OPC UA Clients**: Multiple clients for subscribing to OPC UA nodes and logging data
- **Database Layer**: Support for both SQLite and PostgreSQL with repository pattern
- **Security**: Credentials management with bcrypt hashing

## Project Structure

```
ModbusSimForOpcUA/
├── OPC_SIM_SERVER.py              # Main OPC UA server (reads Modbus data)
├── OPC_MODSIM_CLIENT.py           # OPC UA client with SQLite backend
├── OPC_SIM_CLIENT2.py             # Alternative OPC UA client (SQLite)
├── OPC_CLIENT_PUBSUB.PY           # OPC UA client with PostgreSQL backend
├── Subcription_object.py          # Subscription handler definitions
├── nodes_config.json              # Node configuration for OPC server
├── .env                           # Environment variables (create from .env.template)
├── .env.template                  # Template for environment variables
├── setup.txt                      # Setup documentation
├── Database/
│   ├── Connection/
│   │   ├── PostgresSqlConnection.py
│   │   └── SqlLiteConnection.py
│   ├── Interface/
│   │   └── ITelemetryRepository.py
│   └── Service/
│       ├── PostgresRepositoryService.py
│       └── SqlLiteRepositoryService.py
└── Security/
    ├── OPC_SERVER_SECURITY.py     # Security and authentication
    └── credentials.json           # Generated credentials (auto-created)
```

## Installation

### Prerequisites

- Python 3.7+
- pip package manager

### Required Packages

```bash
pip install python-opcua
pip install pymodbus
pip install psycopg2
pip install python-dotenv
pip install bcrypt
```

Or install all at once:

```bash
pip install python-opcua pymodbus psycopg2 python-dotenv bcrypt
```

## Configuration

### 1. Environment Variables

Copy `.env.template` to `.env` and configure your settings:

```bash
cp .env.template .env
```

Edit `.env` with your specific configuration:

```
# OPC UA Settings
OPC_URL=opc.tcp://10.10.10.65:4840
MODBUS_HOST_IP=10.10.10.50
MODBUS_HOST_PORT=502

# Database Settings (PostgreSQL)
PG_HOST=localhost
PG_PORT=5432
PG_DB=opc_mixer_data
PG_USER=postgres
PG_PASSWORD=your_password

# Client Settings
UPDATE_INTERVAL=1
PERIOD_INTERVAL=500
CHANGE_THRESHOLD=0.0001
```

### 2. Node Configuration

Edit `nodes_config.json` to configure which Modbus registers to expose:

```json
{
  "NODES": [
    ["Speed", "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Speed", 1, 0],
    ["Torque", "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Torque", 1, 2],
    ...
  ]
}
```

Each node entry contains:
- Signal name (e.g., "Speed", "Torque")
- OPC UA NodeId string
- Modbus slave ID
- Modbus register address

## Usage

### 1. Start the OPC UA Server

The server reads data from Modbus registers and exposes them via OPC UA:

```bash
python OPC_SIM_SERVER.py
```

The server will:
- Connect to the Modbus server
- Create OPC UA nodes based on `nodes_config.json`
- Continuously read Modbus registers and update OPC UA values
- Display readings in a formatted table

### 2. Run OPC UA Client with PostgreSQL

Connects to the OPC UA server and logs data to PostgreSQL:

```bash
python OPC_CLIENT_PUBSUB.PY
```

Features:
- Automatic node discovery
- Data change subscriptions
- Periodic machine snapshots
- PostgreSQL persistence
- Thread-safe database operations

### 3. Run OPC UA Client with SQLite

Alternative client using SQLite database:

```bash
python OPC_MODSIM_CLIENT.py
# or
python OPC_SIM_CLIENT2.py
```

## Database Schema

### node_master
Stores all OPC UA nodes discovered or configured:
```sql
CREATE TABLE node_master (
    node_id INTEGER PRIMARY KEY,
    mixer_name TEXT,
    signal_name TEXT,
    opc_node_id TEXT UNIQUE,
    created_at TIMESTAMP
)
```

### node_last_value
Stores the most recent value for each node:
```sql
CREATE TABLE node_last_value (
    id INTEGER PRIMARY KEY,
    node_id INTEGER,
    value REAL,
    timestamp DATETIME,
    FOREIGN KEY (node_id) REFERENCES node_master
)
```

### telemetry
Records all value changes (when threshold is exceeded):
```sql
CREATE TABLE telemetry (
    id INTEGER PRIMARY KEY,
    node_id INTEGER,
    value REAL,
    timestamp DATETIME,
    FOREIGN KEY (node_id) REFERENCES node_master
)
```

### machine_snapshot
Periodic snapshots of all mixer values:
```sql
CREATE TABLE machine_snapshot (
    id INTEGER PRIMARY KEY,
    timestamp DATETIME,
    machine_id TEXT,
    speed REAL,
    torque REAL,
    volume REAL,
    temp REAL,
    power REAL,
    current REAL
)
```

## Security

### Generate Credentials

```bash
python Security/OPC_SERVER_SECURITY.py
```

This generates `credentials.json` with bcrypt-hashed credentials:

```json
{
    "Username": "$2b$12$...",
    "Password": "$2b$12$...",
    "Salt": "$2b$12$..."
}
```

### Client Authentication

The `client_credentials()` method authenticates incoming connections using bcrypt verification.

## Data Flow

```
Modbus Server
    ↓
OPC_SIM_SERVER.py (reads Modbus registers)
    ↓
OPC UA Server (exposes via OPC UA)
    ↓
OPC UA Client (OPC_CLIENT_PUBSUB.PY or OPC_MODSIM_CLIENT.py)
    ↓
Database (PostgreSQL/SQLite)
    ↓
Tables: node_master, node_last_value, telemetry, machine_snapshot
```

## Key Features

### Change Detection
Only significant changes (exceeding `CHANGE_THRESHOLD`) are recorded to optimize database storage.

### Thread Safety
- Database operations use threading locks
- Snapshot creation in separate daemon thread
- Safe for concurrent access

### Node Discovery
Automatic discovery of OPC UA node hierarchy:
```
Objects
└── ASRock
    └── RES0
        ├── Mixer_101
        │   └── CATHMI
        │       ├── Speed
        │       ├── Torque
        │       ├── Volume
        │       ├── Temperature
        │       ├── Power
        │       └── Current
        ├── Mixer_102
        └── Mixer_103
```

### Modbus Integration
- Reads floating-point values from Modbus holding registers
- Big-Endian byte order (standard for floats)
- Handles connection timeouts gracefully

## Logging

All clients and servers output detailed logs with timestamps:

```
[10:30:45] OPC UA Server started at opc.tcp://0.0.0.0:4840
[10:30:46] Reading values from Modbus registers and updating OPC UA nodes...
[10:30:47] Mixer_101:
  Speed       :   1500.00 RPM
  Torque      :     45.50 Nm
```

## Troubleshooting

### Connection Issues
- Verify Modbus/OPC UA server IPs and ports
- Check firewall rules
- Ensure `.env` file is properly configured

### Database Issues
- For PostgreSQL: Verify credentials and database existence
- For SQLite: Check file permissions
- Use `init_table()` to create missing tables

### Import Errors
```bash
pip install -r requirements.txt
# or
pip install python-opcua pymodbus psycopg2 python-dotenv bcrypt
```

## Performance Tuning

### Change Threshold
Adjust `CHANGE_THRESHOLD` in `.env` to reduce noise:
- Lower values: More telemetry records (more storage)
- Higher values: Less data, might miss important changes

### Update Interval
- `UPDATE_INTERVAL`: Controls snapshot frequency (seconds)
- `PERIOD_INTERVAL`: OPC UA subscription period (milliseconds)

### Database Connection Pool
For PostgreSQL, adjust connection parameters in `PostgresSqlConnection.py` for better concurrency.

## Future Enhancements

- [ ] Web dashboard for real-time visualization
- [ ] REST API for data queries
- [ ] Advanced authentication (OAuth2, LDAP)
- [ ] Data export to CSV/Excel
- [ ] Alerts and notifications
- [ ] Time-series database support (InfluxDB)
- [ ] Cloud synchronization

## License

© 2024 Vinay Sharma. All rights reserved.

## Support

For issues or questions, contact the development team.
