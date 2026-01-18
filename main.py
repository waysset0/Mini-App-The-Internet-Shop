# main.py - Запуск всех модулей
import threading
import asyncio
import signal
import sys
import logging
import time

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

shutdown_event = threading.Event()


def run_api_server():
    """Запуск FastAPI сервера"""
    try:
        logger.info("🚀 Запуск API сервера...")
        import uvicorn
        from app import app
        
        # Отключаем обработку сигналов в uvicorn тоже
        config = uvicorn.Config(
            app,
            host="0.0.0.0",
            port=8000,
            log_level="info"
        )
        server = uvicorn.Server(config)
        
        # Отключаем установку сигналов
        server.install_signal_handlers = lambda: None
        
        server.run()
    except Exception as e:
        logger.error(f"❌ Ошибка API: {e}")
        import traceback
        traceback.print_exc()


def run_telegram_bot():
    """Запуск Telegram бота"""
    try:
        logger.info("🤖 Запуск Telegram бота...")
        
        # Создаём новый event loop для этого потока
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        # Импортируем ПОСЛЕ установки event loop
        from bot import main as bot_main
        
        # Запускаем
        loop.run_until_complete(bot_main())
        
    except Exception as e:
        logger.error(f"❌ Ошибка бота: {e}")
        import traceback
        traceback.print_exc()
    finally:
        try:
            loop.close()
        except:
            pass


def signal_handler(signum, frame):
    """Обработчик сигналов в главном потоке"""
    logger.info("\n⏹️ Получен сигнал остановки...")
    shutdown_event.set()
    # Даём потокам время на завершение
    time.sleep(1)
    sys.exit(0)


def main():
    # Регистрируем сигналы ТОЛЬКО в главном потоке
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    logger.info("=" * 50)
    logger.info("🏪 E-commerce Telegram Mini App")
    logger.info("=" * 50)
    
    # API сервер
    api_thread = threading.Thread(target=run_api_server, daemon=True, name="API")
    api_thread.start()
    logger.info("✅ API сервер запущен")
    
    time.sleep(2)
    
    # Telegram бот
    bot_thread = threading.Thread(target=run_telegram_bot, daemon=True, name="Bot")
    bot_thread.start()
    logger.info("✅ Telegram бот запущен")
    
    time.sleep(1)
    
    logger.info("=" * 50)
    logger.info("📡 API: http://localhost:8000")
    logger.info("🤖 Бот: активен")
    logger.info("Нажмите Ctrl+C для остановки")
    logger.info("=" * 50)
    
    # Главный цикл - держим программу запущенной
    try:
        while not shutdown_event.is_set():
            # Проверяем что потоки живы
            if not api_thread.is_alive():
                logger.error("❌ API поток упал!")
            if not bot_thread.is_alive():
                logger.error("❌ Bot поток упал!")
            time.sleep(5)
    except KeyboardInterrupt:
        logger.info("\n⏹️ Ctrl+C получен")
    
    logger.info("👋 Завершено")


if __name__ == "__main__":
    main()