import requests
import time
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, List, Tuple
from dotenv import load_dotenv

load_dotenv()

API_KEY = os.getenv("KOBIS_API_KEY")
BASE_URL = "http://www.kobis.or.kr/kobisopenapi/webservice/rest"


# ==============================
# 공통: 요청 헬퍼
# ==============================
def get_json(path: str, params: Dict[str, Any]) -> Dict[str, Any]:
    """KOBIS JSON 호출 공통 함수 (타임아웃 + 재시도)."""
    url = f"{BASE_URL}/{path}.json"
    params = {"key": API_KEY, **params}

    max_retries = 5
    backoff = 3

    for attempt in range(1, max_retries + 1):
        try:
            r = requests.get(url, params=params, timeout=30)
            r.raise_for_status()
            return r.json()
        except (requests.exceptions.ReadTimeout, requests.exceptions.ConnectionError) as e:
            print(f"[retry] {attempt}/{max_retries} {e}")
            if attempt == max_retries:
                raise
            time.sleep(backoff * attempt)


# ==============================
# 주간 박스오피스 기준일 생성
# ==============================
def week_range_for_year(year: int) -> List[str]:
    """
    주간 박스오피스용 기준일(targetDt) 리스트 생성.
    해당 연도의 매주 월요일을 targetDt로 사용. [web:170]
    """
    dates: List[str] = []
    d = datetime(year, 1, 1)
    while d.weekday() != 0:  # 0=월요일
        d += timedelta(days=1)

    while d.year == year:
        dates.append(d.strftime("%Y%m%d"))
        d += timedelta(days=7)

    return dates


# ==============================
# 연도별 주간 박스오피스 → movieCd별 최대 audiAcc
# ==============================
def collect_weekly_boxoffice_for_year(year: int) -> Dict[str, Dict[str, Any]]:
    """
    연도 전체 주간 박스오피스를 모아서
    movieCd별 누적관객수(audiAcc)의 최대값을 기록. [web:170][web:190]
    반환: { movieCd: { 'movieCd', 'movieNm', 'openDt', 'audiAcc_max' } }
    """
    movie_stats: Dict[str, Dict[str, Any]] = {}

    targets = week_range_for_year(year)
    print(f"[year {year}] weekly targets: {len(targets)} weeks")

    for idx, target_dt in enumerate(targets, start=1):
        print(f"[weekly] year={year} week {idx}/{len(targets)} targetDt={target_dt}")
        data = get_json(
            "boxoffice/searchWeeklyBoxOfficeList",
            {
                "targetDt": target_dt,
                "weekGb": "0",       # 주간 [web:170]
                "itemPerPage": 10,   # 상위 10편만
            },
        )
        result = data.get("boxOfficeResult", {})
        box_list = result.get("weeklyBoxOfficeList", []) or result.get("weeklyBoxOffice", [])

        for item in box_list:
            movie_cd = item.get("movieCd")
            if not movie_cd:
                continue

            movie_nm = item.get("movieNm")
            open_dt = item.get("openDt")
            audi_acc_str = item.get("audiAcc") or "0"
            try:
                audi_acc = int(audi_acc_str.replace(",", ""))
            except ValueError:
                audi_acc = 0

            stat = movie_stats.get(movie_cd)
            if not stat:
                movie_stats[movie_cd] = {
                    "movieCd": movie_cd,
                    "movieNm": movie_nm,
                    "openDt": open_dt,
                    "audiAcc_max": audi_acc,
                }
            else:
                if audi_acc > stat.get("audiAcc_max", 0):
                    stat["audiAcc_max"] = audi_acc

        time.sleep(0.2)

    print(f"[year {year}] collected stats for {len(movie_stats)} movies")
    return movie_stats


# ==============================
# 상세 정보 + 정체성 키 + 필드 정리
# ==============================
def fetch_movie_detail(movie_cd: str) -> Dict[str, Any]:
    """영화 상세정보(searchMovieInfo) 호출. [web:121]"""
    data = get_json(
        "movie/searchMovieInfo",
        {"movieCd": movie_cd},
    )
    return data


