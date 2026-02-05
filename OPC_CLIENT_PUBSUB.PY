import time
import sqlite3
import threading
import logging
from datetime import datetime, timezone
from opcua import Client
from Database.Connection.PostgresSqlConnection import PostgresSqlConnection, create_database_if_not_exists
from Database.Interface.ITelemetryRepository import ITelemetryRepository
from Database.Service.PostgresRepositoryService import PostgresRepositoryService
from dotenv import load_dotenv
import os
import sys

# Add Security module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'Security'))
from SecurityManager import ClientSecurityManager

load_dotenv()

OPCUA_URL = os.getenv("OPC_URL")
UPDATE_INTERVAL = float(os.getenv("UPDATE_INTERVAL"))
PERIOD_INTERVAL = float(os.getenv("PERIOD_INTERVAL"))
CHANGE_THRESHOLD = float(os.getenv("CHANGE_THRESHOLD"))

# Security Configuration
CLIENT_USERNAME = os.getenv("SECURITY_USERNAME", "Vinay")
CLIENT_PASSWORD = os.getenv("SECURITY_PASSWORD", "Vinay@123")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

class Handler:
    def __init__(self, repo: ITelemetryRepository, node_id_map, CHANGE_THRESHOLD):
        self.repo = repo
        self.node_id_map = node_id_map
        self.CHANGE_THRESHOLD = CHANGE_THRESHOLD
        self.last_known_values = repo.get_all_last_known_values()
        self.lock = threading.Lock()
    
    def datachange_notification(self, node, val, data):
        try:
            with self.lock:  
                node_id = self.node_id_map.get(node.nodeid.to_string())
                if not node_id:
                    return
                
                source_time = data.monitored_item.Value.SourceTimestamp.strftime("%Y-%m-%d %H:%M:%S")
                last_value = self.last_known_values.get(node_id)
                
                if values_are_different(last_value, val, self.CHANGE_THRESHOLD):
                    # Insert telemetry record
                    self.repo.insert_telemetry_record(node_id, val, source_time)
                    
                    # Update last known value in DB
                    self.repo.update_last_known_value(node_id, val, source_time)
                  
                    # Update local cache
                    self.last_known_values[node_id] = val
                    logging.info(f"Updated node {node_id}: {val}")
                    
        except Exception as e:
            logging.error(f"Handler error: {e}")


class SnapshotThread(threading.Thread):
    """
    Separate thread that creates machine snapshots at regular intervals
    """
    def __init__(self, repo: ITelemetryRepository, interval_seconds=1):
        super().__init__(daemon=True)  # Daemon thread exits when main program exits
        self.repo = repo
        self.interval = interval_seconds
        self.running = True
        self.lock = threading.Lock()
    
    def run(self):
        """
        Main loop - creates snapshots every `interval` seconds
        """
        logging.info(f"Snapshot thread started (interval: {self.interval}s)")
        
        while self.running:
            try:
                timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                
                # Create snapshot from current node_last_value data
                self.repo.create_machine_snapshots(timestamp)
                
                logging.info(f"Snapshot created at {timestamp}")
                
            except Exception as e:
                logging.error(f"Snapshot creation failed: {e}")
            
            # Wait for the next interval
            time.sleep(self.interval)
    
    def stop(self):
        """
        Stop the snapshot thread gracefully
        """
        self.running = False
        logging.info("Snapshot thread stopping...")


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


def values_are_different(old_value, new_value, threshold=CHANGE_THRESHOLD):
    """
    Compare two values to determine if they've changed
    Uses threshold for floating-point comparison
    """
    if old_value is None:
        return True  # First time reading
    
    try:
        old_float = float(old_value)
        new_float = float(new_value)
        return abs(old_float - new_float) > threshold
    except (ValueError, TypeError):
        return old_value != new_value


