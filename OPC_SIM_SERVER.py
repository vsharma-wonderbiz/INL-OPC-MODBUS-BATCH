# opcua_sim_server.py
import random
import time
from datetime import datetime
import struct
from opcua import Server, ua
from opcua.ua import uaerrors
from pymodbus.client.sync import ModbusTcpClient
from dotenv import load_dotenv
import os
import json
import sys

# Add Security module to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'Security'))
from SecurityManager import ServerSecurityManager

load_dotenv()

ENDPOINT = os.getenv("OPC_URL")
SERVER_NAME = os.getenv("SERVER_NAME")

# Modbus connection settings
MODBUS_HOST =os.getenv("MODBUS_HOST_IP")  # Change to your Modbus server IP
MODBUS_PORT = os.getenv("MODBUS_HOST_PORT")

with open("nodes_config.json") as f:
    config = json.load(f)
    
NODES = [tuple(node) for node in config["NODES"]]

# NODES = [
#     ("Speed",        "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Speed",        1,  0),#40001
#     ("Torque",       "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Torque",       1,  2),#40003
#     ("Volume",       "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Volume",       1,  4),#40005
#     ("Temperature",  "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Temperature",  1,  6),#40007
#     ("Power",        "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Power",        1,  8),#40009
#     ("Current",      "ns=2;s=ASRock.RES0.Mixer_101.CATHMI.Current",      1,  10),#40011
#     ("Speed",        "ns=2;s=ASRock.RES0.Mixer_102.CATHMI.Speed",        1,  12),#40013
#     ("Torque",       "ns=2;s=ASRock.RES0.Mixer_102.CATHMI.Torque",       1,  14),#40015
#     ("Volume",       "ns=2;s=ASRock.RES0.Mixer_102.CATHMI.Volume",       1,  16),#40017
#     ("Temperature",  "ns=2;s=ASRock.RES0.Mixer_102.CATHMI.Temperature",  1,  18),#40019
#     ("Power",        "ns=2;s=ASRock.RES0.Mixer_102.CATHMI.Power",        1,  20),#40021
#     ("Current",      "ns=2;s=ASRock.RES0.Mixer_102.CATHMI.Current",      1,  22),#40023
#     ("Speed",        "ns=2;s=ASRock.RES0.Mixer_103.CATHMI.Speed",        1,  24),#40025
#     ("Torque",       "ns=2;s=ASRock.RES0.Mixer_103.CATHMI.Torque",       1,  26),#40027
#     ("Volume",       "ns=2;s=ASRock.RES0.Mixer_103.CATHMI.Volume",       1,  28),#40029
#     ("Temperature",  "ns=2;s=ASRock.RES0.Mixer_103.CATHMI.Temperature",  1,  30),#40031
#     ("Power",        "ns=2;s=ASRock.RES0.Mixer_103.CATHMI.Power",        1,  32),#40033
#     ("Current",      "ns=2;s=ASRock.RES0.Mixer_103.CATHMI.Current",      1,  34),#40035
# ]

UNIT_MAP = {
    "Speed": "RPM",
    "Torque": "Nm",
    "Volume": "L",
    "Temperature": "°C",
    "Power": "kW",
    "Current": "A",
}

DEFAULTS = {
    "Speed": 0.0,
    "Torque": 0.0,
    "Volume": 0.0,
    "Temperature": 0.0,
    "Power": 0.0,
    "Current": 0.0,
}

def ua_variant_type(dt: str):
    if dt.upper() == "STRING":
        return ua.VariantType.String
    if dt.upper() == "REAL":
        return ua.VariantType.Float
    return ua.VariantType.String

def ensure_folder(parent, browse_name: str, idx: int):
    """
    Create (or return) a folder named browse_name under parent using namespace index idx.
    Compatible with python-opcua versions where add_folder(idx, name) is supported.
    """
    qname = ua.QualifiedName(browse_name, idx)
    try:
        return parent.get_child(qname)
    except uaerrors.BadNoMatch:
        return parent.add_folder(idx, browse_name)

def read_modbus_register(modbus_client, slave_id, register_address):
    """Read a float from 2 Modbus registers (Big Endian)"""
    try:
        result = modbus_client.read_holding_registers(register_address, 2, unit=slave_id)
        if not result.isError():
            high, low = result.registers
            packed = struct.pack('>HH', high, low)
            value = struct.unpack('>f', packed)[0]
            return value
        else:
            print(f"Error reading registers {register_address}-{register_address+1} from slave {slave_id}: {result}")
            return 0.0
    except Exception as e:
        print(f"Exception reading Modbus: {e}")
        return 0.0

