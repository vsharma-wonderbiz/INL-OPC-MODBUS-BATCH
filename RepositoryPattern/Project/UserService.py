from Repository.IUserRepository import IUserRepository

class UserService:
    
    def __init__(self,repo:IUserRepository):
        self.repo=repo
        
        
    def register_user(self,email,username,password):
        if "@" not in email:
            raise ValueError("Invaloid Error")
        
        if len(password)<8:
            raise ValueError("The length of the password must be 8 to 15 character")
        
        self.repo.create_user(username,email,password)
        
        
    def list_users(self):
        return self.repo.get_all_users()