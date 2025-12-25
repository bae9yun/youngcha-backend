from django.core.management.base import BaseCommand
from movies.models import Person, Movie

class Command(BaseCommand):
    help = 'Check data for Joe Russo'

    def handle(self, *args, **options):
        # 1. Check Person
        people = Person.objects.filter(name__icontains="루소")
        for p in people:
            self.stdout.write(f"Person: {p.name} (ID: {p.id}, TMDB_ID: {p.tmdb_id})")

        # 2. Check Movie
        movies = Movie.objects.filter(title_ko__icontains="어벤져스")
        for m in movies:
            self.stdout.write(f"Movie: {m.title_ko} (Directors: {m.directors})")
            
        # 3. Test Filter
        if people.exists():
            p = people.first()
            qs = Movie.objects.filter(directors__icontains=p.name)
            self.stdout.write(f"Movies found for {p.name}: {qs.count()}")
            for m in qs:
                self.stdout.write(f" - {m.title_ko}")
