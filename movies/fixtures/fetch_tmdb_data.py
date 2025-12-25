import json
import os
import time
import requests
from dotenv import load_dotenv

# Load .env from the parent directory (back/)
load_dotenv(os.path.join(os.path.dirname(__file__), '../../.env'))

# 1) TMDB API 키: 환경변수로 넣어두기
TMDB_API_KEY = os.getenv("TMDB_API_KEY")
if not TMDB_API_KEY:
    raise SystemExit("TMDB_API_KEY 환경변수가 없습니다.")

# 2) 입력/출력 파일 경로
INPUT_PATH = "movies.json"             # 기존 fixtures
OUTPUT_PATH = "movies_enriched.json"   # 새로 만들 fixtures

BASE_MOVIE_URL = "https://api.themoviedb.org/3/search/movie"
BASE_VIDEO_URL = "https://api.themoviedb.org/3/movie/{tmdb_id}/videos"

with open(INPUT_PATH, "r", encoding="utf-8") as f:
    movies = json.load(f)

session = requests.Session()

for item in movies:
    fields = item.get("fields", {})
    title_ko = fields.get("title_ko")
    title_en = fields.get("title_en")
    year = fields.get("year")

    # 이미 채워진 건 건너뛰기
    if fields.get("tmdb_id"):
        continue

    query = title_en or title_ko
    if not query:
        continue

    params = {
        "api_key": TMDB_API_KEY,
        "query": query,
        "year": year,
        "language": "ko-KR",
        "include_adult": "false",
    }

    try:
        r = session.get(BASE_MOVIE_URL, params=params, timeout=10)
        r.raise_for_status()
    except Exception as e:
        print("[search error]", query, year, e)
        time.sleep(0.3)
        continue

    data = r.json()
    results = data.get("results") or []
    if not results:
        print("[no match]", query, year)
        time.sleep(0.3)
        continue

    movie = results[0]
    tmdb_id = movie.get("id")
    fields["tmdb_id"] = tmdb_id
    fields["backdrop_path"] = movie.get("backdrop_path") or ""

    # 예고편(YouTube) 찾기
    trailer_key = ""
    if tmdb_id:
        try:
            rv = session.get(
                BASE_VIDEO_URL.format(tmdb_id=tmdb_id),
                params={"api_key": TMDB_API_KEY, "language": "ko-KR"},
                timeout=10,
            )
            rv.raise_for_status()
            vdata = rv.json()
            for v in vdata.get("results", []):
                if v.get("site") == "YouTube" and v.get("type") in ("Trailer", "Teaser"):
                    trailer_key = v.get("key") or ""
                    break
        except Exception as e:
            print("[video error]", query, year, e)

    fields["trailer_key"] = trailer_key
    item["fields"] = fields

    print("updated:", query, year, tmdb_id, fields["backdrop_path"], trailer_key)
    time.sleep(0.3)  # 너무 빨리 호출하면 rate limit 걸릴 수 있어서 살짝 딜레이

with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    json.dump(movies, f, ensure_ascii=False, indent=2)

print("saved:", OUTPUT_PATH)
