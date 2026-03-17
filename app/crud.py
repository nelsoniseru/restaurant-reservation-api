from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, between
from datetime import datetime, timedelta, date
from typing import List, Optional
from app import models, schemas

# Reservation CRUD operations
def get_reservation(db: Session, reservation_id: int):
    return db.query(models.Reservation).filter(models.Reservation.id == reservation_id).first()

def get_reservations(
    db: Session, 
    skip: int = 0, 
    limit: int = 100,
    status: Optional[str] = None,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None
):
    query = db.query(models.Reservation)
    
    if status:
        query = query.filter(models.Reservation.status == status)
    
    if date_from:
        query = query.filter(models.Reservation.reservation_date >= date_from)
    
    if date_to:
        query = query.filter(models.Reservation.reservation_date <= date_to)
    
    return query.order_by(models.Reservation.reservation_date.desc()).offset(skip).limit(limit).all()

def get_reservations_by_customer(db: Session, customer_email: str):
    return db.query(models.Reservation).filter(
        models.Reservation.customer_email == customer_email
    ).order_by(models.Reservation.reservation_date.desc()).all()

def get_reservations_by_date(db: Session, target_date: date):
    start_date = datetime.combine(target_date, datetime.min.time())
    end_date = datetime.combine(target_date, datetime.max.time())
    
    return db.query(models.Reservation).filter(
        between(models.Reservation.reservation_date, start_date, end_date)
    ).all()

def create_reservation(db: Session, reservation: schemas.ReservationCreate):
    # Check if customer exists, if not create new customer
    customer = db.query(models.Customer).filter(
        models.Customer.email == reservation.customer_email
    ).first()
    
    if not customer:
        customer = models.Customer(
            name=reservation.customer_name,
            email=reservation.customer_email,
            phone=reservation.customer_phone
        )
        db.add(customer)
        db.commit()
        db.refresh(customer)
    
    # Create reservation
    db_reservation = models.Reservation(
        customer_name=reservation.customer_name,
        customer_email=reservation.customer_email,
        customer_phone=reservation.customer_phone,
        reservation_date=reservation.reservation_date,
        party_size=reservation.party_size,
        special_requests=reservation.special_requests
    )
    
    # Assign a table automatically
    table = assign_table(db, reservation.reservation_date, reservation.party_size)
    if table:
        db_reservation.table_number = table.table_number
    
    db.add(db_reservation)
    db.commit()
    db.refresh(db_reservation)
    
    # Update customer total visits
    if customer:
        customer.total_visits += 1
        db.commit()
    
    return db_reservation

def update_reservation(db: Session, reservation_id: int, reservation_update: schemas.ReservationUpdate):
    db_reservation = get_reservation(db, reservation_id)
    if db_reservation:
        update_data = reservation_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_reservation, field, value)
        db.commit()
        db.refresh(db_reservation)
    return db_reservation

def delete_reservation(db: Session, reservation_id: int):
    db_reservation = get_reservation(db, reservation_id)
    if db_reservation:
        db.delete(db_reservation)
        db.commit()
    return db_reservation

def cancel_reservation(db: Session, reservation_id: int):
    db_reservation = get_reservation(db, reservation_id)
    if db_reservation:
        db_reservation.status = models.ReservationStatus.CANCELLED
        db.commit()
        db.refresh(db_reservation)
    return db_reservation

# Table CRUD operations
def get_table(db: Session, table_id: int):
    return db.query(models.Table).filter(models.Table.id == table_id).first()

def get_table_by_number(db: Session, table_number: int):
    return db.query(models.Table).filter(models.Table.table_number == table_number).first()

def get_tables(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Table).offset(skip).limit(limit).all()

def create_table(db: Session, table: schemas.TableCreate):
    db_table = models.Table(
        table_number=table.table_number,
        capacity=table.capacity,
        location=table.location
    )
    db.add(db_table)
    db.commit()
    db.refresh(db_table)
    return db_table

def update_table(db: Session, table_id: int, table_update: schemas.TableUpdate):
    db_table = get_table(db, table_id)
    if db_table:
        update_data = table_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_table, field, value)
        db.commit()
        db.refresh(db_table)
    return db_table

