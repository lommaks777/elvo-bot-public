import csv
import os

FILE_NAME = 'data.csv'

HEADERS = [
    "id чата",
    "Имя",
    "Пол",
    "Город/Область",
    "Где практикует массаж?",
    "Были клиенты?",
    "Техника массажа",
    "Уверенность в соцсетях",
    "Уверенность"
]


def ensure_file_exists():
    if not os.path.isfile(FILE_NAME):
        with open(FILE_NAME, mode='w', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            writer.writerow(HEADERS)


def read_all_rows():
    with open(FILE_NAME, mode='r', newline='', encoding='utf-8') as file:
        reader = csv.reader(file)
        return list(reader)


def write_all_rows(rows):
    with open(FILE_NAME, mode='w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerows(rows)


async def add_new_user(values: list):
    ensure_file_exists()
    with open(FILE_NAME, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(values)
    # Возвращаем номер строки (без заголовков) как имитация updatedRange
    all_rows = read_all_rows()
    return str(len(all_rows) - 1)


async def delete_user_from_sheet(chat_id):
    ensure_file_exists()
    rows = read_all_rows()
    header, data = rows[0], rows[1:]
    new_data = [row for row in data if row[0] != str(chat_id)]
    write_all_rows([header] + new_data)


async def new_many_clients_user(chat_id, clients: str):
    ensure_file_exists()
    rows = read_all_rows()
    header, data = rows[0], rows[1:]
    for row in data:
        if row[0] == str(chat_id):
            if len(row) < 6:
                row += [''] * (6 - len(row) + 1)
            row[5] = clients
    write_all_rows([header] + data)


async def new_fell_user(chat_id, fell: str):
    ensure_file_exists()
    rows = read_all_rows()
    header, data = rows[0], rows[1:]
    for row in data:
        if row[0] == str(chat_id):
            if len(row) < 9:
                row += [''] * (9 - len(row) + 1)
            row[8] = fell
    write_all_rows([header] + data)


ensure_file_exists()
