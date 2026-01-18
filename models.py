# models.py - SQLAlchemy Database Models
# E-commerce Telegram Mini App

from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    create_engine, Column, Integer, String, Float, Boolean, 
    Text, DateTime, ForeignKey, JSON
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

Base = declarative_base()


class User(Base):
    """User model for storing customer information"""
    __tablename__ = 'users'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    telegram_id = Column(Integer, unique=True, nullable=True, index=True)
    name = Column(String(255), nullable=False)
    phone = Column(String(50), nullable=True)
    username = Column(String(255), nullable=True)
    is_admin = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    cart_items = relationship("CartItem", back_populates="user", cascade="all, delete-orphan")
    
    def to_dict(self):
        return {
            "id": self.id,
            "telegram_id": self.telegram_id,
            "name": self.name,
            "phone": self.phone,
            "username": self.username,
            "is_admin": self.is_admin,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class Category(Base):
    """Category model for product categories"""
    __tablename__ = 'categories'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(255), nullable=False)
    icon = Column(String(50), default='📦')
    image = Column(String(500), nullable=True)
    sort_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    products = relationship("Product", back_populates="category", cascade="all, delete-orphan")
    
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "icon": self.icon,
            "image": self.image,
            "sort_order": self.sort_order,
            "is_active": self.is_active,
            "product_count": len(self.products) if self.products else 0
        }


class Product(Base):
    """Product model for store items"""
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    category_id = Column(Integer, ForeignKey('categories.id', ondelete='CASCADE'), nullable=False)
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    price = Column(Float, nullable=False)
    image = Column(String(500), nullable=True)
    stock = Column(Integer, default=0)
    available = Column(Boolean, default=True)
    sort_order = Column(Integer, default=0)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    category = relationship("Category", back_populates="products")
    cart_items = relationship("CartItem", back_populates="product", cascade="all, delete-orphan")
    order_items = relationship("OrderItem", back_populates="product")
    
    def to_dict(self):
        return {
            "id": self.id,
            "category_id": self.category_id,
            "name": self.name,
            "description": self.description,
            "price": self.price,
            "image": self.image,
            "stock": self.stock,
            "available": self.available,
            "sort_order": self.sort_order
        }


class CartItem(Base):
    """Cart item model for user shopping cart"""
    __tablename__ = 'cart_items'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False)
    quantity = Column(Integer, default=1)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="cart_items")
    product = relationship("Product", back_populates="cart_items")
    
    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "product_id": self.product_id,
            "quantity": self.quantity,
            "product": self.product.to_dict() if self.product else None
        }


class Order(Base):
    """Order model for customer orders"""
    __tablename__ = 'orders'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_number = Column(String(50), unique=True, nullable=False, index=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='SET NULL'), nullable=True)
    
    # Customer info
    customer_name = Column(String(255), nullable=False)
    customer_phone = Column(String(50), nullable=False)
    
    # Delivery info
    delivery_method = Column(String(50), default='courier')  # courier, pickup
    address = Column(Text, nullable=True)
    comment = Column(Text, nullable=True)
    
    # Order details
    total = Column(Float, nullable=False)
    status = Column(String(50), default='new')  # new, processing, delivered, canceled
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    
    def to_dict(self):
        return {
            "id": self.id,
            "order_number": self.order_number,
            "user_id": self.user_id,
            "customer_name": self.customer_name,
            "customer_phone": self.customer_phone,
            "delivery_method": self.delivery_method,
            "address": self.address,
            "comment": self.comment,
            "total": self.total,
            "status": self.status,
            "items": [item.to_dict() for item in self.items] if self.items else [],
            "created_at": self.created_at.isoformat() if self.created_at else None
        }


class OrderItem(Base):
    """Order item model for items in an order"""
    __tablename__ = 'order_items'
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    order_id = Column(Integer, ForeignKey('orders.id', ondelete='CASCADE'), nullable=False)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='SET NULL'), nullable=True)
    product_name = Column(String(255), nullable=False)  # Store name in case product is deleted
    quantity = Column(Integer, nullable=False)
    price = Column(Float, nullable=False)  # Store price at time of order
    
    # Relationships
    order = relationship("Order", back_populates="items")
    product = relationship("Product", back_populates="order_items")
    
    def to_dict(self):
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_id": self.product_id,
            "product_name": self.product_name,
            "quantity": self.quantity,
            "price": self.price
        }