def main():
    # Initialize Security Manager
    print("="*80)
    print("Initializing OPC UA Server with Security")
    print("="*80)
    
    security_manager = ServerSecurityManager()
    
    # Check if credentials are configured
    if not security_manager.is_credentials_configured():
        print(" WARNING: Security credentials are not configured!")
        print(" Please run: python Security/OPC_SERVER_SECURITY.py")
        response = input("Continue without security? (yes/no): ").strip().lower()
        if response != "yes":
            print("Exiting...")
            return
    else:
        print(" Server security credentials loaded")
    
    # Modbus Connection
    modbus_client = ModbusTcpClient(MODBUS_HOST, port=MODBUS_PORT)
    
    print(f"\n[*] Connecting to Modbus server at {MODBUS_HOST}:{MODBUS_PORT}...")
    connection_result = modbus_client.connect()
    
    if not connection_result:
        print(" Failed to connect to Modbus server. Exiting...")
        return
    
    print(" Successfully connected to Modbus server!")
    print("=" * 80)
    
    # Initialize OPC UA server with security
    print("\n[*] Initializing OPC UA Server...")
    server = Server()
    
    # Configure security
    security_manager.configure_server_security(server)
    
    uri = "urn:asrock:test"
    idx = server.register_namespace(uri)

    # If your clients rely on ns=2 in NodeIds, it's safer to warn than crash:
    if idx != 2:
        print(f"WARNING: Registered namespace index is {idx}, but NodeIds are hardcoded with ns=2.")
        print("         If values don't appear in your client, restart to ensure ns=2 is free.")

    objects = server.get_objects_node()

    # Build hierarchy
    asrock_folder = ensure_folder(objects, "ASRock", idx)
    res0_folder   = ensure_folder(asrock_folder, "RES0", idx)

    variables_by_nodeid = {}
    node_register_map = {}  # Map node_id_str to (slave_id, register_address)

    for display_name, node_id_str, slave_id, register_address in NODES:
        nodeid = ua.NodeId.from_string(node_id_str)

        # Parse path for folder placement: ASRock.RES0.Mixer_101.CATHMI.Var ["ASRock","RES0","Mixer_101","CATHMI","Var"]
        s_part = node_id_str.split(";s=", 1)[1]
        parts = s_part.split(".")
        mixer_name = parts[2] if len(parts) >= 3 else "UnknownMixer"
        module     = parts[3] if len(parts) >= 4 else "UnknownModule"

        mixer_folder  = ensure_folder(res0_folder, mixer_name, idx)
        module_folder = ensure_folder(mixer_folder, module, idx)

        initial = DEFAULTS.get(display_name, 0.0)

        # Create unique browse name by appending mixer name to avoid collisions
        unique_browse_name = f"{display_name}_{mixer_name}"  #Speed_Mixer101
        
        # Add variable under its module folder with explicit NodeId and unique browse name
        var = module_folder.add_variable(
            nodeid,
            unique_browse_name,
            ua.Variant(initial, ua.VariantType.Float)
        )
        var.set_writable()

        # Unit property: keep it in same ns with unique NodeId string
        unit_prop_id = ua.NodeId.from_string(f"{node_id_str}.Unit")
        var.add_property(unit_prop_id, "Unit", UNIT_MAP.get(display_name, "-"))

        variables_by_nodeid[node_id_str] = var
        node_register_map[node_id_str] = (slave_id, register_address, display_name)

    server.start()
    print(f"[{datetime.now()}] OPC UA Server started at {ENDPOINT} (custom ns={idx})")
    print("=" * 80)
    print("Reading values from Modbus registers and updating OPC UA nodes...")
    print("=" * 80)

    update_interval = 1.0  # seconds
    
    try:
        while True:
            timestamp = datetime.now().strftime('%H:%M:%S')
            print(f"\n[{timestamp}] Reading Modbus Registers:")
            print("=" * 80)
            
            
            mixer_data = {"Mixer_101": {}, "Mixer_102": {}, "Mixer_103": {}}
            
            for node_id_str, var in variables_by_nodeid.items():
                if node_id_str in node_register_map:
                    slave_id, register_address, param_name = node_register_map[node_id_str]
                    
                    # Reading value from Modbus
                    modbus_value = read_modbus_register(modbus_client, slave_id, register_address)
                    
                    # Update OPC UA variable
                    var.set_value(ua.Variant(modbus_value, ua.VariantType.Float))
                    
         
                    parts = node_id_str.split('.')
                    mixer_name = parts[2] if len(parts) >= 3 else "Unknown"
                    
                    if mixer_name in mixer_data:
                        mixer_data[mixer_name][param_name] = modbus_value
            
 
            for mixer_name in ["Mixer_101", "Mixer_102", "Mixer_103"]:
                if mixer_data[mixer_name]:
                    print(f"\n{mixer_name}:")
                    for param_name in ["Speed", "Torque", "Volume", "Temperature", "Power", "Current"]:
                        if param_name in mixer_data[mixer_name]:
                            value = mixer_data[mixer_name][param_name]
                            unit = UNIT_MAP.get(param_name, "")
                            print(f"  {param_name:12s}: {value:8.2f} {unit}")
            
            print("-" * 80)
            
            time.sleep(update_interval)
            
    except KeyboardInterrupt:
        print("\nKeyboardInterrupt received. Stopping server...")
    finally:
        modbus_client.close()
        server.stop()
        print("Modbus connection closed.")
        print("OPC UA Server stopped.")

if __name__ == "__main__":
    main()