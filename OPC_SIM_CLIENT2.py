import os
import time
import sqlite3
import logging
from datetime import datetime
from opcua import Client

# ======================= CONFIGURATION =======================
OPCUA_URL = "opc.tcp://10.10.10.65:4840"
DB_FILE = "Mixer_data.db"
UPDATE_INTERVAL = 1
CHANGE_THRESHOLD = 0.0001  # For floating-point comparison

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)



def init_db(db_file):
    """Initialize database with all required tables"""
    conn = sqlite3.connect(db_file, timeout=30)
    cursor = conn.cursor()
    

    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.execute("PRAGMA foreign_keys = ON")
    
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS node_master (
            node_id INTEGER PRIMARY KEY AUTOINCREMENT,
            mixer_name TEXT NOT NULL,
            signal_name TEXT NOT NULL,
            opc_node_id TEXT NOT NULL UNIQUE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
  
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS node_last_value (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL UNIQUE,
            value REAL NOT NULL,
            timestamp DATETIME NOT NULL,
            FOREIGN KEY (node_id) REFERENCES node_master(node_id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetry (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            node_id INTEGER NOT NULL,
            value REAL NOT NULL,
            timestamp DATETIME NOT NULL,
            FOREIGN KEY (node_id) REFERENCES node_master(node_id)
        )
    """)
    

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS machine_snapshot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME NOT NULL,
            machine_id TEXT NOT NULL,
            speed REAL,
            torque REAL,
            volume REAL,
            temp REAL,
            power REAL,
            current REAL
        )
    """)
    
    conn.commit()
    logging.info(f"Database initialized: {db_file}")
    return conn


def add_nodes_to_master(cursor, nodes):
    """Insert discovered nodes into node_master table"""
    if not nodes:
        logging.warning("No nodes to insert into master table")
        return
    
    inserted_count = 0
    for node in nodes:
        cursor.execute("""
            INSERT OR IGNORE INTO node_master (mixer_name, signal_name, opc_node_id)
            VALUES (?, ?, ?)
        """, (node["mixer_name"], node["signal_name"], node["opc_node_id"]))
        if cursor.rowcount > 0:
            inserted_count += 1
    
    logging.info(f"Inserted {inserted_count} new nodes into node_master")


def get_node_id_mapping(cursor):#done to map the databse node id in the tables 
    """
    Get mapping of OPC node IDs to database node IDs
    Returns: dict {opc_node_id: node_id}
    """
    cursor.execute("SELECT node_id, opc_node_id FROM node_master")
    mapping = {row[1]: row[0] for row in cursor.fetchall()}
    logging.info(f"Loaded {len(mapping)} node mappings from database")
    return mapping


def get_all_last_known_values(cursor):
    """
    Get all last known values from database
    Returns: dict {node_id: value}
    """
    cursor.execute("SELECT node_id, value FROM node_last_value")
    return {row[0]: row[1] for row in cursor.fetchall()}




def get_child_by_name(parent, name):
    """Find a child node by its browse name"""
    try:
        for child in parent.get_children():
            if child.get_browse_name().Name == name:
                return child
        return None
    except Exception as e:
        logging.error(f"Error browsing for child '{name}': {e}")
        return None


def get_all_mixers(res0_node):
    """
    Find all mixer nodes under RES0
    Returns: dict {mixer_name: mixer_node_object}
    """
    mixers = {}
    try:
        for child in res0_node.get_children():
            name = child.get_browse_name().Name
            if name.startswith("Mixer_"):
                mixers[name] = child
        logging.info(f"Found {len(mixers)} mixers: {list(mixers.keys())}")
    except Exception as e:
        logging.error(f"Error finding mixers: {e}")
    return mixers


def normalize_signal_name(raw_name):
    """
    Convert raw OPC signal name to normalized form
    Example: 'Speed_Mixer_101' → 'speed'
    """
    return raw_name.split("_")[0].lower()


def discover_all_nodes(opc_client):
    """
    Discover all mixer signal nodes from OPC UA server
    Returns: list of dicts with node information
    """
    nodes = []
    
    try:
      
        root = opc_client.get_objects_node()
        asrock = get_child_by_name(root, "ASRock")
        if not asrock:
            logging.error("ASRock node not found")
            return nodes
        
        res0 = get_child_by_name(asrock, "RES0")
        if not res0:
            logging.error("RES0 node not found")
            return nodes
        
        
        mixers = get_all_mixers(res0)
        
        
        for mixer_name, mixer_node in mixers.items():
            cathmi = get_child_by_name(mixer_node, "CATHMI")
            if not cathmi:
                logging.warning(f"CATHMI not found for {mixer_name}")
                continue
         
            for signal_node in cathmi.get_children():
                raw_signal_name = signal_node.get_browse_name().Name
                signal_name = normalize_signal_name(raw_signal_name)
                opc_node_id = signal_node.nodeid.to_string()
                
                nodes.append({
                    "mixer_name": mixer_name,
                    "signal_name": signal_name,
                    "opc_node_id": opc_node_id,
                    "opc_node_obj": signal_node
                })
        
        logging.info(f"Discovered {len(nodes)} total signal nodes")
        
    except Exception as e:
        logging.error(f"Node discovery failed: {e}")
    
    return nodes



# to compare the values so that we can decid id the lkv is to be updsted and telemrntry is be be addded or not 
def values_are_different(old_value, new_value, threshold=CHANGE_THRESHOLD):
    """
    Compare two values to determine if they've changed
    Uses threshold for floating-point comparison
    """
    if old_value is None:
        return True  # First time reading
    
    try:
        # Convert to float for comparison
        old_float = float(old_value)
        new_float = float(new_value)
        
        # Check if difference exceeds threshold
        return abs(old_float - new_float) > threshold
    except (ValueError, TypeError):
        # Fallback to direct comparison for non-numeric values
        return old_value != new_value

#is there is a change it updates the lkv od that node id 
def update_last_known_value(cursor, node_id, value, timestamp):
    """
    Update or insert the last known value for a node
    """
    #checks if there is already an entry or not 
    cursor.execute("SELECT id FROM node_last_value WHERE node_id = ?", (node_id,))
    exists = cursor.fetchone()
    
    if exists:

        cursor.execute("""
            UPDATE node_last_value 
            SET value = ?, timestamp = ?
            WHERE node_id = ?
        """, (value, timestamp, node_id))
    else:
       #if there is new mixer nd ist signal added that need to be updated in the tbale os inserts that later will be uodated 
        cursor.execute("""
            INSERT INTO node_last_value (node_id, value, timestamp)
            VALUES (?, ?, ?)
        """, (node_id, value, timestamp))


def insert_telemetry_record(cursor, node_id, value, timestamp):
    """
    Insert a new telemetry record (only when value changes)
    """
    cursor.execute("""
        INSERT INTO telemetry (node_id, value, timestamp)
        VALUES (?, ?, ?)
    """, (node_id, value, timestamp))




def read_all_current_values(opc_node_objects, node_id_map):
    """
    Read current values from all OPC UA nodes
    Returns: dict {node_id: {"value": val, "timestamp": ts, "mixer_name": name, "signal_name": sig}}
    """
    current_values = {}
    timestamp = datetime.now()
    
    for opc_id, node_obj in opc_node_objects.items():
        node_id = node_id_map.get(opc_id)
        if not node_id:
            continue
        
        try:
            value = node_obj.get_value()
            current_values[node_id] = {
                "value": value,
                "timestamp": timestamp,
                "opc_id": opc_id
            }
        except Exception as e:
            logging.error(f"Error reading node {opc_id}: {e}")
    
    return current_values


def process_value_changes(cursor, current_values, last_known_values):
    """
    Compare current values with last known values
    Update LKV and insert telemetry only for changed values
    Returns: count of changed values
    """
    changed_count = 0
    
    for node_id, current_data in current_values.items():
        current_value = current_data["value"]
        timestamp = current_data["timestamp"]

        last_value = last_known_values.get(node_id)
        
        
        if values_are_different(last_value, current_value):
           
            insert_telemetry_record(cursor, node_id, current_value, timestamp)
            
       
            update_last_known_value(cursor, node_id, current_value, timestamp)
            
           
            last_known_values[node_id] = current_value
            
            changed_count += 1
    
    return changed_count


def get_mixer_signal_data(cursor):
    """
    Get current mixer data organized by mixer and signal
    Uses data from node_last_value (LKV) table
    Returns: dict {mixer_name: {signal_name: value}}
    """
    cursor.execute("""
        SELECT nm.mixer_name, nm.signal_name, lkv.value
        FROM node_master nm
        JOIN node_last_value lkv ON nm.node_id = lkv.node_id
    """)
    
    mixer_data = {}
    for mixer_name, signal_name, value in cursor.fetchall():
        if mixer_name not in mixer_data:
            mixer_data[mixer_name] = {}
        mixer_data[mixer_name][signal_name] = value
    
    return mixer_data


def create_machine_snapshots(cursor, timestamp):
    """
    Create snapshot records for all mixers using current LKV data
    """
    mixer_data = get_mixer_signal_data(cursor)
    
    for mixer_name, signals in mixer_data.items():
        cursor.execute("""
            INSERT INTO machine_snapshot 
            (timestamp, machine_id, speed, torque, volume, temp, power, current)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            timestamp,
            mixer_name,
            signals.get("speed"),
            signals.get("torque"),
            signals.get("volume"),
            signals.get("temperature"),
            signals.get("power"),
            signals.get("current")
        ))
    
    logging.info(f"Created snapshots for {len(mixer_data)} mixers")



def main():
    """Main program loop"""
    logging.info("=" * 60)
    logging.info("Starting OPC UA Mixer Data Logger")
    logging.info("=" * 60)
    
    # Initialize database
    conn = init_db(DB_FILE)
    cursor = conn.cursor()
    
    # Connect to OPC UA server
    logging.info(f"Connecting to OPC UA server: {OPCUA_URL}")
    opc_client = Client(OPCUA_URL)
    opc_client.connect()
    logging.info("Connected to OPC UA server")
    
    try:
        # Step 1: Discover all nodes
        logging.info("Starting node discovery...")
        nodes = discover_all_nodes(opc_client)
        
        if not nodes:
            logging.error("No nodes discovered. Exiting.")
            return
        
       #add the nodes to the node master table 
        add_nodes_to_master(cursor, nodes)
        conn.commit()
        
        
        node_id_map = get_node_id_mapping(cursor)
      
       #these make a dictionary whihc is mapping the signal node object with the node id 
        opc_node_objects = {n["opc_node_id"]: n["opc_node_obj"] for n in nodes}
        
        
        last_known_values = get_all_last_known_values(cursor)
        logging.info(f"Loaded {len(last_known_values)} existing last known values")
        
   
        logging.info("Starting data collection loop...")
        iteration = 0
        
        while True:
            iteration += 1
            loop_start = time.time()
            
            try:
               
                current_values = read_all_current_values(opc_node_objects, node_id_map)
                for values in current_values.items():
                    print(values)
                
                #these baically compares all the old and currnet valeu to insert in telemtry and all 
                changed_count = process_value_changes(cursor, current_values, last_known_values)
                
                #these basically update the main table get the data and updates that 
                create_machine_snapshots(cursor, datetime.now())
                
                # Commit all changes
                conn.commit()
                
                # Log statistics
                loop_duration = time.time() - loop_start
                logging.info(
                    f"Iteration {iteration}: "
                    f"Read {len(current_values)} values, "
                    f"{changed_count} changed, "
                    f"Duration: {loop_duration:.2f}s"
                )
                
            except Exception as e:
                logging.error(f"Error in main loop iteration {iteration}: {e}")
                conn.rollback()
            
            time.sleep(UPDATE_INTERVAL)
    
    except KeyboardInterrupt:
        logging.info("Received shutdown signal")
    
    finally:

        logging.info("Shutting down...")
        opc_client.disconnect()
        conn.close()
        logging.info("Program finished")


if __name__ == "__main__":
    main()