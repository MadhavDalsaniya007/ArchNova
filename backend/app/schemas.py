from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, EmailStr, Field


class Setbacks(BaseModel):
    f: float = 5.0
    r: float = 4.0
    l: float = 3.0
    rt: float = 3.0


class PlanRequirements(BaseModel):
    plot_width: float = Field(30.0, ge=15.0, le=300.0)
    plot_depth: float = Field(50.0, ge=20.0, le=300.0)
    unit: Literal["ft", "m"] = "ft"
    facing: Literal["N", "E", "S", "W"] = "E"
    floors: int = Field(1, ge=1, le=3)
    bedrooms: int = Field(2, ge=1, le=6)
    bathrooms: int = Field(2, ge=1, le=6)
    kitchen_type: Literal["open", "closed", "island"] = "closed"
    living_dining: Literal["combined", "separate"] = "combined"
    pooja: bool = True
    study: bool = False
    balcony: bool = True
    parking: int = Field(1, ge=0, le=3)
    garden: bool = True
    style: Literal["Modern", "Traditional", "Minimalist", "Colonial"] = "Modern"
    setbacks: Optional[Setbacks] = None
    vastu: bool = True
    budget: Optional[float] = None
    title: Optional[str] = None


class PlanValidateRequest(BaseModel):
    plan: dict[str, Any]


class PlanCostRequest(BaseModel):
    plan: dict[str, Any]
    region: str = "metro"
    currency: Literal["INR", "USD", "EUR"] = "INR"


class CopilotRequest(BaseModel):
    plan: dict[str, Any]
    message: str
    requirements: Optional[dict[str, Any]] = None


class CopilotResponse(BaseModel):
    reply: str
    updated_plan: Optional[dict[str, Any]] = None
    needs_redraw: bool = False
    credits_used: int = 0
    intent: str = "info"
    compliance: Optional[dict[str, Any]] = None
    vastu: Optional[dict[str, Any]] = None
    cost: Optional[dict[str, Any]] = None


class SavePlanRequest(BaseModel):
    title: str = "Untitled Residence"
    requirements_json: dict[str, Any] = Field(default_factory=dict)
    plan_json: dict[str, Any]


class PlanOut(BaseModel):
    id: int
    title: str
    requirements_json: dict[str, Any]
    plan_json: dict[str, Any]
    score: float
    vastu_score: float
    cost: float
    share_id: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RegisterRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=4, max_length=120)
    guest_id: Optional[str] = None


class LoginRequest(BaseModel):
    email: EmailStr
    password: str
    guest_id: Optional[str] = None


class UserOut(BaseModel):
    id: int
    name: str
    email: str
    credits: int

    class Config:
        from_attributes = True


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut
