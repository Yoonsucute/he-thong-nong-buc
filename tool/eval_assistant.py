"""Đo trợ lý dùng Gemini THẬT (gói miễn phí) trên câu mẫu nghiệp vụ và bộ câu kiểm tra.

Cần GEMINI_API_KEY trong backend/.env. Không chạy trong bộ test thường, không ghi gì vào MySQL.

Chạy (trong thư mục he_thong_nong_buc):
    python tool/eval_assistant.py                                   # mặc định gemini-3.5-flash-lite
    python tool/eval_assistant.py --model gemini-3.8-flash
    python tool/eval_assistant.py --set examples --limit 20         # thử nhanh 20 câu
    python tool/eval_assistant.py --baseline                        # chỉ bộ luật, không gọi Gemini

Mỗi câu chạy đúng đường app đi (interpret: bộ luật chặn trước, Gemini đề xuất, _enforce quyết định),
so thao tác và các trường quan trọng với kết quả đúng. Tự nghỉ giữa các câu cho khỏi vượt giới hạn
mỗi phút của gói miễn phí; gặp 429 thì chờ rồi thử lại.
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import json
from pathlib import Path
import sys
import time
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from backend.env_file import load_env_file  # noqa: E402

load_env_file()

import os  # noqa: E402

from backend import voice_assistant as va  # noqa: E402
from backend.assistant_examples import EXAMPLE_TIME, EXAMPLES  # noqa: E402
from backend import test_voice_corpus as corpus  # noqa: E402

COMPARED = ("origin", "destination", "place", "tab", "awaiting", "depart_minutes")


def cases(which):
    """(nhóm, câu nói, ngữ cảnh, giờ hiện tại, kết quả đúng)."""
    out = []
    if which in ("examples", "all"):
        now = datetime(*EXAMPLE_TIME, tzinfo=va.VIETNAM_TZ)
        for group, text, context, want in EXAMPLES:
            expect = {k: v for k, v in want.items() if k != "reply"}
            out.append((f"mẫu · {group}", text, context, now, expect))
    if which in ("corpus", "all"):
        # Câu KHÔNG nằm trong lời dặn: đo khả năng hiểu câu mới, không phải học thuộc ví dụ.
        for text, destination, minutes in corpus.DEPARTURES:
            out.append(("kiểm tra · giờ khởi hành", text, None, corpus.NOON,
                        {"action": "rain_route", "destination": destination, "depart_minutes": minutes}))
        for text, destination in corpus.TOO_LATE:
            out.append(("kiểm tra · quá 5 giờ", text, None, corpus.NOON,
                        {"action": "answer", "awaiting": "departure", "destination": destination}))
        for text, action, fields in corpus.CASES:
            expect = {"action": action}
            expect.update({k: v for k, v in fields.items() if k in COMPARED})
            reply_has = fields.get("reply")
            if reply_has:
                expect["_reply_has"] = reply_has
            out.append(("kiểm tra · câu tự do", text, None, corpus.NOON, expect))
    return out


def same(a, b):
    if isinstance(a, str) or isinstance(b, str):
        return " ".join(str(a or "").lower().split()) == " ".join(str(b or "").lower().split())
    return a == b


def check(result, expect):
    wrong = []
    for key, value in expect.items():
        if key == "_reply_has":
            if value.lower() not in result.get("reply", "").lower():
                wrong.append(f"reply thiếu '{value}'")
        elif not same(result.get(key), value):
            wrong.append(f"{key}={result.get(key)!r} (đúng: {value!r})")
    return wrong


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default=os.getenv("GEMINI_MODEL") or va.DEFAULT_GEMINI_MODEL)
    parser.add_argument("--set", choices=("examples", "corpus", "all"), default="all")
    parser.add_argument("--limit", type=int, default=0, help="chỉ chạy N câu đầu (0 = tất cả)")
    parser.add_argument("--sleep", type=float, default=4.5, help="giây nghỉ giữa hai câu gọi Gemini")
    parser.add_argument("--baseline", action="store_true", help="chỉ bộ luật, không gọi Gemini")
    parser.add_argument("--output", help="ghi kết quả chi tiết ra tệp JSON")
    args = parser.parse_args()

    if args.baseline:
        os.environ["ASSISTANT_PROVIDER"] = "rules"
    else:
        if not os.getenv("GEMINI_API_KEY", "").strip():
            sys.exit("Chưa có GEMINI_API_KEY trong backend/.env. Lấy khóa miễn phí ở https://aistudio.google.com "
                     "(Get API key), điền vào .env rồi chạy lại.")
        os.environ["ASSISTANT_PROVIDER"] = "gemini"
        os.environ["GEMINI_MODEL"] = args.model
    os.environ.pop("ASSISTANT_AI", None)

    stats = Counter()
    real_post = va._gemini_post

    def patient_post(url, body, key, timeout):
        for attempt in range(4):
            stats["calls"] += 1
            try:
                return real_post(url, body, key, timeout)
            except HTTPError as error:
                if error.code != 429 or attempt == 3:
                    stats[f"http_{error.code}"] += 1
                    raise
                stats["http_429_retried"] += 1
                wait = 30 * (attempt + 1)
                print(f"   … 429 (hết hạn mức mỗi phút), chờ {wait} giây rồi thử lại")
                time.sleep(wait)

    va._gemini_post = patient_post
    todo = cases(args.set)
    if args.limit:
        todo = todo[:args.limit]
    label = "chỉ bộ luật" if args.baseline else f"Gemini {args.model}"
    print(f"Đánh giá trợ lý ({label}) trên {len(todo)} câu …\n")

    by_group = defaultdict(lambda: [0, 0])
    sources = Counter()
    failures, details = [], []
    for index, (group, text, context, now, expect) in enumerate(todo, 1):
        calls_before = stats["calls"]
        result = va.interpret(text, context, now=now)
        wrong = check(result, expect)
        by_group[group][0] += not wrong
        by_group[group][1] += 1
        sources[result.get("source", "?")] += 1
        details.append({"group": group, "text": text, "ok": not wrong, "source": result.get("source"),
                        "result": result, "expect": expect, "wrong": wrong})
        if wrong:
            failures.append((group, text, result.get("source"), wrong, result.get("reply", "")))
        mark = "✓" if not wrong else "✗"
        print(f"{index:3}. {mark} [{result.get('source')}] {text}")
        if stats["calls"] > calls_before and index < len(todo):
            time.sleep(args.sleep)

    total_ok = sum(v[0] for v in by_group.values())
    print("\n=== Kết quả theo nhóm ===")
    for group, (ok, n) in sorted(by_group.items()):
        print(f"{ok:3}/{n:<3} {100 * ok / n:5.1f} %  {group}")
    print(f"\nTổng: {total_ok}/{len(todo)} = {100 * total_ok / max(1, len(todo)):.1f} % đúng")
    print(f"Câu trả lời từ: {dict(sources)}  (rules = bộ luật trả lời, hoặc đề xuất của Gemini bị _enforce bỏ, "
          "hoặc Gemini lỗi)")
    if not args.baseline:
        print(f"Số lần gọi Gemini: {stats['calls']}; 429 đã chờ thử lại: {stats['http_429_retried']}; "
              f"lỗi khác: { {k: v for k, v in stats.items() if k.startswith('http_') and k != 'http_429_retried'} }")
    if failures:
        print("\n=== Câu sai ===")
        for group, text, source, wrong, reply in failures:
            print(f"- [{group}] [{source}] {text}\n    {'; '.join(wrong)}\n    trả lời: {reply}")
    if args.output:
        Path(args.output).write_text(json.dumps({"model": None if args.baseline else args.model, "cases": details},
                                                ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\nĐã ghi chi tiết: {args.output}")


if __name__ == "__main__":
    main()
