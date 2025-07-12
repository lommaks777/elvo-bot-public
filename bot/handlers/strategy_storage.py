import csv
import json
import os

FILE_NAME = 'strategy.csv'

HEADERS = ["chat_id", "day_number", "plan_json", "history_json"]


def ensure_file_exists():
    if not os.path.isfile(FILE_NAME):
        with open(FILE_NAME, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(HEADERS)


def read_all_rows():
    with open(FILE_NAME, 'r', newline='', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        return list(reader)


def write_all_rows(rows):
    with open(FILE_NAME, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=HEADERS)
        writer.writeheader()
        writer.writerows(rows)


def save_user_strategy(chat_id, plan):
    ensure_file_exists()
    rows = read_all_rows()
    new_rows = [row for row in rows if row['chat_id'] != str(chat_id)]
    new_rows.append({
        "chat_id": str(chat_id),
        "day_number": "0",
        "plan_json": json.dumps(plan, ensure_ascii=False),
        "history_json": json.dumps([], ensure_ascii=False)
    })
    write_all_rows(new_rows)


def get_user_strategy(chat_id):
    ensure_file_exists()
    rows = read_all_rows()
    for row in rows:
        if row['chat_id'] == str(chat_id):
            return {
                "chat_id": chat_id,
                "day_number": int(row['day_number']),
                "plan": json.loads(row['plan_json']),
                "history": json.loads(row['history_json'])
            }
    return None


def update_user_strategy(chat_id, day_number=None, plan=None, history=None):
    ensure_file_exists()
    rows = read_all_rows()
    updated = False
    for row in rows:
        if row['chat_id'] == str(chat_id):
            if day_number is not None:
                row['day_number'] = str(day_number)
            if plan is not None:
                row['plan_json'] = json.dumps(plan, ensure_ascii=False)
            if history is not None:
                row['history_json'] = json.dumps(history, ensure_ascii=False)
            updated = True
            break
    if not updated:
        raise ValueError(f"User {chat_id} not found in strategy.csv")
    write_all_rows(rows)
