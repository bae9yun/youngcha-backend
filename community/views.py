from django.db.models import Count
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from rest_framework.parsers import MultiPartParser
from .models import Article, Comment
from .serializers import ArticleListSerializer, ArticleDetailSerializer, CommentSerializer
from .permissions import IsOwnerOrReadOnly

@api_view(['GET'])
@permission_classes([IsAuthenticatedOrReadOnly])
def popular_articles(request):
    articles = Article.objects.annotate(
        like_count=Count('likes')
    ).order_by('-like_count')[:4]
    serializer = ArticleListSerializer(articles, many=True)
    return Response(serializer.data)

# Article Views
class ArticleListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [IsAuthenticatedOrReadOnly]
    parser_classes = [MultiPartParser]

    def get_queryset(self):
        queryset = Article.objects.annotate(
            likes_count=Count('likes', distinct=True),
            comments_count=Count('comments', distinct=True)
        )
        
        sort_option = self.request.query_params.get('sort')
        
        if sort_option == 'likes':
            return queryset.order_by('-likes_count', '-created_at')
        elif sort_option == 'comments':
            return queryset.order_by('-comments_count', '-created_at')
        elif sort_option == 'views':
            return queryset.order_by('-views', '-created_at')
        else:
            # Default to latest
            return queryset.order_by('-created_at')

    def get_serializer_class(self):
        if self.request.method == 'POST':
            return ArticleDetailSerializer
        return ArticleListSerializer

    def perform_create(self, serializer):
        movie_id = self.request.data.get('movie_id')
        movie = None
        if movie_id and movie_id != 'null' and movie_id != 'undefined':
            from movies.models import Movie
            try:
                movie = Movie.objects.get(pk=int(movie_id))
            except (Movie.DoesNotExist, ValueError):
                pass 
        serializer.save(user=self.request.user, movie=movie)

class ArticleDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Article.objects.all()
    serializer_class = ArticleDetailSerializer
    permission_classes = [IsOwnerOrReadOnly]
    parser_classes = [MultiPartParser]

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        instance.views += 1
        instance.save()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    def perform_update(self, serializer):
        # movie_id 키가 존재할 때만 처리 (null/빈값 포함)
        if 'movie_id' in self.request.data:
            movie_id = self.request.data.get('movie_id')
            movie = None
            if movie_id and movie_id != 'null' and movie_id != 'undefined':
                from movies.models import Movie
                try:
                    movie = Movie.objects.get(pk=int(movie_id))
                except (Movie.DoesNotExist, ValueError):
                    pass
            serializer.save(movie=movie)
        else:
            serializer.save()

from notifications.models import Notification
...
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def like_article(request, pk):
    try:
        article = Article.objects.get(pk=pk)
    except Article.DoesNotExist:
        return Response({'detail': 'Article not found.'}, status=status.HTTP_404_NOT_FOUND)

    user = request.user
    if user in article.likes.all():
        article.likes.remove(user)
        liked = False
    else:
        article.likes.add(user)
        liked = True
        # Don't send notification if a user likes their own post
        if article.user != user:
            Notification.objects.create(
                recipient=article.user,
                sender=user,
                verb=f'{user.nickname or user.username}님이 회원님의 게시글을 좋아합니다: "{article.title}"',
                notification_type='new_like',
                target=article
            )
    
    serializer = ArticleDetailSerializer(article, context={'request': request})
    return Response(serializer.data)
...
# Comment Views
class CommentCreateAPIView(generics.CreateAPIView):
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        article = Article.objects.get(pk=self.kwargs.get('article_pk'))
        comment = serializer.save(user=self.request.user, article=article)

        # Create notification if the commenter is not the article owner
        if article.user != self.request.user:
            Notification.objects.create(
                recipient=article.user,
                sender=self.request.user,
                verb=f'{(self.request.user.nickname or self.request.user.username)}님이 회원님의 게시글에 댓글을 남겼습니다: "{article.title}"',
                target=comment,
                notification_type='new_comment'
            )

class CommentDetailAPIView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [IsOwnerOrReadOnly]