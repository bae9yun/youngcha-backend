# test_tmdb_one.py
import os
import requests
from dotenv import load_dotenv

# Load .env from the parent directory (back/)
load_dotenv(os.path.join(os.path.dirname(__file__), '../../.env'))

TMDB_API_KEY = os.getenv("TMDB_API_KEY")
if not TMDB_API_KEY:
    raise SystemExit("TMDB_API_KEY 환경변수가 없습니다.")

title_ko = "반지의 제왕 : 왕의 귀환"
title_en = "The Lord of the Rings: The Return of the King"
year = 2003

BASE_MOVIE_URL = "https://api.themoviedb.org/3/search/movie"
BASE_VIDEO_URL = "https://api.themoviedb.org/3/movie/{tmdb_id}/videos"

# 1) 영화 검색 (영문 제목/연도 기준)
params = {
    "api_key": TMDB_API_KEY,
    "query": title_en or title_ko,
    "year": year,
    "language": "ko-KR",
    "include_adult": "false",
}

res = requests.get(BASE_MOVIE_URL, params=params, timeout=10)
res.raise_for_status()
data = res.json()
results = data.get("results") or []

print("=== search results ===")
print("total:", len(results))
if not results:
    raise SystemExit("검색 결과 없음")

movie = results[0]
tmdb_id = movie.get("id")
backdrop_path = movie.get("backdrop_path")

print("tmdb_id:", tmdb_id)
print("title:", movie.get("title"))
print("backdrop_path:", backdrop_path)
print("backdrop_url:",
      f"https://image.tmdb.org/t/p/w1280{backdrop_path}" if backdrop_path else None)

# 2) 비디오(트레일러) 조회
video_res = requests.get(
    BASE_VIDEO_URL.format(tmdb_id=tmdb_id),
    params={"api_key": TMDB_API_KEY, "language": "ko-KR"},
    timeout=10,
)
video_res.raise_for_status()
vdata = video_res.json()
videos = vdata.get("results", [])

print("\n=== videos ===")
for v in videos:
    print(
        "name:", v.get("name"),
        "| site:", v.get("site"),
        "| type:", v.get("type"),
        "| key:", v.get("key"),
    )

# 3) 첫 번째 YouTube 트레일러 하나만 골라보기
trailer_key = ""
for v in videos:
    if v.get("site") == "YouTube" and v.get("type") in ("Trailer", "Teaser"):
        trailer_key = v.get("key")
        break

print("\nselected trailer_key:", trailer_key)
if trailer_key:
    print("youtube_url:",
          f"https://www.youtube.com/watch?v={trailer_key}")
