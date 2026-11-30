from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel, Field

from .models import Profile


class Costs(BaseModel):
    # Explicit planning assumptions, not quotes from a repair shop or platform.
    travel_cents: int = Field(default=1000, ge=0)
    shipping_cents: int = Field(default=500, ge=0)
    time_cents: int = Field(default=1000, ge=0)
    risk_reserve_cents: int = Field(default=1500, ge=0)
    buy_fee_pct: float = Field(default=0, ge=0, le=100)
    sell_fee_pct: float = Field(default=0, ge=0, le=100)
    cars_inspection_cents: int = Field(default=10000, ge=0)
    cars_reserve_cents: int = Field(default=50000, ge=0)


class Settings(BaseModel):
    profiles: list[Profile] = Field(default_factory=list)
    # Explicit opt-in; robots.txt is also checked by the transport.
    enabled_sources: list[str] = Field(default_factory=list)
    domain_interval_seconds: int = Field(default=120, ge=120, le=86400)
    min_comparables: int = Field(default=8, ge=3)
    history_days: int = Field(default=45, ge=1, le=365)
    quick_sale_factor: float = Field(default=0.85, gt=0, le=1)
    normal_sale_factor: float = Field(default=0.95, gt=0, le=1)
    summary_hour: int = Field(default=20, ge=0, le=23)
    costs: Costs = Field(default_factory=Costs)
    repair_catalog: dict = Field(default_factory=dict)
    user_agents: list[str] = Field(default_factory=lambda: ["DealSniperLT/0.1 (private listing monitor)"])
    proxy_env_names: list[str] = Field(default_factory=list)


def load_settings(path: str | None = None) -> Settings:
    load_dotenv(Path.cwd() / ".env")
    target = Path(path or os.getenv("CONFIG_PATH", "config.yaml"))
    return Settings.model_validate(yaml.safe_load(target.read_text(encoding="utf-8")))
