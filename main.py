import asyncio
import json
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.utils.keyboard import InlineKeyboardBuilder
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import Config
from utils.error_handler import setup_error_handlers
import os
from typing import Union
import re

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("bot.log", encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


bot = Bot(token=Config.BOT_TOKEN)
dp = Dispatcher()

ITEMS_PER_PAGE = 10


def load_json_data(filename):
    filepath = os.path.join(Config.DATA_DIR, filename)
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logger.error(f"Error loading {filename}: {e}")
        return {}


def get_main_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🏛 Объединения вуза",
                   callback_data="main_menu_orgs")
    builder.button(text="📋 Программы и проекты",
                   callback_data="main_menu_programs")
    builder.button(text="👥 Поиск единомышленников",
                   callback_data="main_menu_search")
    builder.button(text="👤 Профиль", callback_data="main_menu_profile")
    builder.adjust(1)
    return builder.as_markup()


def get_back_to_main_menu_keyboard():
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    return builder.as_markup()


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    welcome_text = (
        "👋 Привет, студент УлГТУ!\n\n"
        "Я - твой цифровой помощник «Проектный Драйв Бот».\n"
        "Я помогу тебе:\n"
        "• Узнать о студенческих объединениях\n"
        "• Найти интересные программы и проекты\n"
        "• Найти единомышленников для совместной работы\n\n"
        "Выбери нужный раздел 👇"
    )
    await message.answer(
        welcome_text,
        reply_markup=get_main_menu_keyboard(),
        parse_mode="HTML"
    )


@dp.callback_query(F.data == "back_to_main_menu")
async def back_to_main_menu(callback: types.CallbackQuery):
    welcome_text = (
        "👋 Главное меню\n\n"
        "Выбери нужный раздел 👇"
    )
    try:
        await callback.message.edit_text(
            welcome_text,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="HTML"
        )
    except Exception:
        await callback.message.answer(
            welcome_text,
            reply_markup=get_main_menu_keyboard(),
            parse_mode="HTML"
        )
    await callback.answer()


@dp.callback_query(F.data == "main_menu_orgs")
async def handle_main_menu_orgs(callback: types.CallbackQuery):
    keyboard, text = await build_orgs_keyboard()
    if keyboard:
        await callback.message.edit_text(
            text,
            reply_markup=keyboard
        )
    else:
        await callback.message.edit_text(text)
    await callback.answer()


