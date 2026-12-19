from flask import Flask, render_template_string, request, abort
from waitress import serve
from contextlib import closing
import psycopg2
import os

app = Flask(__name__)

STAGES = [
    "Версия PostgreSQL",
    "Названия таблиц",
    "Названия столбцов",
    "Все записи",
    "Без дубликатов",
    "Статистика NULL",
    "Фильтрация статистики",
    "Сортировка статистики",
    "Агрегатные функции"
]

# Три выбранные системные таблицы и их столбцы.
TABLES = {
    "pg_namespace": ["oid", "nspname", "nspowner"],
    "pg_am": ["amname", "amtype", "amhandler"],
    "pg_language": ["lanowner", "lanispl", "lanpltrusted"]
}

PAGE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Практическая работа № 6</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            background: #f1f5f9;
            color: #1e293b;
            margin: 30px;
        }
        main {
            max-width: 1200px;
            margin: auto;
        }
        nav {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin: 24px 0;
        }
        nav a {
            padding: 12px;
            background: white;
            color: #1e40af;
            border-radius: 6px;
            text-decoration: none;
            border: 1px solid #cbd5e1;
        }
        nav a.active {
            background: #2563eb;
            color: white;
        }
        section {
            background: white;
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 8px;
            overflow-x: auto;
        }
        pre {
            background: #e2e8f0;
            padding: 15px;
            white-space: pre-wrap;
        }
        table {
            width: 100%;
            border-collapse: collapse;
        }
        th, td {
            border: 1px solid #cbd5e1;
            padding: 10px;
            text-align: left;
        }
        th {
            background: #1e40af;
            color: white;
        }
        tr:nth-child(even) {
            background: #f8fafc;
        }
    </style>
</head>
<body>
<main>
    <h1>Практическая работа № 6</h1>
    <p>Тюляев Дмитрий Андреевич — работа с PostgreSQL</p>

    <nav>
        {% for title in stages %}
        <a href="{{ url_for('index', step=loop.index) }}"
           class="{{ 'active' if loop.index == step else '' }}">
            {{ loop.index }}. {{ title }}
        </a>
        {% endfor %}
    </nav>

    <h2>{{ step }}. {{ stages[step - 1] }}</h2>

    {% for block in results %}
    <section>
        <h3>{{ block.title }}</h3>
        <pre>{{ block.query }}</pre>
        <p>Количество записей: {{ block.rows|length }}</p>

        <table>
            <thead>
                <tr>
                    {% for column in block.columns %}
                    <th>{{ column }}</th>
                    {% endfor %}
                </tr>
            </thead>
            <tbody>
                {% for row in block.rows %}
                <tr>
                    {% for value in row %}
                    <td>{{ 'NULL' if value is none else value }}</td>
                    {% endfor %}
                </tr>
                {% endfor %}
            </tbody>
        </table>

        {% if not block.rows %}
        <p>Записи, соответствующие условию, отсутствуют.</p>
        {% endif %}
    </section>
    {% endfor %}
</main>
</body>
</html>
"""


# Выполнение SQL-запроса и получение результатов.
def execute_query(cursor, title, query):
    cursor.execute(query)

    return {
        "title": title,
        "query": query,
        "columns": [column[0] for column in cursor.description],
        "rows": cursor.fetchall()
    }


@app.route("/")
def index():
    step = request.args.get("step", 1, type=int)

    if step not in range(1, len(STAGES) + 1):
        abort(404)

    results = []

    # Подключение к PostgreSQL.
    with closing(psycopg2.connect(
        host="127.0.0.1",
        port=5432,
        database="appdb",
        user=os.environ.get("USER", "codespace")
    )) as connection:

        with connection.cursor() as cursor:

            # Этап 1. Получение версии PostgreSQL.
            if step == 1:
                results.append(execute_query(
                    cursor,
                    "Версия сервера базы данных",
                    "SELECT version();"
                ))

            # Этап 2. Получение списка таблиц.
            elif step == 2:
                results.append(execute_query(
                    cursor,
                    "Таблицы базы данных appdb",
                    """
SELECT schemaname, tablename
FROM pg_catalog.pg_tables
ORDER BY schemaname, tablename;
                    """.strip()
                ))

            # Этап 3. Получение названий столбцов трёх таблиц.
            elif step == 3:
                results.append(execute_query(
                    cursor,
                    "Структура выбранных таблиц",
                    """
SELECT table_name, ordinal_position, column_name, data_type
FROM information_schema.columns
WHERE table_schema = 'pg_catalog'
  AND table_name IN ('pg_namespace', 'pg_am', 'pg_language')
ORDER BY table_name, ordinal_position;
                    """.strip()
                ))

            # Этапы 4 и 5. Все записи и устранение дубликатов.
            elif step in (4, 5):
                distinct = "DISTINCT " if step == 5 else ""

                for table_name, columns in TABLES.items():
                    query = (
                        f"SELECT {distinct}{', '.join(columns)} "
                        f"FROM pg_catalog.{table_name} "
                        "ORDER BY 1, 2, 3;"
                    )

                    results.append(execute_query(
                        cursor, table_name, query
                    ))

            # Этап 6. Фильтрация статистики PostgreSQL.
            elif step == 6:
                results.append(execute_query(
                    cursor,
                    "Статистика NULL в диапазоне от 0.2 до 0.8",
                    """
SELECT starelid, stanullfrac
FROM pg_catalog.pg_statistic
WHERE stanullfrac BETWEEN 0.2 AND 0.8
ORDER BY starelid, stanullfrac;
                    """.strip()
                ))

                        # Этап 7. Фильтрация по значениям stadistinct.
            elif step == 7:
                results.append(execute_query(
                    cursor,
                    "Записи с stadistinct, равным 1.0 или 3.0",
                    """
SELECT starelid, stanullfrac, stadistinct
FROM pg_catalog.pg_statistic
WHERE stadistinct IN (1.0, 3.0);
                    """.strip()
                ))

            # Этап 8. Фильтрация и сортировка статистики.
            elif step == 8:
                results.append(execute_query(
                    cursor,
                    "Сортировка starelid по возрастанию",
                    """
SELECT starelid, stanullfrac, stadistinct
FROM pg_catalog.pg_statistic
WHERE stadistinct = 1.0
ORDER BY starelid ASC;
                    """.strip()
                ))

            # Этап 9. Вычисление агрегатных показателей.
            elif step == 9:
                results.append(execute_query(
                    cursor,
                    "Агрегатные показатели для starelid = 1247",
                    """
SELECT
    AVG(stawidth) AS avg_stawidth,
    MAX(stanullfrac) AS max_stanullfrac,
    AVG(stadistinct) AS avg_stadistinct,
    SUM(stadistinct) AS sum_stadistinct
FROM pg_catalog.pg_statistic
WHERE starelid = 1247;
                    """.strip()
                ))

    return render_template_string(
        PAGE,
        stages=STAGES,
        step=step,
        results=results
    )


if __name__ == "__main__":
    serve(app, host="127.0.0.1", port=5000, url_scheme="http")