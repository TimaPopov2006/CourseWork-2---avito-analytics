from sqlalchemy.orm import Session
from sqlalchemy import func
from models import (
    Listing, PlacementService, PromotionService, AppearanceService,
    DailyStat, ListingAnalyticsCache, Recommendation, ListingRevenue,
    ListingForecast, ListingHistorySummary
)
from datetime import date, datetime, timedelta


def calculate_listing_analytics(db: Session, listing_id: int) -> dict:
    """Рассчитывает аналитику по объявлению"""

    # Получить все статистики
    daily_stats = db.query(DailyStat).filter(
        DailyStat.listing_id == listing_id
    ).all()

    # Сумма просмотров
    total_views = sum(s.total_views for s in daily_stats)
    total_organic_views = sum(s.organic_views for s in daily_stats)
    total_promoted_views = sum(s.promoted_views for s in daily_stats)
    total_contacts = sum(s.total_contacts for s in daily_stats)
    total_favorites = sum(s.favorites for s in daily_stats)

    # Стоимость услуг
    placements = db.query(func.sum(PlacementService.price)).filter(
        PlacementService.listing_id == listing_id
    ).scalar() or 0

    promotions = db.query(func.sum(PromotionService.budget)).filter(
        PromotionService.listing_id == listing_id
    ).scalar() or 0

    appearances = db.query(func.sum(AppearanceService.price)).filter(
        AppearanceService.listing_id == listing_id
    ).scalar() or 0

    total_spent = float(placements) + float(promotions) + float(appearances)

    # Реальный доход из listing_revenues
    total_revenue = db.query(func.sum(ListingRevenue.revenue_amount)).filter(
        ListingRevenue.listing_id == listing_id
    ).scalar() or 0
    total_revenue = float(total_revenue)

    # CPC (стоимость контакта)
    cpc = total_spent / total_contacts if total_contacts > 0 else 0

    # ROI на основе реального дохода
    roi = ((total_revenue - total_spent) / total_spent * 100) if total_spent > 0 else 0

    # Маржа = (доход - расход) / доход * 100
    margin = ((total_revenue - total_spent) / total_revenue * 100) if total_revenue > 0 else 0

    # Дни до окупаемости (если нет дневного дохода, то None)
    daily_revenue = total_revenue / max(1, len(set(s.date for s in daily_stats)) if daily_stats else 1)
    payback_days = (total_spent / daily_revenue) if daily_revenue > 0 else None

    # Средняя стоимость контакта
    avg_contact_value = total_revenue / total_contacts if total_contacts > 0 else 0

    # Обновить кэш
    cache = db.query(ListingAnalyticsCache).filter(
        ListingAnalyticsCache.listing_id == listing_id
    ).first()

    if cache:
        cache.total_views = total_views
        cache.total_organic_views = total_organic_views
        cache.total_promoted_views = total_promoted_views
        cache.total_contacts = total_contacts
        cache.total_favorites = total_favorites
        cache.total_spent = total_spent
        cache.total_revenue = total_revenue
        cache.roi = roi
        cache.cpc = cpc
        cache.avg_contact_value = avg_contact_value
        cache.margin = margin
        cache.payback_days = payback_days or 0
    else:
        cache = ListingAnalyticsCache(
            listing_id=listing_id,
            total_views=total_views,
            total_organic_views=total_organic_views,
            total_promoted_views=total_promoted_views,
            total_contacts=total_contacts,
            total_favorites=total_favorites,
            total_spent=total_spent,
            total_revenue=total_revenue,
            roi=roi,
            cpc=cpc,
            avg_contact_value=avg_contact_value,
            margin=margin,
            payback_days=payback_days or 0
        )
        db.add(cache)

    db.commit()

    return {
        "total_views": total_views,
        "total_organic_views": total_organic_views,
        "total_promoted_views": total_promoted_views,
        "total_contacts": total_contacts,
        "total_favorites": total_favorites,
        "total_spent": round(total_spent, 2),
        "total_revenue": round(total_revenue, 2),
        "roi": round(roi, 2),
        "cpc": round(cpc, 2),
        "margin": round(margin, 2),
        "payback_days": round(payback_days, 1) if payback_days else None,
        "avg_contact_value": round(avg_contact_value, 2)
    }


