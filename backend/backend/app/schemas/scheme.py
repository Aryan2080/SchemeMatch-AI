from datetime import datetime, date
from typing import Optional, List
from pydantic import BaseModel, HttpUrl
from app.models.scheme import SchemeLevel, SchemeCategory, SchemeStatus

class SchemeSourceBase(BaseModel):
    source_title: str
    source_url: str
    guideline_clause_reference: Optional[str] = None
    publication_date: Optional[date] = None
    verified_by: Optional[str] = "SchemeMatch Research Team"
    source_notes: Optional[str] = None

class SchemeSourceOut(SchemeSourceBase):
    id: int
    scheme_id: int
    last_verified_at: datetime

    class Config:
        from_attributes = True

class SchemeDocumentRequirementBase(BaseModel):
    document_name: str
    is_mandatory: bool = True
    issuing_authority: Optional[str] = None
    description: Optional[str] = None

class SchemeDocumentRequirementOut(SchemeDocumentRequirementBase):
    id: int
    scheme_id: int

    class Config:
        from_attributes = True

class SchemeVersionOut(BaseModel):
    id: int
    scheme_id: int
    version_string: str
    is_active: bool
    effective_date: date
    expiry_date: Optional[date] = None
    changelog: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

class SchemeBase(BaseModel):
    scheme_code: str
    official_scheme_name: str
    short_description: str
    ministry_department: str
    implementing_agency: str
    scheme_level: SchemeLevel = SchemeLevel.CENTRAL
    state_code: str = "ALL"
    target_beneficiary: str
    scheme_category: SchemeCategory
    benefit_description: str
    benefit_minimum: Optional[float] = None
    benefit_maximum: Optional[float] = None
    subsidy_percentage: Optional[float] = None
    application_process: str
    application_url: str
    official_information_url: str
    scheme_status: SchemeStatus = SchemeStatus.ACTIVE

class SchemeCreate(SchemeBase):
    sources: Optional[List[SchemeSourceBase]] = None
    documents: Optional[List[SchemeDocumentRequirementBase]] = None

class SchemeOut(SchemeBase):
    id: int
    last_verified_at: datetime
    created_at: datetime
    updated_at: datetime
    versions: Optional[List[SchemeVersionOut]] = None
    sources: Optional[List[SchemeSourceOut]] = None
    documents: Optional[List[SchemeDocumentRequirementOut]] = None

    class Config:
        from_attributes = True

class SchemeFilterParams(BaseModel):
    scheme_level: Optional[SchemeLevel] = None
    state_code: Optional[str] = None
    scheme_category: Optional[SchemeCategory] = None
    search: Optional[str] = None
    target_beneficiary: Optional[str] = None
