from django.db import models
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator


class Movie(models.Model):
    movie_cd = models.CharField(max_length=20, unique=True, null=True, blank=True)
    title_ko = models.CharField(max_length=200)
    title_en = models.CharField(max_length=300, blank=True)
    year = models.IntegerField()
    open_date = models.DateField(null=True, blank=True)
    audi_acc = models.BigIntegerField(null=True, blank=True)
    nation = models.CharField(max_length=100, blank=True)
    genres = models.CharField(max_length=300, blank=True)
    directors = models.CharField(max_length=300, blank=True)
    actors = models.TextField(blank=True)
    runtime = models.IntegerField(null=True, blank=True)
    poster_url = models.URLField(max_length=500, blank=True, null=True)
    overview = models.TextField(blank=True, null=True)
    like_users = models.ManyToManyField(settings.AUTH_USER_MODEL, related_name='like_movies', blank=True)
    tmdb_id = models.IntegerField(db_index=True, null=True, blank=True)        # UNIQUE 제거, Index 추가
    backdrop_path = models.CharField(max_length=300, null=True, blank=True)
    trailer_key = models.CharField(max_length=50, null=True, blank=True)

    watch_grade_nm = models.CharField(
        max_length=20,
        blank=True,
        null=True,
    )
    
    def __str__(self):
        return f"{self.title_ko} ({self.year})"

class Person(models.Model):
    tmdb_id = models.IntegerField(unique=True)          # TMDB person id
    name = models.CharField(max_length=200)
    profile_path = models.CharField(max_length=300, null=True, blank=True)
    birthday = models.CharField(max_length=20, null=True, blank=True)
    place_of_birth = models.CharField(max_length=200, null=True, blank=True)
    biography = models.TextField(null=True, blank=True)

    def __str__(self):
        return self.name


class Casting(models.Model):
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name="castings")
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="castings")
    character = models.CharField(max_length=200, blank=True)  # 맡은 배역
    cast_order = models.IntegerField(null=True, blank=True)   # 크레딧 순서

    class Meta:
        unique_together = ("movie", "person", "character")

    def __str__(self):
        return f"{self.person.name} as {self.character} in {self.movie.title_ko}"


class Review(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='reviews')
    content = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    likes = models.ManyToManyField(
    settings.AUTH_USER_MODEL,
    related_name='liked_reviews',
    blank=True,
    )
    is_spoiler = models.BooleanField(default=False)
    
    def __str__(self):
        return self.content


class Rating(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    movie = models.ForeignKey(Movie, on_delete=models.CASCADE, related_name='ratings')
    score = models.FloatField(validators=[MinValueValidator(0.5), MaxValueValidator(5.0)])

    class Meta:
        unique_together = ('user', 'movie')

    def __str__(self):
        return f'{self.user} rated {self.movie} with {self.score}'