def main():
    logging.info("="*80)
    logging.info("OPC UA Client with Security - PostgreSQL Backend")
    logging.info("="*80)
    
    # Initialize Security Manager
    security_manager = ClientSecurityManager()
    
    # Check if server credentials are configured
    if not security_manager.is_credentials_configured():
        logging.error("[!] Server credentials not configured!")
        logging.error("[!] Please run: python Security/OPC_SERVER_SECURITY.py")
        return
    
    logging.info("[✓] Server credentials loaded")
    
    # Verify client credentials
    logging.info(f"\n[*] Authenticating client with credentials...")
    if not security_manager.authenticate(CLIENT_USERNAME, CLIENT_PASSWORD):
        logging.error("[!] Client authentication failed!")
        return
    
    logging.info("[✓] Client authenticated successfully")
    
    # connection and initialize Database
    logging.info("\n[*] Initializing PostgreSQL database...")
    try:
        create_database_if_not_exists()
        postgresSql_conn = PostgresSqlConnection()
        conn = postgresSql_conn.connect()
        postgresSql_conn.init_table()
        logging.info("[✓] Database tables initialized successfully")
    except Exception as e:
        logging.error(f"[!] Error initializing database: {e}")
        return
    
    # inject service (PostgreSQL)
    try:
        db_repo: ITelemetryRepository = PostgresRepositoryService()
        logging.info("[✓] Database service initialized successfully")
    except Exception as e:
        logging.error(f"[!] Error initializing repository service: {e}")
        return

    # Connect OPC UA client with security
    logging.info(f"\n[*] Connecting to OPC UA server at {OPCUA_URL}...")
    try:
        opc_client = Client(OPCUA_URL)
        # Set client authentication credentials
        opc_client.set_user(CLIENT_USERNAME)
        opc_client.connect()
        logging.info(f"[✓] Connected to OPC UA server")
    except Exception as e:
        logging.error(f"[!] Failed to connect to OPC UA server: {e}")
        return

    # Discover nodes from OPC UA server
    try:
        logging.info("[*] Discovering nodes from OPC UA server...")
        nodes = discover_all_nodes(opc_client)
        logging.info(f"[✓] Discovered {len(nodes)} nodes from OPC UA server")
    except Exception as e:
        logging.error(f"[!] Node discovery failed: {e}")
        nodes = []

    # Insert nodes into database
    try:
        inserted_count = db_repo.add_nodes_to_master(nodes)
        logging.info(f"[✓] Inserted {inserted_count} nodes into node_master table")
    except Exception as e:
        logging.error(f"[!] Failed to insert nodes into database: {e}")

    # Get node_id mapping
    try:
        node_id_mapping = db_repo.get_node_id_mapping()
        logging.info(f"[✓] Retrieved {len(node_id_mapping)} node_id mappings")
    except Exception as e:
        logging.error(f"[!] Failed to retrieve node_id mapping: {e}")
        node_id_mapping = {}

    # Create subscription handler
    try:
        logging.info("\n[*] Creating subscription handler...")
        handler = Handler(db_repo, node_id_mapping, CHANGE_THRESHOLD)
        subscription = opc_client.create_subscription(PERIOD_INTERVAL, handler)
        logging.info("[✓] Subscription created successfully")
    except Exception as e:
        logging.error(f"[!] Failed to create subscription: {e}")
        subscription = None

    # Subscribe to monitored nodes
    if subscription:
        logging.info("[*] Subscribing to monitored nodes...")
        subscribed_count = 0
        for node in nodes:
            try:
                object_node = opc_client.get_node(node["opc_node_id"])
                subscription.subscribe_data_change(object_node)
                subscribed_count += 1
            except Exception as e:
                logging.error(f"[!] Failed to subscribe node {node['opc_node_id']}: {e}")
        logging.info(f"[✓] Subscribed to {subscribed_count} nodes")

    # Start the snapshot thread
    logging.info("\n[*] Starting snapshot thread...")
    snapshot_thread = SnapshotThread(db_repo, interval_seconds=UPDATE_INTERVAL)
    snapshot_thread.start()
    logging.info(f"[✓] Snapshot thread started (creates snapshots every {UPDATE_INTERVAL}s)")

    # Keep the script running
    try:
        logging.info("\n" + "="*80)
        logging.info("Client is now monitoring nodes. Press Ctrl+C to exit.")
        logging.info("="*80 + "\n")
        while True:
            time.sleep(1)  # Keep main thread alive
            
    except KeyboardInterrupt:
        logging.info("\n[*] Shutting down client...")
        
    finally:
        # Stop the snapshot thread
        snapshot_thread.stop()
        snapshot_thread.join(timeout=2)
        
        # Disconnect OPC UA client
        try:
            if opc_client:
                opc_client.disconnect()
                logging.info("[✓] OPC UA client disconnected")
        except Exception as e:
            logging.error(f"[!] Error during client disconnect: {e}")
        
        logging.info("[✓] Client shutdown complete")

            
if __name__ == "__main__":
    main()