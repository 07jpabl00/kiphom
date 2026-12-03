"""KIPHOM entry point: Telegram bot (polling) + /health server in one process.

run_polling() blocks the event loop, so the bot is started manually
(initialize -> start -> start_polling) next to an aiohttp server.
"""

import asyncio
import logging
import signal
import sys

from aiohttp import web
from telegram.ext import Application

import config
from bot import services
from bot.handlers_review import register_fallback_handlers, register_review_handlers
from bot.handlers_start import register_start_handlers

logger = logging.getLogger("kiphom")


async def health(_request: web.Request) -> web.Response:
    return web.Response(text="ok")


def build_health_app() -> web.Application:
    app = web.Application()
    app.router.add_get("/health", health)
    return app


def build_bot(settings: config.Settings) -> Application:
    services.init(settings)
    # concurrent_updates: one user waiting for the photo analysis must not
    # block the others (by default updates are processed one at a time).
    application = (
        Application.builder().token(settings.telegram_token).concurrent_updates(True).build()
    )
    # Order matters: the review conversation first (so /start and /cancelar
    # mid-review are handled by it), then /start and /ayuda, then catch-alls.
    register_review_handlers(application)
    register_start_handlers(application)
    register_fallback_handlers(application)
    return application


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # httpx logs every request URL, and the URL contains the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("aiohttp.access").setLevel(logging.WARNING)


async def run(settings: config.Settings) -> None:
    runner = web.AppRunner(build_health_app())
    await runner.setup()
    site = web.TCPSite(runner, host="0.0.0.0", port=settings.port)
    await site.start()
    logger.info("Health server listening on port %s (GET /health)", settings.port)

    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except (NotImplementedError, RuntimeError):
            # Windows: Ctrl+C arrives as KeyboardInterrupt instead.
            pass

    application = build_bot(settings)
    try:
        async with application:
            await application.start()
            await application.updater.start_polling(drop_pending_updates=True)
            logger.info("Bot running in polling mode")
            try:
                await stop_event.wait()
            finally:
                logger.info("Stopping bot...")
                await application.updater.stop()
                await application.stop()
    finally:
        await runner.cleanup()
        logger.info("Stopped.")


def main() -> None:
    try:
        settings = config.load_settings()
    except config.ConfigError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        sys.exit(1)

    setup_logging(settings.log_level)
    try:
        asyncio.run(run(settings))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
