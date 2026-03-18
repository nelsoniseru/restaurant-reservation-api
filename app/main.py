from fastapi import FastAPI, Depends, HTTPException, status, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, date, timedelta
#hello
from app import models, schemas, crud
from app.database import engine, get_db
from app.config import settings

# Create database tables
models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Restaurant Reservation System API with full validation",
    openapi_tags=[
        {
            "name": "reservations",
            "description": "Reservation operations"
        },
        {
            "name": "tables",
            "description": "Table management"
        },
        {
            "name": "customers",
            "description": "Customer management"
        }
    ]
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, replace with specific origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root endpoint
@app.get("/")
async def root():
    return {
        "message": "Welcome to Restaurant Reservation API",
        "version": settings.VERSION,
        "docs": "/docs",
        "redoc": "/redoc"
    }

# Health check
@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat()
    }

# ==================== RESERVATION ENDPOINTS ====================

@app.post("/api/reservations", response_model=schemas.Reservation, status_code=status.HTTP_201_CREATED, tags=["reservations"])
async def create_reservation(
    reservation: schemas.ReservationCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new reservation
    
    - Validates phone number format
    - Validates reservation date and time (must be during business hours, at least 1 hour in advance)
    - Checks table availability
    - Automatically assigns a suitable table
    """
    # Check availability
    if not crud.check_availability(db, reservation.reservation_date, reservation.party_size):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No tables available for the requested time and party size"
        )
    
    # Check if reservation is within allowed advance booking period
    max_advance = datetime.now() + timedelta(days=settings.MAX_ADVANCE_DAYS)
    if reservation.reservation_date > max_advance:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Reservations can only be made up to {settings.MAX_ADVANCE_DAYS} days in advance"
        )
    
    return crud.create_reservation(db, reservation)

@app.get("/api/reservations", response_model=List[schemas.Reservation], tags=["reservations"])
async def list_reservations(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=1000),
    status: Optional[str] = Query(None, regex="^(pending|confirmed|cancelled|completed|no_show)$"),
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
    db: Session = Depends(get_db)
):
    """
    List all reservations with optional filters
    
    - skip: Number of records to skip (pagination)
    - limit: Maximum number of records to return
    - status: Filter by reservation status
    - date_from: Filter reservations from this date
    - date_to: Filter reservations until this date
    """
    return crud.get_reservations(db, skip=skip, limit=limit, status=status, date_from=date_from, date_to=date_to)

@app.get("/api/reservations/{reservation_id}", response_model=schemas.Reservation, tags=["reservations"])
async def get_reservation(
    reservation_id: int,
    db: Session = Depends(get_db)
):
    """
    Get a specific reservation by ID
    """
    reservation = crud.get_reservation(db, reservation_id)
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reservation not found"
        )
    return reservation

@app.put("/api/reservations/{reservation_id}", response_model=schemas.Reservation, tags=["reservations"])
async def update_reservation(
    reservation_id: int,
    reservation_update: schemas.ReservationUpdate,
    db: Session = Depends(get_db)
):
    """
    Update an existing reservation
    
    - Only provided fields will be updated
    - Validates any date/time changes
    """
    # Check if reservation exists
    existing = crud.get_reservation(db, reservation_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reservation not found"
        )
    
    # If changing date/time, check availability
    if reservation_update.reservation_date:
        if not crud.check_availability(db, reservation_update.reservation_date, 
                                       reservation_update.party_size or existing.party_size):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="No tables available for the new date/time"
            )
    
    updated = crud.update_reservation(db, reservation_id, reservation_update)
    return updated

@app.delete("/api/reservations/{reservation_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["reservations"])
async def delete_reservation(
    reservation_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a reservation (permanent)
    """
    deleted = crud.delete_reservation(db, reservation_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reservation not found"
        )
    return None

@app.post("/api/reservations/{reservation_id}/cancel", response_model=schemas.Reservation, tags=["reservations"])
async def cancel_reservation(
    reservation_id: int,
    db: Session = Depends(get_db)
):
    """
    Cancel a reservation (soft delete - changes status to cancelled)
    """
    reservation = crud.cancel_reservation(db, reservation_id)
    if not reservation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reservation not found"
        )
    return reservation

@app.get("/api/customers/{customer_email}/reservations", response_model=List[schemas.Reservation], tags=["reservations"])
async def get_customer_reservations(
    customer_email: str,
    db: Session = Depends(get_db)
):
    """
    Get all reservations for a specific customer by email
    """
    return crud.get_reservations_by_customer(db, customer_email)

# ==================== TABLE ENDPOINTS ====================

@app.post("/api/tables", response_model=schemas.Table, status_code=status.HTTP_201_CREATED, tags=["tables"])
async def create_table(
    table: schemas.TableCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new table
    """
    # Check if table number already exists
    existing = crud.get_table_by_number(db, table.table_number)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Table {table.table_number} already exists"
        )
    
    return crud.create_table(db, table)

@app.get("/api/tables", response_model=List[schemas.Table], tags=["tables"])
async def list_tables(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    List all tables
    """
    return crud.get_tables(db, skip=skip, limit=limit)

@app.get("/api/tables/{table_id}", response_model=schemas.Table, tags=["tables"])
async def get_table(
    table_id: int,
    db: Session = Depends(get_db)
):
    """
    Get a specific table by ID
    """
    table = crud.get_table(db, table_id)
    if not table:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Table not found"
        )
    return table

