from abc import ABC, abstractmethod

class IUserRepository(ABC):#here ABC is the base class measn the child class hape to implemet all the method
    
    @abstractmethod
    def create_user(self,name,email,password):
        pass
    
    @abstractmethod
    def get_all_users(self):
        pass