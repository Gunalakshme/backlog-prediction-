import json
import os
from locust import HttpUser, between, task

_DISCOVERED = json.loads(os.environ.get("LOAD_ASSETS_JSON", "{}"))
_JS_ASSET = _DISCOVERED.get("js", "/index.html")
_CSS_ASSET = _DISCOVERED.get("css", "/index.html")

CORE_ROUTES = [
    ("GET", "/", {}, "core_root"),
    ("GET", "/index.html", {}, "core_index_html"),
    ("GET", "/favicon.svg", {}, "core_favicon"),
    ("HEAD", "/", {}, "core_head_root"),
    ("HEAD", "/index.html", {}, "core_head_index"),
    ("GET", _JS_ASSET, {}, "asset_main_js"),
    ("GET", _CSS_ASSET, {}, "asset_main_css"),
    ("HEAD", _JS_ASSET, {}, "asset_head_js"),
    ("HEAD", _CSS_ASSET, {}, "asset_head_css"),
    ("GET", "/", {"Accept-Encoding": "gzip, deflate"}, "core_root_gzip"),
    ("GET", _JS_ASSET, {"Accept-Encoding": "gzip, deflate"}, "asset_js_gzip"),
    ("GET", _CSS_ASSET, {"Accept-Encoding": "gzip, deflate"}, "asset_css_gzip"),
    ("GET", "/", {"Cache-Control": "no-cache"}, "core_root_nocache"),
    ("GET", "/", {"Accept": "text/html"}, "core_root_html_accept"),
]

SPA_ROUTES = [
    "/login",
    "/register",
    "/dashboard",
    "/predictor",
    "/planner",
    "/exam-planner",
    "/staff",
    "/staff/tracking",
    "/staff/curriculum",
    "/admin",
    "/admin/users",
    "/admin/subjects",
    "/admin/seed",
    "/student/alice",
    "/student/bob",
    "/student/charlie",
    "/student/david",
    "/student/gunalakshme",
    "/dept/cse",
    "/dept/ece",
    "/dept/me",
    "/dept/it",
    "/dept/eee",
    "/dept/civil",
    "/analytics",
    "/risk-summary",
    "/study-tracker",
    "/countdown",
    "/syllabus",
    "/profile",
]

QUERY_ROUTES = [
    "/?role=student",
    "/?role=staff",
    "/?role=admin",
    "/?tab=predictor",
    "/?tab=planner",
    "/?staffTab=tracking",
    "/?staffTab=curriculum",
    "/?dept=CSE",
    "/?dept=ECE",
    "/?dept=ME",
    "/?dept=IT",
    "/?dept=EEE",
    "/?dept=Civil",
    "/?riskBand=Safe",
    "/?riskBand=Watch",
    "/?riskBand=AtRisk",
    "/?riskBand=HighRisk",
    "/?viewport=mobile",
    "/?viewport=tablet",
    "/?viewport=desktop",
]

SCENARIO_ENDPOINTS = []
for method, path, headers, label in CORE_ROUTES:
    SCENARIO_ENDPOINTS.append((method, path, headers, label))
for route in SPA_ROUTES:
    SCENARIO_ENDPOINTS.append(("GET", route, {}, f"spa_{route.strip('/').replace('/', '_')}"))
for qroute in QUERY_ROUTES:
    slug = qroute.replace("/?", "query_").replace("=", "_")
    SCENARIO_ENDPOINTS.append(("GET", qroute, {}, slug))

# Total: 14 + 30 + 20 = 64 distinct scenarios per user-count tier (64 * 5 = 320 cases)
assert len(SCENARIO_ENDPOINTS) == 64


class WebsiteLoadUser(HttpUser):
    wait_time = between(0.01, 0.04)

    def on_start(self):
        self._cursor = 0

    @task(4)
    def hit_endpoint_round_robin(self):
        # Cycle deterministically so every endpoint receives traffic in every tier
        for _ in range(4):
            method, path, headers, label = SCENARIO_ENDPOINTS[self._cursor % len(SCENARIO_ENDPOINTS)]
            self._cursor += 1
            if method == "HEAD":
                self.client.head(path, headers=headers, name=label)
            else:
                self.client.get(path, headers=headers, name=label)
