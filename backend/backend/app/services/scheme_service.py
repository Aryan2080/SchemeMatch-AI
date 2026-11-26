from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models.scheme import Scheme, SchemeVersion, SchemeSource, SchemeDocumentRequirement, SchemeStatus, SchemeLevel, SchemeCategory
from app.schemas.scheme import SchemeCreate, SchemeFilterParams

class SchemeService:
    @staticmethod
    def get_schemes(
        db: Session,
        skip: int = 0,
        limit: int = 100,
        filters: Optional[SchemeFilterParams] = None
    ) -> List[Scheme]:
        query = db.query(Scheme)

        if filters:
            if filters.scheme_level:
                query = query.filter(Scheme.scheme_level == filters.scheme_level)
            if filters.state_code and filters.state_code != "ALL":
                query = query.filter(or_(Scheme.state_code == "ALL", Scheme.state_code == filters.state_code))
            if filters.scheme_category:
                query = query.filter(Scheme.scheme_category == filters.scheme_category)
            if filters.search:
                term = f"%{filters.search.lower()}%"
                query = query.filter(
                    or_(
                        Scheme.official_scheme_name.ilike(term),
                        Scheme.scheme_code.ilike(term),
                        Scheme.short_description.ilike(term),
                        Scheme.ministry_department.ilike(term),
                        Scheme.target_beneficiary.ilike(term)
                    )
                )

        return query.offset(skip).limit(limit).all()

    @staticmethod
    def get_scheme_by_id(db: Session, scheme_id: int) -> Optional[Scheme]:
        return db.query(Scheme).filter(Scheme.id == scheme_id).first()

    @staticmethod
    def get_scheme_by_code(db: Session, scheme_code: str) -> Optional[Scheme]:
        return db.query(Scheme).filter(Scheme.scheme_code == scheme_code).first()

    @staticmethod
    def get_active_scheme_version(db: Session, scheme_id: int) -> Optional[SchemeVersion]:
        return db.query(SchemeVersion).filter(
            SchemeVersion.scheme_id == scheme_id,
            SchemeVersion.is_active == True
        ).first()

    @staticmethod
    def create_scheme(db: Session, scheme_in: SchemeCreate) -> Scheme:
        scheme = Scheme(
            scheme_code=scheme_in.scheme_code,
            official_scheme_name=scheme_in.official_scheme_name,
            short_description=scheme_in.short_description,
            ministry_department=scheme_in.ministry_department,
            implementing_agency=scheme_in.implementing_agency,
            scheme_level=scheme_in.scheme_level,
            state_code=scheme_in.state_code,
            target_beneficiary=scheme_in.target_beneficiary,
            scheme_category=scheme_in.scheme_category,
            benefit_description=scheme_in.benefit_description,
            benefit_minimum=scheme_in.benefit_minimum,
            benefit_maximum=scheme_in.benefit_maximum,
            subsidy_percentage=scheme_in.subsidy_percentage,
            application_process=scheme_in.application_process,
            application_url=str(scheme_in.application_url),
            official_information_url=str(scheme_in.official_information_url),
            scheme_status=scheme_in.scheme_status,
        )
        db.add(scheme)
        db.commit()
        db.refresh(scheme)

        # Create initial Version 1.0.0
        version = SchemeVersion(
            scheme_id=scheme.id,
            version_string="1.0.0",
            is_active=True,
            changelog="Initial created scheme version."
        )
        db.add(version)
        db.commit()
        db.refresh(version)

        # Add Sources
        if scheme_in.sources:
            for s in scheme_in.sources:
                src = SchemeSource(
                    scheme_id=scheme.id,
                    source_title=s.source_title,
                    source_url=str(s.source_url),
                    guideline_clause_reference=s.guideline_clause_reference,
                    publication_date=s.publication_date,
                    verified_by=s.verified_by,
                    source_notes=s.source_notes,
                )
                db.add(src)

        # Add Documents
        if scheme_in.documents:
            for d in scheme_in.documents:
                doc = SchemeDocumentRequirement(
                    scheme_id=scheme.id,
                    document_name=d.document_name,
                    is_mandatory=d.is_mandatory,
                    issuing_authority=d.issuing_authority,
                    description=d.description,
                )
                db.add(doc)

        db.commit()
        db.refresh(scheme)
        return scheme
