"""Database tables for PoliSense.

These classes describe the schema only. Login, expense editing, and
impact calculations are left for later features.
"""

from datetime import datetime, timezone

from app import db


def _utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    """A login account. password_hash stores a hash, never a plain password."""

    __tablename__ = "users"
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('user', 'admin')",
            name="ck_users_role",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(16), nullable=False, default="user")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    expenses = db.relationship("Expense", back_populates="user")
    analyses = db.relationship("Analysis", back_populates="user")

    def __repr__(self):
        return f"<User {self.email}>"


class Expense(db.Model):
    """Monthly household figures for one user, in rupees."""

    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    salary = db.Column(db.Numeric(12, 2), nullable=False)
    food_cost = db.Column(db.Numeric(12, 2), nullable=False)
    transport_cost = db.Column(db.Numeric(12, 2), nullable=False)
    fuel_cost = db.Column(db.Numeric(12, 2), nullable=False)
    updated_at = db.Column(
        db.DateTime(timezone=True),
        nullable=False,
        default=_utcnow,
        onupdate=_utcnow,
    )

    user = db.relationship("User", back_populates="expenses")

    def __repr__(self):
        return f"<Expense user_id={self.user_id}>"


class Analysis(db.Model):
    """One saved petrol-price result for a user.

    Impacts are monthly amounts in rupees. change_percent is the price
    change in percentage points, such as 8.50 for a rise of 8.5%.
    severity is Low, Medium, or High.
    """

    __tablename__ = "analyses"
    __table_args__ = (
        db.CheckConstraint(
            "severity IN ('Low', 'Medium', 'High')",
            name="ck_analyses_severity",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    change_percent = db.Column(db.Numeric(6, 2), nullable=False)
    transport_impact = db.Column(db.Numeric(12, 2), nullable=False)
    food_impact = db.Column(db.Numeric(12, 2), nullable=False)
    fuel_impact = db.Column(db.Numeric(12, 2), nullable=False)
    total_impact = db.Column(db.Numeric(12, 2), nullable=False)
    severity = db.Column(db.String(16), nullable=False)

    user = db.relationship("User", back_populates="analyses")

    def __repr__(self):
        return f"<Analysis user_id={self.user_id} severity={self.severity}>"


class PetrolPrice(db.Model):
    """Official petrol price in rupees per litre on one date."""

    __tablename__ = "petrol_prices"

    id = db.Column(db.Integer, primary_key=True)
    effective_date = db.Column(db.Date, nullable=False)
    price_per_litre = db.Column(db.Numeric(8, 2), nullable=False)

    def __repr__(self):
        return f"<PetrolPrice {self.effective_date} {self.price_per_litre}>"


class CpiData(db.Model):
    """Consumer price index levels for one month.

    month is stored as a date. Use the first day of that month.
    """

    __tablename__ = "cpi_data"

    id = db.Column(db.Integer, primary_key=True)
    month = db.Column(db.Date, nullable=False)
    transport_index = db.Column(db.Numeric(8, 2), nullable=False)
    food_index = db.Column(db.Numeric(8, 2), nullable=False)

    def __repr__(self):
        return f"<CpiData {self.month}>"
