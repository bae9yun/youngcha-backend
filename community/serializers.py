from rest_framework import serializers
from .models import Article, Comment
from django.contrib.auth import get_user_model
from movies.models import Movie

class CommentSerializer(serializers.ModelSerializer):
    user_nickname = serializers.ReadOnlyField(source='user.nickname')
    user_profile_image = serializers.ImageField(source='user.profile_image', read_only=True)

    class Meta:
        model = Comment
        fields = ('id', 'user_nickname', 'user_profile_image', 'content', 'created_at', 'updated_at', 'article', 'user')
        read_only_fields = ('article', 'user',)


class ArticleListSerializer(serializers.ModelSerializer):
    user_nickname = serializers.ReadOnlyField(source='user.nickname')
    user_profile_image = serializers.ImageField(source='user.profile_image', read_only=True)
    likes_count = serializers.IntegerField(source='likes.count', read_only=True)
    comments_count = serializers.IntegerField(source='comments.count', read_only=True)
    movie_title = serializers.ReadOnlyField(source='movie.title_ko') 

    class Meta:
        model = Article
        fields = ('id', 'title', 'content', 'user_nickname', 'user_profile_image', 'created_at', 'updated_at', 'likes_count', 'comments_count', 'image', 'views', 'movie_title')


class SimpleMovieSerializer(serializers.ModelSerializer):
    class Meta:
        model = Movie
        fields = ('id', 'title_ko', 'poster_url', 'year')


class ArticleDetailSerializer(serializers.ModelSerializer):
    user_nickname = serializers.ReadOnlyField(source='user.nickname')
    user_profile_image = serializers.ImageField(source='user.profile_image', read_only=True)
    comments = serializers.SerializerMethodField()
    likes_count = serializers.IntegerField(source='likes.count', read_only=True)
    is_like = serializers.SerializerMethodField()
    movie = SimpleMovieSerializer(read_only=True)

    class Meta:
        model = Article
        fields = ('id', 'title', 'content', 'user_nickname', 'user_profile_image', 'user', 'created_at', 'updated_at', 'comments', 'likes_count', 'is_like', 'image', 'views', 'movie')
        read_only_fields = ('user', 'movie')

    def get_is_like(self, obj):
        user = self.context['request'].user
        if user.is_authenticated:
            return obj.likes.filter(pk=user.pk).exists()
        return False

    def get_comments(self, obj):
        comments = obj.comments.all().order_by('-created_at')
        return CommentSerializer(comments, many=True, context=self.context).data
