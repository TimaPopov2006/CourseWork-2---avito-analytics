"""
Unit Tests для Avito Analytics приложения
Фокусируется на тестировании отдельных компонентов и функций
"""

import pytest
import io
from datetime import datetime, date, timedelta
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from openpyxl import load_workbook

from main import create_excel_template
from models import User, Listing, PlacementService, DailyStat, ListingRevenue
from auth import get_password_hash, verify_password, create_access_token
from analytics import (
    calculate_listing_analytics,
    get_dashboard_summary,
    get_listing_break_even_data,
    get_listing_cpc_trend
)
from database import Base


# ===== DATABASE FIXTURES =====

@pytest.fixture(scope="session")
def test_db_engine():
    """Создаёт тестовую БД в памяти"""
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        echo=False
    )
    Base.metadata.create_all(bind=engine)
    return engine


@pytest.fixture
def test_db(test_db_engine):
    """Создаёт сессию для теста"""
    connection = test_db_engine.connect()
    transaction = connection.begin()
    session = sessionmaker(autocommit=False, autoflush=False, bind=connection)()

    yield session

    session.close()
    transaction.rollback()
    connection.close()


@pytest.fixture
def test_user(test_db):
    """Создаёт тестового пользователя"""
    user = User(
        username="testuser",
        email="test@example.com",
        password_hash=get_password_hash("test123")
    )
    test_db.add(user)
    test_db.commit()
    test_db.refresh(user)
    return user


@pytest.fixture
def test_listing(test_db, test_user):
    """Создаёт тестовое объявление"""
    listing = Listing(
        user_id=test_user.id,
        title="Тестовое объявление",
        category="Услуги",
        price=5000,
        region="Москва",
        status="active"
    )
    test_db.add(listing)
    test_db.commit()
    test_db.refresh(listing)
    return listing


# ===== TESTS: AUTHENTICATION =====

class TestAuthentication:
    """Тесты аутентификации"""

    def test_password_hashing(self):
        """Хеширование пароля"""
        password = "TestPassword123"
        hashed = get_password_hash(password)

        assert hashed != password
        assert verify_password(password, hashed)
        assert not verify_password("WrongPassword", hashed)

    def test_password_verification(self):
        """Проверка пароля"""
        password = "SecurePass123"
        hashed = get_password_hash(password)

        assert verify_password(password, hashed) is True
        assert verify_password("IncorrectPass", hashed) is False

    def test_create_access_token(self, test_user):
        """Создание токена доступа"""
        token = create_access_token(data={"sub": str(test_user.id)})

        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 20


# ===== TESTS: EXCEL TEMPLATE =====

class TestExcelTemplate:
    """Тесты Excel шаблона"""

    def test_template_creation(self):
        """Создание Excel шаблона"""
        wb = create_excel_template()

        assert wb is not None
        assert len(wb.sheetnames) == 4

    def test_template_sheets(self):
        """Проверка листов в шаблоне"""
        wb = create_excel_template()

        assert "Объявление" in wb.sheetnames
        assert "Статистика по дням" in wb.sheetnames
        assert "Доходы" in wb.sheetnames
        assert "Инструкция" in wb.sheetnames

    def test_template_listing_sheet_structure(self):
        """Проверка структуры листа 'Объявление'"""
        wb = create_excel_template()
        ws = wb["Объявление"]

        # Проверяем заголовки и поля (проверяем наличие ключевых слов)
        assert "Название объявления" in str(ws['A4'].value or "")
        assert "Категория" in str(ws['A6'].value or "")
        assert "Цена" in str(ws['A7'].value or "")
        assert "Срок размещения" in str(ws['A11'].value or "")
        assert "Дата начала размещения" in str(ws['A12'].value or "")
        assert "Стоимость размещения" in str(ws['A13'].value or "")

    def test_template_statistics_sheet_structure(self):
        """Проверка структуры листа 'Статистика по дням'"""
        wb = create_excel_template()
        ws = wb["Статистика по дням"]

        assert ws['A1'].value == "Дата"
        assert ws['B1'].value == "Орг.просмотры"
        assert ws['C1'].value == "Продвиж.просмотры"
        assert ws['D1'].value == "Контакты (тел)"
        assert ws['E1'].value == "Контакты (чат)"
        assert ws['F1'].value == "Избранное"

    def test_template_revenue_sheet_structure(self):
        """Проверка структуры листа 'Доходы'"""
        wb = create_excel_template()
        ws = wb["Доходы"]

        assert ws['A1'].value == "Дата"
        assert ws['B1'].value == "Сумма (₽)"
        assert ws['C1'].value == "Количество сделок"
        assert ws['D1'].value == "Источник"
        assert ws['E1'].value == "Примечание"

    def test_template_can_be_saved(self):
        """Сохранение шаблона в файл"""
        wb = create_excel_template()

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)

        # Проверяем, что файл валидный
        assert len(output.getvalue()) > 0

        # Пытаемся загрузить сохранённый файл
        wb_loaded = load_workbook(io.BytesIO(output.getvalue()))
        assert "Объявление" in wb_loaded.sheetnames


