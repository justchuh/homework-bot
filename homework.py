import logging
import os
import sys
import time

import requests
from dotenv import load_dotenv
from requests.exceptions import RequestException
from telebot import TeleBot, apihelper

from exceptions import APINotFound, ValidationWarning

load_dotenv()
PRACTICUM_TOKEN = os.getenv("PRACTICUM_TOKEN")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")
ALL_MESSAGE = []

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
    isnottokenvar = [name for name, values in all_environment.items()
                     if not values]
    if len(isnottokenvar) != len(all_environment):
        return True
    logger.critical(
        f"проверьте {', '.join(isnottokenvar)}")


def send_message(bot, message):
    """
    Принимает объект бота и сообщение.
    потом отправляет сообщение в user_id
    """
    try:
        bot.send_message(TELEGRAM_CHAT_ID, message)
    except apihelper.ApiException as error:
        logger.error(error)
    else:
        logger.debug("Бот отправил сообщение")


def get_api_answer(timestamp):
    """получение инфомации о домашних заданиях практикума."""
    try:
        payload = {"from_date": int(timestamp)}
        response = requests.get(ENDPOINT, params=payload, headers=HEADERS)
        data = response.json()
        if response.status_code == 200:
            return data
        else:
            raise APINotFound(response.get("error"))
    except RequestException:
        raise APINotFound("неверный формат даты")


def check_response(response):
    """Проверяет соответствие ответа формату, указанном в документации."""
    if not isinstance(response, dict):
        raise TypeError("Запрос не в dict формате")
    homeworks = response.get("homeworks")
    current_date = response.get("current_date")
    if homeworks is None:
        raise TypeError('В запросе нет ключа homework')
    if not isinstance(homeworks, list):
        raise TypeError("key homeworks not list")
    if not current_date:
        raise ValidationWarning('Ключ current_date отсутствует')
    if not isinstance(current_date, int):
        raise ValidationWarning('current_date is not int')


def parse_status(homework):
    """
    Получает запись о статусе дз.
    если дз не найдено выкидывает исключение
    """
    homework_name = homework.get("homework_name")
    verdict = HOMEWORK_VERDICTS.get(homework.get("status"))
    if homework_name is None:
        raise ValueError("Не получилось получить имя ДЗ")
    if verdict is None:
        raise ValueError("Неизвестное имя статуса ДЗ")
    return f'Изменился статус проверки работы "{homework_name}". {verdict}'


def send_latest_error(bot, message, last_message, homework_message_flag=False):
    """Обрабатывает ошибку и отправляет, если она новая."""
    if homework_message_flag:
        if str(message) != str(last_message):
            last_message = message
            send_message(bot, last_message)
    if str(message) != str(last_message):
        last_message = message
        send_message(bot, str(message))
    return last_message


def main():
    """Основная логика работы бота."""
    if check_tokens():
        bot = TeleBot(TELEGRAM_TOKEN)
        timestamp = int(time.time())
        back_status = ""
        while True:
            try:
                print('hello')
                response = get_api_answer(timestamp)
                check_response(response)
                homeworks = response.get("homeworks")
                if len(homeworks) == 0:
                    logger.debug('отсутствие изменения статуса дз')
                else:
                    last_homework = homeworks[-1]
                    homework_status = last_homework.get("status")
                    back_status = send_latest_error(
                        bot, parse_status(last_homework), back_status,
                        homework_message_flag=True)
            except ValidationWarning as error:
                logger.error(error)
            except Exception as error:
                logger.error(error)
                back_status = send_latest_error(bot, error, back_status)
            finally:
                time.sleep(RETRY_PERIOD)


if __name__ == "__main__":
    logging.basicConfig(
        format="%(asctime)s %(levelname)s %(message)s %(funcName)s %(lineno)d",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ],
    )

    main()