def generate_recommendations(db: Session, listing_id: int) -> list:
    """Генерирует рекомендации по объявлению"""

    analytics = calculate_listing_analytics(db, listing_id)
    recommendations = []

    # Удалить старые рекомендации
    db.query(Recommendation).filter(
        Recommendation.listing_id == listing_id
    ).delete()

    total_views = analytics["total_views"]
    total_promoted_views = analytics["total_promoted_views"]
    cpc = analytics["cpc"]
    favorites = analytics["total_favorites"]
    contacts = analytics["total_contacts"]
    roi = analytics["roi"]
    total_spent = analytics["total_spent"]

    # Правило 1: Отрицательный ROI (убыточное продвижение)
    if roi < 0 and total_spent > 0:
        rec = Recommendation(
            listing_id=listing_id,
            recommendation_text="Продвижение убыточно (ROI отрицательный). Проверьте цену товара или снизьте бюджет.",
            recommendation_type="warning"
        )
        recommendations.append(rec)
        db.add(rec)

    # Правило 2: Более 80% просмотров от продвижения
    if total_views > 0 and total_promoted_views / total_views > 0.8:
        rec = Recommendation(
            listing_id=listing_id,
            recommendation_text="Слишком зависите от платного продвижения. Улучшите фото и описание для органического трафика.",
            recommendation_type="warning"
        )
        recommendations.append(rec)
        db.add(rec)

    # Правило 3: Низкая конверсия в избранное
    if contacts > 0 and favorites / contacts < 0.05:
        rec = Recommendation(
            listing_id=listing_id,
            recommendation_text="Низкий процент добавлений в избранное. Улучшите привлекательность объявления.",
            recommendation_type="info"
        )
        recommendations.append(rec)
        db.add(rec)

    # Правило 4: Хороший ROI
    roi = analytics["roi"]
    if roi > 100:
        rec = Recommendation(
            listing_id=listing_id,
            recommendation_text="✅ Отличный ROI! Рассмотрите увеличение бюджета продвижения.",
            recommendation_type="success"
        )
        recommendations.append(rec)
        db.add(rec)

    # Правило 5: Отрицательный ROI
    if roi < -50:
        rec = Recommendation(
            listing_id=listing_id,
            recommendation_text="Убыточное объявление. Рассмотрите изменение цены или остановку платного продвижения.",
            recommendation_type="warning"
        )
        recommendations.append(rec)
        db.add(rec)

    # Правило 6: Нет контактов
    if contacts == 0 and total_views > 50:
        rec = Recommendation(
            listing_id=listing_id,
            recommendation_text="Низкая конверсия просмотров в контакты. Проверьте цену и описание товара.",
            recommendation_type="warning"
        )
        recommendations.append(rec)
        db.add(rec)

    db.commit()
    return recommendations


def get_dashboard_summary(db: Session, user_id: int) -> dict:
    """Получить сводку для дашборда"""

    listings = db.query(Listing).filter(Listing.user_id == user_id).all()

    total_spent = 0
    total_contacts = 0
    total_listings = len(listings)
    roi_values = []

    top_listings = []

    for listing in listings:
        analytics = calculate_listing_analytics(db, listing.id)
        total_spent += analytics["total_spent"]
        total_contacts += analytics["total_contacts"]

        if analytics["roi"] != 0:
            roi_values.append(analytics["roi"])

        top_listings.append({
            "id": listing.id,
            "title": listing.title,
            "price": listing.price,
            "total_views": analytics["total_views"],
            "total_contacts": analytics["total_contacts"],
            "roi": analytics["roi"],
            "cpc": analytics["cpc"],
            "total_spent": analytics["total_spent"]
        })

    # Сортировать по ROI
    top_listings.sort(key=lambda x: x["roi"], reverse=True)
    top_listings = top_listings[:5]  # Топ 5

    avg_roi = sum(roi_values) / len(roi_values) if roi_values else 0

    return {
        "total_spent": round(total_spent, 2),
        "total_listings": total_listings,
        "total_contacts": total_contacts,
        "avg_roi": round(avg_roi, 2),
        "top_listings": top_listings
    }


def get_listing_daily_data(db: Session, listing_id: int, days: int = 30) -> dict:
    """Получить данные по дням для графиков"""

    end_date = date.today()
    start_date = end_date - timedelta(days=days)

    stats = db.query(DailyStat).filter(
        DailyStat.listing_id == listing_id,
        DailyStat.date >= start_date,
        DailyStat.date <= end_date
    ).order_by(DailyStat.date).all()

    dates = [str(s.date) for s in stats]
    organic_views = [s.organic_views for s in stats]
    promoted_views = [s.promoted_views for s in stats]
    contacts = [s.total_contacts for s in stats]
    favorites = [s.favorites for s in stats]

    return {
        "dates": dates,
        "organic_views": organic_views,
        "promoted_views": promoted_views,
        "contacts": contacts,
        "favorites": favorites
    }


def get_revenue_vs_expenses_chart(db: Session, user_id: int, days: int = 30) -> dict:
    """Данные для графика Доход vs Расходы по дням
    График начинается с даты первого объявления пользователя"""

    end_date = date.today()

    # Получить все объявления пользователя
    user_listings = db.query(Listing.id, Listing.created_at).filter(Listing.user_id == user_id).all()
    listing_ids = [l.id for l in user_listings]

    if not listing_ids:
        return {"dates": [], "revenues": [], "expenses": [], "profit": []}

    # Найти самую раннюю дату создания объявления или первую услугу
    earliest_listing_date = min([l.created_at.date() for l in user_listings]) if user_listings else None

    # Найти самую раннюю дату услуги
    earliest_service_dates = []

    earliest_placement = db.query(func.min(PlacementService.start_date)).filter(
        PlacementService.listing_id.in_(listing_ids)
    ).scalar()
    if earliest_placement:
        earliest_service_dates.append(earliest_placement)

    earliest_promotion = db.query(func.min(PromotionService.start_date)).filter(
        PromotionService.listing_id.in_(listing_ids)
    ).scalar()
    if earliest_promotion:
        earliest_service_dates.append(earliest_promotion)

    earliest_appearance = db.query(func.min(AppearanceService.start_date)).filter(
        AppearanceService.listing_id.in_(listing_ids)
    ).scalar()
    if earliest_appearance:
        earliest_service_dates.append(earliest_appearance)

    # Начать с самой ранней даты объявления или услуги
    candidates = []
    if earliest_listing_date:
        candidates.append(earliest_listing_date)
    candidates.extend(earliest_service_dates)

    if candidates:
        start_date = min(candidates)
    else:
        start_date = end_date - timedelta(days=days)

    # Доход по дням
    revenues_by_date = db.query(
        ListingRevenue.date,
        func.sum(ListingRevenue.revenue_amount).label('daily_revenue')
    ).filter(
        ListingRevenue.date >= start_date,
        ListingRevenue.date <= end_date
    ).group_by(ListingRevenue.date).all()

    # Рассчитать ОБЩИЕ расходы (не по дням)
    total_expenses = 0
    if listing_ids:
        placement_cost = db.query(func.sum(PlacementService.price)).filter(
            PlacementService.listing_id.in_(listing_ids)
        ).scalar() or 0
        promotion_cost = db.query(func.sum(PromotionService.budget)).filter(
            PromotionService.listing_id.in_(listing_ids)
        ).scalar() or 0
        appearance_cost = db.query(func.sum(AppearanceService.price)).filter(
            AppearanceService.listing_id.in_(listing_ids)
        ).scalar() or 0
        total_expenses = float(placement_cost) + float(promotion_cost) + float(appearance_cost)

    # Собрать данные по датам
    dates = []
    revenues = []
    expenses = []
    profit = []

    current_date = start_date
    cumulative_revenue = 0

    while current_date <= end_date:
        dates.append(str(current_date))

        daily_rev = next((r.daily_revenue for r in revenues_by_date if r.date == current_date), 0)
        cumulative_revenue += daily_rev
        cumulative_profit = cumulative_revenue - total_expenses

        revenues.append(round(cumulative_revenue, 2))
        expenses.append(round(total_expenses, 2))  # Статичная линия
        profit.append(round(cumulative_profit, 2))

        current_date += timedelta(days=1)

    return {
        "dates": dates,
        "revenues": revenues,
        "expenses": expenses,
        "profit": profit
    }