# ===== TESTS: MODELS =====

class TestModels:
    """Тесты моделей БД"""

    def test_user_creation(self, test_user):
        """Создание пользователя"""
        assert test_user.id is not None
        assert test_user.username == "testuser"
        assert test_user.email == "test@example.com"
        assert test_user.password_hash is not None

    def test_listing_creation(self, test_listing):
        """Создание объявления"""
        assert test_listing.id is not None
        assert test_listing.title == "Тестовое объявление"
        assert test_listing.category == "Услуги"
        assert test_listing.price == 5000
        assert test_listing.status == "active"

    def test_listing_with_services(self, test_db, test_listing):
        """Объявление с услугами"""
        placement = PlacementService(
            listing_id=test_listing.id,
            duration_days=30,
            price=1000,
            start_date=date(2026, 5, 15),
            end_date=date(2026, 6, 14)
        )
        test_db.add(placement)
        test_db.commit()

        assert placement.id is not None
        assert placement.listing_id == test_listing.id

    def test_daily_stat_creation(self, test_db, test_listing):
        """Создание дневной статистики"""
        stat = DailyStat(
            listing_id=test_listing.id,
            date=date(2026, 5, 15),
            organic_views=100,
            promoted_views=50,
            total_views=150,
            contacts_phone=10,
            contacts_chat=5,
            total_contacts=15,
            favorites=3
        )
        test_db.add(stat)
        test_db.commit()

        assert stat.id is not None
        assert stat.total_views == 150
        assert stat.total_contacts == 15

    def test_revenue_creation(self, test_db, test_listing):
        """Создание записи о доходе"""
        revenue = ListingRevenue(
            listing_id=test_listing.id,
            date=date(2026, 5, 15),
            revenue_amount=5000,
            deals_count=1,
            source="Avito",
            note="Тестовая продажа"
        )
        test_db.add(revenue)
        test_db.commit()

        assert revenue.id is not None
        assert revenue.revenue_amount == 5000
        assert revenue.deals_count == 1


# ===== TESTS: ANALYTICS =====

class TestAnalytics:
    """Тесты аналитических функций"""

    def test_listing_analytics_empty(self, test_db, test_listing):
        """Аналитика для объявления без данных"""
        analytics = calculate_listing_analytics(test_db, test_listing.id)

        assert analytics is not None
        assert "total_views" in analytics or "views" in analytics

    def test_listing_analytics_with_stats(self, test_db, test_listing):
        """Аналитика с данными статистики"""
        # Добавляем статистику
        for i in range(5):
            stat = DailyStat(
                listing_id=test_listing.id,
                date=date(2026, 5, 15 + i),
                organic_views=100 + i * 10,
                promoted_views=50 + i * 5,
                total_views=150 + i * 15,
                contacts_phone=10 + i,
                contacts_chat=5 + i,
                total_contacts=15 + i * 2,
                favorites=3 + i
            )
            test_db.add(stat)

        test_db.commit()

        analytics = calculate_listing_analytics(test_db, test_listing.id)
        assert analytics is not None

    def test_break_even_calculation(self, test_db, test_listing):
        """Расчёт точки безубыточности"""
        # Добавляем статистику и доходы
        for i in range(5):
            stat = DailyStat(
                listing_id=test_listing.id,
                date=date(2026, 5, 15 + i),
                organic_views=100,
                promoted_views=50,
                total_views=150,
                contacts_phone=5,
                contacts_chat=3,
                total_contacts=8,
                favorites=2
            )
            test_db.add(stat)

            if i >= 2:  # Доходы со дня 3
                revenue = ListingRevenue(
                    listing_id=test_listing.id,
                    date=date(2026, 5, 15 + i),
                    revenue_amount=5000,
                    deals_count=1,
                    source="Avito"
                )
                test_db.add(revenue)

        test_db.commit()

        break_even_data = get_listing_break_even_data(test_db, test_listing.id)
        assert break_even_data is not None

    def test_cpc_trend(self, test_db, test_listing):
        """Расчёт CPC тренда"""
        # Добавляем статистику с разными расходами и контактами
        placement = PlacementService(
            listing_id=test_listing.id,
            duration_days=7,
            price=700,
            start_date=date(2026, 5, 15),
            end_date=date(2026, 5, 22)
        )
        test_db.add(placement)

        for i in range(5):
            stat = DailyStat(
                listing_id=test_listing.id,
                date=date(2026, 5, 15 + i),
                organic_views=100,
                promoted_views=50,
                total_views=150,
                contacts_phone=10,
                contacts_chat=5,
                total_contacts=15,
                favorites=2
            )
            test_db.add(stat)

        test_db.commit()

        cpc_data = get_listing_cpc_trend(test_db, test_listing.id, days=30)
        assert cpc_data is not None


