import os
import time
import sqlite3
import logging
from datetime import datetime
from opcua import Client
from collections import defaultdict

OPCUA_URL = "opc.tcp://10.10.10.243:4840"
DB_FILE = "Mixer_data.db"
UPDATE_INTERVAL = 1


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)
    
    
def init_db(db_file: str):
    """Initialize SQLite DB and create table if not exists."""
    conn = sqlite3.connect(db_file, timeout=30)
    cursor = conn.cursor()

    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    
    cursor.execute(""" 
        CREATE TABLE IF NOT EXISTS node_master (
        node_id INTEGER PRIMARY KEY AUTOINCREMENT,
        mixer_name TEXT NOT NULL UNIQUE,
        signal_name TEXT NOT NULL UNIQUE,
        opc_node_id TEXT NOT NULL UNIQUE,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
       )
    """)


    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Mixer_signals(
            Id INTEGER PRIMARY KEY AUTOINCREMENT,
            Mixer_ID TEXT NOT NULL,
            DISPLAY_NAME TEXT NOT NULL,
            VALUE REAL NOT NULL,
            UNIT TEXT NOT NULL,
            TIMESTAMP DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute('''
      CREATE TABLE IF NOT EXISTS machine_snapshot (
      id INTEGER PRIMARY KEY AUTOINCREMENT,
      timestamp TEXT NOT NULL,
      machine_id TEXT NOT NULL,
      speed REAL,
      torque REAL,
      volume REAL,
      temp REAL,
      power REAL,
      current REAL
     )
    ''')
     
    conn.commit()
    return conn



def get_child_by_name(parent, name):
    try:
        for c in parent.get_children():
            if c.get_browse_name().Name == name:
                return c
        return None  
    except Exception as e:
        print(f"Error while browsing node '{name}': {e}")
        return None
    
def get_all_mixers(res0_node):
    mixers = {}
    for c in res0_node.get_children():
        name = c.get_browse_name().Name
        if name.startswith("Mixer_"):
            mixers[name] = c
    return mixers
    

def discover_nodes(Client):#browses all the nodes and add the data to the node master table
    nodes=[]

    try:
        root=Client.get_root_node()
        if root is None:
            print("root not found")
            

        asrock=get_child_by_name(root,"ASRock")
        if asrock is None:
            print("Asrock not found")

        res0=get_child_by_name(asrock,"RES0")
        if res0 is None:
            print("RES0 not found")

        mixers=get_all_mixers(res0)

        for mixer_name ,mixer_node in mixers.items():
            cathmi=get_child_by_name(mixer_node,"CATHMI")
            if cathmi is None:
                print("no node cathmi found")

        signals={
            c.get_browse_name().Name: c
                for c in cathmi.get_children()
        }

        for signal_name ,signal_node in signals.items():
            opc_node_id=signal_node.nodeid.to_string()


            nodes.append({
                "mixer_name":mixer_name,
                "opc_node_id":opc_node_id,
                "signal_name":signal_name
            })
        

        return nodes
    
    except Exception as e:
        print(f"Error while browsing node: {e}")
        return None


def add_node_to_db(db_cursor,nodes):
     """Insert nodes data into SQLite DB with retry logic."""
     if not nodes:
         
    

def Extract_signal_value(root_node):
    result = []

    try:
        asrock = get_child_by_name(root_node, "ASRock")
        if asrock is None:
            print("ASRock node not found")
            return []
            
        res0 = get_child_by_name(asrock, "RES0")
        if res0 is None:
            print("RES0 node not found")
            return []
            
        mixers = get_all_mixers(res0)

        for mixer_name, mixer_node in mixers.items():
            cathmi = get_child_by_name(mixer_node, "CATHMI")
            if cathmi is None:
                print(f"CATHMI not found for {mixer_name}")
                continue

            signals = {
                c.get_browse_name().Name: c
                for c in cathmi.get_children()
            }

            for _, signal_node in signals.items():
                value = signal_node.get_value()
                display_name = signal_node.get_display_name().Text
                timestamp = datetime.now()

                try:
                    unit_node = signal_node.get_child(["Unit"])
                    unit = unit_node.get_value()
                except:
                    unit = ""

                result.append({
                    "mixer_id": mixer_name,
                    "display_name": display_name,
                    "value": value,
                    "unit": unit,
                    "timestamp": timestamp
                })

        return result

    except Exception as e:
        print(f"Error while extracting values: {e}")
        import traceback
        traceback.print_exc()
        return []
    

def insert_batch(cursor, conn, data_batch, max_retries=5):
    """Insert batch data into SQLite DB with retry logic."""
    if not data_batch:
        return
    
    for attempt in range(max_retries):
        try:
            cursor.executemany("""
                INSERT INTO Mixer_signals
                (Mixer_ID, DISPLAY_NAME, VALUE, UNIT, TIMESTAMP)
                VALUES (?, ?, ?, ?, ?)
            """, data_batch)
            conn.commit()
            logging.info(f"Successfully inserted {len(data_batch)} records into database")
            return  # Success
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and attempt < max_retries - 1:
                wait_time = 0.1 * (attempt + 1)  # Exponential backoff
                logging.warning(f"Database locked, retrying in {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                logging.error(f"Failed to insert batch after {max_retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Error inserting data: {e}")
            raise


def save_snapshot_to_db(cursor, conn, data_batch, max_retries=5):
    """Insert batch data into SQLite DB with retry logic."""
    if not data_batch:
        return
    
    normalized_data=normalize_snapshot_data(data_batch)
    
    for attempt in range(max_retries):
        try:
            cursor.executemany("""
                  INSERT INTO machine_snapshot
                  (timestamp, machine_id, speed, torque, volume, temp, power, current)
                  VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                  """, normalized_data)
            conn.commit()
            logging.info(f"Successfully inserted {len(normalized_data)} records into database")
            return 
        except sqlite3.OperationalError as e:
            if "locked" in str(e).lower() and attempt < max_retries - 1:
                wait_time = 0.1 * (attempt + 1) 
                logging.warning(f"Database locked, retrying in {wait_time}s... (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
            else:
                logging.error(f"Failed to insert batch after {max_retries} attempts: {e}")
                raise
        except Exception as e:
            logging.error(f"Error inserting data: {e}")
            raise


def normalize_snapshot_data(data_batch):
    grouped = defaultdict(lambda: defaultdict(dict))

    for machine_id, signal_name, value, unit, ts in data_batch:
        signal_key = signal_name.split("_")[0].lower()
        grouped[ts][machine_id][signal_key] = value

    rows = []
    for ts, machines in grouped.items():
        for machine_id, signals in machines.items():
            rows.append((
                ts,
                machine_id,
                signals.get("speed"),
                signals.get("torque"),
                signals.get("volume"),
                signals.get("temperature"),
                signals.get("power"),
                signals.get("current"),
            ))
    return rows
     


def main():
  
    logging.info("Initializing database...")
    conn = init_db(DB_FILE)
    cursor = conn.cursor()
    
   
    logging.info(f"Connecting to OPC UA server at {OPCUA_URL}...")
    client = Client(OPCUA_URL)
    
    try:
        client.connect()
        logging.info("Successfully connected to OPC UA server")
        
        
        while True:
            try:
                
                data = Extract_signal_value(client.get_objects_node())
           
                if not data:
                    logging.warning("No data extracted from OPC UA server")
                    time.sleep(UPDATE_INTERVAL)
                    continue
            
                print("\n" + "=" * 80)
                print(f"Reading at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
                print("=" * 80)
                
                for row in data:
                 
                    print(
                        f"Mixer: {row['mixer_id']:12s} | "
                        f"Signal: {row['display_name']:15s} | "
                        f"Value: {row['value']:8.2f} {row['unit']:5s} | "
                        f"Time: {row['timestamp'].strftime('%H:%M:%S')}"
                    )
                
                #the data will be going in batches to be saved in the database so per second 18 values 3 mixer and 6 signals of that mixture 
                db_data = [
                    (
                        row['mixer_id'],
                        row['display_name'],
                        row['value'],
                        row['unit'],
                        row['timestamp'].strftime('%Y-%m-%d %H:%M:%S')
                    )
                    for row in data
                ]
                print(db_data)
                
                # Insert into database using the existing connection
                insert_batch(cursor, conn, db_data)
                save_snapshot_to_db(cursor,conn,db_data)

                print("-" * 80)
                
            except Exception as e:
                logging.error(f"Error in main loop: {e}")
                import traceback
                traceback.print_exc()
            
            time.sleep(UPDATE_INTERVAL)
            
    except KeyboardInterrupt:
        logging.info("\nKeyboardInterrupt received. Stopping client...")
    except Exception as e:
        logging.error(f"Connection error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        client.disconnect()
        conn.close()
        logging.info("Disconnected from OPC UA server and closed database")


if __name__ == "__main__":
    main()