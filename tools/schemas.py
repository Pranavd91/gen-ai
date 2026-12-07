from pydantic import BaseModel, Field

class MovieInfoResponse(BaseModel):
    title: str = Field(description="Official movie title")
    release_year: str = Field(description="Release year")
    director: str = Field(description="Director(s) of the movie")
    cast: list[str] = Field(description="Main actors")
    genres: list[str] = Field(description="Movie genres")
    imdb_rating: str | None = Field(default=None, description="IMDb rating out of 10")
    runtime: str | None = Field(default=None, description="Duration of the movie")
    plot_summary: str = Field(description="Concise summary of the storyline")