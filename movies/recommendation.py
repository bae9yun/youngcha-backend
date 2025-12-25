from django.core.cache import cache
from django.db.models import Avg, Count
from .models import Rating, Movie
import logging
import random
from datetime import date

logger = logging.getLogger(__name__)


def get_recommendations(user_id, top_n=10, use_cache=False):
    """
    콘텐츠 기반 필터링 추천 시스템 (협업 필터링 제거됨)
    사용자가 선호하는 장르를 기반으로 영화를 추천
    
    Args:
        user_id: 사용자 ID
        top_n: 추천할 영화 개수
        use_cache: 캐싱 사용 여부 (기본값 False로 변경하여 매번 랜덤 추천)
    
    Returns:
        추천 영화 리스트 (Movie 객체)
    """
    # 1. 캐시 확인 (랜덤 추천을 위해 비활성화)
    # if use_cache:
    #     cache_key = f"recommendations_{user_id}_{top_n}"
    #     cached = cache.get(cache_key)
    #     if cached:
    #         logger.info(f"Cache hit for user {user_id}")
    #         return cached
    
    # 2. 사용자 평점 확인
    user_ratings = Rating.objects.filter(user_id=user_id)
    if not user_ratings.exists():
        logger.info(f"No ratings for user {user_id}, using fallback")
        return get_fallback_recommendations(top_n)
    
    # 3. 콘텐츠 기반(장르) 추천 수행
    user_watched = set(user_ratings.values_list('movie_id', flat=True))
    recommended_movies = get_content_based_recommendations(
        user_id,
        top_n,
        exclude_ids=list(user_watched)
    )

    # 4. 부족하면 fallback(인기순) 추가
    if len(recommended_movies) < top_n:
        exclude_ids = list(user_watched) + [m.id for m in recommended_movies]
        
        fallback = get_fallback_recommendations(
            top_n - len(recommended_movies), 
            exclude_ids=exclude_ids
        )
        recommended_movies.extend(fallback)
    
    # 5. 캐싱 (랜덤 추천을 위해 비활성화)
    # if use_cache:
    #     cache.set(cache_key, recommended_movies, 3600)
    
    return recommended_movies


def get_content_based_recommendations(user_id, top_n=10, exclude_ids=None):
    """
    코사인 유사도 기반 콘텐츠 추천 (업그레이드 버전)
    장르 + 감독 + 배우 정보를 결합하여 영화 간 유사도를 계산
    """
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    import pandas as pd
    import numpy as np

    if exclude_ids is None:
        exclude_ids = []

    # 1. 유저가 선호하는 영화(4.0점 이상) 가져오기
    # ★수정: 평점 높은 순이 아니라, '최신순(-id)'으로 가져와서 최근 취향을 반영
    user_liked_movies = list(Rating.objects.filter(
        user_id=user_id,
        score__gte=4.0
    ).order_by('-id').values_list('movie_id', flat=True)[:5])

    if not user_liked_movies:
        return []

    # 2. 전체 영화 데이터 가져오기 (비교 대상)
    # 성능을 위해 필요한 필드만 로드
    all_movies = list(Movie.objects.all().values('id', 'title_ko', 'genres', 'directors', 'actors', 'audi_acc'))
    df = pd.DataFrame(all_movies)
    
    # 3. 데이터 전처리: 'Soup' 만들기 (장르 + 감독 + 배우)
    def create_soup(x):
        # 장르 (가중치 2배)
        genres = ' '.join(x['genres'].split(',')) if x['genres'] else ''
        # 감독
        directors = ' '.join(x['directors'].split(',')[:2]) if x['directors'] else ''
        # 배우 (주연 3명만)
        actors_list = []
        if x['actors']:
            actors_list = [a.strip() for a in x['actors'].split(',')[:3]]
        actors = ' '.join(actors_list)
        
        return f"{genres} {genres} {directors} {actors}"

    df['soup'] = df.apply(create_soup, axis=1)

    # 4. 벡터화 및 코사인 유사도 계산
    count = CountVectorizer(stop_words='english', min_df=1) # 최소 빈도 1
    count_matrix = count.fit_transform(df['soup'])
    
    # 유저가 좋아한 영화들의 인덱스 찾기
    liked_indices = df[df['id'].isin(user_liked_movies)].index.tolist()
    
    if not liked_indices:
        return []

    # 좋아한 영화들과 전체 영화 간의 유사도 계산
    user_sim = cosine_similarity(count_matrix[liked_indices], count_matrix)
    
    # 유사도 합산 (평균 내기)
    sim_scores = user_sim.sum(axis=0)
    
    # 5. 추천 리스트 뽑기
    # 인덱스와 점수 묶기
    sim_scores = list(enumerate(sim_scores))
    
    # 점수 높은 순 정렬
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
    
    # 상위 50개 추출 (자기 자신 및 이미 본 영화 제외, 관객수 필터 적용)
    movie_indices = []
    exclude_ids_set = set(exclude_ids)
    
    for idx, score in sim_scores:
        movie_id = df.iloc[idx]['id']
        audi_acc = df.iloc[idx]['audi_acc'] or 0
        
        # 필터링: 이미 본 영화 제외, 내가 좋아한 영화(기준점) 제외, 관객수 50만 이상
        if (movie_id not in exclude_ids_set) and \
           (movie_id not in user_liked_movies) and \
           (audi_acc >= 500000):
            movie_indices.append(movie_id)
            
        if len(movie_indices) >= 50: # 후보군 50개 확보
            break
    
    # 6. 결과 반환 (랜덤 샘플링)
    if len(movie_indices) > top_n:
        final_ids = random.sample(movie_indices, top_n)
    else:
        final_ids = movie_indices
        
    recommended_objs = list(Movie.objects.filter(id__in=final_ids).annotate(vote_average=Avg('ratings__score')))
    random.shuffle(recommended_objs) # 마지막으로 한 번 더 섞기
    
    return recommended_objs


