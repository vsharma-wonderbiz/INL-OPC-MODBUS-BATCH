from Repository.IUserRepository import IUserRepository
from DbConnection.Sql_lite_conn import get_connection

class SqlLiteUserReposiroty(IUserRepository):
    
    def create_user(self, name, email):
       conn,cursor=get_connection()
       cursor.execute(
            "INSERT INTO users (name, email) VALUES (?, ?)",
            (name, email)
       )
       conn.commit()
       conn.close()
       
    
    
    def get_all_users(self):
        conn,cursor=get_connection()
        cursor.execute("SELECT id, name, email FROM users")
        users=cursor.fetchall()
        conn.close()
        return users