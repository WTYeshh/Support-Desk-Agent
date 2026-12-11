"""Fictional movie catalog with CSS gradient posters and showtimes (no copyrighted assets)."""

MOVIES = [
    {
        "id": 1,
        "title": "Nebula Drift",
        "genre": ["Sci-Fi", "Adventure"],
        "rating": "PG-13",
        "duration": "2h 14m",
        "price": 16.50,
        "tagline": "Beyond the outer rim, silence has a signal.",
        "gradient": "linear-gradient(135deg, #311042 0%, #6D28D9 48%, #EC4899 100%)",
        "showtimes": ["17:30", "20:15", "22:45"],
        "taken_seats": {"17:30": ["B4", "B5", "C3"], "20:15": ["C4", "C5", "D4", "D5"], "22:45": ["A1", "E8"]},
    },
    {
        "id": 2,
        "title": "Midnight Signal",
        "genre": ["Thriller", "Mystery"],
        "rating": "UA",
        "duration": "1h 58m",
        "price": 15.00,
        "tagline": "One frequency. Twelve suspects. Zero alibis.",
        "gradient": "linear-gradient(135deg, #0F172A 0%, #1D4ED8 55%, #06B6D4 100%)",
        "showtimes": ["18:00", "21:00"],
        "taken_seats": {"18:00": ["C4", "C5"], "21:00": ["B3", "B4", "D6"]},
    },
    {
        "id": 3,
        "title": "Sunlit Atelier",
        "genre": ["Drama", "Indie"],
        "rating": "PG",
        "duration": "1h 52m",
        "price": 14.00,
        "tagline": "Every canvas remembers the hands that painted it.",
        "gradient": "linear-gradient(135deg, #431407 0%, #EA580C 52%, #FBBF24 100%)",
        "showtimes": ["16:45", "19:30"],
        "taken_seats": {"16:45": ["D3", "D4"], "19:30": ["C2", "C3", "C4"]},
    },
    {
        "id": 4,
        "title": "Clockwork Harbor",
        "genre": ["Animation", "Family"],
        "rating": "U",
        "duration": "1h 41m",
        "price": 13.50,
        "tagline": "Where brass gears power the tide.",
        "gradient": "linear-gradient(135deg, #064E3B 0%, #0D9488 55%, #38BDF8 100%)",
        "showtimes": ["15:00", "17:45", "20:00"],
        "taken_seats": {"15:00": ["B2", "B3"], "17:45": ["C5", "C6"], "20:00": ["A4", "A5"]},
    },
    {
        "id": 5,
        "title": "Velvet Encore",
        "genre": ["Music", "Romance"],
        "rating": "PG-13",
        "duration": "2h 06m",
        "price": 17.00,
        "tagline": "One final set before the lights go down.",
        "gradient": "linear-gradient(135deg, #4C0519 0%, #BE123C 52%, #FB7185 100%)",
        "showtimes": ["19:00", "21:45"],
        "taken_seats": {"19:00": ["C4", "C5", "D4"], "21:45": ["B6", "B7"]},
    },
    {
        "id": 6,
        "title": "Ironwood Protocol",
        "genre": ["Action", "Heist"],
        "rating": "UA",
        "duration": "2h 19m",
        "price": 18.00,
        "tagline": "The vault opens once every seven years.",
        "gradient": "linear-gradient(135deg, #1E1B4B 0%, #4338CA 50%, #F97316 100%)",
        "showtimes": ["18:15", "21:30"],
        "taken_seats": {"18:15": ["C3", "C4", "C5", "C6"], "21:30": ["D2", "D3"]},
    },
]

SEAT_ROWS = ["A", "B", "C", "D", "E"]
SEAT_COLS = [1, 2, 3, 4, 5, 6, 7, 8]
ALL_SEATS = {f"{r}{c}" for r in SEAT_ROWS for c in SEAT_COLS}


def get_movie(movie_id: int) -> dict | None:
    for m in MOVIES:
        if m["id"] == movie_id:
            return m
    return None
