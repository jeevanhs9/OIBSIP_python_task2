

import tkinter as tk
from tkinter import ttk, messagebox
import requests
import threading
from datetime import datetime, timezone


API_KEY = "9715bdff3c4032bab6c3dab6310429fe"


BASE_URL   = "https://api.openweathermap.org/data/2.5"
IP_GEO_URL = "https://ipapi.co/json/"


ICONS = {
    "clear sky": "☀️", "few clouds": "🌤️", "scattered clouds": "⛅",
    "broken clouds": "🌥️", "overcast clouds": "☁️",
    "light rain": "🌧️", "moderate rain": "🌧️", "heavy intensity rain": "⛈️",
    "shower rain": "🌦️", "rain": "🌧️", "thunderstorm": "⛈️",
    "light snow": "🌨️", "snow": "❄️", "mist": "🌫️",
    "fog": "🌫️", "haze": "🌫️", "drizzle": "🌦️",
}


BG = {
    "clear":        "#4f97e3",
    "clouds":       "#2c3e50",
    "rain":         "#1c2b3a",
    "drizzle":      "#1c2b3a",
    "thunderstorm": "#0d0d1a",
    "snow":         "#2c3e6b",
    "mist":         "#2c3344",
    "default":      "#1a1a2e",
}




def get_icon(description: str) -> str:
    d = description.lower()
    for key, icon in ICONS.items():
        if key in d:
            return icon
    return "🌡️"

def get_bg(weather_main: str) -> str:
    return BG.get(weather_main.lower(), BG["default"])

def fmt_temp(c: float, unit: str) -> str:
    if unit == "F":
        return f"{c * 9/5 + 32:.0f}°F"
    return f"{c:.0f}°C"

def fmt_time(ts: int, tz_offset: int) -> str:
    dt = datetime.fromtimestamp(ts + tz_offset, tz=timezone.utc)
    return dt.strftime("%I:%M %p")

def fmt_day(ts: int) -> str:
    return datetime.fromtimestamp(ts).strftime("%a %d")

def wind_dir(deg: int) -> str:
    return ["N","NE","E","SE","S","SW","W","NW"][round(deg / 45) % 8]



class WeatherAPI:
    """Handles all API calls and data parsing."""

    def current(self, city: str) -> dict:
        r = requests.get(f"{BASE_URL}/weather",
                         params={"q": city, "appid": API_KEY, "units": "metric"},
                         timeout=8)
        r.raise_for_status()
        return r.json()

    def forecast(self, lat: float, lon: float) -> dict:
        r = requests.get(f"{BASE_URL}/forecast",
                         params={"lat": lat, "lon": lon, "appid": API_KEY,
                                 "units": "metric", "cnt": 40},
                         timeout=8)
        r.raise_for_status()
        return r.json()

    def location_from_ip(self) -> str:
        r = requests.get(IP_GEO_URL, timeout=5)
        r.raise_for_status()
        return r.json().get("city", "London")

    def daily(self, forecast: dict) -> list:
        days = {}
        for item in forecast["list"]:
            day = datetime.fromtimestamp(item["dt"]).strftime("%Y-%m-%d")
            if day not in days:
                days[day] = {"temps": [],
                             "desc": item["weather"][0]["description"],
                             "dt": item["dt"]}
            days[day]["temps"].append(item["main"]["temp"])
        return [{"dt": v["dt"], "min": min(v["temps"]),
                 "max": max(v["temps"]), "desc": v["desc"]}
                for v in list(days.values())[:6]]

    def hourly(self, forecast: dict) -> list:
        return forecast["list"][:8]



