import json
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.error import URLError
from urllib.request import Request, urlopen
import webbrowser


API_URL = "https://eth.cnnd.vn/api-weather.htm"
HOST = "127.0.0.1"
PORT = 8001


def _text(value, default=""):
    if value is None:
        return default
    if isinstance(value, dict):
        return str(value.get("index", default))
    return str(value)


def _date(value):
    if not value:
        return ""
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).date().isoformat()
    except ValueError:
        return str(value)[:10]


def normalize_weather(payload):
    """Reduce the API response to the fields used by the dashboard."""
    records = payload.get("data", []) if isinstance(payload, dict) else []
    locations = {}

    for record in records:
        if not isinstance(record, dict):
            continue

        address = _text(record.get("address"))
        parts = [part.strip() for part in address.split(",") if part.strip()]
        province = parts[-1] if parts else _text(
            record.get("current_weather", {}).get("location"), "Chưa rõ tỉnh/thành"
        )
        city = ", ".join(parts[:-1]) if len(parts) > 1 else (parts[0] if parts else province)
        key = address or "{},{}".format(city, province)
        current = record.get("current_weather") or {}
        day = record.get("day_weather") or {}
        forecast = record.get("forecast") or []
        air = current.get("air_quality")
        if isinstance(air, dict):
            air = air.get("status", "")

        location = locations.setdefault(
            key,
            {
                "address": address or city,
                "city": city,
                "province": province,
                "current": {
                    "temperature": _text(current.get("temperature"), "--"),
                    "status": _text(current.get("status"), "Chưa có mô tả"),
                    "humidity": _text(current.get("humidity"), "--"),
                    "wind": "{}{}".format(
                        _text((current.get("wind") or {}).get("index"), "--"),
                        _text((current.get("wind") or {}).get("unit"), " km/h"),
                    ),
                    "air_quality": _text(air, "--"),
                },
                "forecast": [],
            },
        )
        for item in forecast:
            if not isinstance(item, dict):
                continue
            date = _date(item.get("date"))
            if date:
                location["forecast"].append(
                    {
                        "date": date,
                        "high": _text(item.get("high"), "--"),
                        "low": _text(item.get("low"), "--"),
                        "status": _text(item.get("status"), "Chưa có mô tả"),
                        "rain": _text(item.get("predictability"), "--"),
                    }
                )
        if not location["forecast"] and day:
            date = _date(record.get("date"))
            if date:
                location["forecast"].append(
                    {
                        "date": date,
                        "high": _text(day.get("temperature"), "--"),
                        "low": "--",
                        "status": _text(day.get("status"), "Chưa có mô tả"),
                        "rain": _text(day.get("predictability"), "--"),
                    }
                )

    return sorted(locations.values(), key=lambda item: (item["province"], item["city"]))


