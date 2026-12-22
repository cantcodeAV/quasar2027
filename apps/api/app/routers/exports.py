from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Response
from sqlalchemy import case, func, select

from app.core.audit import append_audit, verify_chain
from app.core.security import SessionDep
from app.engines.exports import report_pdf, workbook
from app.engines.facts import VERIFIED
from app.engines.kpis import six_kpis
from app.models import Drive, EligibilityRuleVersion, SkillCatalog, Student, StudentSkill, Tenant
from app.routers.deps import Officer

router = APIRouter(prefix="/exports", tags=["exports"])
MEDIA = {
    "pdf": "application/pdf",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


@router.get("/naac-nirf", response_class=Response)
async def naac_nirf(
    officer: Officer, session: SessionDep, format: Literal["pdf", "xlsx"] = "pdf"
) -> Response:
    placed = func.count().filter(Student.offer_count > 0)
    pay = func.avg(Student.current_ctc_lpa).filter(Student.offer_count > 0)
    branches = [["Branch", "Students", "Placed", "Placement %", "Average LPA"]]
    higher = [["Branch", "Students", "Planning higher studies"]]
    for branch, n, got, average, studies in await session.execute(
        select(
            Student.branch, func.count(), placed, pay,
            func.count().filter(Student.higher_studies),
        ).group_by(Student.branch).order_by(Student.branch)
    ):  # fmt: skip
        average = round(float(average), 2) if average is not None else "No data"
        branches.append([branch, n, got, round(100 * got / n, 1), average])
        higher.append([branch, n, studies])

    band = case(
        (Student.current_ctc_lpa < 5, "Below 5 LPA"),
        (Student.current_ctc_lpa < 10, "5 to 10 LPA"),
        (Student.current_ctc_lpa < 15, "10 to 15 LPA"),
        else_="15 LPA and above",
    )
    lowest = func.min(Student.current_ctc_lpa)
    salaries = [["Salary band", "Students"]]
    for name, n in await session.execute(
        select(band, func.count()).where(Student.offer_count > 0).group_by(band).order_by(lowest)
    ):
        salaries.append([name, n])

    cohort = await session.scalar(select(func.count()).select_from(Student))
    coverage = [["Skill", "Verified students", "Share of cohort %"]]
    for name, n in await session.execute(
        select(SkillCatalog.name, func.count())
        .join(StudentSkill, StudentSkill.skill_id == SkillCatalog.id)
        .where(VERIFIED)
        .group_by(SkillCatalog.name)
        .order_by(func.count().desc(), SkillCatalog.name)
    ):
        coverage.append([name, n, round(100 * n / cohort, 1)])

    chain = await verify_chain(session, officer.tenant_id)
    checks = [["Item", "Rule version", "Result", "Lowest impact ratio"]]
    for drive, rule in await session.execute(
        select(Drive, EligibilityRuleVersion)
        .join(EligibilityRuleVersion, EligibilityRuleVersion.id == Drive.active_rule_version_id)
        .order_by(Drive.drive_date)
    ):
        status = (rule.fairness_json or {}).get("status", "NOT_COMPUTED").replace("_", " ")
        ratio = "Undefined" if rule.four_fifths_ratio is None else float(rule.four_fifths_ratio)
        checks.append([drive.company_name, rule.version_tag, status, ratio])
    checks.append(
        ["Audit chain", f"{chain.entries_checked} entries",
         "VALID" if chain.valid else "BROKEN", "Not applicable"]
    )  # fmt: skip

    kpis = [["KPI", "Value", "Meaning"]]
    for k in await six_kpis(session):
        value = "No data" if k["value"] is None else f"{k['value']} {k['unit']}"
        kpis.append([k["label"], value, k["meaning"]])

    sheets = {
        "KPI Summary": kpis,
        "Branch Outcomes": branches,
        "Salary Bands": salaries,
        "Higher Studies": higher,
        "Verified Skill Coverage": coverage,
        "Fairness and Audit": checks,
    }
    tenant = await session.get(Tenant, officer.tenant_id)
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    if format == "xlsx":
        content = workbook(sheets)
    else:
        notes = [
            "Computed live from VeriPlace records. Demo data is synthetic.",
            "This is a working summary, not an official NAAC or NIRF submission form.",
        ]
        content = report_pdf(tenant.name, f"{now:%d %b %Y, %H:%M} IST", notes, sheets)
    await append_audit(
        session, tenant_id=officer.tenant_id, action_type="REPORT_EXPORTED",
        entity_type="report", entity_id=f"naac-nirf.{format}", actor_user_id=officer.id,
        actor_role=officer.role,
    )  # fmt: skip
    name = f"naac-nirf-{now:%Y-%m-%d}.{format}"
    return Response(
        content,
        media_type=MEDIA[format],
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
