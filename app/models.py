"""
Database models for the application.

This module contains the SQLAlchemy models used throughout the application,
including the Product model for storing product-related information and the
Admin model for authentication and user management. It also includes utility
methods for password hashing and verification, as well as automatic timestamp
handling for created and updated records.
"""

#app/models
import hashlib
from app import db
from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

class Product(db.Model):
    """
    Represents a product in the store.

    This model stores essential information about each product, including
    its name, price, category, stock availability, description, and image URL.
    Timestamps track when products are created and last updated.

    Attributes:
        id (int): Primary key identifier for the product.
        name (str): Name of the product. Cannot be null.
        price (float): Product price. Cannot be null.
        description (str): Optional long description of the product.
        stock (int): Available product stock. Defaults to 1.
        category (str): Product category (e.g., "anime", "stationery"). Cannot be null.
        image_url (str): Optional URL to the product image.
        created_at (datetime): Timestamp when the product was created.
        updated_at (datetime): Timestamp when the product was last updated.

    Returns:
        Product: An instance representing a product record in the database.
    """
    __tablename__ = 'product'

    # getting values from a db
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Float, nullable=False)
    description = db.Column(db.Text)
    stock = db.Column(db.Integer,default=1)
    category = db.Column(db.String(50), nullable=False)
    image_url = db.Column(db.String(255))

    original_price = db.Column(db.Float)
    discount_percentage = db.Column(db.Float)

    highlights = db.Column(db.Text)

    # Meesho dropshipping fields
    source_url = db.Column(db.String(500))
    meesho_price = db.Column(db.Float)
    markup_percentage = db.Column(db.Float, default=20.0)
    last_synced = db.Column(db.DateTime)
    is_imported = db.Column(db.Boolean, default=False)

    # Publishing: a draft stays out of the shop until an admin publishes it.
    # `published` is the default, so an old row keeps showing.
    slug = db.Column(db.String(120), unique=True, index=True)
    status = db.Column(db.String(20), nullable=False, default='published', index=True)
    archived_at = db.Column(db.DateTime)

    images = db.relationship('ProductImage',backref='product',lazy='dynamic',cascade='all, delete-orphan',order_by = 'ProductImage.display_order')

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    #helper function
    def __repr__(self):
        """
        Return a string representation of the product.

        Returns:
            str: Human-readable representation of the Product instance.
        """
        return f'<Product {self.name}>'
    
    @property
    def is_published(self):
        """True when a shopper may see this product."""
        return self.status == 'published'

    @property
    def has_discount(self):
        # discount activity (True/False)
        return self.original_price and self.original_price > self.price

    @property
    def discount_amount(self):
        # discount amount
        if self.has_discount:
            return self.original_price - self.price
        return 0

    @property
    def calculated_discount_percent(self):
        """
        discount percentage
        
        :param self: Description
        """
        if self.discount_percentage:
            return self.discount_percentage
        if self.has_discount:
            return int(((self.original_price - self.price) / self.original_price) * 100)
        return 0
    
    @property
    def selling_price(self):
        """The price a shopper pays. `price` is the one stored price.

        Meesho posting and sync set `price` from the supplier cost and markup.
        An admin price edit sets `price` too, so the edit is the charged price.
        """
        return self.price
    
    @property
    def primary_image(self):
        """
        Docstring for primary_image
        Return Primary Img or First img if no primary img exists
        """
        
        primary = ProductImage.query.filter_by(
            product_id = self.id,
            is_primary=True
        ).first()

        if primary:
            return primary
        
        first_image = ProductImage.query.filter_by(
            product_id=self.id
        ).order_by(ProductImage.display_order).first()

        return first_image
    
    @property
    def get_image_url(self):
        """
        Docstring for get_image_url
        to get the primary image url of primary image
        """

        primary = self.primary_image

        if primary:
            return primary.image_url
        
        return self.image_url

    @property
    def gallery_images(self):
        """All images for the gallery, primary first.

        The gallery must open on the primary image. The other images keep
        their display order.
        """
        return sorted(
            self.images.all(),
            key=lambda image: (not image.is_primary, image.display_order or 0),
        )
    
class ProductImage(db.Model):
    """
    Docstring for ProductImage
    Represent an image associated with a product.
    """

    __tablename__ = 'productImage'

    id = db.Column(db.Integer, primary_key = True)

    product_id = db.Column(db.Integer, db.ForeignKey('product.id'),nullable=False)

    display_order = db.Column(db.Integer,default=0)

    image_url = db.Column(db.String(500),nullable=False)

    is_primary = db.Column(db.Boolean,default=False)

    created_at = db.Column(db.DateTime,default = datetime.utcnow)

    def __repr__(self):
        return f'<Product Image {self.id} for product {self.product_id}>'

