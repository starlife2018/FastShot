# FastShot

## Замена иконки приложения

Для замены иконки приложения используется скрипт `change_icon.py`.

### Использование

```bash
python change_icon.py <path_to_new_icon.png_or_ico>
```

### Аргументы

- `<path_to_new_icon.png_or_ico>` - Путь к новому файлу иконки. Поддерживаются форматы PNG и ICO.

### Пример использования

```bash
python change_icon.py <path_to_new_icon.png_or_ico>
```

### Шаги для замены иконки

1. **Подготовьте новую иконку** в формате PNG или ICO.
2. **Откройте командную строку** в папке с проектом.
3. **Выполните команду** с путем к вашей новой иконке:
   ```bash
   python change_icon.py path/to/your/icon.png
   ```
4. **Скрипт автоматически** обновит `src/icons.py` и пересоберет `FastShot.exe`.