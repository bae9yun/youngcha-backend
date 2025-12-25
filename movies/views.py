from django.shortcuts import get_object_or_404
from django.db import models
from django.db.models import Avg, Count
from datetime import date
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination

# model 및 serializers
from .models import Movie, Review, Rating, Person, Casting
from .serializers import (
    MovieListSerializer,
    MovieDetailSerializer,
    ReviewSerializer,
    RatingSerializer,
    PersonSerializer,
    FilmographyItemSerializer,
    UserReviewSerializer,
    UserRatingSerializer,
)
from .services import detect_spoiler
from .recommendation import get_recommendations, clear_user_recommendation_cache
import threading


def check_spoiler_in_background(review_id, content):
    """
    백그라운드에서 스포일러 여부를 확인하고 DB를 업데이트합니다.
    """
    try:
        is_spoiler = detect_spoiler(content)
        # 리뷰가 삭제되었을 수도 있으므로 예외처리
        try:
            review = Review.objects.get(pk=review_id)
            # 내용이 변경되었을 수도 있으므로 확인 (선택사항, 여기선 생략 가능하지만 안전하게)
            if review.content == content:
                review.is_spoiler = is_spoiler
                review.save()
        except Review.DoesNotExist:
            pass
    except Exception as e:
        print(f"Background spoiler check failed: {e}")


from django.db.models.functions import Replace
from django.db.models import Value

@api_view(["GET"])
def movie_list(request):
    """
    영화 리스트 조회 + 검색 + 정렬 + 장르 필터
    """
    qs = Movie.objects.annotate(
        vote_average=Avg('ratings__score'),
        review_count=Count('reviews')
    )
# ... (rest of the file)
# Search for rate_and_review function to replace.


    # 0. Status Filter (Released/Upcoming)
    status_param = request.GET.get("status")
    today = date.today()
    if status_param == "released":
        qs = qs.filter(open_date__lte=today)
    elif status_param == "upcoming":
        qs = qs.filter(open_date__gt=today)

    # 1. Search Query (Space-insensitive)
    query = request.GET.get("query")
    if query:
        clean_query = query.replace(" ", "") # 검색어에서 공백 제거
        qs = qs.annotate(
            title_ko_nospace=Replace('title_ko', Value(' '), Value('')),
            title_en_nospace=Replace('title_en', Value(' '), Value(''))
        ).filter(
            models.Q(title_ko_nospace__icontains=clean_query) | 
            models.Q(title_en_nospace__icontains=clean_query) |
            models.Q(overview__icontains=query)
        ).distinct()

    # 2. Genre Filter
    genre = request.GET.get("genre")
    if genre:
        qs = qs.filter(genres__icontains=genre)

    # 3. Sorting
    sort_option = request.GET.get("sort", "latest")
    
    if sort_option == "audience":
        qs = qs.order_by("-audi_acc")
    elif sort_option == "rating":
        qs = qs.order_by("-vote_average")
    elif sort_option == "review_count":
        qs = qs.order_by("-review_count")
    else:
        # "latest" or default
        qs = qs.order_by("-open_date", "-year")

    paginator = PageNumberPagination()
    # 요청에서 page_size를 가져오거나 기본값 10 사용
    page_size = request.GET.get("page_size", 10)
    try:
        paginator.page_size = int(page_size)
    except ValueError:
        paginator.page_size = 10
        
    paginated_qs = paginator.paginate_queryset(qs, request)
    serializer = MovieListSerializer(paginated_qs, many=True)
    return paginator.get_paginated_response(serializer.data)