@dp.callback_query(F.data == "main_menu_programs")
async def handle_main_menu_programs(callback: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="Региональные",
                   callback_data="programs_regional_page_0")
    builder.button(text="Федеральные",
                   callback_data="programs_federal_page_0")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(2)
    await callback.message.edit_text(
        "Выберите тип программ:",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@dp.callback_query(F.data == "main_menu_search")
async def handle_main_menu_search(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    profiles = load_profiles()

    if user_id not in profiles:
        builder = InlineKeyboardBuilder()
        builder.button(text="🛠 Заполнить профиль",
                       callback_data="fill_profile")
        builder.button(text="🔙 Назад в главное меню",
                       callback_data="back_to_main_menu")
        builder.adjust(1)
        await callback.message.edit_text(
            "Для поиска единомышленников необходимо заполнить профиль. "
            "Хотите заполнить его сейчас?",
            reply_markup=builder.as_markup()
        )
        return

    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 По интересам",
                   callback_data="search_by_interest")
    builder.button(text="🤝 Схожие интересы",
                   callback_data="search_similar_interests")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.edit_text(
        "Выберите тип поиска единомышленников:",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@dp.callback_query(F.data == "main_menu_profile")
async def handle_main_menu_profile(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    profiles = load_profiles()
    interests = load_interests()

    if user_id not in profiles:
        builder = InlineKeyboardBuilder()
        builder.button(text="🛠 Заполнить профиль",
                       callback_data="fill_profile")
        builder.button(text="🔙 Назад в главное меню",
                       callback_data="back_to_main_menu")
        builder.adjust(1)
        await callback.message.edit_text(
            "Ваш профиль не заполнен. Хотите заполнить его сейчас?",
            reply_markup=builder.as_markup()
        )
    else:
        profile = profiles[user_id]
        user_interests = []
        for interest_id in profile['interests']:
            interest = next((i for i
                             in interests if i['id'] == interest_id), None)
            if interest:
                user_interests.append(interest['name'])
            else:
                user_interests.append(f"Неизвестный интерес (ID: {
                    interest_id
                })")

        interests_text = "\n".join([f"• {name}" for name in user_interests])

        response = (
            f"👤 <b>Ваш профиль</b>\n\n"
            f"<b>Имя:</b> {profile['first_name']}\n"
            f"<b>Фамилия:</b> {profile['last_name']}\n\n"
            f"<b>Сферы интересов:</b>\n{interests_text}"
        )

        builder = InlineKeyboardBuilder()
        builder.button(text="✏️ Редактировать", callback_data="edit_profile")
        builder.button(text="🗑 Удалить", callback_data="delete_profile")
        builder.button(text="🔙 Назад в главное меню",
                       callback_data="back_to_main_menu")
        builder.adjust(1)

        await callback.message.edit_text(
            response,
            parse_mode="HTML",
            reply_markup=builder.as_markup()
        )
    await callback.answer()


async def build_orgs_keyboard(page: int = 0):
    organizations = load_json_data(Config.STUDENT_ORGANIZATIONS)
    if not organizations:
        return None, "Информация об объединениях временно недоступна."

    total_pages = (len(organizations) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE
    start_idx = page * ITEMS_PER_PAGE
    end_idx = min((page + 1) * ITEMS_PER_PAGE, len(organizations))
    current_orgs = organizations[start_idx:end_idx]

    builder = InlineKeyboardBuilder()
    for org in current_orgs:
        builder.button(
            text=org["name"], callback_data=f"org_{org['id']}_{page}"
        )

    pagination_builder = InlineKeyboardBuilder()
    if page > 0:
        pagination_builder.button(
            text="⬅️", callback_data=f"orgs_page_{page-1}"
        )
    if end_idx < len(organizations):
        pagination_builder.button(
            text="➡️", callback_data=f"orgs_page_{page+1}"
        )

    pagination_builder.button(text="🔙 Назад в главное меню",
                              callback_data="back_to_main_menu")

    builder.adjust(1)
    if pagination_builder.buttons:
        pagination_builder.adjust(2)
        builder.attach(pagination_builder)

    text = (
        f"🏛 Студенческие объединения УлГТУ "
        f"(Страница {page+1}/{total_pages}):"
    )
    return builder.as_markup(), text


@dp.callback_query(F.data.startswith("orgs_page_"))
async def handle_orgs_page(callback: types.CallbackQuery):
    page = int(callback.data.split("_")[2])
    keyboard, text = await build_orgs_keyboard(page)

    if keyboard:
        try:
            await callback.message.edit_text(
                text,
                reply_markup=keyboard
            )
        except Exception as edit_error:
            logger.debug(f"Could not edit message: {edit_error}")
            await callback.message.answer(
                text,
                reply_markup=keyboard
            )
            try:
                await callback.message.delete()
            except Exception as delete_error:
                logger.debug(f"Could not delete message: {delete_error}")
    else:
        await callback.message.answer(text)

    await callback.answer()


@dp.callback_query(F.data.startswith("org_"))
async def show_organization_details(callback: types.CallbackQuery,
                                    state: FSMContext):
    parts = callback.data.split("_")
    org_id = parts[1]
    page = int(parts[2]) if len(parts) > 2 else 0

    organizations = load_json_data(Config.STUDENT_ORGANIZATIONS)
    org = next((o for o in organizations if o["id"] == org_id), None)
    if not org:
        await callback.answer("Объединение не найдено")
        return

    back_builder = InlineKeyboardBuilder()
    back_builder.button(text="🔙 Назад к списку",
                        callback_data=f"orgs_page_{page}")
    back_builder.button(text="🔙 Назад в главное меню",
                        callback_data="back_to_main_menu")
    back_builder.adjust(1)

    response = f"<b>{org['name']}</b>\n\n{org['description']}"

    try:
        try:
            await callback.message.delete()
        except Exception as delete_error:
            logger.debug(f"Could not delete message: {delete_error}")

        if org.get("file") and os.path.exists(org["file"]):
            file_extension = os.path.splitext(org["file"])[1].lower()

            with open(org["file"], 'rb') as file:
                file_data = file.read()
                file_input = types.BufferedInputFile(
                    file_data,
                    filename=os.path.basename(org["file"])
                )

                if file_extension in ['.pdf']:
                    msg = await callback.message.answer_document(
                        document=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )
                elif file_extension in ['.jpg', '.jpeg', '.png']:
                    msg = await callback.message.answer_photo(
                        photo=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )
                elif file_extension in ['.mp4', '.mov']:
                    msg = await callback.message.answer_video(
                        video=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )
                else:
                    msg = await callback.message.answer_document(
                        document=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )

        elif org.get("image") and os.path.exists(org["image"]):
            with open(org["image"], 'rb') as photo:
                msg = await callback.message.answer_photo(
                    photo=types.BufferedInputFile(
                        photo.read(),
                        filename=org["image"].split("/")[-1]
                    ),
                    caption=response,
                    parse_mode="HTML",
                    reply_markup=back_builder.as_markup()
                )

        else:
            msg = await callback.message.answer(
                response,
                parse_mode="HTML",
                reply_markup=back_builder.as_markup()
            )
        await state.update_data(last_message_id=msg.message_id)
    except Exception as e:
        logger.error(f"Error showing organization: {e}")
        await callback.message.answer(
            response,
            parse_mode="HTML",
            reply_markup=back_builder.as_markup()
        )

    await callback.answer()


async def build_programs_keyboard(program_type: str, page: int = 0):
    filename = f"{program_type}_programs.json"
    programs = load_json_data(filename)

    if not programs:
        return None, "Программы не найдены"

    total_pages = (len(programs) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE
    start_idx = page * ITEMS_PER_PAGE
    end_idx = min((page + 1) * ITEMS_PER_PAGE, len(programs))
    current_programs = programs[start_idx:end_idx]

    builder = InlineKeyboardBuilder()
    for program in current_programs:
        builder.button(
            text=program["name"],
            callback_data=f"program_{program_type}_{program['id']}_{page}"
        )

    pagination_builder = InlineKeyboardBuilder()

    if page > 0:
        pagination_builder.button(
            text="⬅️",
            callback_data=f"programs_{program_type}_page_{page-1}"
        )

    pagination_builder.button(
        text="🔙 К типам",
        callback_data="back_to_program_types"
    )

    if end_idx < len(programs):
        pagination_builder.button(
            text="➡️",
            callback_data=f"programs_{program_type}_page_{page+1}"
        )

    pagination_builder.button(
        text="🔙 Назад в главное меню",
        callback_data="back_to_main_menu"
    )

    pagination_builder.adjust(len(list(pagination_builder.buttons)))

    builder.adjust(1)
    builder.attach(pagination_builder)

    program_type_name = (
        "Региональные"
        if program_type == "regional"
        else "Федеральные"
    )
    text = (
        f"📋 {program_type_name} программы "
        f"(Страница {page+1}/{total_pages}):"
    )
    return builder.as_markup(), text


@dp.callback_query(F.data == "back_to_program_types")
async def back_to_program_types(callback: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="Региональные",
                   callback_data="programs_regional_page_0")
    builder.button(text="Федеральные",
                   callback_data="programs_federal_page_0")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(2)
    await callback.message.edit_text(
        "Выберите тип программ:",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("programs_") & F.data.contains("_page_"))
async def handle_programs_list(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    program_type = parts[1]
    page = int(parts[3])

    keyboard, text = await build_programs_keyboard(program_type, page)

    if keyboard:
        try:
            await callback.message.edit_text(
                text,
                reply_markup=keyboard
            )
        except Exception as edit_error:
            logger.debug(f"Could not edit message: {edit_error}")
            await callback.message.answer(
                text,
                reply_markup=keyboard
            )
            try:
                await callback.message.delete()
            except Exception as delete_error:
                logger.debug(f"Could not delete message: {delete_error}")
    else:
        await callback.message.answer(text)

    await callback.answer()


@dp.callback_query(F.data.startswith("program_"))
async def show_program_details(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    program_type = parts[1]
    program_id = parts[2]
    page = int(parts[3]) if len(parts) > 3 else 0

    filename = f"{program_type}_programs.json"
    programs = load_json_data(filename)

    program = next((p for p in programs if p["id"] == program_id), None)
    if not program:
        await callback.answer("Программа не найдена")
        return

    back_builder = InlineKeyboardBuilder()
    back_builder.button(text="🔙 Назад к списку",
                        callback_data=f"programs_{program_type}_page_{page}")
    back_builder.button(text="🔙 Назад в главное меню",
                        callback_data="back_to_main_menu")
    back_builder.adjust(1)

    response = f"<b>{program['name']}</b>\n\n{program['description']}"

    try:
        try:
            await callback.message.delete()
        except Exception as delete_error:
            logger.debug(f"Could not delete message: {delete_error}")

        if program.get("file") and os.path.exists(program["file"]):
            file_extension = os.path.splitext(program["file"])[1].lower()

            with open(program["file"], 'rb') as file:
                file_data = file.read()
                file_input = types.BufferedInputFile(
                    file_data,
                    filename=os.path.basename(program["file"])
                )

                if file_extension in ['.pdf']:
                    await callback.message.answer_document(
                        document=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )
                elif file_extension in ['.jpg', '.jpeg', '.png']:
                    await callback.message.answer_photo(
                        photo=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )
                elif file_extension in ['.mp4', '.mov']:
                    await callback.message.answer_video(
                        video=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )
                else:
                    await callback.message.answer_document(
                        document=file_input,
                        caption=response,
                        parse_mode="HTML",
                        reply_markup=back_builder.as_markup()
                    )

        elif program.get("image") and os.path.exists(program["image"]):
            with open(program["image"], 'rb') as photo:
                await callback.message.answer_photo(
                    photo=types.BufferedInputFile(
                        photo.read(),
                        filename=program["image"].split("/")[-1]
                    ),
                    caption=response,
                    parse_mode="HTML",
                    reply_markup=back_builder.as_markup()
                )

        else:
            await callback.message.answer(
                response,
                parse_mode="HTML",
                reply_markup=back_builder.as_markup()
            )
    except Exception as e:
        logger.error(f"Error showing program: {e}")
        await callback.message.answer(
            response,
            parse_mode="HTML",
            reply_markup=back_builder.as_markup()
        )

    await callback.answer()


@dp.callback_query(F.data == "search_by_interest")
async def search_by_interest(callback: types.CallbackQuery):
    interests = load_interests()

    builder = InlineKeyboardBuilder()
    for interest in interests:
        builder.button(text=interest["name"],
                       callback_data=f"search_interest_{interest['id']}")

    builder.button(text="🔙 Назад", callback_data="back_to_search_menu")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(2)

    await callback.message.edit_text(
        "Выберите интерес для поиска:",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@dp.callback_query(F.data == "search_similar_interests")
async def search_similar_interests(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    profiles = load_profiles()
    interests = load_interests()

    if user_id not in profiles:
        await callback.answer("Профиль не найден")
        return

    user_profile = profiles[user_id]
    user_interests = set(user_profile["interests"])

    similar_profiles = []
    for profile_user_id, profile in profiles.items():
        if profile_user_id == user_id:
            continue

        profile_interests = set(profile["interests"])
        if user_interests & profile_interests:
            profile_with_id = profile.copy()
            profile_with_id["id"] = profile_user_id
            similar_profiles.append(profile_with_id)

    if not similar_profiles:
        await callback.message.edit_text(
            "Не найдено людей со схожими интересами",
            reply_markup=types.InlineKeyboardMarkup(
                inline_keyboard=[
                    [types.InlineKeyboardButton(
                        text="🔙 Назад",
                        callback_data="back_to_search_menu"
                    )],
                    [types.InlineKeyboardButton(
                        text="🔙 Назад в главное меню",
                        callback_data="back_to_main_menu"
                    )]
                ]
            )
        )
        await callback.answer()
        return

    await show_similar_profiles_page(callback,
                                     similar_profiles,
                                     user_interests,
                                     interests,
                                     0)


async def show_similar_profiles_page(callback: types.CallbackQuery,
                                     profiles: list,
                                     user_interests: set,
                                     interests: list,
                                     page: int = 0):
    total_pages = (len(profiles) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE
    start_idx = page * ITEMS_PER_PAGE
    end_idx = min((page + 1) * ITEMS_PER_PAGE, len(profiles))
    current_profiles = profiles[start_idx:end_idx]

    builder = InlineKeyboardBuilder()
    for profile in current_profiles:
        builder.button(
            text=f"{profile['first_name']} {profile['last_name']}",
            callback_data=f"view_profile_{profile['id']}"
        )

    pagination_builder = InlineKeyboardBuilder()
    if page > 0:
        pagination_builder.button(text="⬅️",
                                  callback_data=f"similar_page_{page-1}")

    pagination_builder.button(text="🔙 Назад",
                              callback_data="back_to_search_menu")

    if end_idx < len(profiles):
        pagination_builder.button(text="➡️",
                                  callback_data=f"similar_page_{page+1}")

    pagination_builder.button(
        text="🔙 Назад в главное меню",
        callback_data="back_to_main_menu")

    builder.adjust(1)
    if pagination_builder.buttons:
        pagination_builder.adjust(2)
        builder.attach(pagination_builder)

    user_interest_names = [
        next((i["name"]
              for i in interests if i["id"] == interest_id), "Неизвестно")
        for interest_id in user_interests
    ]

    response = (
        "👥 Люди со схожими интересами:\n\n"
        "<b>Ваши интересы:</b>\n"
        + "\n".join([f"• {name}" for name in user_interest_names]) + "\n\n"
        + f"Найдено {len(profiles)} человек(а) "
        + f"(Страница {page+1}/{total_pages}):"
    )

    await callback.message.edit_text(
        response,
        parse_mode="HTML",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("similar_page_"))
async def handle_similar_page(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    profiles = load_profiles()
    interests = load_interests()

    if user_id not in profiles:
        await callback.answer("Профиль не найден")
        return

    page = int(callback.data.split("_")[2])
    user_profile = profiles[user_id]
    user_interests = set(user_profile["interests"])

    similar_profiles = []
    for profile_user_id, profile in profiles.items():
        if profile_user_id == user_id:
            continue

        profile_interests = set(profile["interests"])
        if user_interests & profile_interests:
            profile_with_id = profile.copy()
            profile_with_id["id"] = profile_user_id
            similar_profiles.append(profile_with_id)

    await show_similar_profiles_page(callback,
                                     similar_profiles,
                                     user_interests,
                                     interests,
                                     page)


@dp.callback_query(F.data.startswith("search_interest_"))
async def show_users_by_interest(callback: types.CallbackQuery):
    interest_id = int(callback.data.split("_")[2])
    profiles = load_profiles()
    interests = load_interests()
    user_id = str(callback.from_user.id)

    interest_name = next(
        (i["name"] for i in interests if i["id"] == interest_id),
        "Неизвестный интерес"
    )

    users_with_interest = []
    for profile_user_id, profile in profiles.items():
        if profile_user_id == user_id:
            continue

        if interest_id in profile["interests"]:
            profile_with_id = profile.copy()
            profile_with_id["id"] = profile_user_id
            users_with_interest.append(profile_with_id)

    if not users_with_interest:
        await callback.message.edit_text(
            f"Не найдено людей с интересом '{interest_name}'",
            reply_markup=types.InlineKeyboardMarkup(
                inline_keyboard=[
                    [types.InlineKeyboardButton(
                        text="🔙 Назад",
                        callback_data="search_by_interest"
                    )],
                    [types.InlineKeyboardButton(
                        text="🔙 Назад в главное меню",
                        callback_data="back_to_main_menu"
                    )]
                ]
            )
        )
        await callback.answer()
        return

    await show_interest_profiles_page(callback,
                                      users_with_interest,
                                      interest_name,
                                      interest_id,
                                      0)


async def show_interest_profiles_page(callback: types.CallbackQuery,
                                      profiles: list,
                                      interest_name: str,
                                      interest_id: int,
                                      page: int = 0):
    total_pages = (len(profiles) + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE
    start_idx = page * ITEMS_PER_PAGE
    end_idx = min((page + 1) * ITEMS_PER_PAGE, len(profiles))
    current_profiles = profiles[start_idx:end_idx]

    builder = InlineKeyboardBuilder()
    for profile in current_profiles:
        builder.button(
            text=f"{profile['first_name']} {profile['last_name']}",
            callback_data=f"view_profile_{profile['id']}"
        )

    pagination_builder = InlineKeyboardBuilder()
    if page > 0:
        pagination_builder.button(
            text="⬅️",
            callback_data=f"interest_page_{interest_id}_{page-1}"
        )

    pagination_builder.button(
        text="🔙 Назад",
        callback_data="search_by_interest"
    )

    if end_idx < len(profiles):
        pagination_builder.button(
            text="➡️",
            callback_data=f"interest_page_{interest_id}_{page+1}")

    pagination_builder.button(text="🔙 Назад в главное меню",
                              callback_data="back_to_main_menu")

    builder.adjust(1)
    if pagination_builder.buttons:
        pagination_builder.adjust(2)
        builder.attach(pagination_builder)

    response = (
        f"👥 Люди с интересом '{interest_name}':\n\n"
        + f"Найдено {len(profiles)} человек(а) "
        + f"(Страница {page+1}/{total_pages}):"
    )

    await callback.message.edit_text(
        response,
        reply_markup=builder.as_markup()
    )
    await callback.answer()


@dp.callback_query(F.data.startswith("interest_page_"))
async def handle_interest_page(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    interest_id = int(parts[2])
    page = int(parts[3])

    profiles = load_profiles()
    interests = load_interests()
    user_id = str(callback.from_user.id)

    interest_name = next(
        (i["name"] for i in interests if i["id"] == interest_id),
        "Неизвестный интерес"
    )

    users_with_interest = []
    for profile_user_id, profile in profiles.items():
        if profile_user_id == user_id:
            continue

        if interest_id in profile["interests"]:
            profile_with_id = profile.copy()
            profile_with_id["id"] = profile_user_id
            users_with_interest.append(profile_with_id)

    await show_interest_profiles_page(callback,
                                      users_with_interest,
                                      interest_name,
                                      interest_id,
                                      page)


@dp.callback_query(F.data.startswith("view_profile_"))
async def view_user_profile(callback: types.CallbackQuery):
    profile_id = callback.data.split("_")[2]
    profiles = load_profiles()
    interests = load_interests()

    profile = profiles.get(profile_id)
    if not profile:
        await callback.answer("Профиль не найден")
        return

    interest_names = []
    for interest_id in profile["interests"]:
        interest = next((i for i in interests if i["id"] == interest_id), None)
        if interest:
            interest_names.append(interest["name"])

    try:
        user = await bot.get_chat(profile_id)
        username = f"@{user.username}" if user.username else "нет username"
        profile_link = (
            f'<a href="tg://user?id={profile_id}">'
            f'{profile["first_name"]} {profile["last_name"]}</a>'
        )
    except Exception as e:
        logger.error(f"Error getting user info: {e}")
        profile_link = f"{profile['first_name']} {profile['last_name']}"
        username = "недоступен"

    response = (
        f"👤 <b>{profile_link}</b>\n"
        f"📱 Telegram: {username}\n\n"
        f"<b>Интересы:</b>\n"
        + "\n".join([f"• {name}" for name in interest_names])
    )

    if "Люди с интересом" in callback.message.text:
        interest_name = callback.message.text.split("'")[1]
        interests_data = load_interests()
        interest_id = next(
            (i["id"]
             for i in interests_data if i["name"] == interest_name), None)

        page_match = re.search(r'Страница (\d+)/(\d+)', callback.message.text)
        page = int(page_match.group(1)) - 1 if page_match else 0

        if interest_id:
            back_callback = f"interest_page_{interest_id}_{page}"
        else:
            back_callback = "search_by_interest"
    else:
        page_match = re.search(r'Страница (\d+)/(\d+)', callback.message.text)
        page = int(page_match.group(1)) - 1 if page_match else 0
        back_callback = f"similar_page_{page}"

    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад", callback_data=back_callback)
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.edit_text(
        response,
        parse_mode="HTML",
        reply_markup=builder.as_markup(),
        disable_web_page_preview=True
    )
    await callback.answer()


@dp.callback_query(F.data == "back_to_search_menu")
async def back_to_search_menu(callback: types.CallbackQuery):
    builder = InlineKeyboardBuilder()
    builder.button(text="🔍 По интересам",
                   callback_data="search_by_interest")
    builder.button(text="🤝 Схожие интересы",
                   callback_data="search_similar_interests")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.edit_text(
        "Выберите тип поиска единомышленников:",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


class ProfileStates(StatesGroup):
    waiting_for_first_name = State()
    waiting_for_last_name = State()
    waiting_for_interests = State()
    editing_choice = State()
    editing_field = State()


def load_interests():
    try:
        with open(
            os.path.join(
                Config.DATA_DIR,
                Config.INTERESTS_FILE), 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def load_profiles():
    try:
        with open(
            os.path.join(
                Config.DATA_DIR,
                Config.PROFILES_FILE), 'r', encoding='utf-8') as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_profiles(profiles):
    os.makedirs(Config.DATA_DIR, exist_ok=True)
    with open(
        os.path.join(
            Config.DATA_DIR,
            Config.PROFILES_FILE), 'w', encoding='utf-8') as f:
        json.dump(profiles, f, ensure_ascii=False, indent=2)


async def show_profile_after_edit(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    profiles = load_profiles()
    profile = profiles.get(user_id)

    if not profile:
        return

    interests = load_interests()
    user_interests = [
        next((i['name']
              for i in interests if i['id'] == interest_id), "Неизвестно")
        for interest_id in profile['interests']
    ]
    interests_text = "\n".join([f"• {name}" for name in user_interests])

    response = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"<b>Имя:</b> {profile['first_name']}\n"
        f"<b>Фамилия:</b> {profile['last_name']}\n\n"
        f"<b>Сферы интересов:</b>\n{interests_text}"
    )

    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Редактировать", callback_data="edit_profile")
    builder.button(text="🗑 Удалить", callback_data="delete_profile")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.answer(
        response,
        parse_mode="HTML",
        reply_markup=builder.as_markup())


@dp.message(F.text == "Профиль")
async def show_profile(message: types.Message):
    user_id = str(message.from_user.id)
    profiles = load_profiles()
    interests = load_interests()

    if user_id not in profiles:
        builder = InlineKeyboardBuilder()
        builder.button(text="🛠 Заполнить профиль",
                       callback_data="fill_profile")
        await message.answer(
            "Ваш профиль не заполнен. Хотите заполнить его сейчас?",
            reply_markup=builder.as_markup()
        )
    else:
        profile = profiles[user_id]
        user_interests = []
        for interest_id in profile['interests']:
            interest = next(
                (i for i in interests if i['id'] == interest_id), None)
            if interest:
                user_interests.append(interest['name'])
            else:
                user_interests.append(
                    f"Неизвестный интерес (ID: {interest_id})")

        interests_text = "\n".join([f"• {name}" for name in user_interests])

        response = (
            f"👤 <b>Ваш профиль</b>\n\n"
            f"<b>Имя:</b> {profile['first_name']}\n"
            f"<b>Фамилия:</b> {profile['last_name']}\n\n"
            f"<b>Сферы интересов:</b>\n{interests_text}"
        )

        builder = InlineKeyboardBuilder()
        builder.button(text="✏️ Редактировать", callback_data="edit_profile")
        builder.button(text="🗑 Удалить", callback_data="delete_profile")
        builder.adjust(1)

        await message.answer(response,
                             parse_mode="HTML",
                             reply_markup=builder.as_markup())


@dp.callback_query(F.data == "fill_profile")
async def start_filling_profile(callback: types.CallbackQuery,
                                state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    await callback.message.edit_text("Введите ваше имя:",
                                     reply_markup=builder.as_markup())
    await state.set_state(ProfileStates.waiting_for_first_name)
    await callback.answer()


@dp.message(ProfileStates.waiting_for_first_name)
async def process_first_name(message: types.Message, state: FSMContext):
    await state.update_data(first_name=message.text)
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    await message.answer("Введите вашу фамилию:",
                         reply_markup=builder.as_markup())
    await state.set_state(ProfileStates.waiting_for_last_name)


@dp.message(ProfileStates.waiting_for_last_name)
async def process_last_name(message: types.Message, state: FSMContext):
    await state.update_data(last_name=message.text)
    await show_interests_selection(message, state)


async def show_interests_selection(
        message: Union[types.Message, types.CallbackQuery],
        state: FSMContext,
        is_editing: bool = False):
    interests = load_interests()
    data = await state.get_data()
    selected_interests = data.get("selected_interests", [])

    builder = InlineKeyboardBuilder()
    for interest in interests:
        text = ('✅ '
                if interest['id'] in selected_interests
                else '') + interest['name']
        builder.button(text=text, callback_data=f"interest_{interest['id']}")

    builder.button(text="✅ Готово", callback_data="save_interests")
    builder.adjust(2)

    text = "Выберите сферы интересов (можно несколько):"
    if isinstance(message, types.Message):
        await message.answer(text, reply_markup=builder.as_markup())
    else:
        await message.message.edit_text(text, reply_markup=builder.as_markup())

    await state.set_state(ProfileStates.waiting_for_interests)
    await state.update_data(is_editing=is_editing)


@dp.callback_query(F.data.startswith("interest_"),
                   ProfileStates.waiting_for_interests)
async def toggle_interest(callback: types.CallbackQuery, state: FSMContext):
    interest_id = int(callback.data.split("_")[1])
    data = await state.get_data()
    selected_interests = data.get("selected_interests", [])

    if interest_id in selected_interests:
        selected_interests.remove(interest_id)
    else:
        selected_interests.append(interest_id)

    await state.update_data(selected_interests=selected_interests)
    await show_interests_selection(callback,
                                   state,
                                   data.get("is_editing", False))
    await callback.answer()


@dp.callback_query(F.data == "save_interests",
                   ProfileStates.waiting_for_interests)
async def save_interests(callback: types.CallbackQuery, state: FSMContext):
    try:
        data = await state.get_data()
        selected_interests = data.get("selected_interests", [])

        if not selected_interests:
            await callback.answer("Выберите хотя бы одну сферу интересов!")
            return

        user_id = str(callback.from_user.id)
        profiles = load_profiles()

        if data.get("is_editing", False):
            profile_data = profiles.get(user_id, {})
            profile_data.update({
                "interests": selected_interests,
                "first_name": profile_data.get("first_name", ""),
                "last_name": profile_data.get("last_name", "")
            })
        else:
            profile_data = {
                "interests": selected_interests,
                "first_name": data.get("first_name", ""),
                "last_name": data.get("last_name", "")
            }

        profiles[user_id] = profile_data
        save_profiles(profiles)
        await state.clear()

        await callback.message.edit_text("✅ Профиль успешно сохранен!")
        await show_profile_after_edit(callback)

    except Exception as e:
        logger.error(f"Error saving profile: {e}")
        await callback.answer("Произошла ошибка при сохранении профиля")
    finally:
        await callback.answer()


@dp.callback_query(F.data == "edit_profile")
async def edit_profile_menu(callback: types.CallbackQuery, state: FSMContext):
    builder = InlineKeyboardBuilder()
    builder.button(text="✏️ Имя", callback_data="edit_first_name")
    builder.button(text="✏️ Фамилия", callback_data="edit_last_name")
    builder.button(text="✏️ Интересы", callback_data="edit_interests")
    builder.button(text="🔙 Назад", callback_data="cancel_editing")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.edit_text(
        "Выберите, что хотите изменить:",
        reply_markup=builder.as_markup()
    )
    await state.set_state(ProfileStates.editing_choice)
    await callback.answer()


@dp.callback_query(F.data == "cancel_editing")
async def cancel_editing(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await show_profile_after_edit(callback)


@dp.callback_query(F.data.startswith("edit_"), ProfileStates.editing_choice)
async def select_field_to_edit(callback: types.CallbackQuery,
                               state: FSMContext):
    action = callback.data
    user_id = str(callback.from_user.id)
    profiles = load_profiles()
    profile = profiles.get(user_id, {})

    if action == "edit_first_name":
        await callback.message.edit_text("Введите новое имя:")
        await state.set_state(ProfileStates.editing_field)
        await state.update_data(
            editing_field="first_name",
            current_first_name=profile.get("first_name", ""),
            current_last_name=profile.get("last_name", "")
        )
    elif action == "edit_last_name":
        await callback.message.edit_text("Введите новую фамилию:")
        await state.set_state(ProfileStates.editing_field)
        await state.update_data(
            editing_field="last_name",
            current_first_name=profile.get("first_name", ""),
            current_last_name=profile.get("last_name", "")
        )
    elif action == "edit_interests":
        await state.update_data(
            selected_interests=profile.get("interests", []),
            is_editing=True
        )
        await show_interests_selection(callback, state, is_editing=True)
    elif action == "cancel_editing":
        await cancel_editing(callback, state)

    await callback.answer()


@dp.message(ProfileStates.editing_field)
async def process_field_editing(message: types.Message, state: FSMContext):
    data = await state.get_data()
    field = data.get("editing_field")
    new_value = message.text

    user_id = str(message.from_user.id)
    profiles = load_profiles()

    if user_id in profiles:
        profiles[user_id][field] = new_value
        save_profiles(profiles)

    await state.clear()
    await message.answer(
        f"✅ {'Имя' if field == 'first_name' else 'Фамилия'} успешно изменена!"
    )
    await show_profile(message)


@dp.callback_query(F.data == "delete_profile")
async def delete_profile(callback: types.CallbackQuery):
    user_id = str(callback.from_user.id)
    profiles = load_profiles()

    if user_id in profiles:
        del profiles[user_id]
        save_profiles(profiles)

    builder = InlineKeyboardBuilder()
    builder.button(text="🛠 Заполнить профиль", callback_data="fill_profile")
    builder.button(text="🔙 Назад в главное меню",
                   callback_data="back_to_main_menu")
    builder.adjust(1)

    await callback.message.edit_text(
        "Ваш профиль удален. Хотите создать новый?",
        reply_markup=builder.as_markup()
    )
    await callback.answer()


setup_error_handlers(dp)


async def main():
    logger.info("Starting bot")
    try:
        await dp.start_polling(bot)
    except asyncio.CancelledError:
        logger.info("Bot stopped by user request")
    except Exception as e:
        logger.error(f"Bot stopped with error: {e}", exc_info=True)
    finally:
        await bot.session.close()

if __name__ == "__main__":
    async def run_bot():
        while True:
            try:
                await main()
            except Exception as e:
                logger.error(f"Bot crashed, restarting... Error: {e}")
                await asyncio.sleep(5)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        loop.run_until_complete(run_bot())
    except KeyboardInterrupt:
        logger.info("Received exit signal, shutting down...")
    finally:
        loop.close()
