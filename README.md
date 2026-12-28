# proofboard

Дошка задач, де картку закриває звіт про зроблене, а не перетягування мишкою. Веб-дошки ще нема.

A task board where a report about the work closes the card, not dragging it. No web board yet.

## Бот / Bot

`bot/board.py`: картки дій і питань та відповіді на них одним рядком у Telegram (`12 готово`, `7 1`,
`12 пізніше 05.01`). Одна копія на одного власника, без моделі, лише стандартна бібліотека Python 3.12.

A single-owner Telegram bot: action and question cards, answered with one line each. No LLM, standard library only.

1. Тека даних `~/.board` (або `BOARD_HOME`), у ній `config.json`: `{"token": "…", "owner": 123}` (id чату власника).
2. `python3 bot/board.py run`
3. Картки: `python3 bot/board.py add < cards.jsonl`; відповіді: `python3 bot/board.py answers --after 0`.

Тести / tests: `python -m unittest discover -s bot`
