# accounts/serializers.py
from dj_rest_auth.registration.serializers import RegisterSerializer
from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


# 회원가입용 커스텀 Serializer
class CustomRegisterSerializer(RegisterSerializer):
    # 추가 프로필 필드
    last_name_ko = serializers.CharField(required=False, allow_blank=True)
    first_name_ko = serializers.CharField(required=False, allow_blank=True)
    nickname = serializers.CharField(required=True)
    intro = serializers.CharField(required=False, allow_blank=True)  # 한줄소개

    def validate_nickname(self, value):
        if User.objects.filter(nickname=value).exists():
            raise serializers.ValidationError("이미 사용 중인 닉네임입니다.")
        return value

    # dj-rest-auth가 회원 생성 후 호출하는 훅
    def custom_signup(self, request, user):
        print(">>> custom_signup called", self.validated_data)
        user.last_name_ko = self.validated_data.get('last_name_ko', '')
        user.first_name_ko = self.validated_data.get('first_name_ko', '')
        user.nickname = self.validated_data.get('nickname')
        user.intro = self.validated_data.get('intro', '')
        user.save()


# 다른 곳에서 import 하고 있을 수 있어서, 최소한의 UserSerializer 유지
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'nickname',
            'last_name_ko',
            'first_name_ko',
            'profile_image',
        )


# 프로필 조회/수정용 Serializer
class ProfileSerializer(serializers.ModelSerializer):
    like_movies = serializers.SerializerMethodField(read_only=True)
    follower_count = serializers.IntegerField(source='followers.count', read_only=True)
    following_count = serializers.IntegerField(source='following.count', read_only=True)
    rating_count = serializers.SerializerMethodField(read_only=True)
    comment_count = serializers.SerializerMethodField(read_only=True)
    rated_movies = serializers.SerializerMethodField(read_only=True)
    commented_movies = serializers.SerializerMethodField(read_only=True)
    articles = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = (
            'id',
            'username',
            'email',
            'nickname',
            'last_name_ko',
            'first_name_ko',
            'profile_image',
            'intro',
            'follower_count',
            'following_count',
            'rating_count',
            'comment_count',
            'like_movies',
            'rated_movies',
            'commented_movies',
            'articles',
        )
        read_only_fields = (
            'id',
            'username',
            'email',
            'follower_count',
            'following_count',
            'rating_count',
            'comment_count',
            'like_movies',
            'rated_movies',
            'commented_movies',
            'articles',
        )

    def get_like_movies(self, obj):
        from movies.serializers import MovieListSerializer
        movies = obj.like_movies.all()
        return MovieListSerializer(movies, many=True, context=self.context).data

    def get_rating_count(self, obj):
        return obj.rating_set.count()

    def get_comment_count(self, obj):
        from movies.models import Review
        return Review.objects.filter(user=obj).count()

    def get_rated_movies(self, obj):
        from movies.serializers import UserRatingSerializer
        ratings = obj.rating_set.all().select_related('movie').order_by('-id')
        return UserRatingSerializer(ratings, many=True, context=self.context).data

    def get_commented_movies(self, obj):
        from movies.serializers import UserReviewSerializer
        from movies.models import Review
        reviews = Review.objects.filter(user=obj).select_related('movie').order_by('-created_at')
        return UserReviewSerializer(reviews, many=True, context=self.context).data

    def get_articles(self, obj):
        from community.serializers import ArticleListSerializer
        from community.models import Article
        articles = Article.objects.filter(user=obj).order_by('-created_at')
        return ArticleListSerializer(articles, many=True, context=self.context).data
