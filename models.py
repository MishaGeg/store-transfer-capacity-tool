from datetime import datetime
from hashlib import sha256

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

from catalog import BRAND_SCOPES

db = SQLAlchemy()


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    brand_scope = db.Column(db.String(20), nullable=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def password_fingerprint(self):
        return sha256(self.password_hash.encode()).hexdigest()

    def editable_pairs(self):
        if self.brand_scope is None:
            return None
        return [list(pair) for pair in BRAND_SCOPES[self.brand_scope]]

    def can_edit_pair(self, brand, segment):
        return self.brand_scope is None or (brand, segment) in BRAND_SCOPES[self.brand_scope]

    __table_args__ = (
        db.CheckConstraint(
            "role IN ('admin', 'supply_chain', 'store_manager')",
            name="check_user_role",
        ),
        db.CheckConstraint(
            "brand_scope IS NULL OR (role = 'supply_chain' AND brand_scope IN "
            "('AWLAB', 'BAMBINO', 'BATA', 'CORSO', 'SCARPIERA', 'STUDIO'))",
            name="check_user_brand_scope",
        ),
    )


class Store(db.Model):
    __tablename__ = "stores"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    type = db.Column(db.String(20), nullable=False)

    location_code = db.Column(db.String(20), nullable=True)
    total_capacity = db.Column(db.Integer, nullable=True)

    __table_args__ = (
        db.CheckConstraint("type IN ('store', 'warehouse')", name="check_store_type"),
        db.UniqueConstraint("location_code", name="uq_stores_location_code"),
        db.CheckConstraint("total_capacity >= 0", name="ck_stores_total_capacity_non_negative"),
    )


class StockSnapshot(db.Model):
    __tablename__ = "stock_snapshots"

    id = db.Column(db.Integer, primary_key=True)
    category = db.Column(db.String(20), nullable=False)
    segment = db.Column(db.String(10), nullable=False, default="ADULTS")
    quantity = db.Column(db.Integer, nullable=False)
    brand = db.Column(db.String(50), nullable=False)
    snapshot_date = db.Column(db.DateTime, nullable=False)

    store_id = db.Column(db.Integer, db.ForeignKey("stores.id"), nullable=False)

    __table_args__ = (
        db.CheckConstraint(
            "segment IN ('ADULTS', 'KIDS')", name="check_stock_snapshot_segment"
        ),
        db.UniqueConstraint(
            "store_id",
            "brand",
            "category",
            "segment",
            name="unique_stock_snapshot_store_brand_category_segment",
        ),
    )


class BrandCapacity(db.Model):
    __tablename__ = "capacities"

    id = db.Column(db.Integer, primary_key=True)
    brand = db.Column(db.String(50), nullable=False)
    segment = db.Column(db.String(10), nullable=False)
    capacity = db.Column(db.Integer, nullable=False)

    store_id = db.Column(db.Integer, db.ForeignKey("stores.id"), nullable=False)

    __table_args__ = (
        db.UniqueConstraint(
            "store_id", "brand", "segment", name="unique_brand_capacity_store_id_brand_segment"
        ),
        db.CheckConstraint(
            "segment IN ('ADULTS', 'KIDS')", name="check_capacity_segment"
        ),
    )


class PlannedTransfer(db.Model):
    __tablename__ = "transfers"

    id = db.Column(db.Integer, primary_key=True)
    brand = db.Column(db.String(50), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    segment = db.Column(db.String(10), nullable=False, default="ADULTS")
    submitted_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    from_store_id = db.Column(db.Integer, db.ForeignKey("stores.id"), nullable=False)
    to_store_id = db.Column(db.Integer, db.ForeignKey("stores.id"), nullable=False)

    __table_args__ = (
        db.CheckConstraint(
            "from_store_id != to_store_id", name="ck_transfer_different_stores"
        ),
        db.CheckConstraint("quantity > 0", name="ck_transfer_positive_quantity"),
        db.CheckConstraint(
            "segment IN ('ADULTS', 'KIDS')", name="check_transfer_segment"
        ),
    )
