import sqlite3

Database_name="Repository.db"

def get_connection():
    conn=sqlite3.connect(Database_name)
    cursor=conn.cursor() 
    
    return conn,cursor