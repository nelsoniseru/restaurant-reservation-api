from pydantic import BaseModel, Field, EmailStr, validator, ConfigDict
from datetime import datetime, date, time
from typing import Optional, List
from enum import Enum
import re

class ReservationStatus(str, Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"
    COMPLETED = "completed"
    NO_SHOW = "no_show"

class TableStatus(str, Enum):
    AVAILABLE = "available"
    OCCUPIED = "occupied"
    RESERVED = "reserved"
    MAINTENANCE = "maintenance"

# Base Reservation Schemas
class ReservationBase(BaseModel):
    customer_name: str = Field(..., min_length=2, max_length=100, description="Customer full name")
    customer_email: EmailStr = Field(..., description="Customer email address")
    customer_phone: str = Field(..., min_length=10, max_length=20, description="Customer phone number")
    reservation_date: datetime = Field(..., description="Reservation date and time")
    party_size: int = Field(..., ge=1, le=20, description="Number of people (1-20)")
    special_requests: Optional[str] = Field(None, max_length=500, description="Special requests or notes")

    @validator('customer_phone')
    def validate_phone(cls, v):
        # Remove any non-digit characters
        phone = re.sub(r'\D', '', v)
        if len(phone) < 10 or len(phone) > 15:
            raise ValueError('Phone number must have between 10 and 15 digits')
        
        # Check if it's a valid phone number format
        phone_pattern = re.compile(r'^\+?[1-9]\d{1,14}$')
        if not phone_pattern.match(phone):
            raise ValueError('Invalid phone number format. Use international format (e.g., +1234567890)')
        return v

    @validator('reservation_date')
    def validate_reservation_date(cls, v):
        if v < datetime.now():
            raise ValueError('Reservation date cannot be in the past')
        
        # Check if within business hours (11 AM to 10 PM)
        if v.hour < 11 or v.hour >= 22:
            raise ValueError('Reservations are only available from 11:00 AM to 10:00 PM')
        
        # Check if it's at least 1 hour in advance
        min_advance = datetime.now() + timedelta(hours=1)
        if v < min_advance:
            raise ValueError('Reservations must be made at least 1 hour in advance')
        
        return v

class ReservationCreate(ReservationBase):
    pass

class ReservationUpdate(BaseModel):
    customer_name: Optional[str] = Field(None, min_length=2, max_length=100)
    customer_email: Optional[EmailStr] = None
    customer_phone: Optional[str] = Field(None, min_length=10, max_length=20)
    reservation_date: Optional[datetime] = None
    party_size: Optional[int] = Field(None, ge=1, le=20)
    special_requests: Optional[str] = Field(None, max_length=500)
    status: Optional[ReservationStatus] = None

    @validator('customer_phone')
    def validate_phone(cls, v):
        if v is not None:
            phone = re.sub(r'\D', '', v)
            if len(phone) < 10 or len(phone) > 15:
                raise ValueError('Phone number must have between 10 and 15 digits')
        return v

class Reservation(ReservationBase):
    id: int
    status: ReservationStatus
    table_number: Optional[int] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

# Table Schemas
class TableBase(BaseModel):
    table_number: int = Field(..., ge=1, description="Table number")
    capacity: int = Field(..., ge=1, le=12, description="Maximum capacity")
    location: Optional[str] = Field(None, max_length=50, description="Table location")

class TableCreate(TableBase):
    pass

class TableUpdate(BaseModel):
    capacity: Optional[int] = Field(None, ge=1, le=12)
    location: Optional[str] = Field(None, max_length=50)
    status: Optional[TableStatus] = None

class Table(TableBase):
    id: int
    status: TableStatus
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Customer Schemas
class CustomerBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(..., min_length=10, max_length=20)
    favorite_table: Optional[int] = None
    notes: Optional[str] = Field(None, max_length=500)

class CustomerCreate(CustomerBase):
    pass

class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=100)
    email: Optional[EmailStr] = None
    phone: Optional[str] = Field(None, min_length=10, max_length=20)
    favorite_table: Optional[int] = None
    notes: Optional[str] = Field(None, max_length=500)

class Customer(CustomerBase):
    id: int
    total_visits: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

# Availability Schemas
class AvailabilityCheck(BaseModel):
    date: date
    time: Optional[time] = None
    party_size: int = Field(..., ge=1, le=20)

class AvailableSlot(BaseModel):
    datetime: datetime
    tables_available: int

# Response Schemas
class ReservationResponse(BaseModel):
    success: bool
    message: str
    data: Optional[Reservation] = None

class ReservationListResponse(BaseModel):
    success: bool
    total: int
    data: List[Reservation]

# Import for validator
from datetime import timedelta