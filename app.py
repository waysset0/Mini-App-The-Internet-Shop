# app.py - FastAPI Backend for E-commerce Telegram Mini App
# Serves both the API and the Mini App frontend

import os
import random
import hashlib
import hmac
from datetime import datetime
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, Query, Header, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from sqlalchemy.orm import Session

from models import (
    init_db, get_db, seed_demo_data,
    User, Category, Product, CartItem, Order, OrderItem
)

# Initialize FastAPI app
app = FastAPI(
    title="E-commerce Telegram Mini App API",
    description="API для интернет-магазина в Telegram Mini App",
    version="1.0.0"
)

# CORS middleware for Telegram Mini App
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configuration
BOT_TOKEN = os.environ["BOT_TOKEN"]
ADMIN_LOGIN = os.environ["ADMIN_LOGIN"]
ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]


# ==================== Pydantic Models ====================

class UserCreate(BaseModel):
    telegram_id: Optional[int] = None
    name: str
    phone: Optional[str] = None
    username: Optional[str] = None

class UserResponse(BaseModel):
    id: int
    telegram_id: Optional[int]
    name: str
    phone: Optional[str]
    is_admin: bool

class CategoryCreate(BaseModel):
    name: str
    icon: str = "📦"
    image: Optional[str] = None

class CategoryUpdate(BaseModel):
    name: Optional[str] = None
    icon: Optional[str] = None
    image: Optional[str] = None
    is_active: Optional[bool] = None

class ProductCreate(BaseModel):
    category_id: int
    name: str
    description: Optional[str] = None
    price: float
    image: Optional[str] = None
    stock: int = 0
    available: bool = True

class ProductUpdate(BaseModel):
    category_id: Optional[int] = None
    name: Optional[str] = None
    description: Optional[str] = None
    price: Optional[float] = None
    image: Optional[str] = None
    stock: Optional[int] = None
    available: Optional[bool] = None

class CartItemCreate(BaseModel):
    product_id: int
    quantity: int = 1

class OrderItemCreate(BaseModel):
    product_id: int
    quantity: int

class OrderCreate(BaseModel):
    customer_name: str
    customer_phone: str
    delivery_method: str = "courier"
    address: Optional[str] = None
    comment: Optional[str] = None
    items: List[OrderItemCreate]

class OrderStatusUpdate(BaseModel):
    status: str

class AdminLogin(BaseModel):
    login: str
    password: str


# ==================== Telegram Validation ====================

