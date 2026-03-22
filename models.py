from utils.extensions import db
from sqlalchemy.orm import Mapped,mapped_column,relationship
from sqlalchemy import Integer, String, Text, DateTime, Enum, ForeignKey,Time
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime,time
from typing import List



class EmailCode(db.Model):
    __tablename__ = 'email_code'
    id : Mapped[int] = mapped_column(Integer, primary_key=True,autoincrement=True)
    code : Mapped[str] = mapped_column(String(10))
    email : Mapped[str] = mapped_column(String(100))
    create_time : Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class User(db.Model):
    __tablename__ = 'user'
    id:Mapped[int] = mapped_column(Integer, primary_key=True,autoincrement=True)
    username:Mapped[str] = mapped_column(String(50))
    _password:Mapped[str] = mapped_column(String(200))
    role:Mapped[str] = mapped_column(Enum('ADMIN','USER'),default='USER')
    email:Mapped[str] = mapped_column(String(100))

    reservations: Mapped[List["Reservation"]] = relationship(
        "Reservation",
        back_populates="user",
        foreign_keys="Reservation.user_id"
    )
    feedbacks: Mapped[List["Feedback"]] = relationship(
        "Feedback",
        back_populates="user",
        foreign_keys="Feedback.user_id"
    )
    approvals: Mapped[List["Reservation"]] = relationship(
        "Reservation",
        back_populates="approver",
        foreign_keys="Reservation.approved_by"
    )


#装饰器
#把password变成只读属性，对外暴露password接口，但实际读取的是私有属性 _password
    @property
    def password(self):
        return self._password

    @password.setter
    def password(self,raw_password):
        self._password = generate_password_hash(raw_password)

    def check_password(self,raw_password):
        return check_password_hash(self._password,raw_password)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)



class Meeting_room(db.Model):
    __tablename__ = 'meeting_room'
    id:Mapped[int] = mapped_column(Integer, primary_key=True,autoincrement=True)
    room_name:Mapped[str] = mapped_column(String(100))
    capacity: Mapped[int] = mapped_column(Integer)
    location: Mapped[str] = mapped_column(String(100))
    content:Mapped[str] = mapped_column(Text)
    floor: Mapped[str] = mapped_column(Enum('一楼','二楼','三楼'), nullable=True)
    equipment:Mapped[str] = mapped_column(String(200))
    opening_time:Mapped[time] = mapped_column(Time)
    closing_time:Mapped[time] = mapped_column(Time)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)


    reservations: Mapped[List["Reservation"]] = relationship(
        "Reservation",
        back_populates="room",
        foreign_keys="Reservation.room_id"
)


# ============ 预订表 ============
class Reservation(db.Model):
    __tablename__ = 'reservation'
    id:Mapped[int] = mapped_column(Integer, primary_key=True,autoincrement=True)
    user_id:Mapped[int] = mapped_column(Integer,ForeignKey('user.id'))
    room_id:Mapped[int] = mapped_column(Integer,ForeignKey('meeting_room.id'))
    room_name:Mapped[str] = mapped_column(String(100))
    start_time:Mapped[datetime] = mapped_column(DateTime)
    end_time:Mapped[datetime] = mapped_column(DateTime)
    status:Mapped[str] = mapped_column(Enum('PENDING','BOOKED','CANCELLED','REJECTED'))
    title: Mapped[str] = mapped_column(String(100), nullable=True)
    purpose: Mapped[str] = mapped_column(String(200), nullable=True)
    phone: Mapped[str] = mapped_column(String(20))
    note: Mapped[str] = mapped_column(Text, nullable=True)
    equipment_req: Mapped[str] = mapped_column(String(200), nullable=True)
    participants: Mapped[int] = mapped_column(Integer)

    approved_by: Mapped[int] = mapped_column(ForeignKey('user.id'),nullable=True)
    approved_at: Mapped[datetime] = mapped_column(nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime,default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(default=datetime.now, onupdate=datetime.now)


    user: Mapped['User'] = relationship('User', back_populates='reservations',foreign_keys='Reservation.user_id')
    room: Mapped['Meeting_room'] = relationship('Meeting_room', back_populates='reservations',foreign_keys='Reservation.room_id')
    approver: Mapped['User'] = relationship('User', back_populates="approvals",foreign_keys='Reservation.approved_by')


# ============ 反馈表 ============
class Feedback(db.Model):
    __tablename__ = 'feedback'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('user.id'), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    type: Mapped[str] = mapped_column(Enum('ROOM','SYSTEM','EQUIPMENT'))
    status: Mapped[str] = mapped_column(Enum('PENDING','PROCESSED'), default='PENDING')
    admin_reply: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    processed_at: Mapped[datetime] = mapped_column(nullable=True)

    # 双向关系
    user: Mapped["User"] = relationship("User",back_populates="feedbacks",foreign_keys='Feedback.user_id')