"""Settings management router for web-based configuration."""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from src.config import runtime_settings, settings

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingsResponse(BaseModel):
    """Current settings response (without sensitive data)."""
    app_name: str
    app_version: str
    gli_version: str
    guidelines_version: str
    openai_api_key_configured: bool
    openai_model: str
    institution_name: str
    physician_name: str
    physician_crm: str


class SettingsUpdate(BaseModel):
    """Settings update request."""
    openai_api_key: str | None = Field(None, description="OpenAI API key")
    openai_model: str | None = Field(None, description="OpenAI model to use")
    institution_name: str | None = Field(None, description="Institution/clinic name")
    physician_name: str | None = Field(None, description="Physician name for reports")
    physician_crm: str | None = Field(None, description="Physician CRM number")


class APIKeyTest(BaseModel):
    """API key test request."""
    api_key: str = Field(..., description="API key to test")


class APIKeyTestResponse(BaseModel):
    """API key test response."""
    valid: bool
    message: str
    model: str | None = None


@router.get("", response_model=SettingsResponse)
async def get_settings() -> SettingsResponse:
    """
    Get current application settings.

    Returns settings without exposing sensitive values like API keys.
    """
    return SettingsResponse(
        app_name=settings.app_name,
        app_version=settings.app_version,
        gli_version=settings.gli_version,
        guidelines_version=settings.guidelines_version,
        openai_api_key_configured=bool(runtime_settings.openai_api_key),
        openai_model=runtime_settings.openai_model,
        institution_name=runtime_settings.institution_name,
        physician_name=runtime_settings.physician_name,
        physician_crm=runtime_settings.physician_crm,
    )


@router.patch("", response_model=SettingsResponse)
async def update_settings(update: SettingsUpdate) -> SettingsResponse:
    """
    Update application settings.

    Only provided fields will be updated. Pass null/None to clear a setting.
    """
    update_data = update.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        if hasattr(runtime_settings, key):
            setattr(runtime_settings, key, value)

    return await get_settings()


@router.post("/test-api-key", response_model=APIKeyTestResponse)
async def test_api_key(request: APIKeyTest) -> APIKeyTestResponse:
    """
    Test if an OpenAI API key is valid.

    Makes a minimal API call to verify the key works.
    """
    import openai

    try:
        client = openai.OpenAI(api_key=request.api_key)

        # Make a minimal request to test the key
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": "Hi"}],
            max_tokens=5,
        )

        return APIKeyTestResponse(
            valid=True,
            message="API key is valid and working",
            model=response.model,
        )
    except openai.AuthenticationError:
        return APIKeyTestResponse(
            valid=False,
            message="Invalid API key. Please check and try again.",
        )
    except openai.RateLimitError:
        return APIKeyTestResponse(
            valid=True,
            message="API key is valid but rate limited. It should work normally.",
        )
    except Exception as e:
        return APIKeyTestResponse(
            valid=False,
            message=f"Error testing API key: {str(e)}",
        )


@router.delete("/api-key")
async def clear_api_key() -> dict:
    """
    Clear the stored API key.
    """
    runtime_settings.openai_api_key = None
    return {"message": "API key cleared successfully"}