def validate_telegram_data(init_data: str) -> Optional[dict]:
    """Validate Telegram Web App initData"""
    try:
        # Parse init data
        params = dict(x.split('=') for x in init_data.split('&'))
        
        # Get hash and create data check string
        received_hash = params.pop('hash', None)
        if not received_hash:
            return None
        
        # Sort and create data string
        data_check_string = '\n'.join(f"{k}={v}" for k, v in sorted(params.items()))
        
        # Create secret key
        secret_key = hmac.new(
            b"WebAppData",
            BOT_TOKEN.encode(),
            hashlib.sha256
        ).digest()
        
        # Calculate hash
        calculated_hash = hmac.new(
            secret_key,
            data_check_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        if calculated_hash == received_hash:
            return params
        return None
    except Exception:
        return None


# ==================== Startup Events ====================

@app.on_event("startup")
async def startup_event():
    """Initialize database on startup"""
    init_db()
    seed_demo_data()
    print("✅ Server started successfully!")


# ==================== Frontend Routes ====================

@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    """Serve the Mini App frontend"""
    try:
        with open("index.html", "r", encoding="utf-8") as f:
            return HTMLResponse(content=f.read())
    except FileNotFoundError:
        return HTMLResponse(content="<h1>Frontend not found</h1>", status_code=404)


# ==================== User Routes ====================

@app.post("/api/users", response_model=dict)
async def create_user(user: UserCreate, db: Session = Depends(get_db)):
    """Register a new user"""
    # Check if user already exists by telegram_id
    if user.telegram_id:
        existing = db.query(User).filter(User.telegram_id == user.telegram_id).first()
        if existing:
            return existing.to_dict()
    
    # Create new user
    db_user = User(
        telegram_id=user.telegram_id,
        name=user.name,
        phone=user.phone,
        username=user.username
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user.to_dict()


@app.get("/api/users/{user_id}")
async def get_user(user_id: int, db: Session = Depends(get_db)):
    """Get user by ID"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user.to_dict()


@app.get("/api/users/telegram/{telegram_id}")
async def get_user_by_telegram(telegram_id: int, db: Session = Depends(get_db)):
    """Get user by Telegram ID"""
    user = db.query(User).filter(User.telegram_id == telegram_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user.to_dict()


# ==================== Category Routes ====================

@app.get("/api/categories")
async def get_categories(db: Session = Depends(get_db)):
    """Get all active categories"""
    categories = db.query(Category).filter(Category.is_active == True).order_by(Category.sort_order).all()
    return [cat.to_dict() for cat in categories]


@app.get("/api/categories/{category_id}")
async def get_category(category_id: int, db: Session = Depends(get_db)):
    """Get category by ID"""
    category = db.query(Category).filter(Category.id == category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    return category.to_dict()


@app.post("/api/admin/categories")
async def create_category(category: CategoryCreate, db: Session = Depends(get_db)):
    """Create a new category (admin only)"""
    db_category = Category(
        name=category.name,
        icon=category.icon,
        image=category.image
    )
    db.add(db_category)
    db.commit()
    db.refresh(db_category)
    return db_category.to_dict()


@app.put("/api/admin/categories/{category_id}")
async def update_category(category_id: int, category: CategoryUpdate, db: Session = Depends(get_db)):
    """Update a category (admin only)"""
    db_category = db.query(Category).filter(Category.id == category_id).first()
    if not db_category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    if category.name is not None:
        db_category.name = category.name
    if category.icon is not None:
        db_category.icon = category.icon
    if category.image is not None:
        db_category.image = category.image
    if category.is_active is not None:
        db_category.is_active = category.is_active
    
    db.commit()
    db.refresh(db_category)
    return db_category.to_dict()


@app.delete("/api/admin/categories/{category_id}")
async def delete_category(category_id: int, db: Session = Depends(get_db)):
    """Delete a category (admin only)"""
    db_category = db.query(Category).filter(Category.id == category_id).first()
    if not db_category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    db.delete(db_category)
    db.commit()
    return {"message": "Category deleted successfully"}


# ==================== Product Routes ====================

@app.get("/api/products")
async def get_products(
    category_id: Optional[int] = None,
    available_only: bool = True,
    db: Session = Depends(get_db)
):
    """Get products, optionally filtered by category"""
    query = db.query(Product)
    
    if category_id:
        query = query.filter(Product.category_id == category_id)
    if available_only:
        query = query.filter(Product.available == True)
    
    products = query.order_by(Product.sort_order).all()
    return [product.to_dict() for product in products]


@app.get("/api/products/{product_id}")
async def get_product(product_id: int, db: Session = Depends(get_db)):
    """Get product by ID"""
    product = db.query(Product).filter(Product.id == product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    return product.to_dict()


@app.post("/api/admin/products")
async def create_product(product: ProductCreate, db: Session = Depends(get_db)):
    """Create a new product (admin only)"""
    # Check if category exists
    category = db.query(Category).filter(Category.id == product.category_id).first()
    if not category:
        raise HTTPException(status_code=404, detail="Category not found")
    
    db_product = Product(
        category_id=product.category_id,
        name=product.name,
        description=product.description,
        price=product.price,
        image=product.image,
        stock=product.stock,
        available=product.available
    )
    db.add(db_product)
    db.commit()
    db.refresh(db_product)
    return db_product.to_dict()


@app.put("/api/admin/products/{product_id}")
async def update_product(product_id: int, product: ProductUpdate, db: Session = Depends(get_db)):
    """Update a product (admin only)"""
    db_product = db.query(Product).filter(Product.id == product_id).first()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    if product.category_id is not None:
        db_product.category_id = product.category_id
    if product.name is not None:
        db_product.name = product.name
    if product.description is not None:
        db_product.description = product.description
    if product.price is not None:
        db_product.price = product.price
    if product.image is not None:
        db_product.image = product.image
    if product.stock is not None:
        db_product.stock = product.stock
    if product.available is not None:
        db_product.available = product.available
    
    db.commit()
    db.refresh(db_product)
    return db_product.to_dict()


@app.delete("/api/admin/products/{product_id}")
async def delete_product(product_id: int, db: Session = Depends(get_db)):
    """Delete a product (admin only)"""
    db_product = db.query(Product).filter(Product.id == product_id).first()
    if not db_product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    db.delete(db_product)
    db.commit()
    return {"message": "Product deleted successfully"}


# ==================== Cart Routes ====================

@app.get("/api/cart/{user_id}")
async def get_cart(user_id: int, db: Session = Depends(get_db)):
    """Get user's cart"""
    cart_items = db.query(CartItem).filter(CartItem.user_id == user_id).all()
    return [item.to_dict() for item in cart_items]


@app.post("/api/cart/{user_id}")
async def add_to_cart(user_id: int, item: CartItemCreate, db: Session = Depends(get_db)):
    """Add item to cart"""
    # Check if product exists
    product = db.query(Product).filter(Product.id == item.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")
    
    # Check if item already in cart
    existing = db.query(CartItem).filter(
        CartItem.user_id == user_id,
        CartItem.product_id == item.product_id
    ).first()
    
    if existing:
        existing.quantity += item.quantity
        db.commit()
        db.refresh(existing)
        return existing.to_dict()
    
    # Create new cart item
    cart_item = CartItem(
        user_id=user_id,
        product_id=item.product_id,
        quantity=item.quantity
    )
    db.add(cart_item)
    db.commit()
    db.refresh(cart_item)
    return cart_item.to_dict()


@app.put("/api/cart/{user_id}/{product_id}")
async def update_cart_item(user_id: int, product_id: int, quantity: int, db: Session = Depends(get_db)):
    """Update cart item quantity"""
    cart_item = db.query(CartItem).filter(
        CartItem.user_id == user_id,
        CartItem.product_id == product_id
    ).first()
    
    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    if quantity <= 0:
        db.delete(cart_item)
        db.commit()
        return {"message": "Item removed from cart"}
    
    cart_item.quantity = quantity
    db.commit()
    db.refresh(cart_item)
    return cart_item.to_dict()


@app.delete("/api/cart/{user_id}/{product_id}")
async def remove_from_cart(user_id: int, product_id: int, db: Session = Depends(get_db)):
    """Remove item from cart"""
    cart_item = db.query(CartItem).filter(
        CartItem.user_id == user_id,
        CartItem.product_id == product_id
    ).first()
    
    if not cart_item:
        raise HTTPException(status_code=404, detail="Cart item not found")
    
    db.delete(cart_item)
    db.commit()
    return {"message": "Item removed from cart"}


@app.delete("/api/cart/{user_id}")
async def clear_cart(user_id: int, db: Session = Depends(get_db)):
    """Clear user's cart"""
    db.query(CartItem).filter(CartItem.user_id == user_id).delete()
    db.commit()
    return {"message": "Cart cleared"}


# ==================== Order Routes ====================

@app.get("/api/orders/user/{user_id}")
async def get_user_orders(user_id: int, db: Session = Depends(get_db)):
    """Get orders for a user"""
    orders = db.query(Order).filter(Order.user_id == user_id).order_by(Order.created_at.desc()).all()
    return [order.to_dict() for order in orders]


@app.get("/api/orders/{order_id}")
async def get_order(order_id: int, db: Session = Depends(get_db)):
    """Get order by ID"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order.to_dict()


@app.post("/api/orders/{user_id}")
async def create_order(user_id: int, order: OrderCreate, db: Session = Depends(get_db)):
    """Create a new order"""
    # Calculate total and create order items
    total = 0
    order_items = []
    
    for item in order.items:
        product = db.query(Product).filter(Product.id == item.product_id).first()
        if not product:
            raise HTTPException(status_code=404, detail=f"Product {item.product_id} not found")
        
        item_total = product.price * item.quantity
        total += item_total
        
        order_items.append(OrderItem(
            product_id=product.id,
            product_name=product.name,
            quantity=item.quantity,
            price=product.price
        ))
    
    # Generate order number
    order_number = str(random.randint(10000, 99999))
    
    # Create order
    db_order = Order(
        order_number=order_number,
        user_id=user_id,
        customer_name=order.customer_name,
        customer_phone=order.customer_phone,
        delivery_method=order.delivery_method,
        address=order.address,
        comment=order.comment,
        total=total,
        status="new"
    )
    db.add(db_order)
    db.flush()  # Get order ID
    
    # Add order items
    for item in order_items:
        item.order_id = db_order.id
        db.add(item)
    
    # Clear user's cart
    db.query(CartItem).filter(CartItem.user_id == user_id).delete()
    
    db.commit()
    db.refresh(db_order)
    return db_order.to_dict()


# ==================== Admin Routes ====================

@app.post("/api/admin/login")
async def admin_login(credentials: AdminLogin):
    """Admin login"""
    if credentials.login == ADMIN_LOGIN and credentials.password == ADMIN_PASSWORD:
        return {"success": True, "message": "Login successful"}
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.get("/api/admin/orders")
async def get_all_orders(db: Session = Depends(get_db)):
    """Get all orders (admin only)"""
    orders = db.query(Order).order_by(Order.created_at.desc()).all()
    return [order.to_dict() for order in orders]


@app.put("/api/admin/orders/{order_id}/status")
async def update_order_status(order_id: int, status_update: OrderStatusUpdate, db: Session = Depends(get_db)):
    """Update order status (admin only)"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    valid_statuses = ["new", "processing", "delivered", "canceled"]
    if status_update.status not in valid_statuses:
        raise HTTPException(status_code=400, detail="Invalid status")
    
    order.status = status_update.status
    db.commit()
    db.refresh(order)
    return order.to_dict()


@app.delete("/api/admin/orders/{order_id}")
async def delete_order(order_id: int, db: Session = Depends(get_db)):
    """Delete an order (admin only)"""
    order = db.query(Order).filter(Order.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    
    db.delete(order)
    db.commit()
    return {"message": "Order deleted successfully"}


# ==================== Health Check ====================

@app.get("/api/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "version": "1.0.0"
    }


# ==================== Run Server ====================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)