class WeatherApp(tk.Tk):
    """Main application window."""

    def __init__(self):
        super().__init__()
        self.title("🌤️ Weather App")
        self.geometry("860x700")
        self.resizable(True, True)
        self.minsize(720, 580)
        self.configure(bg="#1a1a2e")

        self.api      = WeatherAPI()
        self.unit     = tk.StringVar(value="C")
        self.cur      = None   # current weather data
        self.fct      = None   # forecast data

        self._build_ui()
        # Auto-detect location on startup
        threading.Thread(target=self._auto_locate, daemon=True).start()



    def _build_ui(self):
        self._build_topbar()
        self._build_searchbar()
        self._build_statusbar()
        self._build_scrollarea()

    def _build_topbar(self):
        bar = tk.Frame(self, bg="#12122a", pady=10)
        bar.pack(fill="x")

        tk.Label(bar, text="🌤️  Weather App",
                 font=("Segoe UI", 14, "bold"),
                 bg="#12122a", fg="white").pack(side="left", padx=16)

        # °C / °F toggle
        uf = tk.Frame(bar, bg="#12122a")
        uf.pack(side="right", padx=16)
        for label, val in [("°C", "C"), ("°F", "F")]:
            tk.Radiobutton(uf, text=label, variable=self.unit, value=val,
                           bg="#12122a", fg="#aaaacc", selectcolor="#2a2a4a",
                           activebackground="#12122a", activeforeground="white",
                           font=("Segoe UI", 11, "bold"), cursor="hand2",
                           command=self._refresh).pack(side="left", padx=5)

    def _build_searchbar(self):
        sf = tk.Frame(self, bg="#1a1a2e", pady=12)
        sf.pack(fill="x", padx=20)

        self.search_var = tk.StringVar()
        self.entry = tk.Entry(sf, textvariable=self.search_var,
                              font=("Segoe UI", 12), bg="#2a2a4a",
                              fg="#666688", insertbackground="white",
                              relief="flat", bd=0,
                              highlightthickness=2,
                              highlightcolor="#6366f1",
                              highlightbackground="#3a3a5a")
        self.entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(0,8))
        self.entry.insert(0, "Enter city name...")
        self.entry.bind("<FocusIn>",  self._clear_hint)
        self.entry.bind("<FocusOut>", self._restore_hint)
        self.entry.bind("<Return>",   lambda e: self._search())

        tk.Button(sf, text="Search 🔍",
                  font=("Segoe UI", 10, "bold"),
                  bg="#6366f1", fg="white", relief="flat",
                  activebackground="#4f52c9", cursor="hand2",
                  padx=14, pady=9,
                  command=self._search).pack(side="left")

        tk.Button(sf, text="📍 Auto",
                  font=("Segoe UI", 10),
                  bg="#2a2a4a", fg="#aaaacc", relief="flat",
                  activebackground="#3a3a6a", cursor="hand2",
                  padx=10, pady=9,
                  command=lambda: threading.Thread(
                      target=self._auto_locate, daemon=True).start()
                  ).pack(side="left", padx=(8,0))

    def _build_statusbar(self):
        self.status_var = tk.StringVar(value="Detecting your location...")
        self.status_lbl = tk.Label(self, textvariable=self.status_var,
                                   bg="#1a1a2e", fg="#6366f1",
                                   font=("Segoe UI", 9))
        self.status_lbl.pack()

    def _build_scrollarea(self):
        self.canvas = tk.Canvas(self, bg="#1a1a2e", highlightthickness=0)
        sb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=sb.set)
        self.canvas.pack(side="left", fill="both", expand=True, padx=(16,0), pady=8)
        sb.pack(side="right", fill="y")

        self.body = tk.Frame(self.canvas, bg="#1a1a2e")
        self._cwin = self.canvas.create_window((0,0), window=self.body, anchor="nw")
        self.body.bind("<Configure>",
                       lambda e: self.canvas.configure(
                           scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>",
                         lambda e: self.canvas.itemconfig(self._cwin, width=e.width))
        self.canvas.bind_all("<MouseWheel>",
                             lambda e: self.canvas.yview_scroll(
                                 int(-1*(e.delta/120)), "units"))

        self._build_current_card()
        self._build_details_card()
        self._build_hourly_card()
        self._build_forecast_card()

    def _build_current_card(self):
        self.cur_card = tk.Frame(self.body, bg="#16213e")
        self.cur_card.pack(fill="x", pady=(0, 10))

        self.lbl_city    = self._lbl(self.cur_card, "—", 22, "bold", "white",   "#16213e")
        self.lbl_country = self._lbl(self.cur_card, "",  11, "normal","#8888aa","#16213e")
        self.lbl_icon    = self._lbl(self.cur_card, "🌡️",52, "normal","white",  "#16213e",
                                     font_family="Segoe UI Emoji")
        self.lbl_temp    = self._lbl(self.cur_card, "—", 50, "bold", "white",   "#16213e")
        self.lbl_feels   = self._lbl(self.cur_card, "",  11, "normal","#8888aa","#16213e")
        self.lbl_desc    = self._lbl(self.cur_card, "—", 13, "normal","#ccccee","#16213e",
                                     pady=(4, 18))

    def _build_details_card(self):
        wrap = tk.Frame(self.body, bg="#1a1a2e")
        wrap.pack(fill="x", pady=(0,10))
        self._sec_title(wrap, "Details")

        self.det_frame = tk.Frame(wrap, bg="#1a1a2e")
        self.det_frame.pack(fill="x")
        self.det = {}
        specs = [
            ("💧","Humidity","hum"), ("💨","Wind","wind"),
            ("🌡️","Pressure","pres"), ("👁️","Visibility","vis"),
            ("🌅","Sunrise","rise"), ("🌇","Sunset","set"),
        ]
        for i, (ico, name, key) in enumerate(specs):
            c = tk.Frame(self.det_frame, bg="#16213e", padx=12, pady=10)
            c.grid(row=i//3, column=i%3, padx=4, pady=4, sticky="ew")
            self.det_frame.columnconfigure(i%3, weight=1)
            tk.Label(c, text=ico,  font=("Segoe UI Emoji",18), bg="#16213e").pack()
            tk.Label(c, text=name, font=("Segoe UI",8),        bg="#16213e", fg="#6666aa").pack()
            v = tk.Label(c, text="—", font=("Segoe UI",11,"bold"), bg="#16213e", fg="white")
            v.pack()
            self.det[key] = v

    def _build_hourly_card(self):
        wrap = tk.Frame(self.body, bg="#1a1a2e")
        wrap.pack(fill="x", pady=(0,10))
        self._sec_title(wrap, "Hourly Forecast  (Next 24 h)")
        self.hourly_frame = tk.Frame(wrap, bg="#1a1a2e")
        self.hourly_frame.pack(fill="x")

    def _build_forecast_card(self):
        wrap = tk.Frame(self.body, bg="#1a1a2e")
        wrap.pack(fill="x", pady=(0,24))
        self._sec_title(wrap, "5-Day Forecast")
        self.fct_frame = tk.Frame(wrap, bg="#1a1a2e")
        self.fct_frame.pack(fill="x")

    # ── DATA LOADING ───────────────────────────────────────────

    def _auto_locate(self):
        try:
            city = self.api.location_from_ip()
        except Exception:
            city = "London"
        self.after(0, lambda: self._load(city))

    def _search(self):
        city = self.search_var.get().strip()
        if not city or city == "Enter city name...":
            messagebox.showwarning("Input needed", "Please enter a city name.")
            return
        self._load(city)

    def _load(self, city: str):
        self._status(f"⏳ Loading {city}…", "#6366f1")
        threading.Thread(target=self._fetch, args=(city,), daemon=True).start()

    def _fetch(self, city: str):
        try:
            cur = self.api.current(city)
            fct = self.api.forecast(cur["coord"]["lat"], cur["coord"]["lon"])
            self.cur = cur
            self.fct = fct
            self.after(0, self._refresh)
        except requests.HTTPError as e:
            code = e.response.status_code
            if code == 401:
                self.after(0, lambda: self._status(
                    "❌ Invalid API key — paste your key into weather_app.py", "#f87171"))
            elif code == 404:
                self.after(0, lambda: self._status(
                    f"❌ City '{city}' not found. Try a different name.", "#f87171"))
            else:
                self.after(0, lambda: self._status(f"❌ HTTP {code}", "#f87171"))
        except requests.ConnectionError:
            self.after(0, lambda: self._status("❌ No internet connection.", "#f87171"))
        except Exception as e:
            self.after(0, lambda: self._status(f"❌ {e}", "#f87171"))



    def _refresh(self):
        if not self.cur:
            return
        d    = self.cur
        unit = self.unit.get()
        bg   = get_bg(d["weather"][0]["main"])


        for w in [self.cur_card, self.lbl_city, self.lbl_country,
                  self.lbl_icon, self.lbl_temp, self.lbl_feels, self.lbl_desc]:
            w.configure(bg=bg)

        self.lbl_city.configure(text=d["name"])
        self.lbl_country.configure(text=d["sys"]["country"])
        self.lbl_icon.configure(text=get_icon(d["weather"][0]["description"]))
        self.lbl_temp.configure(text=fmt_temp(d["main"]["temp"], unit))
        self.lbl_feels.configure(
            text=f"Feels like {fmt_temp(d['main']['feels_like'], unit)}")
        self.lbl_desc.configure(
            text=d["weather"][0]["description"].capitalize())

        tz = d.get("timezone", 0)
        self.det["hum"].configure(  text=f"{d['main']['humidity']}%")
        self.det["wind"].configure( text=f"{d['wind']['speed']} m/s "
                                        f"{wind_dir(d['wind'].get('deg',0))}")
        self.det["pres"].configure( text=f"{d['main']['pressure']} hPa")
        vis = d.get("visibility", 0)
        self.det["vis"].configure(  text=f"{vis/1000:.1f} km" if vis else "N/A")
        self.det["rise"].configure( text=fmt_time(d["sys"]["sunrise"], tz))
        self.det["set"].configure(  text=fmt_time(d["sys"]["sunset"],  tz))


        self._fill_hourly(tz, unit)
        # Forecast
        self._fill_forecast(unit)

        self._status(
            f"✅ Updated {datetime.now().strftime('%H:%M:%S')} — {d['name']}",
            "#34d399")

    def _fill_hourly(self, tz: int, unit: str):
        for w in self.hourly_frame.winfo_children(): w.destroy()
        if not self.fct: return
        for i, item in enumerate(self.api.hourly(self.fct)):
            c = tk.Frame(self.hourly_frame, bg="#16213e", padx=8, pady=8)
            c.grid(row=0, column=i, padx=3, sticky="ew")
            self.hourly_frame.columnconfigure(i, weight=1)
            tk.Label(c, text=fmt_time(item["dt"], tz),
                     font=("Segoe UI",8), bg="#16213e", fg="#8888aa").pack()
            tk.Label(c, text=get_icon(item["weather"][0]["description"]),
                     font=("Segoe UI Emoji",16), bg="#16213e").pack()
            tk.Label(c, text=fmt_temp(item["main"]["temp"], unit),
                     font=("Segoe UI",10,"bold"), bg="#16213e", fg="white").pack()

    def _fill_forecast(self, unit: str):
        for w in self.fct_frame.winfo_children(): w.destroy()
        if not self.fct: return
        for i, day in enumerate(self.api.daily(self.fct)):
            c = tk.Frame(self.fct_frame, bg="#16213e", padx=10, pady=10)
            c.grid(row=0, column=i, padx=3, sticky="ew")
            self.fct_frame.columnconfigure(i, weight=1)
            tk.Label(c, text=fmt_day(day["dt"]),
                     font=("Segoe UI",9,"bold"), bg="#16213e", fg="#aaaacc").pack()
            tk.Label(c, text=get_icon(day["desc"]),
                     font=("Segoe UI Emoji",22), bg="#16213e").pack(pady=4)
            tk.Label(c, text=fmt_temp(day["max"], unit),
                     font=("Segoe UI",11,"bold"), bg="#16213e", fg="white").pack()
            tk.Label(c, text=fmt_temp(day["min"], unit),
                     font=("Segoe UI",9), bg="#16213e", fg="#5566aa").pack()



    def _lbl(self, parent, text, size, weight, fg, bg,
             font_family="Segoe UI", pady=(0,0)):
        l = tk.Label(parent, text=text,
                     font=(font_family, size, weight),
                     bg=bg, fg=fg)
        l.pack(pady=pady)
        return l

    def _sec_title(self, parent, text):
        tk.Label(parent, text=text, font=("Segoe UI",11,"bold"),
                 bg="#1a1a2e", fg="#6366f1").pack(anchor="w", padx=4, pady=(0,6))

    def _status(self, msg: str, color: str = "#7a8dd6"):
        self.status_var.set(msg)
        self.status_lbl.configure(fg=color)

    def _clear_hint(self, e):
        if self.search_var.get() == "Enter city name...":
            self.entry.delete(0, "end")
            self.entry.configure(fg="white")

    def _restore_hint(self, e):
        if not self.search_var.get():
            self.entry.insert(0, "Enter city name...")
            self.entry.configure(fg="#adadde")



if __name__ == "__main__":
    if API_KEY == "YOUR_API_KEY_HERE":
        root = tk.Tk(); root.withdraw()
        messagebox.showwarning(
            "API Key Missing",
            "Open weather_app.py and replace\n"
            "  API_KEY = '9715bdff3c4032bab6c3dab6310429fe'\n"
            "with your real OpenWeatherMap key.\n\n"
            "Get one free at: https://openweathermap.org/api"
        )
        root.destroy()
    else:
        WeatherApp().mainloop()