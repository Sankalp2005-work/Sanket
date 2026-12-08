"""Idempotent seed script for Phase 3 core reference data.

Seeds:
- 10 departments under domain='jansunwai_1076'
- 5 UP demo districts (LGD codes marked PLACEHOLDER_LGD_* until verified)
- 12 blocks (2-3 per district, LGD codes marked PLACEHOLDER_LGD_*)
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.models import Block, Department, District

DEPARTMENTS_DATA = [
    {
        "name": "UP Jal Nigam / Water Supply",
        "code": "JAL_NIGAM",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Public Works Department (PWD)",
        "code": "PWD_ROADS",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Electricity (UPPCL)",
        "code": "UPPCL_POWER",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Medical & Health Services",
        "code": "HEALTH_CMO",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Basic & Secondary Education",
        "code": "EDUCATION_BSA",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Revenue & Land Records",
        "code": "REVENUE_DM",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "UP Police (Law & Order)",
        "code": "POLICE_UP",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Social Welfare (Pensions & Scholarships)",
        "code": "SOCIAL_WELFARE",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Urban Local Bodies (Nagar Nigam / Palika)",
        "code": "NAGAR_NIGAM",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
    {
        "name": "Rural Development (PM Awas, MGNREGA, Panchayat)",
        "code": "RURAL_DEV",
        "domain": "jansunwai_1076",
        "taxonomy_version": "1.0",
    },
]

# NOTE: LGD codes are explicitly marked PLACEHOLDER_LGD_* and must be replaced
# with verified lgdirectory.gov.in codes before the live hackathon demo.
DISTRICTS_AND_BLOCKS = [
    {
        "name": "Lucknow",
        "lgd_code": "PLACEHOLDER_LGD_DIST_LKO",
        "blocks": [
            {"name": "Bakshi Ka Talab", "lgd_code": "PLACEHOLDER_LGD_BLK_LKO_BKT"},
            {"name": "Chinhat", "lgd_code": "PLACEHOLDER_LGD_BLK_LKO_CHN"},
            {"name": "Sarojini Nagar", "lgd_code": "PLACEHOLDER_LGD_BLK_LKO_SRJ"},
        ],
    },
    {
        "name": "Varanasi",
        "lgd_code": "PLACEHOLDER_LGD_DIST_VNS",
        "blocks": [
            {"name": "Kashi Vidyapeeth", "lgd_code": "PLACEHOLDER_LGD_BLK_VNS_KVP"},
            {"name": "Chiraigaon", "lgd_code": "PLACEHOLDER_LGD_BLK_VNS_CHR"},
        ],
    },
    {
        "name": "Sultanpur",
        "lgd_code": "PLACEHOLDER_LGD_DIST_SLN",
        "blocks": [
            {"name": "Kurebhar", "lgd_code": "PLACEHOLDER_LGD_BLK_SLN_KRB"},
            {"name": "Jaisinghpur", "lgd_code": "PLACEHOLDER_LGD_BLK_SLN_JSP"},
            {"name": "Lambhua", "lgd_code": "PLACEHOLDER_LGD_BLK_SLN_LMB"},
        ],
    },
    {
        "name": "Gorakhpur",
        "lgd_code": "PLACEHOLDER_LGD_DIST_GKP",
        "blocks": [
            {"name": "Chargawan", "lgd_code": "PLACEHOLDER_LGD_BLK_GKP_CHG"},
            {"name": "Pipraich", "lgd_code": "PLACEHOLDER_LGD_BLK_GKP_PPR"},
        ],
    },
    {
        "name": "Chitrakoot",
        "lgd_code": "PLACEHOLDER_LGD_DIST_CKT",
        "blocks": [
            {"name": "Karwi", "lgd_code": "PLACEHOLDER_LGD_BLK_CKT_KRW"},
            {"name": "Mau", "lgd_code": "PLACEHOLDER_LGD_BLK_CKT_MAU"},
        ],
    },
]


def seed_reference_data(session: Session) -> dict[str, int]:
    """Idempotently seed departments, districts, and blocks. Returns total counts."""
    for dept in DEPARTMENTS_DATA:
        existing = session.execute(
            select(Department).where(
                Department.domain == dept["domain"],
                Department.code == dept["code"],
            )
        ).scalar_one_or_none()
        if existing is None:
            session.add(Department(**dept))

    session.flush()

    for dist_data in DISTRICTS_AND_BLOCKS:
        district = session.execute(
            select(District).where(District.lgd_code == dist_data["lgd_code"])
        ).scalar_one_or_none()
        if district is None:
            district = District(
                name=dist_data["name"],
                lgd_code=dist_data["lgd_code"],
                state="Uttar Pradesh",
            )
            session.add(district)
            session.flush()

        for blk_data in dist_data["blocks"]:
            existing_blk = session.execute(
                select(Block).where(Block.lgd_code == blk_data["lgd_code"])
            ).scalar_one_or_none()
            if existing_blk is None:
                session.add(
                    Block(
                        district_id=district.id,
                        name=blk_data["name"],
                        lgd_code=blk_data["lgd_code"],
                    )
                )

    session.commit()

    dept_count = (
        session.query(Department)
        .filter(Department.domain == "jansunwai_1076")
        .count()
    )
    dist_count = session.query(District).count()
    blk_count = session.query(Block).count()
    return {
        "departments": dept_count,
        "districts": dist_count,
        "blocks": blk_count,
    }


def main() -> None:
    session_factory = get_session_factory()
    with session_factory() as session:
        counts = seed_reference_data(session)
    print(f"Seed complete: {counts}")


if __name__ == "__main__":
    main()
