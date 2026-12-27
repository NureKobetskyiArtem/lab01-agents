"""Середовище агента: перевірені відомості про коди стану HTTP.

Детермінований код без LLM. Джерело всіх фактів: RFC 9110 "HTTP Semantics"
(IETF, 2022), https://www.rfc-editor.org/rfc/rfc9110. Розділи за кодами:
200 - 15.3.1, 201 - 15.3.2, 204 - 15.3.5, 301 - 15.4.2, 304 - 15.4.5,
400 - 15.5.1, 401 - 15.5.2, 403 - 15.5.4, 404 - 15.5.5, 500 - 15.6.1.
Класи кодів: розділи 15.2-15.6.
"""

import re

# код -> (стандартна назва, опис)
STATUSES: dict[str, tuple[str, str]] = {
    "200": (
        "OK",
        "запит виконано успішно. Для GET тіло відповіді містить представлення "
        "ресурсу. Якщо тіло не потрібне, сервер має надсилати 204.",
    ),
    "201": (
        "Created",
        "запит виконано, створено один або кілька нових ресурсів. Адресу "
        "основного ресурсу вказує заголовок Location, а без нього - URI запиту.",
    ),
    "204": (
        "No Content",
        "запит виконано успішно, у відповіді немає тіла. Заголовки описують "
        "стан ресурсу після виконання дії.",
    ),
    "301": (
        "Moved Permanently",
        "ресурс отримав нову постійну адресу, її слід указати в заголовку "
        "Location. Під час переходу клієнт може змінити POST на GET; якщо це "
        "небажано, використовують 308.",
    ),
    "304": (
        "Not Modified",
        "відповідь на умовний GET або HEAD: ресурс не змінився, клієнт може "
        "використати збережену копію. Тіла відповідь не містить.",
    ),
    "400": (
        "Bad Request",
        "сервер не може або не буде обробляти запит через помилку клієнта, "
        "наприклад хибний синтаксис запиту.",
    ),
    "401": (
        "Unauthorized",
        "запит не виконано, бо бракує чинних облікових даних. Сервер "
        "зобов'язаний надіслати заголовок WWW-Authenticate; клієнт може "
        "повторити запит із заголовком Authorization.",
    ),
    "403": (
        "Forbidden",
        "сервер зрозумів запит, але відмовляється його виконувати. Якщо "
        "облікові дані були, їх недостатньо для доступу; повторювати запит "
        "з ними автоматично не слід.",
    ),
    "404": (
        "Not Found",
        "сервер не знайшов поточного представлення ресурсу або не хоче "
        "повідомляти, що воно існує. Код не вказує, тимчасово це чи постійно; "
        "для постійного вилучення краще підходить 410.",
    ),
    "500": (
        "Internal Server Error",
        "сервер натрапив на неочікувану умову, яка завадила виконати запит.",
    ),
}

CLASSES: dict[str, str] = {
    "1xx": "інформаційні: запит отримано, обробка триває",
    "2xx": "успіх: запит отримано, зрозуміло і прийнято",
    "3xx": "перенаправлення: для завершення запиту потрібні подальші дії клієнта",
    "4xx": "помилка клієнта: запит хибний або його неможливо виконати",
    "5xx": "помилка сервера: сервер не зміг виконати коректний запит",
}

NOT_FOUND = "NOT_FOUND"


def normalize_code(code: str) -> str:
    """Зводить 'HTTP 404', '404 Not Found' і 'not found' до ключа '404'."""
    text = " ".join(re.split(r"[\s_-]+", str(code).strip().lower()))
    numbers = re.findall(r"(?<!\d)\d{3}(?!\d)", text)
    if len(numbers) == 1:
        return numbers[0]
    for key, (phrase, _) in STATUSES.items():
        if text == phrase.lower():
            return key
    return text


def lookup_http_status(code: str) -> str:
    """Return verified information about one HTTP status code.

    Use it when the user asks about a specific HTTP status code such as
    200, 301, 401 or 404. Call it separately for every code in the question.

    Args:
        code: the status code as a string, for example "404".

    Returns:
        "<code> <reason phrase>: <description>" or a line starting with NOT_FOUND.
    """
    key = normalize_code(code)
    if key not in STATUSES:
        return f"{NOT_FOUND}: no verified information about '{code}'."
    phrase, description = STATUSES[key]
    return f"{key} {phrase}: {description}"


def list_status_class(status_class: str) -> str:
    """Return the meaning of one HTTP status class and the known codes in it.

    Use it when the user asks about a whole class of codes (2xx, 4xx, client
    errors) and has not named the codes. It returns only code names, so call
    lookup_http_status for details of a particular code.

    Args:
        status_class: the class as a string: "1xx", "2xx", "3xx", "4xx" or "5xx".

    Returns:
        "<class>: <meaning>. Known codes: ..." or a line starting with NOT_FOUND.
    """
    key = str(status_class).strip().lower()
    if key not in CLASSES:
        return f"{NOT_FOUND}: unknown status class '{status_class}'."
    codes = [f"{c} {p}" for c, (p, _) in STATUSES.items() if c[0] == key[0]]
    return f"{key}: {CLASSES[key]}. Known codes: {', '.join(codes) or 'none'}."