def render_page(locations):
    data = json.dumps(locations, ensure_ascii=False).replace("</", "<\\/")
    return """<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="theme-color" content="#eaf4f5">
  <title>Dự báo thời tiết Việt Nam</title>
  <style>
    :root {
      color-scheme: light;
      font-family: Inter, "Segoe UI", Arial, sans-serif;
      color: #183541;
      background: #edf5f5;
      font-synthesis: none;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      min-height: 100vh;
      background:
        radial-gradient(ellipse at 82% 0%, #d7eff0 0, transparent 34rem),
        linear-gradient(160deg, #f3f8f7 0%, #eaf3f3 55%, #f5f7f5 100%);
    }
    .shell { max-width: 1180px; margin: auto; padding: 38px 28px 56px; }
    .topline { display: flex; justify-content: space-between; align-items: center; gap: 16px; }
    .brand { display: flex; align-items: center; gap: 10px; color: #397078; font-size: 13px; font-weight: 750; letter-spacing: .12em; text-transform: uppercase; }
    .brand-mark { display: grid; width: 34px; height: 34px; place-items: center; border-radius: 12px; background: #d7efed; font-size: 19px; }
    .live { color: #4f7479; font-size: 13px; }
    .live::before { content: ""; display: inline-block; width: 8px; height: 8px; margin-right: 8px; border-radius: 50%; background: #58b89e; box-shadow: 0 0 0 4px #58b89e22; }
    .hero { display: flex; justify-content: space-between; align-items: end; gap: 30px; margin: 42px 0 28px; }
    h1 { margin: 0; color: #16343f; font-size: clamp(32px, 5vw, 52px); letter-spacing: -.045em; line-height: 1.08; }
    .intro { max-width: 560px; margin: 13px 0 0; color: #6a8287; font-size: 15px; line-height: 1.65; }
    .hero-icon { flex: 0 0 auto; font-size: 68px; filter: drop-shadow(0 10px 12px #9fb6af55); }
    .toolbar { display: grid; grid-template-columns: minmax(210px, 1fr) minmax(210px, 1fr) minmax(200px, 1.25fr) auto; gap: 12px; padding: 14px; border: 1px solid #ffffff; border-radius: 20px; background: #ffffffb8; box-shadow: 0 12px 35px #2949510b; }
    .field { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
    label { color: #6e858a; font-size: 11px; font-weight: 750; letter-spacing: .1em; text-transform: uppercase; }
    select, input, button { width: 100%; min-height: 43px; padding: 0 13px; border: 1px solid #dfe9e8; border-radius: 12px; color: #24434b; background: #fff; font: inherit; outline: none; }
    select:focus, input:focus { border-color: #58aaa2; box-shadow: 0 0 0 3px #58aaa21c; }
    input::placeholder { color: #9aabad; }
    .refresh { align-self: end; width: auto; min-width: 112px; border: 0; color: white; background: #287c79; font-size: 14px; font-weight: 700; cursor: pointer; transition: background .2s, transform .2s; }
    .refresh:hover { transform: translateY(-1px); background: #206a68; }
    .summary { display: flex; justify-content: space-between; gap: 14px; margin: 26px 2px 14px; color: #779095; font-size: 13px; }
    .summary strong { color: #31555c; }
    .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 15px; }
    .card { position: relative; overflow: hidden; padding: 22px; border: 1px solid #fff; border-radius: 20px; background: #ffffffd9; box-shadow: 0 10px 30px #24464d0b; }
    .card::after { position: absolute; top: -40px; right: -40px; width: 120px; height: 120px; border-radius: 50%; background: #dff2ee70; content: ""; pointer-events: none; }
    .card-head { position: relative; z-index: 1; display: flex; justify-content: space-between; align-items: start; gap: 14px; }
    .place { min-width: 0; }
    .city { margin: 0; overflow-wrap: anywhere; color: #1d4149; font-size: 19px; font-weight: 750; }
    .province { margin-top: 5px; color: #789095; font-size: 13px; }
    .today { white-space: nowrap; padding: 7px 10px; border-radius: 20px; color: #357c75; background: #e6f5ef; font-size: 11px; font-weight: 750; }
    .conditions { display: flex; align-items: center; gap: 15px; margin: 20px 0 18px; }
    .temp { color: #1b424c; font-size: 44px; font-weight: 650; letter-spacing: -.06em; line-height: 1; }
    .temp small { color: #68878a; font-size: 22px; font-weight: 500; vertical-align: top; }
    .status { max-width: 230px; color: #507078; font-size: 14px; line-height: 1.4; }
    .forecast { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 8px 12px; padding: 13px 14px; border-radius: 14px; background: #f2f7f6; }
    .forecast-date { color: #477078; font-size: 12px; font-weight: 750; }
    .forecast-status { grid-column: 1; color: #647f83; font-size: 13px; line-height: 1.4; }
    .range { grid-column: 2; grid-row: 1 / span 2; white-space: nowrap; color: #2e555d; font-size: 14px; font-weight: 750; }
    .details { display: flex; flex-wrap: wrap; gap: 8px 17px; margin-top: 15px; color: #789095; font-size: 12px; }
    .details span { white-space: nowrap; }
    .empty { grid-column: 1 / -1; padding: 48px 20px; border: 1px dashed #cbdcda; border-radius: 20px; color: #6e888d; text-align: center; }
    footer { margin-top: 26px; color: #91a4a5; font-size: 12px; text-align: center; }
    @media (max-width: 760px) {
      .shell { padding: 24px 17px 40px; }
      .hero { margin-top: 32px; }
      .hero-icon { font-size: 54px; }
      .toolbar { grid-template-columns: 1fr 1fr; }
      .refresh { width: 100%; }
    }
    @media (max-width: 560px) {
      .shell { padding: 20px 13px 34px; }
      .live { font-size: 11px; }
      .hero { align-items: center; gap: 6px; margin: 28px 0 22px; }
      .intro { font-size: 14px; }
      .hero-icon { font-size: 43px; }
      .toolbar { gap: 9px; padding: 11px; border-radius: 16px; }
      .field.search { grid-column: 1 / -1; }
      .grid { grid-template-columns: 1fr; }
      .card { padding: 18px; }
      .summary { font-size: 12px; }
    }
  </style>
</head>
<body>
  <main class="shell">
    <div class="topline">
      <div class="brand"><span class="brand-mark">☀</span> Thời tiết Việt Nam</div>
      <div class="live">Dữ liệu trực tiếp từ API</div>
    </div>
    <section class="hero">
      <div>
        <h1>Dự báo thời tiết</h1>
        <p class="intro">Theo dõi thời tiết từng địa điểm, chọn tỉnh thành và ngày muốn xem để lên kế hoạch thật dễ dàng.</p>
      </div>
      <div class="hero-icon" aria-hidden="true">🌤️</div>
    </section>
    <section class="toolbar" aria-label="Bộ lọc dự báo">
      <div class="field">
        <label for="province">Tỉnh / thành phố</label>
        <select id="province"><option value="">Tất cả tỉnh thành</option></select>
      </div>
      <div class="field">
        <label for="date">Ngày dự báo</label>
        <select id="date"><option value="">Ngày gần nhất</option></select>
      </div>
      <div class="field search">
        <label for="search">Tìm địa điểm</label>
        <input id="search" type="search" placeholder="Ví dụ: An Biên, Đà Nẵng">
      </div>
      <button class="refresh" type="button" onclick="window.location.reload()">↻ &nbsp;Tải lại</button>
    </section>
    <div class="summary" aria-live="polite">
      <span id="result-count"></span><span id="date-caption"></span>
    </div>
    <section class="grid" id="cards" aria-live="polite"></section>
    <footer>Nhiệt độ tính bằng °C · Xác suất mưa lấy theo dữ liệu dự báo</footer>
  </main>
  <script>
    const locations = __WEATHER_DATA__;
    const provinceSelect = document.getElementById("province");
    const dateSelect = document.getElementById("date");
    const searchInput = document.getElementById("search");
    const cards = document.getElementById("cards");
    const dateLabel = new Intl.DateTimeFormat("vi-VN", {
      weekday: "long", day: "2-digit", month: "2-digit", year: "numeric"
    });

    function addOption(select, value, label) {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      select.appendChild(option);
    }

    [...new Set(locations.map(item => item.province))].sort((a, b) => a.localeCompare(b, "vi"))
      .forEach(province => addOption(provinceSelect, province, province));
    [...new Set(locations.flatMap(item => item.forecast.map(day => day.date)))].sort()
      .forEach(date => addOption(dateSelect, date, dateLabel.format(new Date(date + "T12:00:00"))));

    function makeElement(tag, className, text) {
      const element = document.createElement(tag);
      if (className) element.className = className;
      if (text !== undefined) element.textContent = text;
      return element;
    }

    function render() {
      const province = provinceSelect.value;
      const selectedDate = dateSelect.value;
      const query = searchInput.value.trim().toLocaleLowerCase("vi");
      const visible = locations.filter(item =>
        (!province || item.province === province) &&
        (!query || (item.city + " " + item.province).toLocaleLowerCase("vi").includes(query))
      );
      cards.replaceChildren();
      document.getElementById("result-count").innerHTML =
        "<strong>" + visible.length + "</strong> địa điểm · <strong>" +
        new Set(visible.map(item => item.province)).size + "</strong> tỉnh/thành";
      document.getElementById("date-caption").textContent = selectedDate
        ? dateLabel.format(new Date(selectedDate + "T12:00:00"))
        : "Dự báo gần nhất";

      if (!visible.length) {
        cards.appendChild(makeElement("div", "empty",
          "Không tìm thấy địa điểm phù hợp. Hãy thử đổi tỉnh thành hoặc từ khóa."));
        return;
      }

      visible.forEach(item => {
        const card = makeElement("article", "card");
        const head = makeElement("div", "card-head");
        const place = makeElement("div", "place");
        place.append(makeElement("h2", "city", item.city),
          makeElement("div", "province", item.province));
        head.append(place, makeElement("span", "today", "HIỆN TẠI"));
        card.appendChild(head);

        const conditions = makeElement("div", "conditions");
        const temperature = makeElement("div", "temp");
        temperature.append(document.createTextNode(item.current.temperature),
          makeElement("small", "", "°"));
        conditions.append(temperature, makeElement("div", "status", item.current.status));
        card.appendChild(conditions);

        const forecast = item.forecast.find(day => day.date === selectedDate) ||
          item.forecast[0];
        if (forecast) {
          const forecastBox = makeElement("div", "forecast");
          const formattedDate = dateLabel.format(new Date(forecast.date + "T12:00:00"));
          forecastBox.append(
            makeElement("div", "forecast-date", formattedDate),
            makeElement("div", "forecast-status", forecast.status),
            makeElement("div", "range", forecast.low + "° – " + forecast.high + "°")
          );
          card.appendChild(forecastBox);
        } else {
          card.appendChild(makeElement("div", "forecast-status", "Chưa có dự báo cho địa điểm này."));
        }

        const details = makeElement("div", "details");
        details.append(
          makeElement("span", "", "💧 Độ ẩm " + item.current.humidity),
          makeElement("span", "", "🌬️ Gió " + item.current.wind),
          makeElement("span", "", "☂️ Khả năng mưa " + (forecast ? forecast.rain : "--"))
        );
        card.appendChild(details);
        cards.appendChild(card);
      });
    }

    provinceSelect.addEventListener("change", render);
    dateSelect.addEventListener("change", render);
    searchInput.addEventListener("input", render);
    render();
  </script>
</body>
</html>""".replace("__WEATHER_DATA__", data)