def get_similar_movies_for_detail(movie_id, top_n=3):
    """
    특정 영화 1개와 가장 유사한 영화 top_n개를 반환 (상세페이지용)
    """
    from sklearn.feature_extraction.text import CountVectorizer
    from sklearn.metrics.pairwise import cosine_similarity
    import pandas as pd
    
    # 1. 전체 영화 데이터 가져오기
    all_movies = list(Movie.objects.all().values('id', 'title_ko', 'genres', 'directors', 'actors', 'audi_acc'))
    df = pd.DataFrame(all_movies)
    
    # 2. 데이터 전처리 (Soup)
    def create_soup(x):
        genres = ' '.join(x['genres'].split(',')) if x['genres'] else ''
        directors = ' '.join(x['directors'].split(',')[:2]) if x['directors'] else ''
        actors_list = []
        if x['actors']:
            actors_list = [a.strip() for a in x['actors'].split(',')[:3]]
        actors = ' '.join(actors_list)
        return f"{genres} {genres} {directors} {actors}"

    df['soup'] = df.apply(create_soup, axis=1)
    
    # 3. 벡터화
    count = CountVectorizer(stop_words='english', min_df=1)
    count_matrix = count.fit_transform(df['soup'])
    
    # 4. 타겟 영화의 인덱스 찾기
    try:
        idx = df[df['id'] == movie_id].index[0]
    except IndexError:
        return []
        
    # 5. 유사도 계산 (타겟 영화 vs 전체)
    sim_scores = list(enumerate(cosine_similarity(count_matrix[idx:idx+1], count_matrix)[0]))
    
    # 6. 정렬 및 필터링
    sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
    
    movie_indices = []
    for i, score in sim_scores:
        target_idx = i
        target_mov = df.iloc[target_idx]
        
        # 자기 자신 제외 & 관객수 10만 이상 (상세페이지 추천은 좀 더 관대하게 10만으로)
        if (target_mov['id'] != movie_id) and (target_mov['audi_acc'] or 0) >= 100000:
            movie_indices.append(target_mov['id'])
            
        if len(movie_indices) >= top_n:
            break
            
    return Movie.objects.filter(id__in=movie_indices).annotate(vote_average=Avg('ratings__score'))


def get_fallback_recommendations(top_n=10, exclude_ids=None):
    """
    추천 데이터가 부족할 때 대체 추천 (신규 유저용)
    주요 장르별 관객수 Top 3 영화들을 모은 뒤, 그 중에서 랜덤으로 10개를 추천
    """
    if exclude_ids is None:
        exclude_ids = []
    
    today = date.today()
    
    # 주요 장르 리스트
    major_genres = [
        '액션', '드라마', '코미디', '스릴러', '애니메이션', 
        '멜로/로맨스', '판타지', '범죄', '모험', '공포', 'SF'
    ]
    
    candidate_movies = set()
    
    # 각 장르별 관객수 Top 10 추출 (개봉작 & 관객 50만명 이상)
    for genre in major_genres:
        genre_top_movies = Movie.objects.exclude(
            id__in=exclude_ids
        ).filter(
            genres__contains=genre,
            open_date__lte=today,
            audi_acc__gte=500000  # 관객수 기준 50만
        ).annotate(
            vote_average=Avg('ratings__score')
        ).order_by('-audi_acc')[:10]
        
        for movie in genre_top_movies:
            candidate_movies.add(movie)
            
    # 후보군 리스트 변환
    candidates_list = list(candidate_movies)
    
    # 후보가 부족하면 전체 관객수 상위로 보충
    if len(candidates_list) < top_n:
        additional = Movie.objects.exclude(
            id__in=exclude_ids + [m.id for m in candidates_list]
        ).filter(
            audi_acc__gte=500000
        ).annotate(
            vote_average=Avg('ratings__score')
        ).order_by('-audi_acc')[:top_n - len(candidates_list)]
        candidates_list.extend(list(additional))
        
    # 랜덤으로 top_n개 선택
    if len(candidates_list) > top_n:
        return random.sample(candidates_list, top_n)
    
    return candidates_list


def clear_user_recommendation_cache(user_id):
    """
    특정 유저의 추천 캐시 삭제
    새로운 평점을 남겼을 때 호출
    """
    cache_keys = [f"recommendations_{user_id}_{n}" for n in [5, 10, 20]]
    for key in cache_keys:
        cache.delete(key)
    logger.info(f"Cleared recommendation cache for user {user_id}")