def delete_table(db: Session, table_id: int):
    db_table = get_table(db, table_id)
    if db_table:
        db.delete(db_table)
        db.commit()
    return db_table

# Customer CRUD operations
def get_customer(db: Session, customer_id: int):
    return db.query(models.Customer).filter(models.Customer.id == customer_id).first()

def get_customer_by_email(db: Session, email: str):
    return db.query(models.Customer).filter(models.Customer.email == email).first()

def get_customers(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.Customer).offset(skip).limit(limit).all()

def create_customer(db: Session, customer: schemas.CustomerCreate):
    db_customer = models.Customer(
        name=customer.name,
        email=customer.email,
        phone=customer.phone,
        favorite_table=customer.favorite_table,
        notes=customer.notes
    )
    db.add(db_customer)
    db.commit()
    db.refresh(db_customer)
    return db_customer

def update_customer(db: Session, customer_id: int, customer_update: schemas.CustomerUpdate):
    db_customer = get_customer(db, customer_id)
    if db_customer:
        update_data = customer_update.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(db_customer, field, value)
        db.commit()
        db.refresh(db_customer)
    return db_customer

# Availability and assignment functions
def check_availability(db: Session, reservation_datetime: datetime, party_size: int) -> bool:
    """Check if there's an available table for the given time and party size"""
    
    # Get all tables that can accommodate the party size
    suitable_tables = db.query(models.Table).filter(
        models.Table.capacity >= party_size,
        models.Table.status == models.TableStatus.AVAILABLE
    ).all()
    
    if not suitable_tables:
        return False
    
    # Check if any of these tables are available at the requested time
    # Consider reservations 2 hours before and after
    check_start = reservation_datetime - timedelta(hours=2)
    check_end = reservation_datetime + timedelta(hours=2)
    
    # Get all reservations during this time window
    existing_reservations = db.query(models.Reservation).filter(
        and_(
            models.Reservation.reservation_date >= check_start,
            models.Reservation.reservation_date <= check_end,
            models.Reservation.status.in_(['confirmed', 'pending'])
        )
    ).all()
    
    # Count reservations per table
    reserved_tables = set([r.table_number for r in existing_reservations if r.table_number])
    
    # Check if any suitable table is not reserved
    available_tables = [t for t in suitable_tables if t.table_number not in reserved_tables]
    
    return len(available_tables) > 0

def assign_table(db: Session, reservation_datetime: datetime, party_size: int):
    """Assign an available table for the reservation"""
    
    suitable_tables = db.query(models.Table).filter(
        models.Table.capacity >= party_size,
        models.Table.status == models.TableStatus.AVAILABLE
    ).all()
    
    if not suitable_tables:
        return None
    
    check_start = reservation_datetime - timedelta(hours=2)
    check_end = reservation_datetime + timedelta(hours=2)
    
    existing_reservations = db.query(models.Reservation).filter(
        and_(
            models.Reservation.reservation_date >= check_start,
            models.Reservation.reservation_date <= check_end,
            models.Reservation.status.in_(['confirmed', 'pending'])
        )
    ).all()
    
    reserved_tables = set([r.table_number for r in existing_reservations if r.table_number])
    
    # Find the smallest suitable table available
    available_tables = [t for t in suitable_tables if t.table_number not in reserved_tables]
    if available_tables:
        # Return the smallest table that fits (optimize table usage)
        return min(available_tables, key=lambda t: t.capacity)
    
    return None

def get_available_slots(db: Session, check_date: date, party_size: int) -> List[datetime]:
    """Get all available time slots for a given date and party size"""
    
    available_slots = []
    start_time = datetime.combine(check_date, datetime.strptime("11:00", "%H:%M").time())
    end_time = datetime.combine(check_date, datetime.strptime("22:00", "%H:%M").time())
    
    # Check every 30 minutes
    current_slot = start_time
    while current_slot <= end_time:
        if check_availability(db, current_slot, party_size):
            available_slots.append(current_slot)
        current_slot += timedelta(minutes=30)
    
    return available_slots