def load_weather():
    request = Request(
        API_URL,
        headers={"User-Agent": "Mozilla/5.0 (compatible; WeatherDashboard/1.0)"},
    )
    with urlopen(request, timeout=30) as response:
        payload = json.loads(response.read().decode("utf-8"))
    if not isinstance(payload, dict) or payload.get("code") != 200:
        raise ValueError("API không trả về dữ liệu thời tiết hợp lệ.")
    return normalize_weather(payload)


class WeatherHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/index.html"):
            self.send_error(404)
            return

        try:
            page = render_page(load_weather())
            status = 200
        except (URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as error:
            page = """<!doctype html>
<html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Lỗi tải dữ liệu thời tiết</title>
<body style="font:16px Segoe UI, sans-serif;background:#edf5f5;color:#24434b;padding:40px">
<h1>Chưa thể tải dự báo thời tiết</h1><p>{}</p>
<p>Kiểm tra kết nối mạng hoặc tải lại trang sau.</p></body></html>""".format(
                escape(str(error))
            )
            status = 502

        content = page.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, format_string, *args):
        print("{} - {}".format(self.address_string(), format_string % args))


def main():
    server = ThreadingHTTPServer((HOST, PORT), WeatherHandler)
    address = "http://{}:{}/".format(HOST, PORT)
    print("Đang mở dự báo thời tiết tại {}".format(address))
    print("Nhấn Ctrl+C để dừng máy chủ.")
    webbrowser.open(address)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐang dừng máy chủ.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
