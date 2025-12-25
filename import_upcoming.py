import os
import json
import django

# Django 환경 설정
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'mypjt.settings')
django.setup()

from movies.models import Movie
from datetime import datetime

def import_upcoming():
    file_path = os.path.join('back', 'movies', 'fixtures', 'upcoming_movies.json')
    
    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    count_new = 0
    count_updated = 0
    
    for entry in data:
        fields = entry['fields']
        tmdb_id = fields.get('tmdb_id')
        
        if not tmdb_id:
            continue
            
        # 개봉일에서 연도 추출
        open_date_str = fields.get('open_date')
        year = 0
        if open_date_str:
            try:
                year = datetime.strptime(open_date_str, '%Y-%m-%d').year
            except ValueError:
                year = 0

        # 중복 체크 (tmdb_id 기준)
        movie, created = Movie.objects.update_or_create(
            tmdb_id=tmdb_id,
            defaults={
                'title_ko': fields.get('title_ko'),
                'title_en': fields.get('title_en', ''),
                'year': year,
                'open_date': open_date_str,
                'nation': fields.get('nation', ''),
                'genres': fields.get('genres', ''),
                'directors': fields.get('directors', ''),
                'actors': fields.get('actors', ''),
                'runtime': fields.get('runtime'),
                'poster_url': fields.get('poster_url'),
                'overview': fields.get('overview', ''),
                'backdrop_path': fields.get('backdrop_path', ''),
                'trailer_key': fields.get('trailer_key', ''),
            }
        )
        
        if created:
            count_new += 1
        else:
            count_updated += 1
            
    print(f"임포트 완료: 신규 생성 {count_new}건, 기존 업데이트 {count_updated}건")

if __name__ == '__main__':
    import_upcoming()
