from fastapi import FastAPI, Depends, HTTPException, status, Form, File, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, StreamingResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime, timedelta, date
import os
import io
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from database import get_db, engine, Base
from models import User, Listing, PlacementService, PromotionService, AppearanceService, DailyStat, ListingRevenue, ListingForecast, ListingHistorySummary
from schemas import (
    UserRegister, UserLogin, UserResponse, ListingCreate, ListingResponse,
    ListingDetailResponse, DailyStatSchema, AvitoConnectRequest, AvitoImportRequest,
    PlacementServiceSchema, PromotionServiceSchema, AppearanceServiceSchema,
    RevenueCreate, RevenueResponse, ForecastCreate, ForecastResponse,
    HistorySummaryCreate, HistorySummaryResponse
)
from auth import (
    get_current_user, authenticate_user, create_access_token, get_password_hash,
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from analytics import (
    calculate_listing_analytics, generate_recommendations, get_dashboard_summary,
    get_listing_daily_data, get_revenue_vs_expenses_chart, get_service_efficiency_stats,
    get_listings_matrix, get_listing_break_even_data, get_listing_cpc_trend,
    get_listing_conversion_funnel, get_listing_forecast_comparison, get_listing_active_services,
    is_old_listing, get_listing_history_summary, create_listing_history_summary,
    delete_listing_history_summary
)
from avito_service import (
    save_avito_token, save_avito_token_with_keys, sync_avito_listings, get_access_token
)
from models import AvitoAccount

# Создать таблицы
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Avito Analytics",
    description="Аналитическая система для оценки эффективности платных услуг Авито",
    version="1.0.0"
)

# Создать папки для статики, если не существуют
os.makedirs("static/css", exist_ok=True)
os.makedirs("static/js", exist_ok=True)
os.makedirs("templates", exist_ok=True)

# Подмонтировать статику
try:
    app.mount("/static", StaticFiles(directory="static"), name="static")
except:
    pass


# ============= СТРАНИЦЫ (HTML) =============

@app.get("/", response_class=HTMLResponse)
async def root():
    # Редиректить на дашборд, клиент проверит авторизацию в JS
    return RedirectResponse(url="/dashboard")


@app.get("/login", response_class=HTMLResponse)
async def login_page():
    return load_template("login.html")


@app.get("/register", response_class=HTMLResponse)
async def register_page():
    return load_template("register.html")


@app.get("/dashboard", response_class=HTMLResponse)
async def dashboard():
    return load_template("dashboard.html")


@app.get("/listings", response_class=HTMLResponse)
async def listings_page():
    return load_template("listings.html")


@app.get("/listings/add", response_class=HTMLResponse)
async def listings_add_page():
    return load_template("listing_add.html")


@app.get("/listings/{listing_id}", response_class=HTMLResponse)
async def listing_detail_page(listing_id: int):
    return load_template("listing_detail.html")


# ============= API: Авторизация =============

