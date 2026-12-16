"""Tạo trang tĩnh public/index.html cho GitHub Pages từ weather.py."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import time

from weather import load_weather, render_page

LIVE_TEXT = "Dữ liệu trực tiếp từ API"


def fetch(attempts=3):
    for attempt in range(1, attempts + 1):
        try:
            locations = load_weather()
            if not locations:
                raise ValueError("API trả về danh sách rỗng.")
            return locations
        except (OSError, ValueError) as error:
            print("Lần {}: {}".format(attempt, error))
            if attempt == attempts:
                raise
            time.sleep(10)


def build(locations):
    now = datetime.now(timezone(timedelta(hours=7)))
    page = render_page(locations)
    if LIVE_TEXT not in page:
        raise ValueError("Không tìm thấy dòng trạng thái để thay giờ cập nhật.")
    return page.replace(LIVE_TEXT, now.strftime("Cập nhật lúc %H:%M ngày %d/%m/%Y"), 1)


if __name__ == "__main__":
    output = Path("public/index.html")
    page = build(fetch())
    output.parent.mkdir(exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print("Đã tạo", output)
