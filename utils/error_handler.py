from aiogram import Dispatcher
from aiogram.types import ErrorEvent
import logging

logger = logging.getLogger(__name__)


async def error_handler(event: ErrorEvent):
    logger.error(f"Error occurred: {event.exception}", exc_info=True)


def setup_error_handlers(dp: Dispatcher):
    dp.errors.register(error_handler)
