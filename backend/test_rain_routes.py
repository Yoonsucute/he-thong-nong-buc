"""Deterministic routing/weather boundary tests; no external API calls."""
from datetime import datetime, timedelta, timezone
import json
from unittest import TestCase
from unittest.mock import MagicMock, patch

from . import app as api
from . import rain_routes as rr


def encode(points):
    output, last = [], [0, 0]
    for point in points:
        for axis, value in enumerate(point):
            value = round(value * 1e6)
            delta = value - last[axis]
            last[axis] = value
            delta = ~(delta << 1) if delta < 0 else delta << 1
            while delta >= 32:
                output.append(chr((32 | (delta & 31)) + 63))
                delta >>= 5
            output.append(chr(delta + 63))
    return "".join(output)


def trip(points, length=5, seconds=(300, 300)):
    return {"status": 0, "summary": {"length": length, "time": sum(seconds)},
            "legs": [{"shape": encode(points), "maneuvers": [
                {"begin_shape_index": i, "end_shape_index": i + 1, "time": duration}
                for i, duration in enumerate(seconds)]}]}


class RainRoutesTests(TestCase):
    def setUp(self):
        config = patch.dict(api.app.config, TESTING=True)
        config.start()
        self.addCleanup(config.stop)
        providers = patch.dict(api.app.extensions, route_heat=(lambda: [], lambda station: []))
        providers.start()
        self.addCleanup(providers.stop)
        self.client = api.app.test_client()
        self.departure = datetime(2026, 11, 16, 3, 30, tzinfo=timezone.utc)
        self.short = trip([[10, 106], [10.002, 106], [10.004, 106]], 5, (300, 300))
        self.dry = trip([[10, 106], [10.05, 106], [10.004, 106]], 8, (720, 180))

    def test_polyline6_roundtrip_negative_and_invalid_shapes(self):
        points = [[10.123456, 106.654321], [-10.25, -106.5], [0, 0]]
        self.assertEqual(rr.decode_shape(encode(points)), points)
        for encoded in ("", "~", "\n", "???"):
            with self.assertRaises((ValueError, rr.RouteError)):
                rr.decode_shape(encoded)

    def test_maneuver_timing_and_segment_coverage(self):
        route = rr.unpack_trip(trip([[10, 106], [10.01, 106], [10.02, 106]], seconds=(30, 870)))
        self.assertAlmostEqual(route["elapsed"][1], 30)
        self.assertAlmostEqual(route["elapsed"][-1], 900)
        segments = rr.samples_for_route(route, self.departure)
        self.assertEqual(segments[0]["start_index"], 0)
        self.assertEqual(segments[-1]["end_index"], len(route["geometry"]) - 1)
        self.assertAlmostEqual(sum(s["duration_seconds"] for s in segments), 900)
        self.assertTrue(all(a["end_index"] == b["start_index"] for a, b in zip(segments, segments[1:])))
        self.assertTrue(all(self.departure < datetime.fromisoformat(s["passed_at"]) < self.departure + timedelta(seconds=900) for s in segments))

    def test_sampling_is_bounded_even_for_long_routes(self):
        route = {"geometry": [[10 + i / 1000, 106] for i in range(1001)], "elapsed": [i * 50 for i in range(1001)],
                 "distance_km": 500, "duration_seconds": 50000}
        self.assertLessEqual(len(rr.samples_for_route(route, self.departure)), 24)

    def fake_services(self, incomplete=False):
        trips = iter([self.short, self.dry, self.short])
        def response(url, *, params=None, payload=None, provider, ttl=300):
            if provider == "valhalla":
                return {"trip": next(trips)}
            if params.get("timezone") == "auto":
                return {"timezone": "Asia/Ho_Chi_Minh"}
            latitudes = [float(value) for value in params["latitude"].split(",")]
            hour = self.departure.replace(minute=0).timestamp()
            return [{"hourly": {"time": [hour + i * 3600 for i in range(4)],
                                "precipitation_probability": [None if incomplete else (90 if lat < 10.01 else 0)] * 4,
                                "precipitation": [0] * 4, "temperature_2m": [27] * 4,
                                "relative_humidity_2m": [55] * 4}} for lat in latitudes]
        return response

    def test_heat_recommendation_can_differ_from_shortest_and_deduplicates(self):
        # Tuyến ngắn đi qua vùng nóng (41°C), tuyến tránh đi vòng qua vùng mát (28°C) đều có trạm ESP32 phủ kín
        cool_trip = trip([[10, 106], [10.002, 106.03], [10.004, 106]], 7, (420, 420))
        hot = self.station("HOT", 10.002, heat=41, seconds_old=0)
        cool_stations = []
        for lon in (106.01, 106.02, 106.03):
            st = self.station(f"C_{lon}", 10.002, heat=28, seconds_old=0)
            st["longitude"] = lon
            st["latest"]["longitude"] = lon
            cool_stations.append(st)
        trips = iter([self.short, cool_trip, self.short])
        def service(url, *, params=None, payload=None, provider, ttl=300):
            return {"trip": next(trips)}
        with api.app.app_context(), \
                patch.dict(api.app.extensions, route_heat=(lambda: [hot, *cool_stations], lambda s: [])), \
                patch.object(rr, "utc_now", return_value=self.departure), \
                patch.object(rr, "http_json", side_effect=service) as upstream:
            result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        self.assertEqual(len(result["routes"]), 2)
        self.assertEqual(result["shortest_route_id"], "route-1")
        self.assertEqual(result["recommended_route_id"], "route-2")
        self.assertEqual(result["lowest_risk_route_id"], "route-2")
        requests = [call.kwargs["payload"] for call in upstream.call_args_list if call.kwargs["provider"] == "valhalla"]
        self.assertEqual(len(requests), 3)
        for payload in requests:
            self.assertEqual(payload["costing"], "motor_scooter")
            self.assertEqual(payload["date_time"], {"type": 1, "value": "2026-11-16T10:30"})
            self.assertNotIn("alternates", payload)
            self.assertEqual(payload["costing_options"]["motor_scooter"]["top_speed"], 60)

    def test_route_without_station_data_is_never_ranked(self):
        with api.app.app_context(), patch.object(rr, "http_json", side_effect=self.fake_services(incomplete=True)):
            result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        self.assertIsNone(result["recommended_route_id"])
        self.assertIsNone(result["lowest_risk_route_id"])
        self.assertEqual(result["shortest_route_id"], "route-1")
        self.assertTrue(result["warnings"])
        for route in result["routes"]:
            self.assertIsNone(route["combined_exposure_minutes"])
            self.assertEqual(route["heat_coverage_percent"], 0)
            self.assertTrue(all(s["risk"] == "unknown" for s in route["segments"]))

    def test_station_outage_preserves_route_but_does_not_recommend(self):
        route = rr.unpack_trip(self.short)
        with api.app.app_context(), patch.object(rr, "http_json", side_effect=rr.RouteError("down", 503)):
            warning = rr.assess_routes([route], self.departure)
        self.assertTrue(warning)
        self.assertFalse(route["heat_complete"])
        self.assertIsNone(route["combined_exposure_minutes"])
        self.assertTrue(route["geometry"])

    def test_motorcycle_uses_vietnam_timezone(self):
        def service(url, *, params=None, payload=None, provider, ttl=300):
            self.assertEqual(payload["date_time"]["value"], "2026-11-16T10:30")
            self.assertEqual(payload["costing"], "motor_scooter")
            return {"trip": self.short}
        with api.app.app_context(), patch.object(rr, "http_json", side_effect=service):
            def assess(routes, departure):
                for route in routes:
                    route.update(heat_complete=True, combined_exposure_minutes=0)
            with patch.object(rr, "assess_routes", side_effect=assess):
                result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        self.assertEqual(len(result["routes"]), 1)
        self.assertEqual(result["shortest_route_id"], result["recommended_route_id"])

    def test_long_trip_retries_without_departure_time(self):
        """Lần 08/12: Thủ Dầu Một → Vũng Tàu (~100 km), Valhalla báo 442 khi có date_time."""
        sent = []
        def service(url, *, params=None, payload=None, provider, ttl=300):
            if params and params.get("timezone") == "auto":
                return {"timezone": "Asia/Ho_Chi_Minh"}
            if provider == "valhalla":
                sent.append("date_time" in payload)
                if "date_time" in payload:
                    raise rr.RouteError("no path", 422, "route_not_found")
                return {"trip": self.short}
            return [{"hourly": {}} for _ in params["latitude"].split(",")]
        with api.app.app_context(), patch.object(rr, "http_json", side_effect=service):
            result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        self.assertEqual(len(result["routes"]), 1)
        # Thử có giờ một lần, sau đó mọi tùy chọn đều gửi không kèm giờ.
        self.assertEqual(sent, [True, False, False, False])
        self.assertNotIn("Một tùy chọn tìm đường không trả được tuyến phù hợp.", result["warnings"])

    def test_public_read_endpoint_and_input_limits_before_upstream(self):
        params = {"start": "10,106", "end": "10.1,106.1", "vehicle": "motorcycle"}
        with patch.object(rr, "find_routes", return_value={"routes": []}) as finder:
            self.assertEqual(self.client.get("/api/rain-route", query_string=params).status_code, 200)
            finder.assert_called_once()
        invalid = [{"start": "nan,106"}, {"end": "91,106"}, {"end": "10,106"}, {"end": "0,0"},
                   {"vehicle": "car"}, {"vehicle": "truck"}, {"departure": "not-a-date"}, {"departure": "2000-01-01T10:00+07:00"},
                   {"departure": (rr.utc_now() + timedelta(days=7)).isoformat()},
                   {"departure": (rr.utc_now() + timedelta(hours=5, minutes=5)).isoformat()}]
        with patch.object(rr, "http_json") as upstream:
            for changes in invalid:
                self.assertEqual(self.client.get("/api/rain-route", query_string=params | changes).status_code, 400, changes)
            upstream.assert_not_called()

    def test_departure_is_limited_to_the_5_hour_lstm_forecast(self):
        now = datetime(2026, 12, 7, 6, 0, tzinfo=timezone.utc)
        self.assertEqual(rr.departure_time("now", now), now)
        for hours in (0.5, 2, 4.99, 5):
            at = now + timedelta(hours=hours)
            self.assertEqual(rr.departure_time(at.isoformat(), now), at)
        for late in (timedelta(hours=5, minutes=2), timedelta(hours=8), timedelta(days=1)):
            with self.assertRaisesRegex(rr.RouteError, "5 giờ"):
                rr.departure_time((now + late).isoformat(), now)
        with self.assertRaises(rr.RouteError):
            rr.departure_time((now - timedelta(minutes=5)).isoformat(), now)

    def test_geocoding_returns_choices_and_coordinates_without_login(self):
        with patch.object(rr, "http_json", return_value=[{"display_name": "Test address", "lat": "10", "lon": "106"}]) as upstream:
            response = self.client.get("/api/rain-route/geocode", query_string={"q": "Test address"})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json["results"][0]["point"], [10, 106])
            self.assertEqual(upstream.call_args.kwargs["provider"], "geocoder")
        with patch.object(rr, "http_json") as upstream:
            self.assertEqual(self.client.get("/api/rain-route/geocode?q=10,106").status_code, 200)
            self.assertEqual(self.client.get("/api/rain-route/geocode?q=x").status_code, 400)
            upstream.assert_not_called()

    def test_geocoding_prefers_vietnam_then_the_nearest_match(self):
        far = {"display_name": "81 Landmark Drive, Virginia", "lat": "37.3", "lon": "-79.2"}
        hcm = {"display_name": "Landmark 81, Bình Thạnh", "lat": "10.795", "lon": "106.722"}
        hanoi = {"display_name": "Landmark 81, Hà Nội", "lat": "21.03", "lon": "105.85"}
        with patch.object(rr, "http_json", return_value=[hanoi, hcm]) as upstream:
            response = self.client.get("/api/rain-route/geocode", query_string={"q": "Landmark 81", "near": "10.97,106.68"})
            self.assertEqual(upstream.call_args.kwargs["params"]["countrycodes"], "vn")
            self.assertEqual(response.json["results"][0]["label"], "Landmark 81, Bình Thạnh")
        # Không có ở Việt Nam: tìm khắp thế giới.
        with patch.object(rr, "http_json", side_effect=[[], {"features": []}, [far]]) as upstream:
            response = self.client.get("/api/rain-route/geocode", query_string={"q": "Landmark 81", "near": "bad"})
            self.assertEqual(response.json["results"][0]["point"], [37.3, -79.2])
            self.assertNotIn("countrycodes", upstream.call_args.kwargs["params"])

    def test_geocoding_prefers_the_well_known_place_over_a_nearer_namesake(self):
        """Lần 08/12: "Đồng Xoài" ra một làng cùng tên ở La Ngà vì gần hơn thành phố."""
        village = {"display_name": "Đồng Xoài, Xã La Ngà, Đồng Nai", "lat": "11.09", "lon": "107.198", "importance": 0.147}
        ward = {"display_name": "Phường Đồng Xoài, Đồng Xoài, Đồng Nai", "lat": "11.527", "lon": "106.863", "importance": 0.3}
        with patch.object(rr, "http_json", return_value=[village, ward]):
            response = self.client.get("/api/rain-route/geocode", query_string={"q": "Đồng Xoài", "near": "10.97,106.68"})
        results = response.json["results"]
        self.assertEqual(results[0]["label"], "Phường Đồng Xoài, Đồng Xoài, Đồng Nai")
        self.assertEqual(set(results[0]), {"label", "point"})  # không lộ trường nội bộ
        # Độ nổi tiếng gần bằng nhau: vẫn chọn chỗ gần điểm đi hơn.
        near_stop = dict(village, importance=0.31)
        with patch.object(rr, "http_json", return_value=[ward, near_stop]):
            response = self.client.get("/api/rain-route/geocode", query_string={"q": "Đồng Xoài", "near": "10.97,106.68"})
        self.assertEqual(response.json["results"][0]["label"], "Đồng Xoài, Xã La Ngà, Đồng Nai")

    def test_geocoding_asks_photon_when_nominatim_misses_words(self):
        petro = {"display_name": "PetroVietnam Landmark, Thành phố Hồ Chí Minh", "lat": "10.797", "lon": "106.750"}
        photon = {"features": [
            {"properties": {"name": "Tòa nhà Landmark 81", "street": "Trần Trọng Kim", "city": "Thành phố Hồ Chí Minh",
                            "countrycode": "VN"}, "geometry": {"coordinates": [106.7226, 10.7958]}},
            {"properties": {"name": "Landmark", "street": "High Street", "countrycode": "GB"},
             "geometry": {"coordinates": [-1.73, 51.42]}},
        ]}
        with patch.object(rr, "http_json", side_effect=[[petro], photon]) as upstream:
            response = self.client.get("/api/rain-route/geocode", query_string={"q": "Landmark 81", "near": "10.97,106.68"})
        results = response.json["results"]
        self.assertTrue(results[0]["label"].startswith("Tòa nhà Landmark 81"))
        self.assertEqual(results[0]["point"], [10.7958, 106.7226])
        self.assertEqual(len(results), 2)  # bỏ kết quả ở Anh
        self.assertEqual(upstream.call_args.kwargs["provider"], "photon")
        # Nominatim khớp đủ chữ: không hỏi Photon.
        with patch.object(rr, "http_json", return_value=[{"display_name": "Chợ Bến Thành, Quận 1", "lat": "10.772", "lon": "106.698"}]) as upstream:
            self.client.get("/api/rain-route/geocode", query_string={"q": "cho ben thanh"})
            self.assertEqual(upstream.call_count, 1)

    def test_provider_timeout_is_a_controlled_error_and_cache_is_reused(self):
        with api.app.app_context(), patch.object(rr, "urlopen", side_effect=TimeoutError):
            with self.assertRaises(rr.RouteError) as error:
                rr.http_json("https://example.invalid/test-timeout", provider="weather")
            self.assertEqual(error.exception.status, 503)
        with api.app.app_context(), patch.object(rr, "urlopen") as upstream:
            upstream.return_value.__enter__.return_value.read.return_value = json.dumps({"ok": True}).encode()
            first = rr.http_json("https://example.invalid/cache-test", provider="weather")
            first["ok"] = False
            second = rr.http_json("https://example.invalid/cache-test", provider="weather")
            self.assertEqual(second, {"ok": True})
            upstream.assert_called_once()

    def test_weather_calls_do_not_queue_behind_each_other(self):
        """Lần 08/12: Flask chạy lâu, tìm đường xếp hàng sau các lời gọi Open-Meteo khác, mất 85 giây."""
        answer = MagicMock()
        answer.__enter__.return_value.read.return_value = json.dumps({"ok": 1}).encode()
        lock = rr._provider_lock("weather")
        lock.acquire()  # một lời gọi Open-Meteo khác đang chạy
        try:
            with api.app.app_context(), patch.object(rr, "urlopen", return_value=answer):
                self.assertEqual(rr.http_json("https://example.invalid/no-queue", provider="weather"), {"ok": 1})
        finally:
            lock.release()

    def test_a_hung_get_is_hedged_with_a_second_request(self):
        """Open-Meteo treo 30 giây ở một kết nối: lần gửi thêm trả ngay, không phải chờ."""
        import threading
        import time as clock
        release = threading.Event()
        answer = MagicMock()
        answer.__enter__.return_value.read.return_value = json.dumps({"fast": 1}).encode()
        calls = []

        def upstream(request, timeout):
            calls.append(timeout)
            if len(calls) == 1:
                release.wait(5)  # kết nối đầu bị treo
                raise TimeoutError()
            return answer
        began = clock.monotonic()
        try:
            with api.app.app_context(), patch.object(rr, "urlopen", side_effect=upstream), \
                    patch.object(rr, "HEDGE_AFTER", 0.1):
                self.assertEqual(rr.http_json("https://example.invalid/hedge", provider="weather"), {"fast": 1})
        finally:
            release.set()
        self.assertLess(clock.monotonic() - began, 2)
        self.assertEqual(len(calls), 2)

    def test_route_deadline_bounds_waiting_and_upstream_timeouts(self):
        answer = MagicMock()
        answer.__enter__.return_value.read.return_value = json.dumps({"ok": 1}).encode()
        with api.app.app_context(), patch.object(rr, "urlopen", return_value=answer) as upstream:
            with rr._budget(4):
                rr.http_json("https://example.invalid/deadline", provider="weather")
            self.assertLessEqual(upstream.call_args.kwargs["timeout"], 4)
        lock = rr._provider_lock("valhalla")
        lock.acquire()  # Valhalla đang bận với yêu cầu khác
        try:
            with api.app.app_context(), rr._budget(0.2), patch.object(rr, "urlopen") as upstream:
                with self.assertRaises(rr.RouteError) as error:
                    rr.http_json("https://example.invalid/busy", payload={"a": 1}, provider="valhalla")
            self.assertEqual(error.exception.status, 503)
            upstream.assert_not_called()
        finally:
            lock.release()
        # Hết giờ thì không gọi thêm dịch vụ nào.
        with api.app.app_context(), rr._budget(0.5), patch.object(rr, "urlopen") as upstream:
            with self.assertRaises(rr.RouteError):
                rr.http_json("https://example.invalid/late", provider="weather")
            upstream.assert_not_called()

    def test_slow_routing_stops_searching_extra_profiles(self):
        calls = []
        def service(url, *, provider, params=None, payload=None, ttl=300):
            calls.append(provider)
            return {"trip": self.short}
        with api.app.app_context(), patch.object(rr, "http_json", side_effect=service), \
                patch.object(rr, "ROUTE_BUDGET_SECONDS", 10):
            result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        self.assertEqual(calls, ["valhalla"])
        self.assertTrue(any("chậm" in warning for warning in result["warnings"]))

    def test_slow_first_connection_is_retried_once(self):
        """Open-Meteo lần đầu quá giờ, lần sau trả ngay: người dùng không thấy lỗi 503."""
        answer = MagicMock()
        answer.__enter__.return_value.read.return_value = json.dumps({"ok": 1}).encode()
        with api.app.app_context(), patch.object(rr, "urlopen", side_effect=[TimeoutError(), answer]) as upstream:
            self.assertEqual(rr.http_json("https://example.invalid/retry-test", provider="conditions"), {"ok": 1})
            self.assertEqual(upstream.call_count, 2)
        # Mạng chập chờn: gửi lại tối đa HTTP_ATTEMPTS lần rồi mới báo lỗi.
        with api.app.app_context(), patch.object(rr, "urlopen", side_effect=TimeoutError) as upstream:
            with self.assertRaises(rr.RouteError):
                rr.http_json("https://example.invalid/always-down", provider="conditions")
            self.assertEqual(upstream.call_count, rr.HTTP_ATTEMPTS)
        # Tra tuyến Valhalla chỉ đọc: mạng chập chờn thì gửi lại được.
        with api.app.app_context(), patch.object(rr, "urlopen", side_effect=[TimeoutError(), answer]) as upstream, \
                patch.object(rr, "_last_request", {}):
            self.assertEqual(rr.http_json("https://example.invalid/valhalla-retry", payload={"a": 1}, provider="valhalla"), {"ok": 1})
            self.assertEqual(upstream.call_count, 2)
        # POST khác không gửi lại.
        with api.app.app_context(), patch.object(rr, "urlopen", side_effect=TimeoutError) as upstream:
            with self.assertRaises(rr.RouteError):
                rr.http_json("https://example.invalid/post-test", payload={"a": 1}, provider="valhalla_x")
            upstream.assert_called_once()

    def long_route(self):
        return {"geometry": [[10, 106], [10.054, 106]], "elapsed": [0, 900],
                "distance_km": 6, "duration_seconds": 900}

    def station(self, key, latitude, heat=39, seconds_old=30, online=True, rain=None):
        stamp = (self.departure - timedelta(seconds=seconds_old)).isoformat()
        return {"device_id": key, "name": "Trạm " + key,
                "latitude": latitude, "longitude": 106, "enabled": True, "is_online": online,
                "location_source": "gps", "location_status": "current", "location_updated_at": stamp, "gps_valid": True,
                "latest": {"created_at": stamp, "temperature": 32, "humidity": 78, "heat_index": heat, "rain_detected": rain,
                           "latitude": latitude, "longitude": 106, "location_source": "gps", "location_updated_at": stamp, "gps_valid": True}}

    def test_sparse_shape_is_split_and_live_station_only_covers_nearby_segment(self):
        live = self.station("LIVE", 10.009)
        stale = self.station("STALE", 10.027, seconds_old=121)
        offline = self.station("OFFLINE", 10.045, online=False)
        route = self.long_route()
        with api.app.app_context(), patch.dict(api.app.extensions, route_heat=(lambda: [live, stale, offline], lambda station: [])), \
                patch.object(rr, "utc_now", return_value=self.departure):
            rr.assess_routes([route], self.departure)
        self.assertEqual(len(route["geometry"]), 4)
        first, middle, last = route["segments"]
        self.assertEqual([s["heat_source"] for s in (first, middle, last)], ["esp32", "unknown", "unknown"])
        self.assertEqual(first["station_id"], "LIVE")
        self.assertEqual((first["temperature"], first["humidity"], first["heat_index"]), (32, 78, 39))
        self.assertEqual(first["risk"], "moderate")  # 32–41: Rất thận trọng
        self.assertEqual(round(route["heat_source_percent"]["esp32"], 1), 33.3)
        self.assertNotIn("max_rain_probability", route)

    def test_scheduled_route_uses_bounded_lstm_and_leaves_uncovered_unknown(self):
        north, south = self.station("N", 10.009), self.station("S", 10.045)
        route = self.long_route()
        hour = self.departure.replace(minute=0)
        forecast = [{"time": (hour + timedelta(hours=i)).isoformat(), "heat_index": 36 + i} for i in range(1, 6)]

        def station_forecast(station):
            return forecast if station["device_id"] == "N" else []

        # Same-hour weather, but far enough beyond the 15-minute measurement window.
        departure = self.departure + timedelta(hours=1)
        with api.app.app_context(), patch.dict(api.app.extensions, route_heat=(lambda: [north, south], station_forecast)), \
                patch.object(rr, "utc_now", return_value=self.departure):
            warning = rr.assess_routes([route], departure)
        first, middle, last = route["segments"]
        self.assertEqual([s["heat_source"] for s in (first, middle, last)], ["lstm", "unknown", "unknown"])
        self.assertEqual(first["station_id"], "N")
        self.assertIsNone(first["temperature"])
        self.assertIn("LSTM", warning)

    def test_score_balances_duration_distance_and_exposure(self):
        routes = [
            {"distance_km": 5, "duration_seconds": 300, "combined_exposure_minutes": 2},
            {"distance_km": 15, "duration_seconds": 1500, "combined_exposure_minutes": 0},
            {"distance_km": 7, "duration_seconds": 480, "combined_exposure_minutes": .7},
        ]
        recommended, shortest, lowest = rr.rank_routes(routes)
        self.assertIs(shortest, routes[0])
        self.assertIs(lowest, routes[1])
        self.assertIs(recommended, routes[2])

    def test_routing_never_calls_open_meteo(self):
        called_providers = []
        def service(url, *, provider, params=None, payload=None, ttl=300):
            called_providers.append(provider)
            return {"trip": self.short}
        with api.app.app_context(), patch.object(rr, "http_json", side_effect=service):
            result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        self.assertEqual(result["shortest_route_id"], "route-1")
        self.assertEqual(set(called_providers), {"valhalla"})
        self.assertEqual(result["attribution"]["weather"], "Trạm đo IoT & LSTM")


    def assess(self, stations, route=None):
        route = route or self.long_route()
        with api.app.app_context(), patch.dict(api.app.extensions, route_heat=(lambda: stations, lambda station: [])), \
                patch.object(rr, "utc_now", return_value=self.departure):
            warning = rr.assess_routes([route], self.departure)
        return route, warning

    def test_simulated_station_heat_is_labelled_simulated_not_esp32(self):
        route, _ = self.assess([self.station("ESP32_11", 10.009)])
        first = route["segments"][0]
        self.assertEqual(first["heat_source"], "simulated")
        self.assertEqual(round(route["heat_source_percent"]["simulated"], 1), 33.3)
        self.assertEqual(route["heat_source_percent"]["esp32"], 0)

    def test_real_station_wins_over_a_nearer_simulated_station(self):
        # T26a: cùng trong 2 km thì dùng trạm thật, dù trạm mô phỏng gần đoạn đường hơn.
        real = self.station("ESP32_01", 10.012, heat=37)
        simulated = self.station("ESP32_11", 10.009, heat=39)
        route, _ = self.assess([simulated, real])
        first = route["segments"][0]
        self.assertEqual(first["heat_source"], "esp32")
        self.assertEqual(first["station_id"], "ESP32_01")
        self.assertEqual(first["heat_index"], 37)
        self.assertEqual(route["heat_source_percent"]["simulated"], 0)

    def lstm_route(self, stations, forecast_ids):
        """Đi sau 30 phút: quá cửa sổ số đo 15 phút, chỉ còn dự báo LSTM."""
        hour = self.departure.replace(minute=0)
        forecast = [{"time": (hour + timedelta(hours=i)).isoformat(), "heat_index": 36 + i} for i in range(1, 6)]
        route = self.long_route()
        with api.app.app_context(), patch.dict(api.app.extensions, route_heat=(
                lambda: stations, lambda st: forecast if st["device_id"] in forecast_ids else [])), \
                patch.object(rr, "utc_now", return_value=self.departure):
            rr.assess_routes([route], self.departure + timedelta(minutes=30))
        return route["segments"][0]

    def test_real_station_forecast_wins_over_a_nearer_simulated_forecast(self):
        first = self.lstm_route([self.station("ESP32_11", 10.009), self.station("ESP32_01", 10.012)],
                                {"ESP32_01", "ESP32_11"})
        self.assertEqual((first["heat_source"], first["station_id"]), ("lstm", "ESP32_01"))

    def test_forecast_of_a_simulated_station_is_labelled_simulated(self):
        # Dự báo chạy trên chuỗi số liệu mô phỏng: không được ghi là LSTM của trạm thật.
        first = self.lstm_route([self.station("ESP32_11", 10.009)], {"ESP32_11"})
        self.assertEqual((first["heat_source"], first["station_id"]), ("simulated", "ESP32_11"))

    def test_simulated_station_is_used_only_without_a_real_one(self):
        route, _ = self.assess([self.station("ESP32_11", 10.009), self.station("ESP32_01", 10.045)])
        first, _, last = route["segments"]
        self.assertEqual((first["heat_source"], first["station_id"]), ("simulated", "ESP32_11"))
        self.assertEqual((last["heat_source"], last["station_id"]), ("esp32", "ESP32_01"))

    def test_real_station_near_route_reports_rain_but_does_not_change_ranking(self):
        dry, _ = self.assess([self.station("ESP32_01", 10.009, rain=False)])
        wet, _ = self.assess([self.station("ESP32_01", 10.009, rain=True)])
        self.assertEqual(dry["rain_notices"], [])
        self.assertEqual(len(wet["rain_notices"]), 1)
        notice = wet["rain_notices"][0]
        self.assertEqual(notice["station_id"], "ESP32_01")
        self.assertEqual(notice["measured_at"], (self.departure - timedelta(seconds=30)).isoformat())
        self.assertIn("Trạm ESP32_01 gần tuyến đang ghi nhận có mưa", notice["text"])
        self.assertIn("10:29", notice["text"])  # giờ đo theo giờ Việt Nam
        self.assertEqual(dry["combined_exposure_minutes"], wet["combined_exposure_minutes"])

    def test_simulated_or_far_station_rain_is_never_reported(self):
        simulated, _ = self.assess([self.station("ESP32_11", 10.009, rain=True)])
        far, _ = self.assess([self.station("ESP32_01", 10.2, rain=True)])
        stale, _ = self.assess([self.station("ESP32_01", 10.009, rain=True, seconds_old=600)])
        self.assertEqual(simulated["rain_notices"], [])
        self.assertEqual(far["rain_notices"], [])
        self.assertEqual(stale["rain_notices"], [])

    def test_ranking_reasons_talk_about_heat_only(self):
        with api.app.app_context(), patch.object(rr, "http_json", return_value={"trip": self.short}):
            result = rr.find_routes([10, 106], [10.004, 106], "motorcycle", self.departure)
        text = " ".join(result["reasons"].values()) + " " + result["method"]
        self.assertNotIn("mưa", text)
        self.assertNotIn("rain", text)
        self.assertIn("nóng bức", result["reasons"]["lowest_risk"])
        route = result["routes"][0]
        self.assertIn("rain_notices", route)
        self.assertNotIn("rain_score", route)

    def test_unranked_routes_explain_why_with_data_share(self):
        route, warning = self.assess([self.station("ESP32_01", 10.009)])
        self.assertIsNone(route["combined_exposure_minutes"])
        self.assertIn("33%", warning)
        self.assertIn("2 km", warning)
        self.assertNotIn("mưa", warning)