class StockMove(db.Model):
    """One change to the shelf count of a product.

    The shelf count (`Product.stock`) is a running total. This table keeps
    every step, so a number can always be explained: a sale, a cancel, an
    expired order, a return or a hand edit.

    `ref` names the cause, for example `order:12:sale`. One row per product
    for each ref, so the same sale cannot be counted two times.
    """

    __tablename__ = 'stock_move'

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    delta = db.Column(db.Integer, nullable=False)
    # sale, cancel, expired, return, manual
    reason = db.Column(db.String(20), nullable=False)
    ref = db.Column(db.String(60), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    product = db.relationship('Product', backref='stock_moves')

    __table_args__ = (
        db.UniqueConstraint('ref', 'product_id', name='uq_stock_move_ref_product'),
    )

    def __repr__(self):
        return f'<StockMove {self.reason} {self.delta:+d} for {self.product_id}>'


class EmailOutbox(db.Model):
    """One email queued in the database and sent later with a bounded retry.

    `event_key` names one event, for example `order:12:placed:buyer`, so a
    retry cannot queue or send the same message twice.
    """

    __tablename__ = 'email_outbox'

    id = db.Column(db.Integer, primary_key=True)
    to_address = db.Column(db.String(200), nullable=False)
    subject = db.Column(db.String(300), nullable=False)
    body = db.Column(db.Text, nullable=False)
    event_key = db.Column(db.String(120), unique=True)
    status = db.Column(db.String(20), nullable=False, default='pending', index=True)
    attempts = db.Column(db.Integer, nullable=False, default=0)
    last_error = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    sent_at = db.Column(db.DateTime)

    def __repr__(self):
        return f'<EmailOutbox {self.id} {self.status} to {self.to_address}>'


def password_tag(password_hash):
    """Short tag that changes when the password changes.

    The login id carries this tag. After a password reset the tag changes,
    so every old session fails the user loader and is logged out.
    """
    if not password_hash:
        return '0'
    return hashlib.sha256(password_hash.encode()).hexdigest()[:8]


class User(db.Model, UserMixin):
    """One account for a customer or an admin. The role tells them apart.

    `role` is `customer` or `admin`; `is_admin` checks it. `email_verified_at`
    is set by the verification link or a password reset link. `totp_secret`
    is the shared key for the 6-digit admin login code, and `totp_enabled_at`
    says the admin confirmed it once.
    """
    __tablename__ = 'users'

    ROLE_CUSTOMER = 'customer'
    ROLE_ADMIN = 'admin'

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String, unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200))
    role = db.Column(db.String(20), nullable=False, default=ROLE_CUSTOMER)
    email_verified_at = db.Column(db.DateTime)
    totp_secret = db.Column(db.String(64))
    totp_enabled_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    @property
    def is_admin(self):
        return self.role == self.ROLE_ADMIN

    @property
    def is_verified(self):
        return self.email_verified_at is not None

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        """Login id: `user_<id>_<password tag>`."""
        return f'user_{self.id}_{password_tag(self.password_hash)}'

    def __repr__(self):
        return f'<User {self.username} ({self.role})>'


class Cart(db.Model):
    """
    Represents a shopping cart for customers.
    
    Stores cart information for both guest users (session-based) and
    logged-in users (database-backed). Each cart can have multiple items.
    
    Attributes:
        id (int): Primary key identifier for the cart.
        user_id (int): Foreign key to Admin (customer) - nullable for guest carts.
        session_id (str): Session ID for guest users.
        created_at (datetime): Timestamp when the cart was created.
        updated_at (datetime): Timestamp when the cart was last updated.
    """
    __tablename__ = 'cart'

    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    session_id = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    items = db.relationship('CartItem', backref='cart', lazy='dynamic', cascade='all, delete-orphan')

    @property
    def total(self):
        """Calculate cart total from all items."""
        return sum(item.subtotal for item in self.items.all())

    @property
    def item_count(self):
        """Return total number of items in cart."""
        return sum(item.quantity for item in self.items.all())

    def __repr__(self):
        return f'<Cart {self.id} ({self.item_count} items)>'


