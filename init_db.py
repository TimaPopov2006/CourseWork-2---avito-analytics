#!/usr/bin/env python3
"""
Скрипт инициализации базы данных Avito Analytics
"""

import pymysql
import sys

# Параметры подключения
DB_HOST = "localhost"
DB_PORT = 3306
DB_USER = "root"
DB_PASSWORD = ""  # Измените если нужно
DB_NAME = "avito_analytics_new"
NEW_USER = "avito_user"
NEW_PASSWORD = "avito123"

def create_database():
    """Создать базу данных и пользователя"""

    print("=" * 60)
    print("Инициализация БД Avito Analytics")
    print("=" * 60)

    # Подключитесь к MySQL без БД
    try:
        print("\n[1/4] Подключение к MySQL...")
        connection = pymysql.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD if DB_PASSWORD else None,
            charset='utf8mb4'
        )
        cursor = connection.cursor()
        print("✅ Подключение успешно")
    except pymysql.Error as e:
        print(f"❌ Ошибка подключения: {e}")
        print("\nПроверьте:")
        print("1. MySQL запущен")
        print("2. Правильное имя пользователя (по умолчанию 'root')")
        print("3. Правильный пароль (по умолчанию пусто)")
        sys.exit(1)

    try:
        # Создать БД
        print("\n[2/4] Создание базы данных...")
        cursor.execute(f"""
            CREATE DATABASE IF NOT EXISTS {DB_NAME}
            CHARACTER SET utf8mb4
            COLLATE utf8mb4_unicode_ci
        """)
        print(f"✅ База данных '{DB_NAME}' создана")

        # Создать пользователя
        print("\n[3/4] Создание пользователя...")
        cursor.execute(f"DROP USER IF EXISTS '{NEW_USER}'@'localhost'")
        cursor.execute(f"""
            CREATE USER '{NEW_USER}'@'localhost' IDENTIFIED BY '{NEW_PASSWORD}'
        """)
        cursor.execute(f"""
            GRANT ALL PRIVILEGES ON {DB_NAME}.* TO '{NEW_USER}'@'localhost'
        """)
        cursor.execute("FLUSH PRIVILEGES")
        print(f"✅ Пользователь '{NEW_USER}' создан")

        # Загрузить SQL скрипт
        print("\n[4/4] Загрузка структуры БД...")
        with open('database.sql', 'r', encoding='utf-8') as f:
            sql_content = f.read()

        # Разделить на отдельные запросы
        queries = sql_content.split(';')

        # Переключиться на нужную БД
        cursor.execute(f"USE {DB_NAME}")

        for i, query in enumerate(queries):
            query = query.strip()
            if query:
                try:
                    cursor.execute(query)
                except pymysql.Error as e:
                    # Игнорировать ошибки "already exists"
                    if "already exists" not in str(e):
                        print(f"⚠️  Ошибка в запросе {i+1}: {e}")

        connection.commit()
        print("✅ База данных инициализирована")

        # Показать информацию о подключении
        print("\n" + "=" * 60)
        print("✅ УСПЕШНО!")
        print("=" * 60)
        print("\nДанные для подключения:")
        print(f"  Host: {DB_HOST}")
        print(f"  Port: {DB_PORT}")
        print(f"  Database: {DB_NAME}")
        print(f"  User: {NEW_USER}")
        print(f"  Password: {NEW_PASSWORD}")
        print("\nТеперь можно запустить приложение:")
        print("  python main.py")
        print("=" * 60)

    except pymysql.Error as e:
        print(f"❌ Ошибка выполнения SQL: {e}")
        sys.exit(1)
    finally:
        cursor.close()
        connection.close()

if __name__ == "__main__":
    create_database()
