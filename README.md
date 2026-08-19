<div align="center">

# 📊 Яндекс Вордстат парсер + Google Trends

**Автоматический сбор и анализ поисковых запросов для SEO-контента**

Собирает точные частотности из **Яндекс Вордстата** (популярные, похожие, динамика за 24 месяца)
и тренды из **Google Trends** (интерес по дням, восходящие запросы, регионы).

![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

**Работает как самостоятельный скрипт И как скилл Hermes Agent** 🤖

---

</div>

## Что это и зачем

Готовый пайплайн ключевых слов для контент-команд и AI-агентов:

1. **Google Trends** - быстрый обзор: интерес по времени, топ-запросы, восходящие тренды, топ регионов
2. **Яндекс Вордстат** - точные помесячные объёмы поиска через Chrome CDP (без API-ключа!)
3. **Фильтрация** - отбор ВЧ/СЧ/НЧ ключей, GEO-фильтр для локального бизнеса

Подходит для: SEO-статей, постов Telegram-каналов, лендингов, контент-плана.

## Установка

```bash
pip install -r requirements.txt
```

## Google Trends

```bash
# Обзор по ключам
python trends.py --kw "нейросеть,искусственный интеллект" --days 30

# Вся аналитика сразу (интерес + топ + восходящие + регионы)
python trends.py --kw "биткоин" --all

# JSON для скриптов и агентов
python trends.py --kw "нейросеть" --json

# Свой регион и локаль
python trends.py --kw "ai" --geo RU --hl ru-RU
```

> Google может отдавать 429 при частых запросах. Скрипт сам ждёт 3 сек между вызовами и делает 3 ретрая.

## Яндекс Вордстат

Требуется Chrome с remote debugging (порт 9222), залогиненный в Яндекс:

```bash
# Запуск Chrome (один раз)
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:/path/to/profile" --no-first-run

# Парсинг ключей
python wordstat_parser.py --kw "нейросеть,биткоин" --save
python wordstat_parser.py --kw "ключ" --save --dir ./output
```

Результат в `./data/ws_<ключ>.json`:

```json
{
  "keyword": "биткоин",
  "popular": [{"query": "биткоин цена", "count": 2450000}],
  "similar": [{"query": "btc", "count": 120000}],
  "dynamics": [{"period": "июль 2025", "count": 3100000}]
}
```

## Типовой пайплайн

1. `trends.py --kw "<ниша>" --days 90` - обзор трендов, восходящие запросы
2. Выбрать 5-10 ключей из топ/восходящих
3. `wordstat_parser.py --kw "кл1,кл2" --save` - точные объёмы Яндекса
4. Отфильтровать мусор (конкуренты, экосистема)
5. Составить топ-10-20 ключей для SEO-статей

## Для локального бизнеса (GEO)

Метод "Услуга + Гео": ключ валиден только если содержит и услугу, и географию.

```python
service_words = ["стрижк","парикмахер","окрашиван","салон красот"]
geo_words = ["спб","санкт-петербург","петербург","москв"]
```

Пороги частотности ниже: ВЧ >5K, СЧ 500-5000 (для федеральных ниш ВЧ >100K).

## Hermes Agent

Репозиторий можно установить как скилл Hermes Agent - скилл `yandex-wordstat-parser`
содержит полный рабочий процесс в `SKILL.md`. Агент читает его и сразу понимает
пайплайн: инструменты, форматы данных, фильтрацию.

## Автор

<div align="center">

**G Tech Media** - автоматизация контента для digital-команд

📺 [YouTube: Neiroseti II AI](https://www.youtube.com/neiroseti-ii-ai) |
📢 [Telegram: @Neiroset_io](https://t.me/Neiroset_io) |
🤖 [Бот: @NeironkaII_bot](https://t.me/NeironkaII_bot) |
🏢 [TG компании: @g_techmedia](https://t.me/g_techmedia)

</div>

## License

MIT

---

<div align="center">Made with ❤️ by G Tech Media | SEO-инструменты для контент-команд</div>