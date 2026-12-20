"""Database tables for PoliSense.

These classes describe the schema only. Saving an analysis row is left
for a later feature.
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


class PolicyRecord(db.Model):
    """A headline reading waiting for an admin, or already reviewed.

    state is Pending until an admin approves, corrects, or rejects it.
    submitted_by is the user who sent it. reviewer_id and reviewed_at
    stay empty until that review.
    """

    __tablename__ = "policy_records"
    __table_args__ = (
        db.CheckConstraint(
            "state IN ('Pending', 'Approved', 'Corrected', 'Rejected')",
            name="ck_policy_records_state",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    headline_text = db.Column(db.Text, nullable=False)
    direction = db.Column(db.String(16), nullable=False)
    value = db.Column(db.Numeric(12, 2), nullable=False)
    unit = db.Column(db.String(32), nullable=False)
    change_percent = db.Column(db.Numeric(8, 2), nullable=False)
    effective_date = db.Column(db.Date, nullable=True)
    state = db.Column(db.String(16), nullable=False, default="Pending")
    submitted_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    reviewer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    reviewed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)

    submitter = db.relationship("User", foreign_keys=[submitted_by])
    reviewer = db.relationship("User", foreign_keys=[reviewer_id])

    def __repr__(self):
        return f"<PolicyRecord {self.id} {self.state}>"


class WeightRetrainRun(db.Model):
    """One retraining result for one target (transport or food).

    A run writes two rows that share run_id. accepted says whether the fit
    passed the acceptance rules in app.weights. status is ok, warning (an
    accepted fit whose holdout error is more than 10 percent worse than the
    previous accepted run for that target) or failed (the fit could not run).
    """

    __tablename__ = "weight_retrain_runs"
    __table_args__ = (
        db.CheckConstraint(
            "target IN ('transport', 'food')",
            name="ck_weight_retrain_runs_target",
        ),
        db.CheckConstraint(
            "status IN ('ok', 'warning', 'failed')",
            name="ck_weight_retrain_runs_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(db.String(32), nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=_utcnow)
    triggered_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    target = db.Column(db.String(16), nullable=False)
    accepted = db.Column(db.Boolean, nullable=False, default=False)
    factor = db.Column(db.String(16), nullable=True)
    n_train = db.Column(db.Integer, nullable=True)
    n_test = db.Column(db.Integer, nullable=True)
    slope = db.Column(db.Float, nullable=True)
    p_value = db.Column(db.Float, nullable=True)
    r_squared = db.Column(db.Float, nullable=True)
    holdout_mae_learned = db.Column(db.Float, nullable=True)
    holdout_mae_fixed = db.Column(db.Float, nullable=True)
    confidence = db.Column(db.String(16), nullable=True)
    reason = db.Column(db.String(255), nullable=False, default="")
    status = db.Column(db.String(16), nullable=False, default="ok")
    note = db.Column(db.Text, nullable=True)

    def __repr__(self):
        return f"<WeightRetrainRun {self.run_id} {self.target} accepted={self.accepted}>"
