import logging
import os
import sys
import time

import requests
from dotenv import load_dotenv
from requests.exceptions import RequestException
from telebot import TeleBot

from exceptions import APINotFound, HomeworkNotFound, BotNotFound

load_dotenv()
PRACTICUM_TOKEN = os.getenv("PRACTICUM_TOKEN")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

RETRY_PERIOD = 600
ENDPOINT = "https://practicum.yandex.ru/api/user_api/homework_statuses/"
HEADERS = {"Authorization": f"OAuth {PRACTICUM_TOKEN}"}

HOMEWORK_VERDICTS = {
    "approved": "Работа проверена: ревьюеру всё понравилось. Ура!",
    "reviewing": "Работа взята на проверку ревьюером.",
    "rejected": "Работа проверена: у ревьюера есть замечания.",
}


logger = logging.getLogger()


def check_tokens():
    """
    Проверка наличия необходимых токенов.
    1)токен дз практикума
    2)токен бота
    3)id chata пользователя
    """
    all_environment = {'pacticum_token': PRACTICUM_TOKEN,
                       'telegramBot_token': TELEGRAM_TOKEN,
                       'chat_id': TELEGRAM_CHAT_ID,
                       }
    istokenvar = dict(
        map(lambda x: (x, bool(all_environment.get(x))), all_environment))
    if all(istokenvar.values()):
        return True
    logger.critical(
        f"проверьте {', '.join([
            name for name, values in istokenvar.items() if values])}")


def send_message(bot, message):
    """
    Принимает объект бота и сообщение.
    потом отправляет сообщение в user_id
    """
    try:
        bot.send_message(TELEGRAM_CHAT_ID, message)
    except Exception:
        raise BotNotFound("Не получилось отправить сообщение")
    else:
        logger.debug("Бот отправил сообщение")


def get_api_answer(timestamp):
    """получение инфомации о домашних заданиях практикума."""
    try:
        payload = {"from_date": int(timestamp)}
        response = requests.get(ENDPOINT, params=payload, headers=HEADERS)
        data = response.json()
    except RequestException:
        raise APINotFound('Сервис недоступен')
    else:
        if response.status_code == 200:
            return data
        else:
            raise APINotFound(response.get("error"))


def check_response(response):
    """Проверяет соответсвие запроса формату указанном в документации."""
    if not isinstance(response, dict):
        raise TypeError("Запрос не в dict формате")
    homeworks = response.get("homeworks")
    current_date = response.get("current_date")
    if homeworks is None or current_date is None:
        raise TypeError("Нет необзодимых ключей")
    if not isinstance(current_date, int):
        raise TypeError('current_date is not int')
    if not isinstance(homeworks, list):
        raise TypeError("Ключ homeworks not list")


def parse_status(homework):
    """
    Получает запись о статусе дз.
    если дз не найдено выкидывает исключение
    """
    homework_name = homework.get("homework_name")
    verdict = HOMEWORK_VERDICTS.get(homework.get("status"))
    if bool(homework_name) and bool(verdict):
        return f'Изменился статус проверки работы "{homework_name}". {verdict}'
    else:
        raise HomeworkNotFound("where is homework?")


def main():
    """Основная логика работы бота."""
    if check_tokens():
        bot = TeleBot(TELEGRAM_TOKEN)
        timestamp = int(time.time())
        back_status = ""
        while True:
            try:

                response = get_api_answer(timestamp)
                check_response(response)
                homeworks = response.get("homeworks")
                if len(homeworks) == 0:
                    logger.debug("Пустой список дз")
                else:
                    last_homework = homeworks[-1]
                    homework_status = last_homework.get("status")
                    if back_status != homework_status:
                        back_status = homework_status
                        send_message(bot, parse_status(last_homework))
            except BotNotFound as error:
                logger.error(error)
            except Exception as error:
                message = f"Сбой в работе программы: {error}"
                logger.error(message)
                send_message(message)
            time.sleep(RETRY_PERIOD)


if __name__ == "__main__":
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(message)s %(funcName)s %(lineno)d",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )
    main()
