# community/management/commands/seed_dummy_data.py

import random
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.contrib.auth import get_user_model

from movies.models import Movie, Rating, Review
from community.models import Article, Comment  # app 이름/모델 경로는 너 프로젝트 기준에 맞게 조절

User = get_user_model()


FIRST_NAMES = [
    "지민", "서연", "민준", "하윤", "도윤", "서준", "예준", "시우", "주원", "윤우",
    "하준", "유진", "가은", "다은", "민서", "수아", "소윤", "채원", "하린", "연우",
]

LAST_NAMES = [
    "김", "이", "박", "최", "정", "강", "조", "윤", "장", "임",
]

NICK_FRAGMENTS = [
    "영화덕후", "팝콘요정", "시네필", "밤샘러", "감성러", "스릴러광", "멜로좋아",
    "공포러버", "리뷰장인", "현장직관", "상영관러", "플레이리스트", "드라마틱",
]

INTRO_TEMPLATES = [
    "요즘 {genre} 위주로 보고 있어요.",
    "주로 {genre} 좋아합니다.",
    "{genre} 장르면 일단 무조건 봅니다.",
    "가볍게 {genre} 보는 걸 좋아해요.",
    "퇴근 후에 {genre} 한 편이 행복입니다.",
]

GENRES = ["스릴러", "로맨스", "SF", "공포", "코미디", "애니메이션", "드라마"]


REVIEW_SENTENCES = [
    "생각보다 훨씬 재밌었어요.",
    "기대보다는 조금 아쉬웠지만 볼만했습니다.",
    "OST가 너무 좋아서 계속 생각납니다.",
    "연기가 진짜 몰입감 있게 느껴졌어요.",
    "전개가 살짝 늘어지긴 하는데 끝은 좋았습니다.",
    "극장에서 봤으면 더 좋았을 것 같아요.",
    "여운이 오래 남는 영화네요.",
    "가볍게 보기 좋은 작품이에요.",
    "한 번쯤은 볼 만한 영화 같습니다.",
    "취향만 맞으면 정말 재밌게 볼 수 있어요.",
]

ARTICLE_TITLES = [
    "오늘 본 영화 중 최고는 이거였습니다",
    "요즘 넷플릭스에서 뭐 보세요?",
    "극장에서 혼자 영화 보는 거 어때요?",
    "다들 최애 장르가 뭐에요?",
    "이 영화 명장면 어디라고 생각하세요?",
    "엔딩 해석이 갈리는 영화 추천해요",
    "다시 보고 싶은 영화 한 편씩만 적어봐요",
    "가볍게 볼만한 영화 추천해주세요",
    "OST가 좋은 영화 추천받아요",
    "요즘 극장 가기 너무 좋네요",
]

ARTICLE_BODIES = [
    "어제 우연히 본 영화인데 생각보다 너무 좋아서 혼자 신나 있었습니다. 혹시 보신 분 있나요?",
    "주말마다 OTT로 영화 한 편씩 보고 있는데, 추천 목록이 떨어졌어요. 다들 뭐 보시나요?",
    "혼자 극장 가는 걸 좋아하는데, 요즘은 오히려 더 편한 것 같아요. 다들 혼영 어떠세요?",
    "스토리도 좋았지만, 특히 후반부 연기가 너무 인상 깊었습니다. 비슷한 분위기 영화 있으면 추천 부탁드려요.",
    "요즘은 분위기 좋은 영화 위주로 보고 있어요. 카페에서 틀어놓기 좋은 영화도 추천해주세요.",
]

COMMENT_BODIES = [
    "오 이 영화 진짜 재밌죠 ㅋㅋ",
    "저도 그 장면이 가장 인상 깊었어요.",
    "추천 감사합니다, 한 번 찾아볼게요!",
    "취향 비슷한 것 같아서 반갑네요.",
    "아직 못 봤는데 궁금해지네요.",
    "저는 살짝 아쉬웠지만 그래도 볼만했어요.",
    "극장에서 봤으면 더 좋았을 것 같아요.",
    "공감합니다, 엔딩이 특히 좋았어요.",
]