def get_service_efficiency_stats(db: Session, user_id: int) -> list:
    """Статистика по эффективности каждого типа услуги"""

    user_listings = db.query(Listing.id).filter(Listing.user_id == user_id).all()
    listing_ids = [l.id for l in user_listings]

    if not listing_ids:
        return []

    stats = []

    # Размещение
    placement_data = db.query(
        func.sum(PlacementService.price).label('total_spent'),
        func.count(func.distinct(PlacementService.listing_id)).label('listings_count')
    ).filter(PlacementService.listing_id.in_(listing_ids)).first()

    if placement_data and placement_data.total_spent:
        placements = db.query(PlacementService.listing_id).filter(
            PlacementService.listing_id.in_(listing_ids)
        ).all()
        placement_listing_ids = [p.listing_id for p in placements]

        total_contacts = db.query(func.sum(DailyStat.total_contacts)).filter(
            DailyStat.listing_id.in_(placement_listing_ids)
        ).scalar() or 0

        cpc = float(placement_data.total_spent) / float(total_contacts) if total_contacts > 0 else 0

        # Средний ROI для размещений
        roi_values = []
        for lid in placement_listing_ids:
            analyt = db.query(ListingAnalyticsCache).filter(
                ListingAnalyticsCache.listing_id == lid
            ).first()
            if analyt:
                roi_values.append(analyt.roi)

        avg_roi = sum(roi_values) / len(roi_values) if roi_values else 0

        stats.append({
            "service_type": "placement",
            "service_name": "Размещение",
            "total_spent": round(float(placement_data.total_spent), 2),
            "total_contacts": int(total_contacts),
            "avg_cpc": round(cpc, 2),
            "avg_roi": round(avg_roi, 2),
            "listings_count": int(placement_data.listings_count or 0)
        })

    # Продвижение
    promotion_data = db.query(
        func.sum(PromotionService.budget).label('total_spent'),
        func.count(func.distinct(PromotionService.listing_id)).label('listings_count')
    ).filter(PromotionService.listing_id.in_(listing_ids)).first()

    if promotion_data and promotion_data.total_spent:
        promotions = db.query(PromotionService.listing_id).filter(
            PromotionService.listing_id.in_(listing_ids)
        ).all()
        promotion_listing_ids = [p.listing_id for p in promotions]

        total_contacts = db.query(func.sum(DailyStat.total_contacts)).filter(
            DailyStat.listing_id.in_(promotion_listing_ids)
        ).scalar() or 0

        cpc = float(promotion_data.total_spent) / float(total_contacts) if total_contacts > 0 else 0

        roi_values = []
        for lid in promotion_listing_ids:
            analyt = db.query(ListingAnalyticsCache).filter(
                ListingAnalyticsCache.listing_id == lid
            ).first()
            if analyt:
                roi_values.append(analyt.roi)

        avg_roi = sum(roi_values) / len(roi_values) if roi_values else 0

        stats.append({
            "service_type": "promotion",
            "service_name": "Продвижение",
            "total_spent": round(float(promotion_data.total_spent), 2),
            "total_contacts": int(total_contacts),
            "avg_cpc": round(cpc, 2),
            "avg_roi": round(avg_roi, 2),
            "listings_count": int(promotion_data.listings_count or 0)
        })

    # Визуальные улучшения
    appearance_data = db.query(
        func.sum(AppearanceService.price).label('total_spent'),
        func.count(func.distinct(AppearanceService.listing_id)).label('listings_count')
    ).filter(AppearanceService.listing_id.in_(listing_ids)).first()

    if appearance_data and appearance_data.total_spent:
        appearance = db.query(AppearanceService.listing_id).filter(
            AppearanceService.listing_id.in_(listing_ids)
        ).all()
        appearance_listing_ids = [a.listing_id for a in appearance]

        total_contacts = db.query(func.sum(DailyStat.total_contacts)).filter(
            DailyStat.listing_id.in_(appearance_listing_ids)
        ).scalar() or 0

        cpc = float(appearance_data.total_spent) / float(total_contacts) if total_contacts > 0 else 0

        roi_values = []
        for lid in appearance_listing_ids:
            analyt = db.query(ListingAnalyticsCache).filter(
                ListingAnalyticsCache.listing_id == lid
            ).first()
            if analyt:
                roi_values.append(analyt.roi)

        avg_roi = sum(roi_values) / len(roi_values) if roi_values else 0

        stats.append({
            "service_type": "appearance",
            "service_name": "Визуальные улучшения",
            "total_spent": round(float(appearance_data.total_spent), 2),
            "total_contacts": int(total_contacts),
            "avg_cpc": round(cpc, 2),
            "avg_roi": round(avg_roi, 2),
            "listings_count": int(appearance_data.listings_count or 0)
        })

    return stats


def get_listings_matrix(db: Session, user_id: int) -> list:
    """Матрица всех объявлений с метриками"""

    listings = db.query(Listing).filter(Listing.user_id == user_id).all()

    matrix = []
    for listing in listings:
        analytics = calculate_listing_analytics(db, listing.id)

        matrix.append({
            "id": listing.id,
            "title": listing.title,
            "price": listing.price,
            "total_spent": analytics["total_spent"],
            "total_revenue": analytics["total_revenue"],
            "total_contacts": analytics["total_contacts"],
            "roi": analytics["roi"],
            "margin": analytics["margin"],
            "cpc": analytics["cpc"],
            "payback_days": analytics.get("payback_days")
        })

    # Сортировать по ROI по убыванию
    matrix.sort(key=lambda x: x["roi"], reverse=True)

    return matrix