def get_open_year_from_detail(detail: Dict[str, Any]) -> int | None:
    """
    상세정보에서 개봉연도(openDt → YYYYMMDD, 없으면 prdtYear) 추출. [web:121]
    """
    mi = detail.get("movieInfoResult", {}).get("movieInfo", {})
    open_dt = (mi.get("openDt") or "").strip()
    if len(open_dt) >= 4 and open_dt[:4].isdigit():
        return int(open_dt[:4])
    prdt_year = (mi.get("prdtYear") or "").strip()
    if prdt_year.isdigit():
        return int(prdt_year)
    return None


def make_identity_key(movie_info_detail: Dict[str, Any]) -> Tuple:
    """
    '같은 영화' 판별용 키:
    - 제목(국문) + 감독 이름 리스트 + 배우 이름 상위 5명. [web:121]
    """
    mi = movie_info_detail.get("movieInfoResult", {}).get("movieInfo", {})

    title = (mi.get("movieNm") or "").strip()

    directors = mi.get("directors", []) or []
    dir_names = sorted(d.get("peopleNm", "").strip() for d in directors)

    actors = mi.get("actors", []) or []
    act_names = sorted(a.get("peopleNm", "").strip() for a in actors[:5])

    return (
        title,
        tuple(dir_names),
        tuple(act_names),
    )


def strip_unneeded_fields(detail: Dict[str, Any]) -> Dict[str, Any]:
    """
    detail 객체에서 staffs 전체 제거. [web:121]
    """
    result = json.loads(json.dumps(detail))  # 깊은 복사
    mi = result.get("movieInfoResult", {}).get("movieInfo", {})
    if "staffs" in mi:
        mi["staffs"] = []  # 아예 비우기
    return result


# ==============================
# 연도별 TOP 100 수집 + 클린업
# ==============================
def collect_year_top100_by_audience(start_year: int, end_year: int) -> List[Dict[str, Any]]:
    """
    연도별로:
      - 주간 박스오피스 수집 → movieCd별 audiAcc_max 계산
      - 관객수 기준 상위 100편 선택
      - 상세정보 붙이고,
        * 개봉연도(openDt/prdtYear) == year 인 영화만 남김
        * 제목+감독+배우(5명) 동일하면 중복 제거
        * staffs 비우기
    """
    all_results: List[Dict[str, Any]] = []

    for year in range(start_year, end_year + 1):
        print(f"=== YEAR {year} ===")
        stats = collect_weekly_boxoffice_for_year(year)

        stats_list = list(stats.values())
        stats_list.sort(key=lambda x: x.get("audiAcc_max", 0), reverse=True)
        top_stats = stats_list[:100]

        print(f"[year {year}] top candidates: {len(top_stats)}")

        seen_identities = set()
        year_result: List[Dict[str, Any]] = []

        for idx, s in enumerate(top_stats, start=1):
            movie_cd = s["movieCd"]
            print(f"[detail] year={year} ({idx}/{len(top_stats)}) movieCd={movie_cd}")
            try:
                detail = fetch_movie_detail(movie_cd)
            except Exception as e:
                print(f"  -> detail error: {e}")
                continue

            # 개봉연도 필터
            open_year = get_open_year_from_detail(detail)
            if open_year != year:
                print(f"  -> skip: open_year={open_year} != target_year={year}")
                continue

            identity = make_identity_key(detail)
            if identity in seen_identities:
                print("  -> duplicate (same title/directors/actors), skip")
                continue
            seen_identities.add(identity)

            clean_detail = strip_unneeded_fields(detail)

            entry = {
                "year": year,
                "movieCd": movie_cd,
                "movieNm": s.get("movieNm"),
                "openDt": s.get("openDt"),
                "audiAcc": s.get("audiAcc_max"),
                "detail": clean_detail,
            }
            year_result.append(entry)
            time.sleep(0.2)

        print(f"[year {year}] unique movies after merge: {len(year_result)}")
        all_results.extend(year_result)

    return all_results


# ==============================
# 엔트리 포인트
# ==============================
def main():
    out_dir = "kobis_clean"
    os.makedirs(out_dir, exist_ok=True)

    # 테스트 부분은 필요 없으면 지워도 되고 놔둬도 됨

    print("=== FULL RUN: 1990~2025 관객수 TOP 100 (개봉연도 필터 적용) ===")
    all_results = collect_year_top100_by_audience(1990, 2002)
    full_path = os.path.join(out_dir, "kobis_clean_1990_2002_top100_by_year.json")
    with open(full_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"전체 저장 완료: {full_path}")
    print(f"총 영화 수: {len(all_results)}")


if __name__ == "__main__":
    main()
