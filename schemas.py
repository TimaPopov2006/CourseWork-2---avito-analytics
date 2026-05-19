from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional, List
from datetime import date, datetime

# Auth
class UserRegister(BaseModel):
    username: str
    email: EmailStr
    password: str
    full_name: Optional[str] = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    full_name: Optional[str]
    is_active: bool


# Listings
class PlacementServiceSchema(BaseModel):
    duration_days: int
    contact_limit: Optional[int] = None
    price: float
    start_date: date
    end_date: date

    model_config = ConfigDict(from_attributes=True)


class PromotionServiceSchema(BaseModel):
    promotion_type: str
    budget: float
    expected_views: Optional[int] = None
    start_date: date
    end_date: date

    model_config = ConfigDict(from_attributes=True)


class AppearanceServiceSchema(BaseModel):
    service_name: str
    price: float
    start_date: date
    end_date: date

    model_config = ConfigDict(from_attributes=True)


class ListingCreate(BaseModel):
    title: str
    description: Optional[str] = None
    category: str
    price: float
    region: Optional[str] = None


class ListingAddServices(BaseModel):
    placement: Optional[PlacementServiceSchema] = None
    promotions: Optional[List[PromotionServiceSchema]] = None
    appearance: Optional[List[AppearanceServiceSchema]] = None


class ListingResponse(BaseModel):
    id: int
    title: str
    price: float
    category: str
    status: str
    region: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ListingDetailResponse(ListingResponse):
    description: Optional[str]
    placement_services: List[PlacementServiceSchema]
    promotion_services: List[PromotionServiceSchema]
    appearance_services: List[AppearanceServiceSchema]

    model_config = ConfigDict(from_attributes=True)


# Analytics
class DailyStatSchema(BaseModel):
    date: date
    organic_views: int = 0
    promoted_views: int = 0
    contacts_phone: int = 0
    contacts_chat: int = 0
    favorites: int = 0

    model_config = ConfigDict(from_attributes=True)


class ListingAnalyticsSummary(BaseModel):
    listing_id: int
    total_views: int
    total_organic_views: int
    total_promoted_views: int
    total_contacts: int
    total_favorites: int
    total_spent: float
    roi: float
    cpc: float

    model_config = ConfigDict(from_attributes=True)


class RecommendationSchema(BaseModel):
    id: int
    recommendation_text: str
    recommendation_type: str
    is_read: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DashboardSummary(BaseModel):
    total_spent: float
    total_listings: int
    total_contacts: int
    avg_roi: float
    top_listings: List[dict]

    model_config = ConfigDict(from_attributes=True)


# Авито интеграция
class AvitoConnectRequest(BaseModel):
    access_token: str
    refresh_token: Optional[str] = None


class AvitoImportRequest(BaseModel):
    import_type: str = "all"


# Доходы (новое)
class RevenueCreate(BaseModel):
    date: date
    revenue_amount: float
    deals_count: int = 1
    source: str = "manual"
    note: Optional[str] = None


class RevenueResponse(RevenueCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    listing_id: int
    created_at: datetime


# Матрица объявлений (новое)
class ListingMatrixRow(BaseModel):
    id: int
    title: str
    price: float
    total_spent: float
    total_revenue: float
    total_contacts: int
    roi: float
    margin: float
    cpc: float
    payback_days: Optional[float]


# Сравнение эффективности услуг (новое)
class ServiceEfficiencyRow(BaseModel):
    service_type: str
    service_name: str
    total_spent: float
    total_contacts: int
    avg_cpc: float
    avg_roi: float
    listings_count: int


# Прогнозы просмотров (Phase 3)
class ForecastCreate(BaseModel):
    promotion_type: str
    start_date: date
    end_date: date
    views_min: int
    views_max: int
    note: Optional[str] = None


class ForecastResponse(ForecastCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    listing_id: int
    created_at: datetime


# Историческое резюме (Phase 4)
class HistorySummaryCreate(BaseModel):
    placement_cost: float = 0
    promotion_cost: float = 0
    appearance_cost: float = 0
    total_revenue: float
    total_contacts: int = 0
    total_views: int = 0
    summary_end_date: date
    note: Optional[str] = None


class HistorySummaryResponse(HistorySummaryCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    listing_id: int
    created_at: datetime
    updated_at: datetime
