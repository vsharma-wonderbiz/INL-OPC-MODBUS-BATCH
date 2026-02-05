# Testing Guide

## Quick Start Testing

### 1. Setup Phase
```bash
# Install dependencies
python startup.py
# Select option 8

# Setup security credentials
python startup.py
# Select option 6
```

### 2. Server Testing

#### Start OPC UA Server
```bash
python OPC_SIM_SERVER.py
```

Expected output:
```
Connecting to Modbus server at 10.10.10.50:502...
Successfully connected to Modbus server!
================================================================================
[HH:MM:SS] OPC UA Server started at opc.tcp://0.0.0.0:4840 (custom ns=2)
================================================================================
Reading values from Modbus registers and updating OPC UA nodes...
================================================================================

[HH:MM:SS] Reading Modbus Registers:
================================================================================

Mixer_101:
  Speed       :   1500.00 RPM
  Torque      :     45.50 Nm
  ...
```

### 3. Client Testing

#### Option A: Test with PostgreSQL Client (OPC_CLIENT_PUBSUB.PY)

Prerequisites:
- PostgreSQL server running
- Database configured in .env
- OPC UA Server running

```bash
python OPC_CLIENT_PUBSUB.PY
```

Expected output:
```
Initializing the database...
Database tables initialized successfully.
Database service initialized successfully.
Connected to OPC UA server at opc.tcp://10.10.10.65:4840
Discovered 18 nodes from OPC UA server
Inserted 18 nodes into node_master table
Retrieved node_id mapping:
...
Subscription created successfully
Subscribed to node: ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Speed
...
Snapshot thread started (creates snapshots every 1 second)
Client is now monitoring nodes. Press Ctrl+C to exit.
```

#### Option B: Test with SQLite Client (OPC_MODSIM_CLIENT.py)

```bash
python OPC_MODSIM_CLIENT.py
```

Expected output:
```
Initializing the database...
Database tables initialized successfully.
Database service initialized successfully.
Connected to OPC UA server at opc.tcp://10.10.10.65:4840
Discovered 18 nodes from OPC UA server
Inserted 18 nodes into node_master table
Retrieved node_id mapping:
...
```

### 4. Database Verification

#### SQLite Database Check
```bash
sqlite3 Mixer_data.db
> .tables
machine_snapshot  node_last_value  telemetry  node_master
> SELECT COUNT(*) FROM node_master;
18
> SELECT COUNT(*) FROM telemetry;
> (should show growing numbers as values change)
```

#### PostgreSQL Database Check
```bash
psql -U postgres -d opc_mixer_data
> SELECT COUNT(*) FROM node_master;
18
> SELECT COUNT(*) FROM machine_snapshot;
> (should show growing numbers)
```

## Unit Testing

### Test Node Configuration Loading
```bash
python -c "
import json
with open('nodes_config.json') as f:
    config = json.load(f)
    print(f'Loaded {len(config[\"NODES\"])} nodes')
    for node in config['NODES'][:3]:
        print(f'  - {node[0]}: {node[1]}')"
```

### Test Database Connection (SQLite)
```bash
python -c "
from Database.Connection.SqlLiteConnection import SqlLiteConnection
conn = SqlLiteConnection()
db = conn.connect()
print('SQLite connection successful')
conn.init_table()
print('Tables created successfully')"
```

### Test Database Connection (PostgreSQL)
```bash
python -c "
from Database.Connection.PostgresSqlConnection import PostgresSqlConnection, create_database_if_not_exists
create_database_if_not_exists()
conn = PostgresSqlConnection()
db = conn.connect()
print('PostgreSQL connection successful')"
```

### Test Security Module
```bash
python -c "
from Security.OPC_SERVER_SECURITY import OPC_SERVER_SECURITY
sec = OPC_SERVER_SECURITY()
print('Security module loaded successfully')
print(f'Salt generated: {sec.salt[:10]}...')"
```

## Integration Testing

### Test 1: Complete Data Flow (SQLite)
1. Start OPC UA Server: `python OPC_SIM_SERVER.py`
2. In another terminal, start client: `python OPC_MODSIM_CLIENT.py`
3. Let it run for 30 seconds
4. Check database: `sqlite3 Mixer_data.db "SELECT COUNT(*) FROM telemetry;"`
5. Should see growing number of records

