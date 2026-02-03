import psycopg2
from psycopg2.extras import RealDictCursor

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "MixerDb",
    "user": "postgres",
    "password": "Vinay@123"
}

class PostgresSqlConnection:
    def __init__(self):
        self.conn = None

    def connect(self):
        self.conn = psycopg2.connect(**DB_CONFIG)
        self.conn.autocommit = False
        print("PostgreSQL connected")
        return self.conn

    def init_table(self):
        self.conn = self.connect()
        cursor = self.conn.cursor()

        # =========================
        # node_master
        # =========================
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS node_master (
            node_id SERIAL PRIMARY KEY,
            mixer_name TEXT NOT NULL,
            signal_name TEXT NOT NULL,
            opc_node_id TEXT NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)

        # =========================
        # node_last_value
        # =========================
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS node_last_value (
            id SERIAL PRIMARY KEY,
            node_id INTEGER NOT NULL UNIQUE,
            value DOUBLE PRECISION NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            CONSTRAINT fk_node
                FOREIGN KEY (node_id)
                REFERENCES node_master(node_id)
                ON DELETE CASCADE
        )
        """)

        # =========================
        # telemetry
        # =========================
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS telemetry (
            id SERIAL PRIMARY KEY,
            node_id INTEGER NOT NULL,
            value DOUBLE PRECISION NOT NULL,
            timestamp TIMESTAMP NOT NULL,
            CONSTRAINT fk_node_telemetry
                FOREIGN KEY (node_id)
                REFERENCES node_master(node_id)
                ON DELETE CASCADE
        )
        """)

        # =========================
        # machine_snapshot
        # =========================
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS machine_snapshot (
            id SERIAL PRIMARY KEY,
            timestamp TIMESTAMP NOT NULL,
            machine_id TEXT NOT NULL,
            speed DOUBLE PRECISION,
            torque DOUBLE PRECISION,
            volume DOUBLE PRECISION,
            temp DOUBLE PRECISION,
            power DOUBLE PRECISION,
            current DOUBLE PRECISION
        )
        """)

        self.conn.commit()
        cursor.close()
