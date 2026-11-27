from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field


class GitHubProfile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    login: str = Field(min_length=1)
    followers: int = Field(default=0, ge=0)
    public_repos: int = Field(default=0, ge=0)
    name: str | None = None
    avatar_url: AnyHttpUrl
    html_url: AnyHttpUrl


class Repository(BaseModel):
    name: str
    language: str | None
    url: AnyHttpUrl


class UserMessages(BaseModel):
    followers: str | None
    repositories: str | None


class UserResponse(BaseModel):
    username: str
    name: str | None
    followers: int = Field(ge=0)
    repositories: list[Repository]
    most_used_languages: list[str]
    technologies: list[str]
    avatar_url: AnyHttpUrl
    profile_url: AnyHttpUrl
    messages: UserMessages