# Database setup
DATABASE_URL = "sqlite:////data/shop.db"
# For async: DATABASE_URL = "sqlite+aiosqlite:///./shop.db"

engine = create_engine(DATABASE_URL, echo=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Initialize database and create tables"""
    Base.metadata.create_all(bind=engine)
    print("Database initialized successfully!")


def get_db():
    """Get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed_demo_data():
    """Seed database with demo data"""
    db = SessionLocal()
    
    try:
        # Check if data already exists
        if db.query(Category).first():
            print("Demo data already exists, skipping...")
            return
        
        # Create categories
        categories = [
            Category(name="Смартфоны", icon="📱", image="https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?w=400"),
            Category(name="Ноутбуки", icon="💻", image="https://images.unsplash.com/photo-1496181133206-80ce9b88a853?w=400"),
            Category(name="Наушники", icon="🎧", image="https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=400"),
            Category(name="Часы", icon="⌚", image="https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=400"),
            Category(name="Камеры", icon="📷", image="https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=400"),
            Category(name="Аксессуары", icon="🔌", image="https://images.unsplash.com/photo-1583394838336-acd977736f90?w=400"),
        ]
        
        db.add_all(categories)
        db.commit()
        
        # Create products
        products = [
            Product(category_id=1, name="iPhone 15 Pro", description="Титановый корпус, камера 48 МП, чип A17 Pro", price=129990, image="https://images.unsplash.com/photo-1695048133142-1a20484d2569?w=400", stock=10, available=True),
            Product(category_id=1, name="Samsung Galaxy S24", description="Galaxy AI, камера 200 МП, AMOLED экран", price=89990, image="https://images.unsplash.com/photo-1610945265064-0e34e5519bbf?w=400", stock=15, available=True),
            Product(category_id=1, name="Xiaomi 14", description="Leica камера, Snapdragon 8 Gen 3", price=59990, image="https://images.unsplash.com/photo-1598327105666-5b89351aff97?w=400", stock=20, available=True),
            Product(category_id=2, name="MacBook Pro 16\"", description="M3 Pro, 18 ГБ RAM, 512 ГБ SSD", price=249990, image="https://images.unsplash.com/photo-1517336714731-489689fd1ca8?w=400", stock=5, available=True),
            Product(category_id=2, name="ASUS ROG Zephyrus", description="RTX 4070, Intel i9, 32 ГБ RAM", price=189990, image="https://images.unsplash.com/photo-1603302576837-37561b2e2302?w=400", stock=8, available=True),
            Product(category_id=3, name="AirPods Pro 2", description="Активное шумоподавление, пространственное аудио", price=24990, image="https://images.unsplash.com/photo-1600294037681-c80b4cb5b434?w=400", stock=30, available=True),
            Product(category_id=3, name="Sony WH-1000XM5", description="Лучшее шумоподавление, 30 часов работы", price=34990, image="https://images.unsplash.com/photo-1618366712010-f4ae9c647dcb?w=400", stock=12, available=True),
            Product(category_id=4, name="Apple Watch Ultra 2", description="Титановый корпус, двухчастотный GPS", price=79990, image="https://images.unsplash.com/photo-1434493789847-2f02dc6ca35d?w=400", stock=7, available=True),
            Product(category_id=5, name="Sony A7 IV", description="Полнокадровая камера, 33 МП", price=199990, image="https://images.unsplash.com/photo-1516035069371-29a1b244cc32?w=400", stock=3, available=True),
            Product(category_id=6, name="Зарядное устройство MagSafe", description="Быстрая беспроводная зарядка 15 Вт", price=4990, image="https://images.unsplash.com/photo-1609091839311-d5365f9ff1c5?w=400", stock=50, available=True),
        ]
        
        db.add_all(products)
        db.commit()
        
        # Create admin user
        admin = User(
            telegram_id=None,
            name="Администратор",
            phone="+7 (999) 123-45-67",
            username="admin",
            is_admin=True
        )
        db.add(admin)
        db.commit()
        
        print("Demo data seeded successfully!")
        
    except Exception as e:
        db.rollback()
        print(f"Error seeding data: {e}")
    finally:
        db.close()


if __name__ == "__main__":
    init_db()
    seed_demo_data()