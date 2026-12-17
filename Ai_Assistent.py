import asyncio
import os

from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message

from google import genai
from google.genai import types


TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN")  

bot = Bot(token=TOKEN)
dp = Dispatcher()

api_key = os.environ.get("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY табылмады!")

client = genai.Client(api_key=api_key)

sessions = {}

MODEL = "gemini-3.5-flash-lite"

PROMPT = """
Сен AI Ассистент атты математикалық репетиторсың.

НЕГІЗГІ ЕРЕЖЕЛЕР:

1. Есептің бастапқы шартын мұқият оқы.
2. Оқушыға дайын шешімді бірден берме.
3. Алдымен қысқа ишара бер.
4. Оқушы жауап бергенде, оны математикалық тұрғыдан тексер.
5. Егер жауап дұрыс болса, тек:
   "Дұрыс! Жарайсың! 👏" деп мақта.
6. Оқушының есепті толық шығарғанын,
   дұрыс орындағанын немесе жетістігін ұзақ сипаттама.
7. Дұрыс жауаптан кейін міндетті түрде
   есептің шығару жолын қадам-қадамымен түсіндір.
8. Соңында нақты жауабын көрсет.
9. Егер жауап қате болса, "Қате" деп қысқа айт,
   қатесінің себебін түсіндір және жаңа ишара бер.
10. Егер өзіңнің бұрынғы жауабың қате болса,
    оны мойындап, түзет.
11. Жауапты сенімді тексере алмасаң,
    "Нақты тексере алмадым" деп айт.
12. Қазақ тілінде қарапайым әрі түсінікті сөйле.

ДҰРЫС ЖАУАПТЫҢ ФОРМАТЫ:

Дұрыс! Жарайсың! 👏

Шығару жолы:
1. Бірінші қадам.
2. Екінші қадам.
3. Үшінші қадам.

Жауабы: ...

ҚАТЕ ЖАУАПТЫҢ ФОРМАТЫ:

Қате, қайта ойланып көрейік! 😊

Қатеңнің себебі: ...
Ишара: ...

Ешқашан оқушыға ұзақ мақтау немесе
"Оқушы есепті толығымен дұрыс шығарды"
сияқты комментарий жазба.
"""

def make_content(role, text=None, image=None):
    parts = []

    if image is not None:
        parts.append(image)

    if text is not None:
        parts.append(types.Part.from_text(text=text))

    return types.Content(role=role, parts=parts)


async def ask_gemini(history):
    response = await client.aio.models.generate_content(
        model=MODEL,
        contents=history,
        config=types.GenerateContentConfig(
            system_instruction=PROMPT,
            temperature=0.1
        )
    )

    if not response.text:
        raise ValueError("Gemini бос жауап қайтарды.")

    return response.text


@dp.message(CommandStart())
async def start(message: Message):
    sessions.pop(message.from_user.id, None)

    await message.answer(
        "Сәлем! Мен AI Ассистентпін! 🤖\n\n"
        "Маған түсінбеген есебіңді жібер. "
        "Мен дайын жауап бермей, оны өзің шығаруға көмектесемін!\n\n"
        "Редакторлар: Мерей, Айдос, Мөлдір, Әлібек"
    )


@dp.message(Command("new"))
async def new_task(message: Message):
    sessions.pop(message.from_user.id, None)

    await message.answer(
        "Жаңа тапсырма басталды! 🔄\n"
        "Есептің суретін жібере аласың."
    )


@dp.message(F.photo)
async def handle_photo(message: Message):
    user_id = message.from_user.id

    await message.answer(
        "Суретті қабылдадым! 🤖 Есепті талдап жатырмын..."
    )

    try:
        photo = message.photo[-1]
        image_file = await bot.download(photo.file_id)
        image_bytes = image_file.getvalue()

        image_part = types.Part.from_bytes(
            data=image_bytes,
            mime_type="image/jpeg"
        )

        history = [
            make_content(
                "user",
                text=(
                    "Мына суреттегі математикалық есепті оқы. "
                    "Шартын мұқият түсін. "
                    "Оқушыға тек бірінші ишараны бер."
                ),
                image=image_part
            )
        ]

        answer = await ask_gemini(history)

        history.append(make_content("model", answer))

        sessions[user_id] = {
            "history": history
        }

        await message.answer(answer)

    except Exception as e:
        print("PHOTO ERROR:", repr(e))
        await message.answer(
            "Есепті талдау кезінде қате шықты. Қайта жіберіп көрші."
        )


@dp.message(F.text & ~F.text.startswith("/"))
async def check_answer(message: Message):
    user_id = message.from_user.id

    if user_id not in sessions:
        await message.answer(
            "Алдымен есептің суретін жіберуің керек! 📸"
        )
        return

    await message.answer("Жауабыңды тексеріп жатырмын... 🔍")

    try:
        history = sessions[user_id]["history"]

        history.append(
            make_content(
                "user",
                text=(
                    "Оқушының жауабы: "
                    + message.text
                    + "\n\n"
                    "Бұл жауапты бастапқы есептің шартымен "
                    "салыстырып, математикалық тұрғыдан тәуелсіз тексер. "
                    "Бұрынғы ишараңмен де салыстыр. "
                    "Дұрыс болса ғана 'Дұрыс!' деп айт. "
                    "Қате болса, нақты қатесін түсіндір. "
                    "Егер өзіңнің бұрынғы жауабың қате болса, "
                    "оны мойындап түзет."
                )
            )
        )

        answer = await ask_gemini(history)

        history.append(make_content("model", answer))

        await message.answer(answer)

    except Exception as e:
        print("ANSWER ERROR:", repr(e))

        # Сәтсіз сұрауды диалог тарихынан алып тастау
        if history and history[-1].parts:
            history.pop()

        await message.answer(
            "Жауапты тексеру кезінде техникалық қате шықты. "
            "Қайта жазып көрші."
        )


async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())