import logging
from exceptions import APINotFound, HomeworkNotFound, BotNOtFOund
import requests
from telebot import TeleBot
from dotenv import load_dotenv
import os
import time
import sys
from requests.exceptions import RequestException
import datetime
load_dotenv()


PRACTICUM_TOKEN = os.getenv('PRACTICUM_TOKEN')
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

RETRY_PERIOD = 600
ENDPOINT = 'https://practicum.yandex.ru/api/user_api/homework_statuses/'
HEADERS = {'Authorization': f'OAuth {PRACTICUM_TOKEN}'}

HOMEWORK_VERDICTS = {
    'approved': 'Работа проверена: ревьюеру всё понравилось. Ура!',
    'reviewing': 'Работа взята на проверку ревьюером.',
    'rejected': 'Работа проверена: у ревьюера есть замечания.'
}
logging.basicConfig(
    format='%(asctime)s %(levelname)s %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),  # для ERROR
        logging.StreamHandler(sys.stdout),  # для CRITICAL
        logging.StreamHandler(sys.stdout)   # для DEBUG
    ]
)

logger = logging.getLogger()


def check_tokens():
    all_environment = [PRACTICUM_TOKEN, TELEGRAM_TOKEN, TELEGRAM_CHAT_ID]
    if all(list(map(lambda x: x != None, all_environment))):
        return True
    logger.critical('проверьте токе или id чата')
    raise BotNOtFOund('проверьте токе или id чата')


def send_message(bot, message):
    '''Принимает объект бота и сообщение,
    потом отправляет сообщение в TELEGRAM_CHAT_ID'''
    try:
        bot.send_message(TELEGRAM_CHAT_ID, message)
    except:
        logger.error('Не получилось отпрвить сообщение')
    logger.debug('Бот отправил сообщение')


def get_api_answer(timestamp):
    '''получение инфомации о домашних заданиях'''
    try:
        payload = {'from_date': int(timestamp)}
        response = requests.get(ENDPOINT, params=payload, headers=HEADERS)
    except RequestException:
        logger.error('RequestException')
        return ''
    else:
        if response.status_code == 200:
            return response.json()
        elif response.status_code == 400:
            error = response.get('error')
            logger.error(error.get('error'))
            raise APINotFound(error)
        elif response.status_code == 401:
            logger.error(response.get('message'))
            raise APINotFound(response.get('message'))
        else:
            logger.error('Что то пошло не так')
            raise APINotFound('Что то пошло не так')


def check_response(response):
    if not isinstance(response, dict):
        logger.error('Запрос не в dict формате')
        raise TypeError
    homeworks = response.get('homeworks')
    if not isinstance(homeworks, list):
        logger.error('ДЗ не в list формате')
        raise TypeError
    # if not (len(homeworks) > 0 and response.get('current_date')):
    #     create_log(int(time.time()), 'ERROR',
    #                'ДЗ не найдено')
    #     raise HomeworkNotFound


def parse_status(homework):
    homework_name = homework.get('homework_name')
    verdict = HOMEWORK_VERDICTS.get(homework.get('status'))
    if homework_name != None and verdict != None:
        logger.error('Неожиданный ствтус домашней работы')
        return f'Изменился статус проверки работы "{homework_name}". {verdict}'
    else:
        raise HomeworkNotFound('where homework?')


def main():
    """Основная логика работы бота."""
    check_tokens()
    # Создаем объект класса бота
    bot = TeleBot(TELEGRAM_TOKEN)
    timestamp = int(time.time())
    back_status = ''
    response = get_api_answer(timestamp)
    while True:
        try:

            response = get_api_answer(timestamp)
            check_response(response)
            last_homework = response.get('homeworks')[-1]
            homework_status = last_homework.get('status')
            if back_status == homework_status:
                logger.debug('статус домашнего задание не новый')
            else:
                back_status = homework_status
            send_message(bot, parse_status(last_homework))

        except Exception as error:
            message = f'Сбой в работе программы: {error}'
            # loggs
        time.sleep(600)


if __name__ == '__main__':
    main()