def get_listing_break_even_data(db: Session, listing_id: int, start_date: str = None, end_date: str = None) -> dict:
    """Трекер окупаемости: общие расходы (статичная линия), накопительный доход, точка безубыточности"""

    # Обработка переданных дат или использование автоматического диапазона
    if start_date and end_date:
        try:
            start_d = datetime.fromisoformat(start_date).date()
            end_d = datetime.fromisoformat(end_date).date()
        except ValueError:
            # Если формат неправильный, используем автоматический диапазон
            end_d = date.today()
            start_d = end_d - timedelta(days=30)
    else:
        end_d = date.today()
        # Найти самую раннюю дату начала любой услуги
        earliest_dates = []

        earliest_placement = db.query(func.min(PlacementService.start_date)).filter(
            PlacementService.listing_id == listing_id
        ).scalar()
        if earliest_placement:
            earliest_dates.append(earliest_placement)

        earliest_promotion = db.query(func.min(PromotionService.start_date)).filter(
            PromotionService.listing_id == listing_id
        ).scalar()
        if earliest_promotion:
            earliest_dates.append(earliest_promotion)

        earliest_appearance = db.query(func.min(AppearanceService.start_date)).filter(
            AppearanceService.listing_id == listing_id
        ).scalar()
        if earliest_appearance:
            earliest_dates.append(earliest_appearance)

        # Начать с самой ранней даты или с сегодня - 30 дней, если нет услуг
        if earliest_dates:
            start_d = min(earliest_dates)
        else:
            start_d = end_d - timedelta(days=30)

    # Рассчитать ОБЩИЕ расходы (сумма всех услуг)
    total_placement_cost = db.query(func.sum(PlacementService.price)).filter(
        PlacementService.listing_id == listing_id
    ).scalar() or 0

    total_promotion_cost = db.query(func.sum(PromotionService.budget)).filter(
        PromotionService.listing_id == listing_id
    ).scalar() or 0

    total_appearance_cost = db.query(func.sum(AppearanceService.price)).filter(
        AppearanceService.listing_id == listing_id
    ).scalar() or 0

    total_expenses = float(total_placement_cost) + float(total_promotion_cost) + float(total_appearance_cost)

    # Ежедневные доходы
    revenues_by_date = {}
    for rev in db.query(ListingRevenue).filter(ListingRevenue.listing_id == listing_id).all():
        if start_d <= rev.date <= end_d:
            revenues_by_date[rev.date] = revenues_by_date.get(rev.date, 0) + rev.revenue_amount

    # Собрать данные по датам
    dates = []
    revenues_list = []
    expenses_list = []
    profit_list = []
    cumulative_revenue = 0
    break_even_day = None

    current_date = start_d
    while current_date <= end_d:
        dates.append(str(current_date))
        daily_revenue = revenues_by_date.get(current_date, 0)

        cumulative_revenue += daily_revenue
        profit = cumulative_revenue - total_expenses

        revenues_list.append(round(cumulative_revenue, 2))
        expenses_list.append(round(total_expenses, 2))  # Статичная линия затрат
        profit_list.append(round(profit, 2))

        # Найти день окупаемости
        if break_even_day is None and profit >= 0:
            break_even_day = str(current_date)

        current_date += timedelta(days=1)

    remaining_to_break_even = max(0, total_expenses - cumulative_revenue)

    # Расчёт ROI и чистой прибыли
    net_profit = cumulative_revenue - total_expenses
    roi = (net_profit / total_expenses * 100) if total_expenses > 0 else 0

    return {
        "dates": dates,
        "revenues": revenues_list,
        "expenses": expenses_list,
        "profit": profit_list,
        "break_even_day": break_even_day,
        "remaining_to_break_even": round(remaining_to_break_even, 2),
        "total_spent": round(total_expenses, 2),
        "total_revenue": round(cumulative_revenue, 2),
        "net_profit": round(net_profit, 2),
        "roi": round(roi, 2)
    }