### Test 2: Complete Data Flow (PostgreSQL)
1. Ensure PostgreSQL is running
2. Configure .env with database details
3. Start OPC UA Server: `python OPC_SIM_SERVER.py`
4. In another terminal, start client: `python OPC_CLIENT_PUBSUB.PY`
5. Let it run for 30 seconds
6. Check database: `psql -d opc_mixer_data -c "SELECT COUNT(*) FROM telemetry;"`
7. Should see growing number of records

### Test 3: Change Threshold Test
Edit `.env` and set:
```
CHANGE_THRESHOLD=10.0
```

This will only record significant changes. Monitor telemetry table growth.

### Test 4: Multi-Client Testing
1. Start OPC UA Server
2. Start SQLite client in one terminal
3. Start PostgreSQL client in another terminal
4. Both should subscribe and record data independently

## Performance Testing

### Monitor Database Growth
```bash
# Every 5 seconds, check telemetry records
while true; do
  count=$(sqlite3 Mixer_data.db "SELECT COUNT(*) FROM telemetry;")
  echo "$(date): $count records"
  sleep 5
done
```

### Monitor Memory Usage
```bash
# Watch Python process memory
watch -n 1 'ps aux | grep python'
```

### Monitor CPU Usage
```bash
# Start a resource monitor
top
```

## Stress Testing

### Load Test: Multiple Rapid Changes
Modify OPC_SIM_SERVER.py to generate random values more frequently:
```python
# Increase read frequency
update_interval = 0.1  # 100ms instead of 1s
```

Monitor database inserts and ensure:
- No data loss
- No duplicate records
- Proper timestamp ordering

## Common Issues and Solutions

### Issue: "Cannot connect to Modbus server"
- Check MODBUS_HOST_IP and MODBUS_HOST_PORT in .env
- Verify Modbus server is running
- Check firewall rules

### Issue: "ASRock node not found"
- Verify OPC UA Server is running
- Check nodes_config.json is valid
- Ensure OPC_URL matches server endpoint

### Issue: "No nodes discovered"
- Confirm OPC UA Server created nodes
- Check node path hierarchy (ASRock→RES0→Mixer_XXX→CATHMI)
- Verify browse permissions

### Issue: "Database lock error"
- Close other database connections
- Increase timeout in connection settings
- Use PostgreSQL instead of SQLite for concurrent access

### Issue: "AuthenticationFailed"
- Run: `python Security/OPC_SERVER_SECURITY.py` to regenerate credentials
- Check credentials.json is readable

## Cleanup and Reset

### Clear SQLite Data
```bash
rm Mixer_data.db
# New database will be created on next run
```

### Clear PostgreSQL Data
```bash
psql -U postgres -d opc_mixer_data -c "
TRUNCATE machine_snapshot;
TRUNCATE telemetry;
TRUNCATE node_last_value;
TRUNCATE node_master;
"
```

### Reset Credentials
```bash
rm Security/credentials.json
python Security/OPC_SERVER_SECURITY.py
```

## Continuous Monitoring

### Setup Log Monitoring
```bash
# Create a log file
python OPC_CLIENT_PUBSUB.PY > client.log 2>&1 &
tail -f client.log
```

### Dashboard Query
Monitor real-time data:
```bash
watch -n 1 'sqlite3 Mixer_data.db "
SELECT 
  (SELECT COUNT(*) FROM node_master) as total_nodes,
  (SELECT COUNT(*) FROM telemetry) as telemetry_records,
  (SELECT COUNT(DISTINCT DATE(timestamp)) FROM telemetry) as unique_dates
;"'
```

## Success Criteria

✓ OPC UA Server connects to Modbus
✓ OPC UA Server starts listening
✓ Client connects to OPC UA Server
✓ Nodes are discovered automatically
✓ Data changes are recorded
✓ Database records increase over time
✓ No errors or warnings in console
✓ Memory usage is stable
✓ CPU usage is low (<5%)
✓ Both SQLite and PostgreSQL work