@app.post("/api/auth/register")
async def register(user_data: UserRegister, db: Session = Depends(get_db)):
    existing = db.query(User).filter(
        (User.email == user_data.email) | (User.username == user_data.username)
    ).first()

    if existing:
        raise HTTPException(status_code=400, detail="Email или username уже зарегистрирован")

    user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=get_password_hash(user_data.password),
        full_name=user_data.full_name
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    access_token = create_access_token(
        data={"sub": user.id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse.model_validate(user)
    }


@app.post("/api/auth/login")
async def login(user_data: UserLogin, db: Session = Depends(get_db)):
    user = authenticate_user(db, user_data.email, user_data.password)

    if not user:
        raise HTTPException(status_code=401, detail="Неверный email или пароль")

    access_token = create_access_token(
        data={"sub": user.id},
        expires_delta=timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse.model_validate(user)
    }


# ============= API: Объявления =============

@app.get("/api/listings")
async def get_listings(
    status_filter: str = "active",
    limit: int = 20,
    offset: int = 0,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    query = db.query(Listing).filter(Listing.user_id == current_user.id)

    if status_filter != "all":
        query = query.filter(Listing.status == status_filter)

    total = query.count()
    listings = query.limit(limit).offset(offset).all()

    result = []
    for listing in listings:
        analytics = calculate_listing_analytics(db, listing.id)
        result.append({
            "id": listing.id,
            "title": listing.title,
            "price": listing.price,
            "category": listing.category,
            "status": listing.status,
            "created_at": listing.created_at,
            "total_views": analytics["total_views"],
            "total_contacts": analytics["total_contacts"],
            "roi": analytics["roi"],
            "cpc": analytics["cpc"],
            "total_spent": analytics["total_spent"]
        })

    return {"total": total, "items": result}


@app.post("/api/listings")
async def create_listing(
    listing: ListingCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    db_listing = Listing(
        user_id=current_user.id,
        title=listing.title,
        description=listing.description,
        category=listing.category,
        price=listing.price,
        region=listing.region,
        status="active"
    )
    db.add(db_listing)
    db.commit()
    db.refresh(db_listing)

    # Создать запись в кэш аналитики
    from models import ListingAnalyticsCache
    cache = ListingAnalyticsCache(listing_id=db_listing.id)
    db.add(cache)
    db.commit()

    return ListingResponse.model_validate(db_listing)


@app.get("/api/listings/excel-template", response_class=Response)
async def get_excel_template(current_user: User = Depends(get_current_user)):
    """Скачать Excel-шаблон для импорта объявления"""
    try:
        wb = create_excel_template()

        # Сохранить в BytesIO
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        file_bytes = output.getvalue()

        return Response(
            content=file_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": "attachment; filename=avito_listing_template.xlsx"}
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка при создании шаблона: {str(e)}")


@app.get("/api/listings/{listing_id}")
async def get_listing(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    return ListingDetailResponse.model_validate(listing)


@app.delete("/api/listings/{listing_id}")
async def delete_listing(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    db.delete(listing)
    db.commit()

    return {"message": "Объявление удалено"}


# ============= API: Услуги =============

@app.post("/api/listings/{listing_id}/placement")
async def add_placement_service(
    listing_id: int,
    service: PlacementServiceSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    db_service = PlacementService(
        listing_id=listing_id,
        duration_days=service.duration_days,
        contact_limit=service.contact_limit,
        price=service.price,
        start_date=service.start_date,
        end_date=service.end_date
    )
    db.add(db_service)
    db.commit()

    return {"id": db_service.id, "message": "Услуга размещения добавлена"}


@app.post("/api/listings/{listing_id}/promotion")
async def add_promotion_service(
    listing_id: int,
    service: PromotionServiceSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    db_service = PromotionService(
        listing_id=listing_id,
        promotion_type=service.promotion_type,
        budget=service.budget,
        expected_views=service.expected_views,
        start_date=service.start_date,
        end_date=service.end_date
    )
    db.add(db_service)
    db.commit()

    return {"id": db_service.id, "message": "Услуга продвижения добавлена"}


@app.post("/api/listings/{listing_id}/appearance")
async def add_appearance_service(
    listing_id: int,
    service: AppearanceServiceSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    db_service = AppearanceService(
        listing_id=listing_id,
        service_name=service.service_name,
        price=service.price,
        start_date=service.start_date,
        end_date=service.end_date
    )
    db.add(db_service)
    db.commit()

    return {"id": db_service.id, "message": "Визуальное улучшение добавлено"}


# ============= API: Аналитика =============

@app.get("/api/dashboard/summary")
async def dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    summary = get_dashboard_summary(db, current_user.id)
    return summary


@app.get("/api/dashboard/revenue-chart")
async def dashboard_revenue_chart(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    data = get_revenue_vs_expenses_chart(db, current_user.id, days=days)
    return data


@app.get("/api/dashboard/service-efficiency")
async def dashboard_service_efficiency(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    stats = get_service_efficiency_stats(db, current_user.id)
    return {"services": stats}


@app.get("/api/dashboard/listings-matrix")
async def dashboard_listings_matrix(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    matrix = get_listings_matrix(db, current_user.id)
    return {"listings": matrix}


@app.get("/api/listings/{listing_id}/analytics")
async def listing_analytics(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить аналитику по объявлению

    Query params:
        start_date (str, optional): Начальная дата в формате YYYY-MM-DD
        end_date (str, optional): Конечная дата в формате YYYY-MM-DD
        Если даты не указаны, возвращает данные за последние 30 дней
    """
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    # Определить период для расчета аналитики
    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date()
            print(f"Analytics for period: {start} to {end}")
        except ValueError:
            raise HTTPException(status_code=400, detail="Неверный формат даты")

        # Получить аналитику для конкретного периода
        daily_stats = db.query(DailyStat).filter(
            DailyStat.listing_id == listing_id,
            DailyStat.date >= start,
            DailyStat.date <= end
        ).all()

        # Рассчитать аналитику вручную для выбранного периода
        analytics = {
            "total_views": sum(s.total_views for s in daily_stats),
            "total_organic_views": sum(s.organic_views for s in daily_stats),
            "total_contacts": sum(s.total_contacts for s in daily_stats),
            "total_spent": 0,  # Будет рассчитано из services
            "total_revenue": 0,  # Будет рассчитано из revenues
            "roi": 0,
            "margin": 0,
            "cpc": 0
        }

        # Получить расходы за период (placement, promotion, appearance services)
        placement_stats = db.query(func.sum(PlacementService.price)).filter(
            PlacementService.listing_id == listing_id,
            PlacementService.start_date <= end,
            PlacementService.end_date >= start
        ).scalar() or 0

        promotion_stats = db.query(func.sum(PromotionService.budget)).filter(
            PromotionService.listing_id == listing_id,
            PromotionService.start_date <= end,
            PromotionService.end_date >= start
        ).scalar() or 0

        appearance_stats = db.query(func.sum(AppearanceService.price)).filter(
            AppearanceService.listing_id == listing_id,
            AppearanceService.start_date <= end,
            AppearanceService.end_date >= start
        ).scalar() or 0

        analytics["total_spent"] = placement_stats + promotion_stats + appearance_stats

        # Получить доходы за период
        revenue_stats = db.query(func.sum(ListingRevenue.revenue_amount)).filter(
            ListingRevenue.listing_id == listing_id,
            ListingRevenue.date >= start,
            ListingRevenue.date <= end
        ).scalar()
        analytics["total_revenue"] = revenue_stats or 0

        # Рассчитать ROI и маржу
        if analytics["total_spent"] > 0:
            analytics["roi"] = (analytics["total_revenue"] - analytics["total_spent"]) / analytics["total_spent"] * 100
            analytics["margin"] = (analytics["total_revenue"] - analytics["total_spent"]) / analytics["total_revenue"] * 100 if analytics["total_revenue"] > 0 else 0
            analytics["cpc"] = analytics["total_spent"] / analytics["total_contacts"] if analytics["total_contacts"] > 0 else 0

        # Получить ежедневные данные за период
        daily_data = []
        for stat in daily_stats:
            daily_data.append({
                "date": str(stat.date),
                "total_views": stat.total_views,
                "organic_views": stat.organic_views,
                "promoted_views": stat.promoted_views,
                "total_contacts": stat.total_contacts,
                "contacts_phone": stat.contacts_phone,
                "contacts_chat": stat.contacts_chat,
                "favorites": stat.favorites
            })
    else:
        # Получить аналитику за последние 30 дней (по умолчанию)
        analytics = calculate_listing_analytics(db, listing.id)
        daily_data = get_listing_daily_data(db, listing.id, days=30)

    recommendations = generate_recommendations(db, listing.id)

    return {
        "title": listing.title,
        "price": listing.price,
        "category": listing.category,
        "region": listing.region,
        "total_views": analytics["total_views"],
        "total_organic_views": analytics["total_organic_views"],
        "total_contacts": analytics["total_contacts"],
        "total_spent": analytics["total_spent"],
        "total_revenue": analytics["total_revenue"],
        "roi": analytics["roi"],
        "margin": analytics["margin"],
        "cpc": analytics["cpc"],
        "recommendations": [
            {
                "id": r.id,
                "recommendation_text": r.recommendation_text,
                "recommendation_type": r.recommendation_type,
                "is_read": r.is_read
            }
            for r in recommendations
        ],
        "daily_data": daily_data
    }


@app.post("/api/listings/{listing_id}/daily-stats")
async def add_daily_stats(
    listing_id: int,
    stats: DailyStatSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    if stats.date > date.today():
        raise HTTPException(status_code=400, detail="Нельзя добавлять данные в будущее. Максимальная дата - сегодня")

    # Проверить, есть ли уже статистика на эту дату
    existing = db.query(DailyStat).filter(
        DailyStat.listing_id == listing_id,
        DailyStat.date == stats.date
    ).first()

    if existing:
        existing.organic_views = stats.organic_views
        existing.promoted_views = stats.promoted_views
        existing.total_views = stats.organic_views + stats.promoted_views
        existing.contacts_phone = stats.contacts_phone
        existing.contacts_chat = stats.contacts_chat
        existing.total_contacts = stats.contacts_phone + stats.contacts_chat
        existing.favorites = stats.favorites
    else:
        existing = DailyStat(
            listing_id=listing_id,
            date=stats.date,
            organic_views=stats.organic_views,
            promoted_views=stats.promoted_views,
            total_views=stats.organic_views + stats.promoted_views,
            contacts_phone=stats.contacts_phone,
            contacts_chat=stats.contacts_chat,
            total_contacts=stats.contacts_phone + stats.contacts_chat,
            favorites=stats.favorites
        )
        db.add(existing)

    db.commit()

    return {"message": "Статистика добавлена"}


@app.post("/api/listings/{listing_id}/revenue")
async def add_revenue(
    listing_id: int,
    revenue: RevenueCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    if revenue.date > date.today():
        raise HTTPException(status_code=400, detail="Нельзя добавлять доход в будущее. Максимальная дата - сегодня")

    db_revenue = ListingRevenue(
        listing_id=listing_id,
        date=revenue.date,
        revenue_amount=revenue.revenue_amount,
        deals_count=revenue.deals_count,
        source=revenue.source,
        note=revenue.note
    )
    db.add(db_revenue)
    db.commit()
    db.refresh(db_revenue)

    return RevenueResponse.model_validate(db_revenue)


@app.get("/api/listings/{listing_id}/revenue")
async def get_revenue_history(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    query = db.query(ListingRevenue).filter(ListingRevenue.listing_id == listing_id)

    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date()
            query = query.filter(ListingRevenue.date >= start, ListingRevenue.date <= end)
        except ValueError:
            raise HTTPException(status_code=400, detail="Неверный формат даты")

    revenues = query.order_by(ListingRevenue.date.desc()).all()

    return [RevenueResponse.model_validate(r) for r in revenues]


# ============= API: Phase 3 - Дашборды (Break-even, CPC, Funnel, Forecast) =============

@app.get("/api/listings/{listing_id}/analytics/break-even")
async def analytics_break_even(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    data = get_listing_break_even_data(db, listing_id, start_date, end_date)
    return data


@app.get("/api/listings/{listing_id}/analytics/cpc-trend")
async def analytics_cpc_trend(
    listing_id: int,
    threshold: float = 50,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    data = get_listing_cpc_trend(db, listing_id, threshold=threshold, start_date=start_date, end_date=end_date)
    return data


@app.get("/api/listings/{listing_id}/analytics/funnel")
async def analytics_funnel(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    data = get_listing_conversion_funnel(db, listing_id, start_date=start_date, end_date=end_date)
    return data


@app.get("/api/listings/{listing_id}/analytics/forecast")
async def analytics_forecast(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    data = get_listing_forecast_comparison(db, listing_id, start_date=start_date, end_date=end_date)
    return data


@app.get("/api/listings/{listing_id}/analytics/views")
async def analytics_views(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    query = db.query(DailyStat).filter(DailyStat.listing_id == listing_id)

    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date()
            query = query.filter(DailyStat.date >= start, DailyStat.date <= end)
        except ValueError:
            raise HTTPException(status_code=400, detail="Неверный формат даты")

    daily_stats = query.order_by(DailyStat.date).all()

    if not daily_stats:
        return {"dates": [], "organic_views": [], "promoted_views": []}

    return {
        "dates": [str(s.date) for s in daily_stats],
        "organic_views": [s.organic_views for s in daily_stats],
        "promoted_views": [s.promoted_views for s in daily_stats]
    }


@app.get("/api/listings/{listing_id}/analytics/sources")
async def analytics_sources(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    query = db.query(DailyStat).filter(DailyStat.listing_id == listing_id)

    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date()
            query = query.filter(DailyStat.date >= start, DailyStat.date <= end)
        except ValueError:
            raise HTTPException(status_code=400, detail="Неверный формат даты")

    daily_stats = query.all()

    organic = sum(s.organic_views for s in daily_stats)
    promoted = sum(s.promoted_views for s in daily_stats)

    return {
        "organic": organic,
        "promoted": promoted
    }


@app.get("/api/listings/{listing_id}/analytics/contacts")
async def analytics_contacts(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    query = db.query(DailyStat).filter(DailyStat.listing_id == listing_id)

    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date()
            query = query.filter(DailyStat.date >= start, DailyStat.date <= end)
        except ValueError:
            raise HTTPException(status_code=400, detail="Неверный формат даты")

    daily_stats = query.order_by(DailyStat.date).all()

    if not daily_stats:
        return {"dates": [], "contacts": []}

    return {
        "dates": [str(s.date) for s in daily_stats],
        "contacts": [s.total_contacts for s in daily_stats]
    }


@app.get("/api/listings/{listing_id}/analytics/favorites")
async def analytics_favorites(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    query = db.query(DailyStat).filter(DailyStat.listing_id == listing_id)

    if start_date and end_date:
        try:
            start = datetime.fromisoformat(start_date).date()
            end = datetime.fromisoformat(end_date).date()
            query = query.filter(DailyStat.date >= start, DailyStat.date <= end)
        except ValueError:
            raise HTTPException(status_code=400, detail="Неверный формат даты")

    daily_stats = query.order_by(DailyStat.date).all()

    if not daily_stats:
        return {"dates": [], "favorites": []}

    return {
        "dates": [str(s.date) for s in daily_stats],
        "favorites": [s.favorites for s in daily_stats]
    }


@app.get("/api/listings/{listing_id}/daily-stats")
async def get_daily_stats_by_date_range(
    listing_id: int,
    start_date: str = None,
    end_date: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить ежедневную статистику за выбранный период

    Query params:
        start_date (str, optional): Начальная дата в формате YYYY-MM-DD
        end_date (str, optional): Конечная дата в формате YYYY-MM-DD
        Если даты не указаны, возвращает последние 30 дней
    """
    print(f"\n{'='*60}")
    print(f"ПОЛУЧЕНИЕ ЕЖЕДНЕВНОЙ СТАТИСТИКИ")
    print(f"Listing ID: {listing_id}")
    print(f"User ID: {current_user.id}")
    print(f"Start date: {start_date}")
    print(f"End date: {end_date}")
    print(f"{'='*60}")

    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        print(f"❌ Объявление {listing_id} не найдено для пользователя {current_user.id}")
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    try:
        # Если даты указаны, парсим их
        if start_date and end_date:
            print(f"🔄 Парсирую даты: start_date='{start_date}', end_date='{end_date}'")
            try:
                start = datetime.fromisoformat(start_date).date()
                end = datetime.fromisoformat(end_date).date()
                print(f"✅ Даты распарсены: {start} и {end}")
            except ValueError as parse_error:
                print(f"❌ Ошибка парсинга дат: {parse_error}")
                print(f"   Ожидаемый формат: YYYY-MM-DD")
                raise parse_error
        else:
            # По умолчанию последние 30 дней
            print(f"📅 Даты не указаны, используются последние 30 дней")
            end = datetime.now().date()
            start = end - timedelta(days=30)

        # Получить статистику за период
        daily_stats = db.query(DailyStat).filter(
            DailyStat.listing_id == listing_id,
            DailyStat.date >= start,
            DailyStat.date <= end
        ).order_by(DailyStat.date).all()

        print(f"📅 Период: {start} до {end}")
        print(f"📊 Найдено записей в БД за этот период: {len(daily_stats)}")

        # Диагностика: проверить какие даты вообще есть в БД
        all_stats = db.query(DailyStat).filter(
            DailyStat.listing_id == listing_id
        ).order_by(DailyStat.date).all()

        if all_stats:
            first_date = all_stats[0].date
            last_date = all_stats[-1].date
            print(f"ℹ️ ДИАГНОСТИКА: В БД для этого объявления есть данные:")
            print(f"   - Первая дата: {first_date}")
            print(f"   - Последняя дата: {last_date}")
            print(f"   - Всего записей: {len(all_stats)}")
        else:
            print(f"⚠️ ДИАГНОСТИКА: В БД нет данных для объявления {listing_id}")
            print(f"   Нужно синхронизировать данные из Avito!")

        if not daily_stats:
            print(f"⚠️ Нет данных за выбранный период")
            return {
                "start_date": str(start),
                "end_date": str(end),
                "total_days": 0,
                "data": []
            }

        # Форматировать ответ
        data = []
        for stat in daily_stats:
            data.append({
                "date": str(stat.date),
                "organic_views": stat.organic_views,
                "promoted_views": stat.promoted_views,
                "total_views": stat.total_views,
                "contacts_phone": stat.contacts_phone,
                "contacts_chat": stat.contacts_chat,
                "total_contacts": stat.total_contacts,
                "favorites": stat.favorites
            })

        print(f"✅ Данные успешно подготовлены: {len(data)} дней")

        return {
            "start_date": str(start),
            "end_date": str(end),
            "total_days": len(data),
            "data": data
        }

    except ValueError as e:
        print(f"❌ ValueError при парсинге дат: {e}")
        raise HTTPException(status_code=400, detail=f"Неверный формат дат: {e}")
    except Exception as e:
        print(f"❌ Ошибка при получении статистики: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/listings/{listing_id}/active-services")
async def get_active_services(
    listing_id: int,
    date_str: str = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    check_date = date.fromisoformat(date_str) if date_str else date.today()
    data = get_listing_active_services(db, listing_id, check_date)
    return data


@app.post("/api/listings/{listing_id}/forecast")
async def add_forecast(
    listing_id: int,
    forecast: ForecastCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    db_forecast = ListingForecast(
        listing_id=listing_id,
        promotion_type=forecast.promotion_type,
        start_date=forecast.start_date,
        end_date=forecast.end_date,
        views_min=forecast.views_min,
        views_max=forecast.views_max,
        note=forecast.note
    )
    db.add(db_forecast)
    db.commit()
    db.refresh(db_forecast)

    return ForecastResponse.model_validate(db_forecast)


# ============= Phase 4: Исторические данные =============

@app.get("/api/listings/{listing_id}/is-old")
async def check_if_old_listing(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Проверить, является ли объявление старым (> 7 дней)"""
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    old = is_old_listing(db, listing_id, days_threshold=7)
    history = get_listing_history_summary(db, listing_id)

    return {
        "is_old": old,
        "days_since_creation": (date.today() - listing.created_at.date()).days,
        "has_history": history["has_history"],
        "history": history if old else None
    }


@app.get("/api/listings/{listing_id}/history-summary")
async def get_history_summary(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить историческое резюме объявления"""
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    history = db.query(ListingHistorySummary).filter(
        ListingHistorySummary.listing_id == listing_id
    ).first()

    if not history:
        return {"has_history": False}

    return HistorySummaryResponse.model_validate(history)


@app.post("/api/listings/{listing_id}/history-summary")
async def create_history_summary(
    listing_id: int,
    summary: HistorySummaryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Создать или обновить историческое резюме объявления"""
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    # Удалить старое резюме если существует
    delete_listing_history_summary(db, listing_id)

    # Создать новое
    history = create_listing_history_summary(
        db,
        listing_id=listing_id,
        placement_cost=summary.placement_cost,
        promotion_cost=summary.promotion_cost,
        appearance_cost=summary.appearance_cost,
        total_revenue=summary.total_revenue,
        total_contacts=summary.total_contacts,
        total_views=summary.total_views,
        summary_end_date=summary.summary_end_date,
        note=summary.note
    )

    return {
        "success": True,
        "message": "Историческое резюме добавлено",
        "history": HistorySummaryResponse.model_validate(history)
    }


@app.delete("/api/listings/{listing_id}/history-summary")
async def delete_history_summary(
    listing_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить историческое резюме объявления"""
    listing = db.query(Listing).filter(
        Listing.id == listing_id,
        Listing.user_id == current_user.id
    ).first()

    if not listing:
        raise HTTPException(status_code=404, detail="Объявление не найдено")

    if delete_listing_history_summary(db, listing_id):
        return {"success": True, "message": "Исторические данные удалены"}
    else:
        return {"success": False, "message": "Исторических данных не найдено"}


# ============= API: Excel импорт объявлений =============

def create_excel_template():
    """Создаёт Excel-шаблон для импорта объявлений"""
    wb = Workbook()

    # Удалить пустой лист по умолчанию
    wb.remove(wb.active)

    # === ЛИСТ 1: ОБЪЯВЛЕНИЕ ===
    ws_listing = wb.create_sheet("Объявление", 0)
    ws_listing.column_dimensions['A'].width = 35
    ws_listing.column_dimensions['B'].width = 50

    # Стили
    header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF", size=11)
    section_fill = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
    section_font = Font(bold=True, size=11)
    input_fill = PatternFill(start_color="FFFFE0", end_color="FFFFE0", fill_type="solid")

    row = 1

    # Главный заголовок
    ws_listing.merge_cells(f'A{row}:B{row}')
    ws_listing[f'A{row}'] = "ШАБЛОН ИМПОРТА ОБЪЯВЛЕНИЯ"
    ws_listing[f'A{row}'].font = header_font
    ws_listing[f'A{row}'].fill = header_fill
    ws_listing[f'A{row}'].alignment = Alignment(horizontal="center", vertical="center")
    ws_listing.row_dimensions[row].height = 25
    row += 2

    # Основная информация
    ws_listing[f'A{row}'] = "Основная информация"
    ws_listing[f'A{row}'].font = section_font
    ws_listing[f'A{row}'].fill = section_fill
    row += 1

    # Название
    ws_listing[f'A{row}'] = "Название объявления *"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    # Описание
    ws_listing[f'A{row}'] = "Описание"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    # Категория
    ws_listing[f'A{row}'] = "Категория *"
    ws_listing[f'B{row}'].fill = input_fill
    ws_listing[f'B{row}'] = "Недвижимость"  # Default value
    row += 1

    # Цена
    ws_listing[f'A{row}'] = "Цена (₽) *"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    # Регион
    ws_listing[f'A{row}'] = "Регион"
    ws_listing[f'B{row}'].fill = input_fill
    row += 2

    # Размещение
    ws_listing[f'A{row}'] = "Размещение"
    ws_listing[f'A{row}'].font = section_font
    ws_listing[f'A{row}'].fill = section_fill
    row += 1

    # Срок размещения
    ws_listing[f'A{row}'] = "Срок размещения (дней) *"
    ws_listing[f'B{row}'].fill = input_fill
    ws_listing[f'B{row}'] = 7  # Default
    row += 1

    # Дата начала
    ws_listing[f'A{row}'] = "Дата начала размещения * (ГГГГ-ММ-ДД)"
    ws_listing[f'B{row}'].fill = input_fill
    ws_listing[f'B{row}'].number_format = 'YYYY-MM-DD'
    row += 1

    # Стоимость размещения
    ws_listing[f'A{row}'] = "Стоимость размещения (₽) *"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    # Лимит контактов
    ws_listing[f'A{row}'] = "Лимит контактов (опционально)"
    ws_listing[f'B{row}'].fill = input_fill
    row += 2

    # Продвижение
    ws_listing[f'A{row}'] = "Продвижение (опционально)"
    ws_listing[f'A{row}'].font = section_font
    ws_listing[f'A{row}'].fill = section_fill
    row += 1

    ws_listing[f'A{row}'] = "Тип продвижения"
    ws_listing[f'B{row}'].fill = input_fill
    ws_listing[f'B{row}'] = "x10"
    row += 1

    ws_listing[f'A{row}'] = "Бюджет продвижения (₽)"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    ws_listing[f'A{row}'] = "Дата начала продвижения (ГГГГ-ММ-ДД)"
    ws_listing[f'B{row}'].fill = input_fill
    ws_listing[f'B{row}'].number_format = 'YYYY-MM-DD'
    row += 1

    ws_listing[f'A{row}'] = "Дата окончания продвижения (ГГГГ-ММ-ДД)"
    ws_listing[f'B{row}'].fill = input_fill
    ws_listing[f'B{row}'].number_format = 'YYYY-MM-DD'
    row += 2

    # Визуальные улучшения
    ws_listing[f'A{row}'] = "Визуальные улучшения (опционально)"
    ws_listing[f'A{row}'].font = section_font
    ws_listing[f'A{row}'].fill = section_fill
    row += 1

    ws_listing[f'A{row}'] = "XL-объявление (₽)"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    ws_listing[f'A{row}'] = "Выделить цену цветом (₽)"
    ws_listing[f'B{row}'].fill = input_fill
    row += 1

    ws_listing[f'A{row}'] = "Значки (₽)"
    ws_listing[f'B{row}'].fill = input_fill

    # === ЛИСТ 2: СТАТИСТИКА ПО ДНЯМ ===
    ws_stats = wb.create_sheet("Статистика по дням", 1)

    headers = ["Дата", "Орг.просмотры", "Продвиж.просмотры", "Контакты (тел)", "Контакты (чат)", "Избранное"]
    for col, header in enumerate(headers, 1):
        cell = ws_stats.cell(1, col)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    ws_stats.column_dimensions['A'].width = 15
    for col in range(2, 7):
        ws_stats.column_dimensions[get_column_letter(col)].width = 15

    # Добавить 60 пустых строк для заполнения
    for row in range(2, 62):
        ws_stats[f'A{row}'].number_format = 'YYYY-MM-DD'
        for col in range(2, 7):
            ws_stats.cell(row, col).fill = input_fill

    # === ЛИСТ 3: ДОХОДЫ ===
    ws_revenue = wb.create_sheet("Доходы", 2)

    headers = ["Дата", "Сумма (₽)", "Количество сделок", "Источник", "Примечание"]
    for col, header in enumerate(headers, 1):
        cell = ws_revenue.cell(1, col)
        cell.value = header
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center")

    ws_revenue.column_dimensions['A'].width = 15
    ws_revenue.column_dimensions['B'].width = 15
    ws_revenue.column_dimensions['C'].width = 20
    ws_revenue.column_dimensions['D'].width = 15
    ws_revenue.column_dimensions['E'].width = 30

    # Добавить 20 пустых строк
    for row in range(2, 22):
        ws_revenue[f'A{row}'].number_format = 'YYYY-MM-DD'
        ws_revenue[f'B{row}'].fill = input_fill
        ws_revenue[f'C{row}'].fill = input_fill
        ws_revenue[f'D{row}'].fill = input_fill
        ws_revenue[f'E{row}'].fill = input_fill

    # === ЛИСТ 4: ИНСТРУКЦИЯ ===
    ws_info = wb.create_sheet("Инструкция", 3)
    ws_info.column_dimensions['A'].width = 100

    instructions = [
        ("ИНСТРУКЦИЯ ПО ЗАПОЛНЕНИЮ ШАБЛОНА", header_font, header_fill),
        ("", None, None),
        ("1. Лист 'Объявление':", Font(bold=True), None),
        ("   - Заполните все поля со звёздочкой (*) - они обязательны", None, None),
        ("   - Остальные поля опциональны", None, None),
        ("   - Категория: Недвижимость, Транспорт, Услуги, Электроника, Другое", None, None),
        ("   - Тип продвижения: x2, x5, x10, x20, XL", None, None),
        ("", None, None),
        ("2. Лист 'Статистика по дням':", Font(bold=True), None),
        ("   - Заполните данные по дням, начиная со строки 2", None, None),
        ("   - Каждая строка - один день", None, None),
        ("   - Дата в формате ГГГГ-ММ-ДД (например, 2026-05-14)", None, None),
        ("   - Все остальные колонки содержат числовые значения", None, None),
        ("", None, None),
        ("3. Лист 'Доходы':", Font(bold=True), None),
        ("   - Заполните данные о доходах по дням", None, None),
        ("   - Дата в формате ГГГГ-ММ-ДД", None, None),
        ("   - Сумма - числовое значение в рублях", None, None),
        ("   - Количество сделок - целое число", None, None),
        ("", None, None),
        ("4. После заполнения:", Font(bold=True), None),
        ("   - Нажмите кнопку 'Загрузить и создать объявление'", None, None),
        ("   - Система автоматически создаст объявление со всеми данными", None, None),
    ]

    row = 1
    for text, font_style, fill_style in instructions:
        cell = ws_info[f'A{row}']
        cell.value = text
        if font_style:
            cell.font = font_style
        if fill_style:
            cell.fill = fill_style
        row += 1

    return wb


@app.post("/api/listings/import-excel")
async def import_listings_from_excel(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Импортировать объявление из Excel-файла"""
    try:
        # Прочитать файл
        contents = await file.read()
        wb = load_workbook(io.BytesIO(contents))

        # === ЧИТ Лист "Объявление" ===
        if "Объявление" not in wb.sheetnames:
            raise HTTPException(status_code=400, detail="Не найден лист 'Объявление'")

        ws = wb["Объявление"]

        # Получить значения из столбца B (строки 4-25)
        def get_cell_value(row_num):
            val = ws[f'B{row_num}'].value
            return val if val is not None else None

        # Основная информация (строки 4-8)
        title = get_cell_value(4)
        description = get_cell_value(5)
        category = get_cell_value(6)
        price = get_cell_value(7)
        region = get_cell_value(8)

        # Размещение (строки 11-14)
        placement_duration = get_cell_value(11)
        placement_start_date = get_cell_value(12)
        placement_price = get_cell_value(13)
        placement_contact_limit = get_cell_value(14)

        # Продвижение (строки 17-20)
        promo_type = get_cell_value(17)
        promo_budget = get_cell_value(18)
        promo_start_date = get_cell_value(19)
        promo_end_date = get_cell_value(20)

        # Визуальные (строки 23-25)
        appearance_xl = get_cell_value(23)
        appearance_color = get_cell_value(24)
        appearance_badges = get_cell_value(25)

        # Валидация и преобразование обязательных полей
        errors = []

        # Проверка и преобразование основных полей
        if not title or (isinstance(title, str) and not title.strip()):
            errors.append("Название объявления обязательно")
        else:
            title = str(title).strip()

        if not category or (isinstance(category, str) and not category.strip()):
            errors.append("Категория обязательна")
        else:
            category = str(category).strip()

        # Обработка цены
        if price is None:
            errors.append("Цена обязательна")
        else:
            try:
                price = float(price)
            except (ValueError, TypeError):
                errors.append("Цена должна быть числом")

        # Обработка срока размещения
        if placement_duration is None:
            errors.append("Срок размещения обязателен")
        else:
            try:
                placement_duration = int(float(placement_duration))
            except (ValueError, TypeError):
                errors.append("Срок размещения должен быть числом")

        # Обработка дата начала размещения
        if placement_start_date is None:
            errors.append("Дата начала размещения обязательна")
        else:
            try:
                if isinstance(placement_start_date, str):
                    placement_start_date = datetime.strptime(placement_start_date, "%Y-%m-%d").date()
                elif isinstance(placement_start_date, datetime):
                    placement_start_date = placement_start_date.date()
                elif not isinstance(placement_start_date, date):
                    errors.append("Дата начала размещения имеет неверный формат")
            except (ValueError, TypeError, AttributeError) as e:
                errors.append(f"Дата начала размещения имеет неверный формат: {str(e)}")

        # Обработка стоимости размещения
        if placement_price is None:
            errors.append("Стоимость размещения обязательна")
        else:
            try:
                placement_price = float(placement_price)
            except (ValueError, TypeError):
                errors.append("Стоимость размещения должна быть числом")

        if errors:
            raise HTTPException(status_code=400, detail="Ошибки в данных: " + "; ".join(errors))

        # Преобразовать опциональные поля
        try:
            if description:
                description = str(description).strip() if description else None
            if region:
                region = str(region).strip() if region else None
            if placement_contact_limit:
                placement_contact_limit = int(float(placement_contact_limit))
        except (ValueError, TypeError):
            pass  # Игнорируем ошибки преобразования опциональных полей

        # === СОЗДАНИЕ LISTING ===
        listing = Listing(
            user_id=current_user.id,
            title=str(title),
            description=str(description) if description else None,
            category=str(category),
            price=price,
            region=str(region) if region else None,
            status="active"
        )
        db.add(listing)
        db.flush()  # Получить ID без коммита

        # === СОЗДАНИЕ PLACEMENT SERVICE ===
        placement_end_date = placement_start_date + timedelta(days=placement_duration)
        placement = PlacementService(
            listing_id=listing.id,
            duration_days=placement_duration,
            price=placement_price,
            start_date=placement_start_date,
            end_date=placement_end_date,
            contact_limit=placement_contact_limit
        )
        db.add(placement)

        # === СОЗДАНИЕ PROMOTION SERVICE (если заполнено) ===
        if promo_type and promo_budget is not None:
            try:
                promo_budget = float(promo_budget)
                promo_type = str(promo_type).strip()

                # Обработка дат продвижения
                if promo_start_date:
                    if isinstance(promo_start_date, str):
                        promo_start_date = datetime.strptime(promo_start_date, "%Y-%m-%d").date()
                    elif isinstance(promo_start_date, datetime):
                        promo_start_date = promo_start_date.date()
                    elif not isinstance(promo_start_date, date):
                        promo_start_date = None

                if promo_end_date:
                    if isinstance(promo_end_date, str):
                        promo_end_date = datetime.strptime(promo_end_date, "%Y-%m-%d").date()
                    elif isinstance(promo_end_date, datetime):
                        promo_end_date = promo_end_date.date()
                    elif not isinstance(promo_end_date, date):
                        promo_end_date = None

                if promo_start_date and promo_end_date:
                    promotion = PromotionService(
                        listing_id=listing.id,
                        promotion_type=promo_type,
                        budget=promo_budget,
                        start_date=promo_start_date,
                        end_date=promo_end_date
                    )
                    db.add(promotion)
            except (ValueError, TypeError) as e:
                pass  # Пропустить продвижение если ошибка

        # === СОЗДАНИЕ APPEARANCE SERVICES (если заполнено) ===
        appearance_services = [
            ("XL-объявление", appearance_xl),
            ("Выделить цену цветом", appearance_color),
            ("Значки", appearance_badges)
        ]
        for service_name, service_price in appearance_services:
            if service_price is not None:
                try:
                    service_price = float(service_price)
                    appearance = AppearanceService(
                        listing_id=listing.id,
                        service_name=service_name,
                        price=service_price,
                        start_date=placement_start_date,
                        end_date=placement_end_date
                    )
                    db.add(appearance)
                except (ValueError, TypeError):
                    pass

        db.flush()

        # === ИМПОРТ СТАТИСТИКИ ПО ДНЯМ ===
        stats_imported = 0
        if "Статистика по дням" in wb.sheetnames:
            ws_stats = wb["Статистика по дням"]
            for row in range(2, ws_stats.max_row + 1):
                date_val = ws_stats[f'A{row}'].value
                if not date_val:
                    break

                try:
                    if isinstance(date_val, str):
                        date_val = datetime.strptime(date_val, "%Y-%m-%d").date()
                    elif not isinstance(date_val, date):
                        date_val = date_val.date() if hasattr(date_val, 'date') else None

                    if not date_val:
                        continue

                    org_views = ws_stats[f'B{row}'].value or 0
                    promo_views = ws_stats[f'C{row}'].value or 0
                    contacts_phone = ws_stats[f'D{row}'].value or 0
                    contacts_chat = ws_stats[f'E{row}'].value or 0
                    favorites = ws_stats[f'F{row}'].value or 0

                    daily_stat = DailyStat(
                        listing_id=listing.id,
                        date=date_val,
                        organic_views=int(org_views),
                        promoted_views=int(promo_views),
                        total_views=int(org_views) + int(promo_views),
                        contacts_phone=int(contacts_phone),
                        contacts_chat=int(contacts_chat),
                        total_contacts=int(contacts_phone) + int(contacts_chat),
                        favorites=int(favorites)
                    )
                    db.add(daily_stat)
                    stats_imported += 1
                except (ValueError, TypeError, AttributeError):
                    continue

        # === ИМПОРТ ДОХОДОВ ===
        revenues_imported = 0
        if "Доходы" in wb.sheetnames:
            ws_revenue = wb["Доходы"]
            for row in range(2, ws_revenue.max_row + 1):
                date_val = ws_revenue[f'A{row}'].value
                if not date_val:
                    break

                try:
                    if isinstance(date_val, str):
                        date_val = datetime.strptime(date_val, "%Y-%m-%d").date()
                    elif not isinstance(date_val, date):
                        date_val = date_val.date() if hasattr(date_val, 'date') else None

                    if not date_val:
                        continue

                    amount = ws_revenue[f'B{row}'].value
                    if amount is None:
                        continue

                    amount = float(amount)
                    deals = ws_revenue[f'C{row}'].value or 1
                    source = ws_revenue[f'D{row}'].value or "excel_import"
                    note = ws_revenue[f'E{row}'].value

                    revenue = ListingRevenue(
                        listing_id=listing.id,
                        date=date_val,
                        revenue_amount=amount,
                        deals_count=int(deals),
                        source=str(source),
                        note=str(note) if note else None
                    )
                    db.add(revenue)
                    revenues_imported += 1
                except (ValueError, TypeError, AttributeError):
                    continue

        db.commit()

        return {
            "success": True,
            "listing_id": listing.id,
            "title": listing.title,
            "stats_imported": stats_imported,
            "revenues_imported": revenues_imported,
            "message": f"Объявление '{listing.title}' создано. Статистика: {stats_imported} дней, Доходы: {revenues_imported} записей"
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка при импорте Excel: {str(e)}")


# ============= API: Авито интеграция =============

class AvitoConnectPayload(dict):
    """Модель для подключения Avito"""
    pass


@app.post("/api/avito/connect")
async def connect_avito(
    payload: dict,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Подключить Avito аккаунт и получить токен

    Body (JSON):
        client_id (str, required): Client ID из Avito API
        client_secret (str, required): Client Secret из Avito API
        avito_user_id (str, optional): ID аккаунта Avito (например, 409589002)
    """
    try:
        # Извлечь данные из payload
        client_id = payload.get("client_id", "").strip()
        client_secret = payload.get("client_secret", "").strip()
        avito_user_id = payload.get("avito_user_id", "").strip() or None

        print(f"\n{'='*60}")
        print(f"ПОДКЛЮЧЕНИЕ AVITO")
        print(f"Пользователь БД: {current_user.id}")
        print(f"Client ID: {client_id[:20]}..." if client_id else "Client ID: не предоставлен")
        print(f"Avito User ID: {avito_user_id}")
        print(f"{'='*60}")

        # Валидация
        if not client_id or not client_secret:
            raise HTTPException(
                status_code=400,
                detail="Необходимо предоставить client_id и client_secret"
            )

        if len(client_id) < 5 or len(client_secret) < 5:
            raise HTTPException(
                status_code=400,
                detail="Client ID и Client Secret должны быть достаточной длины"
            )

        # Использовать переданные ключи для получения токена
        result = save_avito_token_with_keys(
            db,
            current_user.id,
            client_id,
            client_secret,
            avito_user_id
        )

        if result.get("success"):
            return {
                "message": result.get("message"),
                "connected": True,
                "avito_user_id": result.get("avito_user_id")
            }
        else:
            raise HTTPException(status_code=400, detail=result.get("message", "Не удалось подключить аккаунт"))

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Connect error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/avito/sync")
async def sync_avito_data(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Синхронизировать данные из Avito"""
    try:
        # Получить аккаунт Avito
        avito_account = db.query(AvitoAccount).filter(
            AvitoAccount.user_id == current_user.id
        ).first()

        if not avito_account:
            raise HTTPException(status_code=404, detail="Avito аккаунт не подключен")

        if not avito_account.access_token:
            raise HTTPException(status_code=400, detail="Токен Avito не найден")

        print(f"Starting sync for user {current_user.id}")
        print(f"Token: {avito_account.access_token[:20]}...")

        # Синхронизировать
        success = sync_avito_listings(db, current_user.id, avito_account)

        if success:
            return {
                "message": "Данные из Avito успешно синхронизированы",
                "last_sync": avito_account.last_sync
            }
        else:
            raise HTTPException(status_code=400, detail="Ошибка при синхронизации данных")

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        print(f"Sync error: {e}")
        print(traceback.format_exc())
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/api/avito/status")
async def get_avito_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить статус подключения Avito"""
    avito_account = db.query(AvitoAccount).filter(
        AvitoAccount.user_id == current_user.id
    ).first()

    if not avito_account:
        return {
            "connected": False,
            "last_sync": None
        }

    return {
        "connected": avito_account.is_connected,
        "last_sync": avito_account.last_sync,
        "avito_user_id": avito_account.avito_user_id
    }


@app.post("/api/avito/disconnect")
async def disconnect_avito(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Отвязать аккаунт Avito"""
    try:
        print(f"\n{'='*60}")
        print(f"ОТВЯЗКА AVITO")
        print(f"Пользователь: {current_user.id}")
        print(f"{'='*60}")

        avito_account = db.query(AvitoAccount).filter(
            AvitoAccount.user_id == current_user.id
        ).first()

        if not avito_account:
            raise HTTPException(
                status_code=404,
                detail="Avito аккаунт не подключен"
            )

        # Сохранить информацию для логирования
        avito_user_id = avito_account.avito_user_id
        print(f"✅ Удаляю аккаунт: {avito_user_id}")

        # Удалить запись из БД
        db.delete(avito_account)
        db.commit()

        print(f"✅ Аккаунт Avito отвязан успешно")

        return {
            "message": "Аккаунт Avito успешно отвязан",
            "disconnected": True,
            "avito_user_id": avito_user_id
        }

    except HTTPException:
        raise
    except Exception as e:
        print(f"❌ Disconnect error: {e}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=400, detail=str(e))


# ============= Вспомогательные функции =============

def load_template(filename: str, context: dict = None) -> str:
    """Загрузить HTML шаблон из папки templates"""
    try:
        with open(f"templates/{filename}", "r", encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        # Возвращать плейсхолдер, если файл не найден
        return f"<h1>Шаблон {filename} не найден</h1><p>Создайте файл templates/{filename}</p>"


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
