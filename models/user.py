from models import  Base
from sqlalchemy.orm import mapped_column,Mapped
from sqlalchemy import Column, Integer, String, DateTime, Boolean
from pwdlib import PasswordHash
from datetime import datetime
password_hash = PasswordHash.recommended()

class User(Base):
    __tablename__ = 'user'
    id:Mapped[int] = mapped_column(Integer, primary_key=True,autoincrement=True)
    email:Mapped[str] = mapped_column(String(100),unique=True)
    username:Mapped[str] = mapped_column(String(100))
    _password:Mapped[str] = mapped_column(String(200))
    is_admin:Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default="0")
    is_active:Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default="1")

    # *args.能接收任意多个、不带名字的值,**kwargs 能接收任意多个、带名字的值
    def __init__(self, *args,**kwargs):
        password = kwargs.pop('password',None)
        super().__init__(*args,**kwargs)
        if password:
            # self.password 会自动调用@password.setter 下面的函数，实现加密，自动存到 self._password。这是property 的官方规则
            self.password = password
    @property
    def password(self):
        return self._password

    @password.setter
    def password(self,password):
       self._password =  password_hash.hash(password)


    def check_password(self,password):
        return password_hash.verify(password,self._password)

class EmailCode(Base):
    __tablename__ = 'email_code'
    id:Mapped[int] = mapped_column(Integer,primary_key=True,autoincrement=True)
    email:Mapped[str] = mapped_column(String(100),unique=True)
    code:Mapped[str] = mapped_column(String(100))
    created_time:Mapped[datetime] = mapped_column(DateTime,default=datetime.now())

