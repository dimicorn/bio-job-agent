import hashlib
import json
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    category: str = Field(min_length=1)
    fact: str = Field(min_length=1)
    evidence: str = Field(min_length=1, description="Verbatim supporting excerpt from resume")


class Regions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    uk: bool = False
    london: bool = True
    slough: bool = False
    stevenage: bool = False
    uxbridge: bool = False
    cambridge: bool = False
    oxford: bool = False


class Eligibility(BaseModel):
    """Facts entered and reviewed by the person, never extracted from a CV."""

    model_config = ConfigDict(extra="forbid")
    reviewed: bool = False
    right_to_work_uk: bool | None = None
    needs_sponsorship: bool | None = None
    notice_period: str | None = None
    other: list[str] = []


class CandidateProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    city: str = ""
    linkedin: str = ""
    github: str = ""
    website: str = ""
    name_evidence: str = ""
    reviewed: bool = False
    resume_hash: str | None = None
    extraction_version: str | None = None
    facts: list[Fact] = []
    uncertainties: list[str] = []
    specialties: list[str] = []
    target_titles: list[str]
    regions: Regions = Regions()
    include_unknown_location: bool = True
    eligibility: Eligibility = Eligibility()


def load_profile(path: Path) -> CandidateProfile:
    return CandidateProfile.model_validate(yaml.safe_load(path.read_text()))


def import_profile(conn, profile: CandidateProfile) -> int:
    payload = json.dumps(profile.model_dump(), sort_keys=True)
    digest = hashlib.sha256(payload.encode()).hexdigest()
    conn.execute(
        "INSERT OR IGNORE INTO candidate_profiles(content_hash, payload) VALUES (?, ?)",
        (digest, payload),
    )
    return conn.execute(
        "SELECT id FROM candidate_profiles WHERE content_hash=?", (digest,)
    ).fetchone()[0]


def require_name(profile: CandidateProfile) -> None:
    if not profile.name.strip() or profile.name.strip().casefold() == "example candidate":
        raise ValueError(
            "Set your name in the candidate profile before generating materials or filling forms"
        )