def get_listing_cpc_trend(db: Session, listing_id: int, days: int = 30, threshold: float = 50, start_date: str = None, end_date: str = None) -> dict:
    """Накопительный CPC по дням: (общий расход) / (контакты на момент дня)"""

    if start_date and end_date:
        try:
            start_d = datetime.fromisoformat(start_date).date()
            end_d = datetime.fromisoformat(end_date).date()
        except ValueError:
            end_d = date.today()
            start_d = end_d - timedelta(days=days)
    else:
        end_d = date.today()
        start_d = end_d - timedelta(days=days)

    # Получить ОБЩИЙ расход по объявлению
    total_placement_cost = db.query(func.sum(PlacementService.price)).filter(
        PlacementService.listing_id == listing_id
    ).scalar() or 0

    total_promotion_cost = db.query(func.sum(PromotionService.budget)).filter(
        PromotionService.listing_id == listing_id
    ).scalar() or 0

    total_appearance_cost = db.query(func.sum(AppearanceService.price)).filter(
        AppearanceService.listing_id == listing_id
    ).scalar() or 0

    total_spent = float(total_placement_cost) + float(total_promotion_cost) + float(total_appearance_cost)

    # Получить дневные контакты в хронологическом порядке
    daily_stats = db.query(DailyStat).filter(
        DailyStat.listing_id == listing_id,
        DailyStat.date >= start_d,
        DailyStat.date <= end_d
    ).order_by(DailyStat.date).all()

    dates = []
    daily_cpc_list = []
    cumulative_contacts = 0

    for stat in daily_stats:
        dates.append(str(stat.date))
        cumulative_contacts += stat.total_contacts

        # Накопительный CPC = общий расход / накопительные контакты на момент дня
        cumulative_cpc = total_spent / cumulative_contacts if cumulative_contacts > 0 else 0
        daily_cpc_list.append(round(cumulative_cpc, 2))

    # Тренд: растёт / падает / стабилен
    trend = "stable"
    if len(daily_cpc_list) > 5:
        first_half = sum(daily_cpc_list[:len(daily_cpc_list)//2]) / (len(daily_cpc_list)//2)
        second_half = sum(daily_cpc_list[len(daily_cpc_list)//2:]) / (len(daily_cpc_list) - len(daily_cpc_list)//2)
        if second_half > first_half * 1.1:
            trend = "up"
        elif second_half < first_half * 0.9:
            trend = "down"

    overall_cpc = total_spent / cumulative_contacts if cumulative_contacts > 0 else 0

    return {
        "dates": dates,
        "daily_cpc": daily_cpc_list,
        "threshold": threshold,
        "overall_cpc": round(overall_cpc, 2),
        "trend": trend
    }


def get_listing_conversion_funnel(db: Session, listing_id: int, start_date: str = None, end_date: str = None) -> dict:
    """Воронка конверсии с бенчмарками по категории"""

    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if not listing:
        return {"error": "Listing not found"}

    # Обработка переданных дат
    date_filter = None
    deals_date_filter = None
    if start_date and end_date:
        try:
            start_d = datetime.fromisoformat(start_date).date()
            end_d = datetime.fromisoformat(end_date).date()
            date_filter = (DailyStat.date >= start_d, DailyStat.date <= end_d)
            deals_date_filter = (ListingRevenue.date >= start_d, ListingRevenue.date <= end_d)
        except ValueError:
            pass

    # Данные текущего объявления
    query = db.query(func.sum(DailyStat.total_views)).filter(DailyStat.listing_id == listing_id)
    if date_filter:
        query = query.filter(*date_filter)
    total_views = int(query.scalar() or 0)

    query = db.query(func.sum(DailyStat.total_contacts)).filter(DailyStat.listing_id == listing_id)
    if date_filter:
        query = query.filter(*date_filter)
    total_contacts = int(query.scalar() or 0)

    query = db.query(func.sum(DailyStat.favorites)).filter(DailyStat.listing_id == listing_id)
    if date_filter:
        query = query.filter(*date_filter)
    total_favorites = int(query.scalar() or 0)

    # Количество сделок (из доходов)
    query = db.query(func.sum(ListingRevenue.deals_count)).filter(ListingRevenue.listing_id == listing_id)
    if deals_date_filter:
        query = query.filter(*deals_date_filter)
    deals_count = int(query.scalar() or 0)

    # Средние по категории (все объявления в этой категории)
    category_listings = db.query(Listing.id).filter(
        Listing.category == listing.category
    ).all()
    category_listing_ids = [l.id for l in category_listings]

    avg_conversion_views_to_contacts = 0
    avg_conversion_contacts_to_deals = 0

    if category_listing_ids:
        query = db.query(func.sum(DailyStat.total_views)).filter(
            DailyStat.listing_id.in_(category_listing_ids)
        )
        if date_filter:
            query = query.filter(*date_filter)
        avg_views = query.scalar() or 1

        query = db.query(func.sum(DailyStat.total_contacts)).filter(
            DailyStat.listing_id.in_(category_listing_ids)
        )
        if date_filter:
            query = query.filter(*date_filter)
        avg_contacts = query.scalar() or 0

        if avg_views > 0:
            avg_conversion_views_to_contacts = (float(avg_contacts) / float(avg_views)) * 100

        if avg_contacts > 0:
            query = db.query(func.sum(ListingRevenue.deals_count)).filter(
                ListingRevenue.listing_id.in_(category_listing_ids)
            )
            if deals_date_filter:
                query = query.filter(*deals_date_filter)
            avg_deals = query.scalar() or 0
            avg_conversion_contacts_to_deals = (float(avg_deals) / float(avg_contacts)) * 100

    # Расчёты для текущего объявления
    conversion_views_to_contacts = (total_contacts / total_views * 100) if total_views > 0 else 0
    conversion_contacts_to_favorites = (total_favorites / total_contacts * 100) if total_contacts > 0 else 0
    conversion_contacts_to_deals = (deals_count / total_contacts * 100) if total_contacts > 0 else 0

    return {
        "stages": [
            {
                "name": "Просмотры",
                "value": total_views,
                "conversion": 100
            },
            {
                "name": "Контакты",
                "value": total_contacts,
                "conversion": round(conversion_views_to_contacts, 1)
            },
            {
                "name": "Избранное",
                "value": total_favorites,
                "conversion": round(conversion_contacts_to_favorites, 1)
            },
            {
                "name": "Продажи",
                "value": deals_count,
                "conversion": round(conversion_contacts_to_deals, 1)
            }
        ]
    }


def get_listing_forecast_comparison(db: Session, listing_id: int, start_date: str = None, end_date: str = None) -> dict:
    """Реальные просмотры vs прогноз Авито"""

    # Получить все прогнозы
    forecasts = db.query(ListingForecast).filter(
        ListingForecast.listing_id == listing_id
    ).order_by(ListingForecast.start_date).all()

    if not forecasts:
        return {
            "dates": [],
            "actual_views": [],
            "forecast_min": [],
            "forecast_max": [],
            "performance_pct": 0,
            "message": "No forecasts available"
        }

    # Получить реальные просмотры
    if start_date and end_date:
        try:
            start_d = datetime.fromisoformat(start_date).date()
            end_d = datetime.fromisoformat(end_date).date()
        except ValueError:
            start_d = min(f.start_date for f in forecasts)
            end_d = max(f.end_date for f in forecasts)
    else:
        start_d = min(f.start_date for f in forecasts)
        end_d = max(f.end_date for f in forecasts)

    daily_stats = db.query(DailyStat).filter(
        DailyStat.listing_id == listing_id,
        DailyStat.date >= start_d,
        DailyStat.date <= end_d
    ).order_by(DailyStat.date).all()

    actual_views_by_date = {s.date: s.total_views for s in daily_stats}

    # Собрать данные по датам (накопительные просмотры)
    dates = []
    actual_views = []
    forecast_min_list = []
    forecast_max_list = []

    current_date = start_d
    total_forecast_min = 0
    total_forecast_max = 0
    cumulative_actual = 0

    while current_date <= end_d:
        dates.append(str(current_date))
        daily_actual = actual_views_by_date.get(current_date, 0)
        cumulative_actual += daily_actual
        actual_views.append(cumulative_actual)
        total_actual = cumulative_actual

        # Найти применимый прогноз на эту дату
        applicable_forecasts = [f for f in forecasts if f.start_date <= current_date <= f.end_date]
        if applicable_forecasts:
            # Усреднить прогнозы если их несколько
            avg_min = sum(f.views_min for f in applicable_forecasts) / len(applicable_forecasts)
            avg_max = sum(f.views_max for f in applicable_forecasts) / len(applicable_forecasts)
            forecast_min_list.append(round(avg_min, 0))
            forecast_max_list.append(round(avg_max, 0))
            total_forecast_min += avg_min
            total_forecast_max += avg_max
        else:
            forecast_min_list.append(0)
            forecast_max_list.append(0)

        current_date += timedelta(days=1)

    # Расчёт производительности
    forecast_avg = (total_forecast_min + total_forecast_max) / 2 if (total_forecast_min + total_forecast_max) > 0 else 1
    performance_pct = round((total_actual / forecast_avg * 100) if forecast_avg > 0 else 0, 1)

    return {
        "dates": dates,
        "actual_views": actual_views,
        "forecast_min": forecast_min_list,
        "forecast_max": forecast_max_list,
        "performance_pct": performance_pct,
        "total_actual": total_actual,
        "total_forecast_min": round(total_forecast_min, 0),
        "total_forecast_max": round(total_forecast_max, 0)
    }


def get_listing_active_services(db: Session, listing_id: int, check_date: date) -> dict:
    """Активные услуги на конкретную дату с информацией о дне"""

    placements = db.query(PlacementService).filter(
        PlacementService.listing_id == listing_id,
        PlacementService.start_date <= check_date,
        PlacementService.end_date >= check_date
    ).all()

    promotions = db.query(PromotionService).filter(
        PromotionService.listing_id == listing_id,
        PromotionService.start_date <= check_date,
        PromotionService.end_date >= check_date
    ).all()

    appearances = db.query(AppearanceService).filter(
        AppearanceService.listing_id == listing_id,
        AppearanceService.start_date <= check_date,
        AppearanceService.end_date >= check_date
    ).all()

    services = []

    for p in placements:
        day_number = (check_date - p.start_date).days + 1
        total_days = (p.end_date - p.start_date).days + 1
        services.append({
            "type": "placement",
            "name": "Размещение",
            "day": day_number,
            "total_days": total_days,
            "emoji": "🔵"
        })

    for p in promotions:
        day_number = (check_date - p.start_date).days + 1
        total_days = (p.end_date - p.start_date).days + 1
        services.append({
            "type": "promotion",
            "name": f"Продвижение {p.promotion_type}",
            "day": day_number,
            "total_days": total_days,
            "emoji": "🟠"
        })

    for a in appearances:
        day_number = (check_date - a.start_date).days + 1
        total_days = (a.end_date - a.start_date).days + 1
        services.append({
            "type": "appearance",
            "name": f"Улучшение: {a.service_name}",
            "day": day_number,
            "total_days": total_days,
            "emoji": "🟡"
        })

    return {"services": services}


def is_old_listing(db: Session, listing_id: int, days_threshold: int = 7) -> bool:
    """Проверить, является ли объявление старым (создано более N дней назад)"""
    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if not listing:
        return False

    days_ago = (datetime.now().date() - listing.created_at.date()).days
    return days_ago > days_threshold


def get_listing_history_summary(db: Session, listing_id: int) -> dict:
    """Получить исторические данные объявления"""
    history = db.query(ListingHistorySummary).filter(
        ListingHistorySummary.listing_id == listing_id
    ).first()

    if not history:
        return {
            "has_history": False,
            "placement_cost": 0,
            "promotion_cost": 0,
            "appearance_cost": 0,
            "total_revenue": 0,
            "total_contacts": 0,
            "total_views": 0
        }

    return {
        "has_history": True,
        "placement_cost": float(history.placement_cost) if history.placement_cost else 0,
        "promotion_cost": float(history.promotion_cost) if history.promotion_cost else 0,
        "appearance_cost": float(history.appearance_cost) if history.appearance_cost else 0,
        "total_revenue": float(history.total_revenue) if history.total_revenue else 0,
        "total_contacts": history.total_contacts or 0,
        "total_views": history.total_views or 0,
        "summary_end_date": str(history.summary_end_date) if history.summary_end_date else None
    }


def create_listing_history_summary(
    db: Session,
    listing_id: int,
    placement_cost: float = 0,
    promotion_cost: float = 0,
    appearance_cost: float = 0,
    total_revenue: float = 0,
    total_contacts: int = 0,
    total_views: int = 0,
    summary_end_date: date = None,
    note: str = None
) -> ListingHistorySummary:
    """Создать историческое резюме для объявления"""

    if summary_end_date is None:
        summary_end_date = date.today() - timedelta(days=1)

    history = ListingHistorySummary(
        listing_id=listing_id,
        placement_cost=placement_cost,
        promotion_cost=promotion_cost,
        appearance_cost=appearance_cost,
        total_revenue=total_revenue,
        total_contacts=total_contacts,
        total_views=total_views,
        summary_end_date=summary_end_date,
        note=note
    )

    db.add(history)

    # Обновить флаг в объявлении
    listing = db.query(Listing).filter(Listing.id == listing_id).first()
    if listing:
        listing.history_summarized = True
        listing.history_end_date = summary_end_date

    db.commit()
    return history


def delete_listing_history_summary(db: Session, listing_id: int) -> bool:
    """Удалить историческое резюме объявления"""
    history = db.query(ListingHistorySummary).filter(
        ListingHistorySummary.listing_id == listing_id
    ).first()

    if history:
        db.delete(history)

        listing = db.query(Listing).filter(Listing.id == listing_id).first()
        if listing:
            listing.history_summarized = False
            listing.history_end_date = None

        db.commit()
        return True

    return False
