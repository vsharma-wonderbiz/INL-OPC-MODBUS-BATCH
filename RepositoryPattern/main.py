from DbConnection.init_db import init_tables

from Repository.IUserRepository import IUserRepository

from Services.SqlLiteUserRepository import SqlLiteUserReposiroty

from Project.UserService import UserService

def main():
    init_tables()
    
    repo=SqlLiteUserReposiroty()
    service=UserService(repo)
    
    service.register_user("vinay123@gmail.com","vinay","Vinay@123")
    print(service.list_users())
    
if __name__ == "__main__":
    main()
    