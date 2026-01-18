import os
from dotenv import load_dotenv

class Config:
    """Конфигурация приложения"""
    
    # Настройки Telegram бота
    BOT_TOKEN: str = os.environ["BOT_TOKEN"]
    
    # URL Mini App (ссылка на ваш хостинг или ngrok)
    WEBAPP_URL: str = os.environ["WEBAPP_URL"]
    
    # Права администратора (ID через запятую)
    ADMIN_IDS: list = [
        int(x) for x in os.environ["ADMIN_IDS"].split(",") if x
    ]
    
    # Настройки базы данных
    DATABASE_URL: str = "/data/shop.db"
    
    # Настройки сервера
    HOST: str = os.environ["HOST"]
    PORT: int = int(os.environ["PORT"])
    DEBUG: bool = os.environ["DEBUG"].lower() == "true"
    
    # Настройки магазина
    SHOP_NAME: str = os.environ["SHOP_NAME"]
    CURRENCY: str = os.environ["CURRENCY"]
    CURRENCY_SYMBOL: str = os.environ["CURRENCY_SYMBOL"]

# Создаем экземпляр конфига для импорта в другие файлы
config = Config()