@api_view(["GET"])
@permission_classes([AllowAny])
def genre_list(request):
    """
    전체 영화에서 유니크한 장르 목록 추출하여 반환
    """
    # 빈 값이나 Null 제외하고 가져오기
    all_genre_strings = Movie.objects.exclude(genres__isnull=True).exclude(genres__exact='').values_list('genres', flat=True)
    
    unique_genres = set()
    for g_str in all_genre_strings:
        if not g_str: continue
        # 콤마로 구분된 경우 분리
        parts = [p.strip() for p in g_str.split(',')]
        for part in parts:
            if part:
                # "공포(호러)" 등 중복 장르 통합
                if '공포' in part and '호러' in part:
                    part = '공포'
                
                # "로맨스"를 "멜로/로맨스"로 통합
                if part == '로맨스':
                    part = '멜로/로맨스'
                
                # 특정 장르 제외
                if part in ["역사", "음악", "서부극(웨스턴)", "기타"]:
                    continue

                unique_genres.add(part)
    
    sorted_genres = sorted(list(unique_genres))
    return Response(sorted_genres, status=status.HTTP_200_OK)



@api_view(["GET"])
def movie_detail(request, pk):
    """
    단일 영화 상세 조회
    """
    movie = get_object_or_404(Movie, pk=pk)
    serializer = MovieDetailSerializer(movie, context={'request': request})
    data = serializer.data

    # ★ 추가: 로그인한 유저가 4.0 이상 평점을 줬다면 유사 영화 추천 데이터 포함
    similar_movies_data = []
    if request.user.is_authenticated:
        my_rating = movie.ratings.filter(user=request.user).first()
        if my_rating and my_rating.score >= 4.0:
            from .recommendation import get_similar_movies_for_detail
            similar_movies = get_similar_movies_for_detail(movie.id, top_n=3)
            similar_movies_data = MovieListSerializer(similar_movies, many=True).data
    
    data['similar_movies'] = similar_movies_data

    return Response(data, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def like_movie(request, movie_pk):
    movie = get_object_or_404(Movie, pk=movie_pk)
    user = request.user
    if movie.like_users.filter(pk=user.pk).exists():
        movie.like_users.remove(user)
        is_liked = False
    else:
        movie.like_users.add(user)
        is_liked = True

    context = {'is_liked': is_liked, 'like_count': movie.like_users.count()}
    return Response(context, status=status.HTTP_200_OK)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_review(request, movie_pk):
    movie = get_object_or_404(Movie, pk=movie_pk)
    serializer = ReviewSerializer(data=request.data)
    if serializer.is_valid(raise_exception=True):
        serializer.save(user=request.user, movie=movie)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


@api_view(['PUT', 'DELETE'])
@permission_classes([IsAuthenticated])
def review_update_delete(request, movie_pk, review_pk):
    movie = get_object_or_404(Movie, pk=movie_pk)
    review = get_object_or_404(Review, pk=review_pk)

    if review.user != request.user:
        return Response({'detail': '권한이 없습니다.'}, status=status.HTTP_403_FORBIDDEN)

    if request.method == 'PUT':
        serializer = ReviewSerializer(review, data=request.data)
        if serializer.is_valid(raise_exception=True):
            serializer.save()
            return Response(serializer.data)
    elif request.method == 'DELETE':
        review.delete()
        return Response({'id': review_pk}, status=status.HTTP_204_NO_CONTENT)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def create_or_update_rating(request, movie_pk):
    movie = get_object_or_404(Movie, pk=movie_pk)
    user = request.user
    score = request.data.get('score')

    if score is None:
        return Response({"detail": "평점을 보내주세요."}, status=status.HTTP_400_BAD_REQUEST)

    score = float(score)
    if not 0.5 <= score <= 5.0:
        return Response({"detail": "평점은 0.5에서 5.0 사이여야 합니다."}, status=status.HTTP_400_BAD_REQUEST)

    rating, created = Rating.objects.get_or_create(
        movie=movie, user=user, defaults={'score': score}
    )

    if not created:
        rating.score = score
        rating.save()

    # 평점 갱신 시 추천 캐시 초기화
    clear_user_recommendation_cache(user.id)

    # ★ 추가: 4.0점 이상일 경우 유사 영화 3개 추천
    similar_movies_data = []
    if score >= 4.0:
        from .recommendation import get_similar_movies_for_detail
        similar_movies = get_similar_movies_for_detail(movie.id, top_n=3)
        similar_movies_data = MovieListSerializer(similar_movies, many=True).data

    serializer = RatingSerializer(rating)
    all_ratings = movie.ratings.all()
    avg_score = 0
    if all_ratings.exists():
        avg_score = round(all_ratings.aggregate(models.Avg('score'))['score__avg'], 1)

    context = {
        'my_rating': serializer.data,
        'avg_score': avg_score,
        'similar_movies': similar_movies_data,
    }
    return Response(context, status=status.HTTP_200_OK)


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def delete_rating(request, movie_pk):
    movie = get_object_or_404(Movie, pk=movie_pk)
    user = request.user

    rating = movie.ratings.filter(user=user).first()
    if not rating:
        return Response({"detail": "평점이 없습니다."}, status=status.HTTP_404_NOT_FOUND)

    rating.delete()
    
    # 평점 삭제 시 추천 캐시 초기화
    clear_user_recommendation_cache(user.id)

    all_ratings = movie.ratings.all()
    avg_score = 0
    if all_ratings.exists():
        avg_score = round(all_ratings.aggregate(models.Avg('score'))['score__avg'], 1)

    return Response({"avg_score": avg_score}, status=status.HTTP_200_OK)


# ★ 평점 + 한줄평 통합 등록/수정
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rate_and_review(request, movie_pk):
    """
    평점(필수) + 한줄평(선택)을 한 번에 등록/수정하는 API
    body 예시: { "score": 8, "content": "재밌음" } 또는 { "score": 7 }
    """
    movie = get_object_or_404(Movie, pk=movie_pk)
    user = request.user

    score = request.data.get('score')
    content = (request.data.get('content') or '').strip()

    if score is None:
        return Response({"detail": "평점(score)은 필수입니다."}, status=status.HTTP_400_BAD_REQUEST)

    try:
        score = float(score)
    except ValueError:
        return Response({"detail": "평점(score)은 숫자여야 합니다."}, status=status.HTTP_400_BAD_REQUEST)

    if not 0.5 <= score <= 5.0:
        return Response({"detail": "평점은 0.5에서 5.0 사이여야 합니다."}, status=status.HTTP_400_BAD_REQUEST)

    # 1) Rating 생성/수정
    rating, created = Rating.objects.get_or_create(
        movie=movie,
        user=user,
        defaults={'score': score},
    )
    if not created:
        rating.score = score
        rating.save()
    
    # 평점 갱신 시 추천 캐시 초기화
    clear_user_recommendation_cache(user.id)
    
    rating_serializer = RatingSerializer(rating)

    # 2) Review(한줄평) 처리: content가 있으면 upsert, 없으면 삭제
    review_data = None
    if content:
        # 백그라운드 처리를 위해 일단 is_spoiler=False로 저장
        review, created_r = Review.objects.get_or_create(
            movie=movie,
            user=user,
            defaults={'content': content, 'is_spoiler': False},
        )
        
        # 내용 업데이트 (생성되지 않았을 경우)
        if not created_r:
            review.content = content
            review.is_spoiler = False # 재검사를 위해 일단 False
            review.save()
            
        # 백그라운드 스레드에서 스포일러 검사 수행
        threading.Thread(target=check_spoiler_in_background, args=(review.pk, content)).start()
        
        review_serializer = ReviewSerializer(review, context={'request': request})
        review_data = review_serializer.data
    else:
        # content가 비어있다면, 기존 리뷰가 있을 시 삭제 처리
        review = Review.objects.filter(movie=movie, user=user).first()
        if review:
            review.delete()

    # 평균 평점 갱신
    all_ratings = movie.ratings.all()
    avg_score = 0
    if all_ratings.exists():
        avg_score = round(all_ratings.aggregate(models.Avg('score'))['score__avg'], 1)

    # ★ 추가: 4.0점 이상일 경우 유사 영화 3개 추천
    similar_movies_data = []
    if score >= 4.0:
        from .recommendation import get_similar_movies_for_detail
        similar_movies = get_similar_movies_for_detail(movie.id, top_n=3)
        # MovieListSerializer를 재사용 (혹은 필요한 필드만 있는 새 Serializer 사용)
        similar_movies_data = MovieListSerializer(similar_movies, many=True).data

    return Response(
        {
            "my_rating": rating_serializer.data,
            "avg_score": avg_score,
            "review": review_data,
            "similar_movies": similar_movies_data, # 추천 영화 리스트 추가
        },
        status=status.HTTP_200_OK,
    )

@api_view(['GET'])
def person_detail(request, person_pk):
    person = get_object_or_404(Person, pk=person_pk)

    # 감독 필모: 최신 연도순
    director_qs = Movie.objects.filter(
        directors__icontains=person.name
    ).order_by('-year')

    # 출연 필모: 캐스팅을 영화 연도 기준으로 최신순 정렬
    actor_castings = (
        Casting.objects
        .filter(person=person)
        .select_related('movie')
        .order_by('-movie__year')
    )

    director_list = [
        {
            **FilmographyItemSerializer(m, context={'request': request}).data,
            'role': '감독',
        }
        for m in director_qs
    ]

    actor_list = [
        {
            **FilmographyItemSerializer(c.movie, context={'request': request}).data,
            'role': c.character or '출연',
        }
        for c in actor_castings
    ]

    person_data = PersonSerializer(person, context={'request': request}).data

    if director_list:
        main_role = 'directing'
    elif actor_list:
        main_role = 'acting'
    else:
        main_role = 'directing'

    return Response(
        {
            'person': person_data,
            'directing': director_list,
            'acting': actor_list,
            'main_role': main_role,
        },
        status=status.HTTP_200_OK,
    )

from notifications.models import Notification
...
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def toggle_review_like(request, movie_pk, review_pk):
    movie = get_object_or_404(Movie, pk=movie_pk)
    review = get_object_or_404(Review, pk=review_pk, movie=movie)
    user = request.user

    if review.user == user:
        return Response({'detail': '자신의 리뷰는 좋아요할 수 없습니다.'}, status=status.HTTP_400_BAD_REQUEST)

    if review.likes.filter(pk=user.pk).exists():
        review.likes.remove(user)
        is_liked = False
    else:
        review.likes.add(user)
        is_liked = True

    return Response(
        {
            'id': review.pk,
            'like_count': review.likes.count(),
            'is_liked': is_liked,
        },
        status=status.HTTP_200_OK,
    )

# 코멘트 남긴 영화 목록
@api_view(['GET'])
@permission_classes([AllowAny])
def user_reviews(request, user_id):
    qs = Review.objects.filter(user_id=user_id).select_related('movie').order_by('-created_at')
    serializer = UserReviewSerializer(qs, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)


# 평점 준 영화 목록
@api_view(['GET'])
@permission_classes([AllowAny])
def user_ratings(request, user_id):
    # Fetch user ratings
    qs = Rating.objects.filter(user_id=user_id).select_related('movie').order_by('-id')
    serializer = UserRatingSerializer(qs, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([AllowAny])
def hero_recommendations(request):
    """
    히어로 섹션용 추천 영화 (장르별 관객수 Top 3 믹스)
    로그인 여부와 상관없이 항상 다양한 장르의 인기작을 보여줌
    """
    from .recommendation import get_fallback_recommendations
    # 5개를 랜덤으로 뽑아서 반환
    recommendations = get_fallback_recommendations(top_n=5)
    serializer = MovieListSerializer(recommendations, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def movie_recommendations(request):
    """
    현재 로그인한 유저를 위한 맞춤 추천 영화
    """
    user_id = request.user.id
    recommended_movies = get_recommendations(user_id, top_n=10)
    serializer = MovieListSerializer(recommended_movies, many=True)
    return Response(serializer.data, status=status.HTTP_200_OK)
