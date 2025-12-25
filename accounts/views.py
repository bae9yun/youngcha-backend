# accounts/views.py
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from rest_framework import status

from dj_rest_auth.registration.views import RegisterView

from .serializers import ProfileSerializer, CustomRegisterSerializer, UserSerializer

User = get_user_model()


# 회원가입: dj-rest-auth RegisterView + CustomRegisterSerializer
class CustomRegisterView(RegisterView):
    serializer_class = CustomRegisterSerializer


# 프로필 조회 / 수정
@api_view(['GET', 'PUT', 'PATCH'])
@permission_classes([IsAuthenticated])
def profile(request):
    user = request.user

    if request.method == 'GET':
        serializer = ProfileSerializer(user)
        return Response(serializer.data)

    partial = request.method == 'PATCH'
    serializer = ProfileSerializer(user, data=request.data, partial=partial)
    if serializer.is_valid():
        serializer.save()
        return Response(serializer.data)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


# 아이디 중복 확인
@api_view(['GET'])
def check_username(request):
    username = request.GET.get('username')
    if not username:
        return Response({'detail': 'username이 필요합니다.'}, status=400)
    exists = User.objects.filter(username=username).exists()
    return Response({'username': username, 'is_available': not exists})


# 이메일 중복 확인
@api_view(['GET'])
def check_email(request):
    email = request.GET.get('email')
    if not email:
        return Response({'detail': 'email이 필요합니다.'}, status=400)
    exists = User.objects.filter(email=email).exists()
    return Response({'email': email, 'is_available': not exists})


# 닉네임 중복 확인
@api_view(['GET'])
def check_nickname(request):
    nickname = request.GET.get('nickname')
    if not nickname:
        return Response({'detail': 'nickname이 필요합니다.'}, status=400)
    exists = User.objects.filter(nickname=nickname).exists()
    return Response({'nickname': nickname, 'is_available': not exists})


from notifications.models import Notification
...
# 팔로우 토글
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def toggle_follow(request, user_pk):
    me = request.user
    target = get_object_or_404(User, pk=user_pk)

    if me == target:
        return Response({'detail': '자기 자신은 팔로우할 수 없습니다.'}, status=400)

    if me.following.filter(pk=target.pk).exists():
        me.following.remove(target)
        is_following = False
    else:
        me.following.add(target)
        is_following = True
        Notification.objects.create(
            recipient=target,
            sender=me,
            verb=f'{(me.nickname or me.username)}님이 회원님을 팔로우하기 시작했습니다.',
            notification_type='new_follower'
        )

    context = {
        'is_following': is_following,
        'follower_count': target.followers.count(),
        'following_count': target.following.count(),
    }
    return Response(context, status=200)

@api_view(['GET'])
@permission_classes([AllowAny])
def user_profile_detail(request, user_pk):
    target = get_object_or_404(User, pk=user_pk)
    serializer = ProfileSerializer(target, context={'request': request})
    return Response(serializer.data, status=status.HTTP_200_OK)


@api_view(['GET'])
@permission_classes([AllowAny])
def followers(request, user_pk):
    user = get_object_or_404(User, pk=user_pk)
    followers = user.followers.all()
    serializer = UserSerializer(followers, many=True)
    return Response(serializer.data)


@api_view(['GET'])
@permission_classes([AllowAny])
def following(request, user_pk):
    user = get_object_or_404(User, pk=user_pk)
    followings = user.following.all()
    serializer = UserSerializer(followings, many=True)
    return Response(serializer.data)