class CartItem(db.Model):
    """
    Represents an item in a shopping cart.
    
    Attributes:
        id (int): Primary key identifier for the cart item.
        cart_id (int): Foreign key to Cart.
        product_id (int): Foreign key to Product.
        quantity (int): Quantity of the product.
        added_at (datetime): Timestamp when the item was added.
    """
    __tablename__ = 'cart_item'

    id = db.Column(db.Integer, primary_key=True)
    cart_id = db.Column(db.Integer, db.ForeignKey('cart.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    added_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    product = db.relationship('Product', backref='cart_items')

    __table_args__ = (
        db.UniqueConstraint('cart_id', 'product_id', name='uq_cart_item_cart_product'),
    )

    @property
    def subtotal(self):
        """Calculate line item subtotal."""
        return self.product.selling_price * self.quantity

    def __repr__(self):
        return f'<CartItem {self.id} x{self.quantity} of {self.product.name}>'


class Order(db.Model):
    """
    Represents a customer order.
    
    Stores order information including customer details, total amount,
    and order/payment status.
    
    Attributes:
        id (int): Primary key identifier for the order.
        order_number (str): Unique order number (e.g., ORD-1001).
        user_id (int): Foreign key to Admin (customer).
        customer_name (str): Customer name.
        customer_email (str): Customer email address.
        customer_phone (str): Customer phone number.
        total_amount (float): Order total amount.
        status (str): Order status (pending, paid, shipped, delivered, cancelled).
        payment_status (str): Payment status (unpaid, paid, failed, refunded).
        shipping_address (text): Delivery address.
        created_at (datetime): Timestamp when the order was created.
        updated_at (datetime): Timestamp when the order was last updated.
    """
    __tablename__ = 'order'

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(db.String(20), unique=True, nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    customer_name = db.Column(db.String(100), nullable=False)
    customer_email = db.Column(db.String(100), nullable=False)
    customer_phone = db.Column(db.String(20), nullable=False)
    total_amount = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='pending')
    payment_status = db.Column(db.String(20), default='unpaid')
    shipping_address = db.Column(db.Text, nullable=False)
    # COD orders do not expire as failed payments. Old rows default to COD.
    payment_method = db.Column(db.String(20), nullable=False, default='cod', server_default='cod')
    # Set once when the units are returned, so a cancel cannot return them again.
    stock_released_at = db.Column(db.DateTime)
    # Unpaid prepaid orders become `expired` and leave the action queue.
    expired_at = db.Column(db.DateTime)
    # One key per checkout form, so a retry returns the same order.
    checkout_key = db.Column(db.String(64), unique=True)
    # Dispatch estimate fixed at checkout time.
    dispatch_date = db.Column(db.Date)
    # Handoff to Meesho: one Meesho order can cover more than one shop item.
    meesho_order_number = db.Column(db.String(80))
    bought_at = db.Column(db.DateTime)
    tracking_number = db.Column(db.String(80))
    tracking_courier = db.Column(db.String(80))
    shipped_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    items = db.relationship('OrderItem', backref='order', lazy='dynamic', cascade='all, delete-orphan')

    @staticmethod
    def generate_order_number():
        """Generate a unique order number."""
        import random
        import string
        return 'ORD-' + ''.join(random.choices(string.digits, k=6))

    def __repr__(self):
        return f'<Order {self.order_number} ({self.status})>'


class OrderItem(db.Model):
    """
    Represents an item in an order.
    
    Stores a snapshot of the product at the time of order.
    
    Attributes:
        id (int): Primary key identifier for the order item.
        order_id (int): Foreign key to Order.
        product_id (int): Foreign key to Product.
        quantity (int): Quantity ordered.
        price (float): Price at the time of order.
    """
    __tablename__ = 'order_item'

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('order.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    price = db.Column(db.Float, nullable=False)
    # Product title and Meesho data at order time, so later edits do not change
    # the record.
    product_name = db.Column(db.String(200))
    meesho_sku = db.Column(db.String(80))
    meesho_price = db.Column(db.Float)
    source_url = db.Column(db.String(500))

    # Relationships
    product = db.relationship('Product', backref='order_items')

    @property
    def subtotal(self):
        """Calculate line item subtotal."""
        return self.price * self.quantity

    def __repr__(self):
        return f'<OrderItem {self.id} x{self.quantity} of {self.product.name}>'


class MeeshoProduct(db.Model):
    """One product clipped from a Meesho page, before it goes to the shop.

    The admin clips products from Meesho into this staging table. The
    Meesho page data stays here in full. A row links to the shop `Product`
    it made, so one clip is never posted twice.
    """

    __tablename__ = 'meesho_product'

    id = db.Column(db.Integer, primary_key=True)
    meesho_sku = db.Column(db.String(80), nullable=False, unique=True, index=True)
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text)
    brand = db.Column(db.String(120))
    category = db.Column(db.String(120))
    mrp = db.Column(db.Float)
    meesho_price = db.Column(db.Float)
    rating = db.Column(db.Float)
    review_count = db.Column(db.Integer)
    stock = db.Column(db.Integer, default=1)
    # Stock the linked shop product got from Meesho at the last post or push.
    posted_stock = db.Column(db.Integer)
    images_json = db.Column(db.Text)
    metadata_json = db.Column(db.Text)
    source_url = db.Column(db.String(500))
    product_id = db.Column(db.Integer, db.ForeignKey('product.id'), nullable=True)

    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    product = db.relationship('Product', backref='meesho_source')

    @property
    def images_list(self):
        """Image URLs as a list."""
        import json
        try:
            value = json.loads(self.images_json or '[]')
        except ValueError:
            return []
        return value if isinstance(value, list) else []

    @property
    def metadata_dict(self):
        """All extra Meesho data as a dict."""
        import json
        try:
            value = json.loads(self.metadata_json or '{}')
        except ValueError:
            return {}
        return value if isinstance(value, dict) else {}

    @property
    def primary_image(self):
        images = self.images_list
        return images[0] if images else None

    @property
    def is_posted(self):
        return self.product_id is not None

    def __repr__(self):
        return f'<MeeshoProduct {self.meesho_sku}>'