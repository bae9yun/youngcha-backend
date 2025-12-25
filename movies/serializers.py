from rest_framework import serializers
from django.db.models import Avg, Count
from .models import Movie, Review, Rating, Person, Casting
from accounts.serializers import UserSerializer
from community.serializers import ArticleListSerializer
from .services import detect_spoiler


def clean_genres(genres_str):
    if not genres_str:
        return ""
    genre_list = [g.strip() for g in genres_str.split(',')]
    cleaned_genres = []
    seen = set()
    for g in genre_list:
        # "공포(호러)"와 같이 괄호로 병기된 경우 "공포"로 통일
        if '공포' in g and '호러' in g:
            g = '공포'
        
        # "로맨스"를 "멜로/로맨스"로 통일
        if g == '로맨스':
            g = '멜로/로맨스'
        
        if g not in seen:
            cleaned_genres.append(g)
            seen.add(g)
    return ", ".join(cleaned_genres)


class MovieListSerializer(serializers.ModelSerializer):
    vote_average = serializers.FloatField(read_only=True)
    genres = serializers.SerializerMethodField()

    class Meta:
        model = Movie
        fields = [
            "id",
            "movie_cd",
            "title_ko",
            "title_en",
            "year",
            "poster_url",
            "nation",
            "genres",
            "vote_average",
            "audi_acc",
        ]

    def get_genres(self, obj):
        return clean_genres(obj.genres)


class ReviewSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    # 이 사용자가 이 영화에 준 평점
    score = serializers.SerializerMethodField()
    # 이 댓글의 공감 수
    like_count = serializers.SerializerMethodField()
    # 현재 로그인 사용자가 공감했는지
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = (
            'id',
            'user',
            'content',
            'created_at',
            'score',
            'like_count',
            'is_liked',
            'is_spoiler',
        )
        read_only_fields = ('is_spoiler',)

    def get_score(self, obj):
        rating = obj.movie.ratings.filter(user=obj.user).first()
        return rating.score if rating else None

    def get_like_count(self, obj):
        return obj.likes.count()

    def get_is_liked(self, obj):
        request = self.context.get('request')
        user = getattr(request, 'user', None)
        if not user or not user.is_authenticated:
            return False
        return obj.likes.filter(pk=user.pk).exists()

    def create(self, validated_data):
        content = validated_data.get('content')
        is_spoiler = detect_spoiler(content)
        
        review = Review.objects.create(is_spoiler=is_spoiler, **validated_data)
        return review

    def update(self, instance, validated_data):
        content = validated_data.get('content', instance.content)
        instance.is_spoiler = detect_spoiler(content)
        
        instance = super().update(instance, validated_data)
        return instance


class RatingSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)

    class Meta:
        model = Rating
        fields = ('id', 'user', 'score',)


class PersonSerializer(serializers.ModelSerializer):
    profile_path = serializers.SerializerMethodField()

    class Meta:
        model = Person
        fields = ('id', 'tmdb_id', 'name', 'profile_path', 'birthday', 'place_of_birth')

    def get_profile_path(self, obj):
        if obj.profile_path:
            return obj.profile_path
        return '/media/images/no_actor_image.png'


class CastingSerializer(serializers.ModelSerializer):
    person = PersonSerializer(read_only=True)

    class Meta:
        model = Casting
        fields = ('id', 'person', 'character', 'cast_order')


class MovieDetailSerializer(serializers.ModelSerializer):
    reviews = ReviewSerializer(many=True, read_only=True)
    like_count = serializers.IntegerField(source='like_users.count', read_only=True)
    is_liked = serializers.SerializerMethodField()
    avg_score = serializers.SerializerMethodField()
    my_score = serializers.SerializerMethodField()
    castings = CastingSerializer(many=True, read_only=True)
    director_persons = serializers.SerializerMethodField()
    ratings_count = serializers.IntegerField(source='ratings.count', read_only=True)
    articles = serializers.SerializerMethodField()
    genres = serializers.SerializerMethodField()

    class Meta:
        model = Movie
        fields = "__all__"

    def get_genres(self, obj):
        return clean_genres(obj.genres)

    def get_is_liked(self, obj):
        user = self.context['request'].user
        if user.is_authenticated:
            return obj.like_users.filter(pk=user.pk).exists()
        return False

    def get_avg_score(self, obj):
        if obj.ratings.exists():
            return round(obj.ratings.aggregate(Avg('score'))['score__avg'], 1)
        return 0

    def get_my_score(self, obj):
        user = self.context['request'].user
        if not user.is_authenticated:
            return None
        rating = obj.ratings.filter(user=user).first()
        return rating.score if rating else None

    def get_director_persons(self, obj):
        """
        Movie.directors 문자열 안의 모든 감독 이름을 꺼내서
        Person 테이블에서 찾아 리스트로 반환
        """
        if not obj.directors:
            return []
        
        names = [n.strip() for n in obj.directors.split(',') if n.strip()]
        if not names:
            return []
            
        # 이름 리스트에 해당하는 Person 객체들을 한 번에 조회
        # 주의: 동명이인이 있을 수 있지만, 현재 구조상 이름으로 매칭
        persons = Person.objects.filter(name__in=names)
        
        # 순서 보장을 위해 이름 순서대로 정렬하거나 매핑 (선택사항, 여기선 DB 조회 순서)
        # 하지만 directors 문자열 순서대로 정렬하면 더 좋음
        person_map = {p.name: p for p in persons}
        ordered_persons = []
        for name in names:
            if name in person_map:
                ordered_persons.append(person_map[name])
                
        return PersonSerializer(ordered_persons, many=True).data

    def get_articles(self, obj):
        articles = obj.articles.annotate(
            num_likes=Count('likes')
        ).order_by('-num_likes', '-created_at')[:3]
        return ArticleListSerializer(articles, many=True).data


class FilmographyItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = Movie
        fields = (
            'id',
            'year',
            'title_ko',
            'title_en',
            'poster_url',
            'genres',
        )


# ★ 유저 프로필에서 "코멘트 남긴 영화" 탭에 사용할 serializer
class UserReviewSerializer(serializers.ModelSerializer):
    movie_title = serializers.ReadOnlyField(source='movie.title_ko')
    movie_poster = serializers.ReadOnlyField(source='movie.poster_url')
    # Review에는 score 필드가 없으므로, Rating에서 가져오는 계산 필드로 정의
    score = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'id',
            'movie',        # 영화 id
            'movie_title',
            'movie_poster',
            'score',        # ← 이제는 Model 필드가 아니라 MethodField
            'content',
            'created_at',
            'is_spoiler',
        ]

    def get_score(self, obj):
        rating = obj.movie.ratings.filter(user=obj.user).first()
        return rating.score if rating else None


# ★ 유저 프로필에서 "평가한 영화" 탭에 사용할 serializer
class UserRatingSerializer(serializers.ModelSerializer):
    movie_title = serializers.ReadOnlyField(source='movie.title_ko')
    movie_poster = serializers.ReadOnlyField(source='movie.poster_url')
    content = serializers.SerializerMethodField()

    class Meta:
        model = Rating
        fields = [
            'id',
            'movie',        # 영화 id
            'movie_title',
            'movie_poster',
            'score',
            'content',
        ]

    def get_content(self, obj):
        review = obj.movie.reviews.filter(user=obj.user).first()
        if review and review.content:
            return review.content
        return None