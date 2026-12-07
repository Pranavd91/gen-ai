import os
import httpx

def get_movie_info(title: str, year: str | None = None) -> dict:
    api_key = os.environ.get("OMDB_API_KEY")
    if not api_key:
        return {"error": "OMDB_API_KEY is not set in environment variables."}

    params = {"apikey": api_key, "t": title, "plot": "short"}
    if year:
        params["y"] = year

    response = httpx.get("https://omdbapi.com", params=params, timeout=10.0)
    data = response.json()

    if data.get("Response") == "False":
        return {"error": data.get("Error", "Movie not found")}

    return {
        "title": data.get("Title"),
        "year": data.get("Year"),
        "rated": data.get("Rated"),
        "released": data.get("Released"),
        "runtime": data.get("Runtime"),
        "genre": data.get("Genre"),
        "director": data.get("Director"),
        "actors": data.get("Actors"),
        "plot": data.get("Plot"),
        "imdb_rating": data.get("imdbRating"),
        "box_office": data.get("BoxOffice"),
    }

MOVIE_INFO_SCHEMA = {
    "type": "function",
    "function": {
        "name": "get_movie_info",
        "description": "Retrieve detailed movie information such as cast, director, release year, plot, and IMDb rating by movie title.",
        "parameters": {
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Title of the movie (e.g., 'Inception', '3 Idiots')",
                },
                "year": {
                    "type": ["string", "null"],
                    "description": "Optional 4-digit release year to disambiguate remakes",
                },
            },
            "required": ["title", "year"],
            "additionalProperties": False,
        },
    },
}