@app.put("/api/tables/{table_id}", response_model=schemas.Table, tags=["tables"])
async def update_table(
    table_id: int,
    table_update: schemas.TableUpdate,
    db: Session = Depends(get_db)
):
    """
    Update a table
    """
    updated = crud.update_table(db, table_id, table_update)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Table not found"
        )
    return updated

@app.delete("/api/tables/{table_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["tables"])
async def delete_table(
    table_id: int,
    db: Session = Depends(get_db)
):
    """
    Delete a table
    """
    deleted = crud.delete_table(db, table_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Table not found"
        )
    return None

# ==================== CUSTOMER ENDPOINTS ====================

@app.post("/api/customers", response_model=schemas.Customer, status_code=status.HTTP_201_CREATED, tags=["customers"])
async def create_customer(
    customer: schemas.CustomerCreate,
    db: Session = Depends(get_db)
):
    """
    Create a new customer
    """
    # Check if customer already exists
    existing = crud.get_customer_by_email(db, customer.email)
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer with this email already exists"
        )
    
    return crud.create_customer(db, customer)

@app.get("/api/customers", response_model=List[schemas.Customer], tags=["customers"])
async def list_customers(
    skip: int = 0,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """
    List all customers
    """
    return crud.get_customers(db, skip=skip, limit=limit)

@app.get("/api/customers/{customer_id}", response_model=schemas.Customer, tags=["customers"])
async def get_customer(
    customer_id: int,
    db: Session = Depends(get_db)
):
    """
    Get a specific customer by ID
    """
    customer = crud.get_customer(db, customer_id)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    return customer

@app.get("/api/customers/email/{email}", response_model=schemas.Customer, tags=["customers"])
async def get_customer_by_email(
    email: str,
    db: Session = Depends(get_db)
):
    """
    Get a customer by email
    """
    customer = crud.get_customer_by_email(db, email)
    if not customer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    return customer

@app.put("/api/customers/{customer_id}", response_model=schemas.Customer, tags=["customers"])
async def update_customer(
    customer_id: int,
    customer_update: schemas.CustomerUpdate,
    db: Session = Depends(get_db)
):
    """
    Update a customer
    """
    updated = crud.update_customer(db, customer_id, customer_update)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Customer not found"
        )
    return updated

# ==================== AVAILABILITY ENDPOINTS ====================

@app.post("/api/availability/check", tags=["reservations"])
async def check_availability(
    check: schemas.AvailabilityCheck,
    db: Session = Depends(get_db)
):
    """
    Check table availability for a specific date, time, and party size
    """
    if check.time:
        # Check specific time
        datetime_to_check = datetime.combine(check.date, check.time)
        is_available = crud.check_availability(db, datetime_to_check, check.party_size)
        
        return {
            "date": check.date.isoformat(),
            "time": check.time.isoformat(),
            "party_size": check.party_size,
            "available": is_available
        }
    else:
        # Get all available slots for the day
        available_slots = crud.get_available_slots(db, check.date, check.party_size)
        
        return {
            "date": check.date.isoformat(),
            "party_size": check.party_size,
            "available_slots": [slot.isoformat() for slot in available_slots],
            "total_slots_available": len(available_slots)
        }

@app.get("/api/availability/dates", tags=["reservations"])
async def get_available_dates(
    party_size: int = Query(..., ge=1, le=20),
    days_ahead: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db)
):
    """
    Get available dates for the next N days
    """
    available_dates = []
    current_date = date.today()
    
    for i in range(days_ahead):
        check_date = current_date + timedelta(days=i)
        slots = crud.get_available_slots(db, check_date, party_size)
        if slots:
            available_dates.append({
                "date": check_date.isoformat(),
                "slots_available": len(slots)
            })
    
    return {
        "party_size": party_size,
        "available_dates": available_dates
    }

# ==================== STATISTICS ENDPOINTS ====================

@app.get("/api/stats/overview", tags=["reservations"])
async def get_statistics(
    db: Session = Depends(get_db)
):
    """
    Get overview statistics
    """
    total_reservations = db.query(models.Reservation).count()
    today_reservations = db.query(models.Reservation).filter(
        models.Reservation.reservation_date >= datetime.combine(date.today(), datetime.min.time()),
        models.Reservation.reservation_date <= datetime.combine(date.today(), datetime.max.time())
    ).count()
    
    total_customers = db.query(models.Customer).count()
    total_tables = db.query(models.Table).count()
    
    return {
        "total_reservations": total_reservations,
        "today_reservations": today_reservations,
        "total_customers": total_customers,
        "total_tables": total_tables,
        "restaurant_name": settings.RESTAURANT_NAME
    }

# Run the application
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)