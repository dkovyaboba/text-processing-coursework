# Курсовая работа № 2 — сравнение технологий обработки больших текстовых данных

## Цель исследования

Сравнить три подхода к обработке одного корпуса англоязычных текстов:

1. **Python** — последовательная обработка.
2. **Hadoop MapReduce** — параллельная обработка через несколько Mapper и один Reducer.
3. **Apache Spark** — параллельная обработка через RDD и несколько задач.

Все платформы выполняют частотный анализ слов, Unigram/Bigram/Trigram и словарную оценку стилевых маркеров. Python остаётся эталоном корректности.

## Структура

- \`common/text_analysis.py\` — эталонная токенизация и анализ Python.
- \`common/style_lexicons.json\` — общие словари стилевых маркеров.
- \`common/shard_text.py\` — потоковая подготовка шардов с правым контекстом.
- \`hadoop/\` — Hadoop Streaming mapper, reducer и launcher.
- \`spark/\` — полный анализ PySpark и launcher.
- \`python/analyze.py\` — последовательный эталон.

## Подготовка стенда

Из каталога \`coursework_2_bigdata\`:

\`\`\`powershell
docker compose up -d
docker compose ps
\`\`\`

Spark UI: http://localhost:8080  
Hadoop NameNode UI: http://localhost:9870

## Python baseline

\`\`\`powershell
docker compose exec benchmark python python/analyze.py data/agriculture_1mb.txt --output results/python_agriculture_1mb.json
\`\`\`

## Hadoop: несколько Mapper, один Reducer

Подготовщик разбивает последовательность токенов на шарды. Каждый шард содержит принадлежащие ему токены и небольшой правый контекст. Mapper считает только принадлежащие шарду токены, но использует контекст для n-грамм и фраз, начинающихся в его собственной части. Поэтому n-граммы, пересекающие границы шардов, не теряются.

По умолчанию размер части — 100 000 токенов. Каждый шард становится отдельным небольшим файлом HDFS, что позволяет Hadoop запускать несколько map tasks. Один Reducer глобально объединяет счётчики и формирует единый JSON.

\`\`\`powershell
docker compose exec namenode bash /workspace/hadoop/run_analysis.sh /workspace/data/agriculture_1mb.txt /workspace/results/hadoop_agriculture_1mb.json
\`\`\`

Изменить размер шардов:
\`\`\`powershell
docker compose exec -e SHARD_TOKENS=50000 namenode bash /workspace/hadoop/run_analysis.sh /workspace/data/agriculture_10mb.txt /workspace/results/hadoop_agriculture_10mb.json
\`\`\`

В benchmark раздельно записываются подготовка шардов, загрузка в HDFS и время Hadoop job. Внутри job учитываются запуск задач, shuffle и Reducer; старт Docker-контейнеров исключён.

## Spark: полный анализ

\`\`\`powershell
docker compose exec benchmark bash /workspace/spark/run_analysis.sh /workspace/data/agriculture_1mb.txt /workspace/results/spark_agriculture_1mb.json
\`\`\`

Для других размеров замените входной и выходной файл. Настройки: \`SHARD_TOKENS\`, \`MIN_PARTITIONS\`, \`TOP_K\`.

Spark использует тот же подготовщик шардов и ту же семантику владения токенами, что и Hadoop. Результат агрегируется через \`reduceByKey\`.

## Проверка эквивалентности

\`\`\`powershell
python -c "import json; a=json.load(open('results/python_agriculture_1mb.json',encoding='utf-8')); b=json.load(open('results/hadoop_agriculture_1mb.json',encoding='utf-8')); keys=['token_count','unique_words','word_frequencies','ngrams','style']; [print(k, 'MATCH' if a.get(k)==b.get(k) else 'DIFFER') for k in keys]"
\`\`\`

Для Spark замените файл на \`spark_agriculture_1mb.json\`. До получения \`MATCH\` по всем полям нельзя считать реализацию проверенной.

## Методика

- Один и тот же файл, словари, top-K и токенизация.
- Минимум пять повторов каждой конфигурации после прогрева.
- Фиксировать размер шардов и число map tasks / Spark partitions.
- Отдельно анализировать подготовку данных, загрузку и вычисления.
- Использовать медиану и разброс повторов.
- Сверять полный JSON, а не только время выполнения.

Docker Compose запускается на одной машине и является **одноузловым учебным стендом**, а не многомашинным кластером. Несколько Mapper и Spark tasks демонстрируют параллельное выполнение в рамках ресурсов одного компьютера, но не сетевое масштабирование.

## Ограничения

Стилевые словари — экспериментальный baseline, а не валидированный универсальный классификатор. Они описывают маркеры категорий scientific, official_business, journalistic и conversational.

После первого запуска обязательно сравнить все поля с Python на всех размерах; особенно внимательно проверить \`style.matched_markers\` и n-граммы на границах. Код добавлен в ветку, но ещё не проверен запуском в Docker Desktop; результаты не следует считать подтверждёнными до прохождения этих тестов.