class Command(BaseCommand):
    help = "더미 유저/평점/리뷰/커뮤니티 글/댓글/좋아요 데이터를 생성합니다."

    def add_arguments(self, parser):
        parser.add_argument(
            "--users",
            type=int,
            default=500,
            help="생성할 유저 수 (default: 500)",
        )

    def handle(self, *args, **options):
        user_count = options["users"]

        self.stdout.write(self.style.WARNING("=== 더미 데이터 생성 시작 ==="))

        # 1. 유저 생성
        users = self.create_users(user_count)

        # 영화가 없으면 멈춤
        movies = list(Movie.objects.all())
        if not movies:
            self.stdout.write(self.style.ERROR("Movie 데이터가 없습니다. 먼저 영화 데이터를 넣어주세요."))
            return

        # 2. 각 유저당 랜덤 영화 20개 평점 + 한줄평 생성
        self.create_ratings_and_reviews(users, movies)

        # 3. 커뮤니티 글 30개 생성 (서로 다른 30명 유저)
        self.create_articles_and_comments(users)

        self.stdout.write(self.style.SUCCESS("=== 더미 데이터 생성 완료 ==="))

    def create_users(self, user_count):
        self.stdout.write("1) 유저 생성 중...")

        existing = User.objects.filter(username__startswith="user").count()
        if existing >= user_count:
            self.stdout.write(self.style.WARNING("user001 ~ user%03d 유저가 이미 존재합니다." % user_count))
            return list(User.objects.filter(username__startswith="user")[:user_count])

        users = []
        used_nicknames = set(User.objects.values_list("nickname", flat=True))

        for i in range(1, user_count + 1):
            username = f"user{i:03d}"
            if User.objects.filter(username=username).exists():
                users.append(User.objects.get(username=username))
                continue

            last = random.choice(LAST_NAMES)
            first = random.choice(FIRST_NAMES)

            # ★ 닉네임 중복 나지 않도록 반복해서 생성
            while True:
                nickname_candidate = f"{last}{first}{random.randint(1, 999)}"
                if nickname_candidate not in used_nicknames:
                    used_nicknames.add(nickname_candidate)
                    nickname = nickname_candidate
                    break

            email = f"{username}@example.com"

            genre = random.choice(GENRES)
            intro_template = random.choice(INTRO_TEMPLATES)
            intro = intro_template.format(genre=genre)

            user = User.objects.create_user(
                username=username,
                email=email,
                password="qwer1111",
            )
            if hasattr(user, "nickname"):
                user.nickname = nickname
            if hasattr(user, "last_name_ko"):
                user.last_name_ko = last
            if hasattr(user, "first_name_ko"):
                user.first_name_ko = first
            if hasattr(user, "intro"):
                user.intro = intro
            user.save()
            users.append(user)

        self.stdout.write(self.style.SUCCESS(f"→ 유저 {len(users)}명 준비 완료"))
        return users


    # ---------- 영화 평점 + 한줄평 ----------
    def create_ratings_and_reviews(self, users, movies):
        self.stdout.write("2) 유저별 영화 평점/한줄평 생성 중...")

        for user in users:
            # 유저당 랜덤 영화 20개
            sample_movies = random.sample(movies, min(20, len(movies)))
            for movie in sample_movies:
                score = random.randint(1, 10)

                # Rating
                rating, _ = Rating.objects.get_or_create(
                    user=user,
                    movie=movie,
                    defaults={"score": score},
                )
                # 이미 있으면 점수만 업데이트
                rating.score = score
                rating.save()

                # 50% 확률로 한줄평 생성/업데이트
                if random.random() < 0.5:
                    content = random.choice(REVIEW_SENTENCES)
                    review, created = Review.objects.get_or_create(
                        user=user,
                        movie=movie,
                        defaults={"content": content},
                    )
                    if not created:
                        review.content = content
                        review.save()

        self.stdout.write(self.style.SUCCESS("→ 영화 평점/한줄평 생성 완료"))

    # ---------- 커뮤니티 글/좋아요/댓글 ----------
    def create_articles_and_comments(self, users):
        self.stdout.write("3) 커뮤니티 글/좋아요/댓글 생성 중...")

        # 랜덤 30명에게 글 1개씩
        article_authors = random.sample(users, min(30, len(users)))
        all_users = list(users)

        for author in article_authors:
            title = random.choice(ARTICLE_TITLES)
            body = random.choice(ARTICLE_BODIES)

            created_at = timezone.now() - timedelta(days=random.randint(0, 30))

            article = Article.objects.create(
                user=author,
                title=title,
                content=body,
                created_at=created_at,
            )

            # 좋아요: 랜덤 유저 5~40명
            like_users = random.sample(all_users, random.randint(5, 40))
            article.likes.set(like_users)

            # 댓글: 3~6개 생성
            comment_count = random.randint(3, 6)
            for _ in range(comment_count):
                commenter = random.choice(all_users)
                comment_body = random.choice(COMMENT_BODIES)
                comment_created_at = created_at + timedelta(
                    hours=random.randint(0, 72)
                )
                Comment.objects.create(
                    user=commenter,
                    article=article,
                    content=comment_body,
                    created_at=comment_created_at,
                )

        self.stdout.write(self.style.SUCCESS("→ 커뮤니티 글/좋아요/댓글 생성 완료"))
