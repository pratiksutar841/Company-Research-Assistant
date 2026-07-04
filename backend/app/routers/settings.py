from fastapi import APIRouter
from ..schemas.research import SettingsUpdate, SettingsResponse
from ..config import settings, get_dynamic_settings, save_dynamic_settings

router = APIRouter(prefix="/settings", tags=["settings"])

@router.get("", response_model=SettingsResponse)
def get_settings():
    dyn = get_dynamic_settings()
    return SettingsResponse(
        discord_bot_token=dyn.get("discord_bot_token") or settings.discord_bot_token,
        discord_channel_id=dyn.get("discord_channel_id") or settings.discord_channel_id,
        applicant_name=dyn.get("applicant_name") or settings.applicant_name,
        applicant_email=dyn.get("applicant_email") or settings.applicant_email
    )

@router.post("", response_model=SettingsResponse)
def update_settings(payload: SettingsUpdate):
    dyn = get_dynamic_settings()
    
    if payload.discord_bot_token is not None:
        dyn["discord_bot_token"] = payload.discord_bot_token
    if payload.discord_channel_id is not None:
        dyn["discord_channel_id"] = payload.discord_channel_id
    if payload.applicant_name is not None:
        dyn["applicant_name"] = payload.applicant_name
    if payload.applicant_email is not None:
        dyn["applicant_email"] = payload.applicant_email
        
    save_dynamic_settings(dyn)
    
    return SettingsResponse(
        discord_bot_token=dyn.get("discord_bot_token"),
        discord_channel_id=dyn.get("discord_channel_id"),
        applicant_name=dyn.get("applicant_name"),
        applicant_email=dyn.get("applicant_email")
    )
