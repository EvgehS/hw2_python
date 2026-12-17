import json
from getpass import getpass
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def api(path, data=None, token=None):
    request = Request("http://127.0.0.1:8000" + path)
    if data is not None:
        request.data = json.dumps(data).encode()
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urlopen(request, timeout=10) as response:
        return json.load(response)


def show_runs(ids, token):
    if not ids:
        print("Запусков пока нет.")
    for run_id in ids:
        run = api(f"/runs/{run_id}", token=token)
        print(f"№{run_id} {run['task']} — {run['status']}")
        if run["error"]:
            print("Ошибка:", run["error"])
        result = run["result"]
        if result and run["task"] == "route":
            stops = " → ".join(f"({x}, {y})" for x, y in result["route"])
            print("Результат:", stops)
            print("Длина маршрута:", result["distance"], "км")
        elif result:
            print("Результат:", result)
        if run["file"]:
            print("Файл:", run["file"])


def main():
    login = input("Логин: ")
    password = getpass("Пароль: ")
    token = api("/login", {"username": login, "password": password})["token"]
    ids = []
    while True:
        choice = input("1 — тест, 2 — маршрут, 3 — мои запуски, 0 — выход: ")
        if choice == "0":
            return
        if choice == "3":
            show_runs(ids, token)
            continue
        if choice == "1":
            seconds = input("Количество секунд: ")
            if not seconds.isdecimal() or int(seconds) < 1:
                print("Введите целое число от 1.")
                continue
            data = {"task": "test", "params": {"seconds": int(seconds)}}
        elif choice == "2":
            data = {"task": "route", "params": {}}
        else:
            continue
        run_id = api("/runs", data, token)["id"]
        ids.append(run_id)
        print("Номер запуска:", run_id)


if __name__ == "__main__":
    try:
        main()
    except HTTPError as error:
        print("Ошибка запроса:", error.code, error.reason)
    except (URLError, TimeoutError):
        print("Не удалось подключиться к сервису.")
