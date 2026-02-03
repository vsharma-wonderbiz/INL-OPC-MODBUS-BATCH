from DbConnection.Sql_lite_conn import get_connection



def init_tables():
        conn, cursor = get_connection()

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            name TEXT,
            email TEXT,
            Password TEXT
        )
        """)

        conn.commit()
        conn.close()
