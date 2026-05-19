from sqlalchemy import Column, Integer, String, Float, DateTime, Date, Boolean, Text, Enum, ForeignKey, Index, Numeric
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import enum
from database import Base

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(100), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(200))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    listings = relationship("Listing", back_populates="user", cascade="all, delete-orphan")
    avito_accounts = relationship("AvitoAccount", back_populates="user", cascade="all, delete-orphan")
    import_logs = relationship("ImportLog", back_populates="user", cascade="all, delete-orphan")


class AvitoAccount(Base):
    __tablename__ = "avito_accounts"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    avito_user_id = Column(String(100), unique=True)
    access_token = Column(String(500))
    refresh_token = Column(String(500))
    token_expires_at = Column(DateTime)
    is_connected = Column(Boolean, default=False)
    last_sync = Column(DateTime)
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="avito_accounts")


class Listing(Base):
    __tablename__ = "listings"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    avito_listing_id = Column(String(100))
    title = Column(String(255), nullable=False)
    description = Column(Text)
    category = Column(String(100))
    price = Column(Float)
    status = Column(String(20), default="active")
    region = Column(String(100))
    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    user = relationship("User", back_populates="listings")
    placement_services = relationship("PlacementService", back_populates="listing", cascade="all, delete-orphan")
    promotion_services = relationship("PromotionService", back_populates="listing", cascade="all, delete-orphan")
    appearance_services = relationship("AppearanceService", back_populates="listing", cascade="all, delete-orphan")
    daily_stats = relationship("DailyStat", back_populates="listing", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="listing", cascade="all, delete-orphan")
    analytics_cache = relationship("ListingAnalyticsCache", back_populates="listing", cascade="all, delete-orphan")
    revenues = relationship("ListingRevenue", back_populates="listing", cascade="all, delete-orphan")
    forecasts = relationship("ListingForecast", back_populates="listing", cascade="all, delete-orphan")
    history_summary = relationship("ListingHistorySummary", back_populates="listing", uselist=False, cascade="all, delete-orphan")

    __table_args__ = (
        Index("idx_user_status", "user_id", "status"),
    )


class PlacementService(Base):
    __tablename__ = "placement_services"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    duration_days = Column(Integer, nullable=False)
    contact_limit = Column(Integer)
    price = Column(Float, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="placement_services")


class PromotionService(Base):
    __tablename__ = "promotion_services"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    promotion_type = Column(String(50), nullable=False)
    budget = Column(Float, nullable=False)
    expected_views = Column(Integer)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="promotion_services")


class AppearanceService(Base):
    __tablename__ = "appearance_services"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    service_name = Column(String(100), nullable=False)
    price = Column(Float, nullable=False)
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="appearance_services")


class DailyStat(Base):
    __tablename__ = "daily_stats"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    date = Column(Date, nullable=False)
    organic_views = Column(Integer, default=0)
    promoted_views = Column(Integer, default=0)
    total_views = Column(Integer, default=0)
    contacts_phone = Column(Integer, default=0)
    contacts_chat = Column(Integer, default=0)
    total_contacts = Column(Integer, default=0)
    favorites = Column(Integer, default=0)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="daily_stats")

    __table_args__ = (
        Index("idx_listing_date", "listing_id", "date"),
    )


class Recommendation(Base):
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    recommendation_text = Column(Text, nullable=False)
    recommendation_type = Column(String(20), default="info")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="recommendations")


class ServiceTypeCatalog(Base):
    __tablename__ = "service_type_catalog"

    id = Column(Integer, primary_key=True)
    service_category = Column(String(50), nullable=False)
    service_name = Column(String(100), nullable=False)
    description = Column(Text)
    base_price = Column(Float)
    currency = Column(String(10), default="RUB")
    created_at = Column(DateTime, default=func.now())


class ImportLog(Base):
    __tablename__ = "import_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    import_type = Column(String(50))
    listings_count = Column(Integer, default=0)
    status = Column(String(20), default="pending")
    error_message = Column(Text)
    created_at = Column(DateTime, default=func.now())

    user = relationship("User", back_populates="import_logs")


class ListingAnalyticsCache(Base):
    __tablename__ = "listing_analytics_cache"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False, unique=True)
    total_views = Column(Integer, default=0)
    total_organic_views = Column(Integer, default=0)
    total_promoted_views = Column(Integer, default=0)
    total_contacts = Column(Integer, default=0)
    total_favorites = Column(Integer, default=0)
    total_spent = Column(Float, default=0)
    total_revenue = Column(Float, default=0)  # Новое
    roi = Column(Float, default=0)
    cpc = Column(Float, default=0)
    avg_contact_value = Column(Float, default=0)
    margin = Column(Float, default=0)  # Новое: (revenue - spent) / revenue * 100
    payback_days = Column(Float, default=0)  # Новое: дни до окупаемости
    contact_limit_reached = Column(Boolean, default=False)
    last_updated = Column(DateTime, default=func.now(), onupdate=func.now())

    listing = relationship("Listing", back_populates="analytics_cache")


class ListingRevenue(Base):
    __tablename__ = "listing_revenues"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    date = Column(Date, nullable=False)
    revenue_amount = Column(Float, nullable=False)
    deals_count = Column(Integer, default=1)
    source = Column(String(50), default="manual")
    note = Column(Text)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="revenues")

    __table_args__ = (
        Index("idx_listing_date_revenue", "listing_id", "date"),
    )


class ListingForecast(Base):
    __tablename__ = "listing_forecasts"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False)
    promotion_type = Column(String(100))
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    views_min = Column(Integer, default=0)
    views_max = Column(Integer, default=0)
    note = Column(Text)
    created_at = Column(DateTime, default=func.now())

    listing = relationship("Listing", back_populates="forecasts")

    __table_args__ = (
        Index("idx_listing_id_forecast", "listing_id"),
        Index("idx_dates_forecast", "start_date", "end_date"),
    )


class ListingHistorySummary(Base):
    """Историческое резюме для старых объявлений (Phase 4)"""
    __tablename__ = "listing_history_summaries"

    id = Column(Integer, primary_key=True)
    listing_id = Column(Integer, ForeignKey("listings.id"), nullable=False, unique=True)

    placement_cost = Column(Numeric(10, 2), default=0)
    promotion_cost = Column(Numeric(10, 2), default=0)
    appearance_cost = Column(Numeric(10, 2), default=0)

    total_revenue = Column(Numeric(10, 2), default=0)
    total_contacts = Column(Integer, default=0)
    total_views = Column(Integer, default=0)

    summary_end_date = Column(Date, nullable=False)
    note = Column(Text)

    created_at = Column(DateTime, default=func.now())
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now())

    listing = relationship("Listing", back_populates="history_summary")

    __table_args__ = (
        Index("idx_listing_id_history", "listing_id"),
        Index("idx_summary_end_date", "summary_end_date"),
    )