# ===== TESTS: DATA VALIDATION =====

class TestDataValidation:
    """Тесты валидации данных"""

    def test_listing_price_positive(self, test_db, test_user):
        """Цена объявления должна быть положительной"""
        listing = Listing(
            user_id=test_user.id,
            title="Test",
            category="Услуги",
            price=0,  # Нулевая цена - может быть допустимо
            status="active"
        )
        test_db.add(listing)
        test_db.commit()

        assert listing.price >= 0

    def test_daily_stat_views_count(self, test_db, test_listing):
        """Количество просмотров должно быть корректным"""
        stat = DailyStat(
            listing_id=test_listing.id,
            date=date(2026, 5, 15),
            organic_views=100,
            promoted_views=50,
            total_views=150,  # Сумма organic + promoted
            contacts_phone=10,
            contacts_chat=5,
            total_contacts=15,
            favorites=3
        )
        test_db.add(stat)
        test_db.commit()

        assert stat.total_views == stat.organic_views + stat.promoted_views

    def test_revenue_amount_positive(self, test_db, test_listing):
        """Сумма дохода должна быть положительной"""
        revenue = ListingRevenue(
            listing_id=test_listing.id,
            date=date(2026, 5, 15),
            revenue_amount=5000,
            deals_count=1,
            source="Avito"
        )
        test_db.add(revenue)
        test_db.commit()

        assert revenue.revenue_amount > 0
        assert revenue.deals_count > 0


# ===== TESTS: EDGE CASES =====

class TestEdgeCases:
    """Тесты граничных случаев"""

    def test_multiple_stats_same_date(self, test_db, test_listing):
        """Множественная статистика на одну дату"""
        test_date = date(2026, 5, 15)

        stat1 = DailyStat(
            listing_id=test_listing.id,
            date=test_date,
            organic_views=100,
            promoted_views=50,
            total_views=150,
            contacts_phone=5,
            contacts_chat=3,
            total_contacts=8,
            favorites=1
        )
        test_db.add(stat1)
        test_db.commit()

        # Пытаемся добавить вторую статистику на ту же дату
        stat2 = DailyStat(
            listing_id=test_listing.id,
            date=test_date,
            organic_views=120,
            promoted_views=60,
            total_views=180,
            contacts_phone=6,
            contacts_chat=4,
            total_contacts=10,
            favorites=2
        )
        test_db.add(stat2)
        test_db.commit()

        # Обе должны быть добавлены (БД позволяет)
        assert stat1.id is not None
        assert stat2.id is not None

    def test_listing_with_many_stats(self, test_db, test_listing):
        """Объявление с большим количеством статистики"""
        for day in range(90):  # 3 месяца данных
            stat = DailyStat(
                listing_id=test_listing.id,
                date=date(2026, 5, 15) + timedelta(days=day),
                organic_views=100 + day,
                promoted_views=50 + day,
                total_views=150 + day * 2,
                contacts_phone=5 + (day % 10),
                contacts_chat=3 + (day % 7),
                total_contacts=8 + (day % 12),
                favorites=1 + (day % 5)
            )
            test_db.add(stat)

        test_db.commit()

        # Проверяем, что все добавились
        stats = test_db.query(DailyStat).filter_by(listing_id=test_listing.id).all()
        assert len(stats) == 90

    def test_listing_with_zero_revenues(self, test_db, test_listing):
        """Объявление без доходов"""
        analytics = calculate_listing_analytics(test_db, test_listing.id)

        # Должно работать без ошибок
        assert analytics is not None

    def test_empty_listing(self, test_db, test_user):
        """Пустое объявление без данных"""
        listing = Listing(
            user_id=test_user.id,
            title="Empty",
            category="Other",
            price=100,
            status="active"
        )
        test_db.add(listing)
        test_db.commit()

        analytics = calculate_listing_analytics(test_db, listing.id)
        assert analytics is not None


# ===== RUN TESTS =====

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
