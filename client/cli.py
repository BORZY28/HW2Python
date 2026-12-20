"""Интерактивный CLI-клиент для демонстрации FastAPI backend."""

import json
from typing import Any

import requests


class BackendClient:
    """Небольшая обёртка над HTTP API с хранением токена в памяти клиента."""

    def __init__(self, base_url: str):
        """Инициализировать клиента с адресом backend-сервиса."""
        self.base_url = base_url.rstrip("/")
        self.token: str | None = None
        self.session = requests.Session()

    def _request(self, method: str, path: str, **kwargs: Any) -> Any:
        """Отправить HTTP-запрос и преобразовать JSON-ответ в Python-объект."""
        headers = kwargs.pop("headers", {})
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        response = self.session.request(
            method, f"{self.base_url}{path}", headers=headers, timeout=30, **kwargs
        )
        response.raise_for_status()
        if response.headers.get("content-type", "").startswith("application/json"):
            return response.json()
        return response.content

    def login(self, username: str, password: str) -> None:
        """Аутентифицироваться и сохранить полученный токен."""
        result = self._request(
            "POST", "/auth/token", json={"username": username, "password": password}
        )
        self.token = result["access_token"]

    def list_tasks(self) -> list[dict]:
        """Получить список доступных задач и их схем."""
        return self._request("GET", "/tasks")

    def start_task(self, task_type: str, params: dict) -> dict:
        """Отправить задачу на выполнение и вернуть её идентификатор."""
        return self._request("POST", "/runs", json={"task_type": task_type, "params": params})

    def list_runs(self) -> list[dict]:
        """Получить историю собственных запусков."""
        return self._request("GET", "/runs")

    def get_run(self, run_id: int) -> dict:
        """Получить статус и результат собственного запуска."""
        return self._request("GET", f"/runs/{run_id}")

    def download_file(self, run_id: int) -> bytes:
        """Скачать JSON-файл результата запуска."""
        return self._request("GET", f"/runs/{run_id}/file")


def main() -> None:
    """Запустить интерактивный цикл аутентификации и управления задачами."""
    base_url = input("Адрес API [http://localhost:8000]: ").strip() or "http://localhost:8000"
    client = BackendClient(base_url)
    try:
        username = input("Логин: ").strip()
        password = input("Пароль: ").strip()
        client.login(username, password)
        print("Аутентификация успешна.")
    except requests.RequestException as error:
        print(f"Не удалось войти: {error}")
        return

    while True:
        print(
            "\n1 — типы задач  2 — запустить задачу  3 — мои запуски "
            "4 — статус/результат  5 — скачать файл  0 — выход"
        )
        choice = input("Выберите действие: ").strip()
        try:
            if choice == "1":
                print(json.dumps(client.list_tasks(), ensure_ascii=False, indent=2))
            elif choice == "2":
                task_type = input("Тип задачи (busy_wait / monte_carlo_pi): ").strip()
                if task_type == "busy_wait":
                    params = {"seconds": int(input("Сколько секунд вычислять [5]: ") or "5")}
                elif task_type == "monte_carlo_pi":
                    samples = int(input("Количество точек [2000000]: ") or "2000000")
                    params = {"samples": samples, "min_duration_seconds": 5}
                else:
                    print("Неизвестный тип задачи.")
                    continue
                run = client.start_task(task_type, params)
                print(f"Запуск создан: ID={run['id']}, статус={run['status']}")
            elif choice == "3":
                print(json.dumps(client.list_runs(), ensure_ascii=False, indent=2))
            elif choice == "4":
                run_id = int(input("ID запуска: "))
                print(json.dumps(client.get_run(run_id), ensure_ascii=False, indent=2))
            elif choice == "5":
                run_id = int(input("ID завершённого запуска: "))
                content = client.download_file(run_id)
                filename = f"run_{run_id}_result.json"
                with open(filename, "wb") as result_file:
                    result_file.write(content)
                print(f"Файл сохранён: {filename}")
            elif choice == "0":
                break
            else:
                print("Неизвестная команда.")
        except (requests.RequestException, ValueError, KeyError) as error:
            print(f"Ошибка: {error}")


if __name__ == "__main__":
    main()
