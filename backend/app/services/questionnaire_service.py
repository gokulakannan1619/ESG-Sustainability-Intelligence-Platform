from __future__ import annotations

import io
from typing import Any

import pandas as pd
from werkzeug.datastructures import FileStorage

from app.exceptions.handlers import AppError, NotFoundError
from app.extensions import db
from app.models.documents import Document, Evidence
from app.models.esg_governance import Approval, AuditLog, Conflict
from app.models.identity import Company, User
from app.models.questionnaires import Answer, Question, Questionnaire
from app.services.document_service import search_evidence_records

QUESTION_TEXT_HINTS = (
    "question_text",
    "question text",
    "question",
    "disclosure",
    "prompt",
    "requirement",
    "inquiry",
    "text",
    "item",
)
CODE_HINTS = ("code", "id", "ref", "number", "no")
CATEGORY_HINTS = ("category", "pillar", "esg", "domain", "topic")


def _detect_column(columns: list[str], hints: tuple[str, ...]) -> str | None:
    lowered = {col: str(col).strip().lower() for col in columns}
    for hint in hints:
        for orig, low in lowered.items():
            if hint == low:
                return orig
    for hint in hints:
        for orig, low in lowered.items():
            if hint in low:
                return orig
    return None


def classify_esg_category(text: str, raw_category: str | None = None) -> str:
    if raw_category:
        low = raw_category.strip().lower()
        if "env" in low or "climate" in low or "ghg" in low or "water" in low or "energy" in low:
            return "Environmental"
        if "soc" in low or "emp" in low or "safety" in low or "human" in low or "train" in low:
            return "Social"
        if "gov" in low or "board" in low or "ethic" in low or "corrupt" in low or "risk" in low:
            return "Governance"

    t = text.lower()
    if any(
        k in t
        for k in (
            "scope 1",
            "scope 2",
            "scope 3",
            "emission",
            "energy",
            "water",
            "waste",
            "ghg",
            "carbon",
        )
    ):
        return "Environmental"
    if any(
        k in t
        for k in ("employee", "gender", "training", "safety", "ltifr", "turnover", "human rights")
    ):
        return "Social"
    if any(
        k in t
        for k in ("board", "anti-corruption", "ethics", "whistleblower", "data protection", "risk")
    ):
        return "Governance"
    return "Environmental"


def serialize_questionnaire(qn: Questionnaire) -> dict[str, Any]:
    answered = (
        db.session.query(Answer)
        .join(Question, Answer.question_id == Question.id)
        .filter(
            Question.questionnaire_id == qn.id,
            Answer.status.notin_(["Not Started", "Not Found"]),
        )
        .count()
    )
    return {
        "id": qn.id,
        "company_id": qn.company_id,
        "title": qn.title,
        "reporting_year": qn.reporting_year,
        "source_filename": qn.source_filename,
        "total_questions": qn.total_questions,
        "answered_questions": answered,
        "status": qn.status,
        "created_at": qn.created_at.isoformat(),
    }


def list_questionnaires(company_id: str | None = None) -> list[dict[str, Any]]:
    query = db.session.query(Questionnaire)
    if company_id:
        query = query.filter_by(company_id=company_id)
    rows = query.order_by(Questionnaire.created_at.desc()).all()
    return [serialize_questionnaire(q) for q in rows]


def create_questionnaire(company_id: str, title: str, reporting_year: int) -> dict[str, Any]:
    if not db.session.get(Company, company_id):
        raise NotFoundError(f"Company {company_id} not found")
    qn = Questionnaire(
        company_id=company_id,
        title=title.strip(),
        reporting_year=reporting_year,
        status="draft",
        total_questions=0,
    )
    db.session.add(qn)
    db.session.commit()
    return serialize_questionnaire(qn)


def import_questionnaire_file(
    file: FileStorage, company_id: str, reporting_year: int, title: str | None = None
) -> dict[str, Any]:
    """Import CSV/Excel questionnaire using semantic column detection (no fixed column names)."""
    if not db.session.get(Company, company_id):
        raise NotFoundError(f"Company {company_id} not found")
    if not file.filename:
        raise AppError("Missing filename", status_code=400)

    raw = file.read()
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext == "csv":
        df = pd.read_csv(io.BytesIO(raw))
    elif ext in ("xlsx", "xls"):
        df = pd.read_excel(io.BytesIO(raw))
    else:
        raise AppError("Questionnaire import supports .csv, .xlsx, or .xls", status_code=400)

    if df.empty:
        raise AppError("Imported questionnaire file contains no rows", status_code=400)

    cols = [str(c) for c in df.columns]
    q_col = _detect_column(cols, QUESTION_TEXT_HINTS)
    if not q_col:
        # Fallback to widest string column
        q_col = max(cols, key=lambda c: df[c].astype(str).str.len().mean())

    code_col = _detect_column(cols, CODE_HINTS)
    cat_col = _detect_column(cols, CATEGORY_HINTS)

    qn = Questionnaire(
        company_id=company_id,
        title=title or file.filename.rsplit(".", 1)[0],
        reporting_year=reporting_year,
        source_filename=file.filename,
        status="imported",
        total_questions=0,
    )
    db.session.add(qn)
    db.session.flush()

    count = 0
    for idx, row in df.iterrows():
        q_text = str(row.get(q_col, "")).strip()
        if not q_text or q_text.lower() == "nan":
            continue
        code_val = (
            str(row.get(code_col, "")).strip()
            if code_col and str(row.get(code_col, "")).strip().lower() != "nan"
            else f"Q-{idx + 1:04d}"
        )
        raw_cat = str(row.get(cat_col, "")).strip() if cat_col else None
        category = classify_esg_category(q_text, raw_cat)

        question = Question(
            questionnaire_id=qn.id,
            question_code=code_val[:64],
            question_text=q_text,
            category=category,
        )
        db.session.add(question)
        db.session.flush()

        db.session.add(
            Answer(
                question_id=question.id,
                answer_text="",
                status="Not Started",
                reporting_period=f"FY {reporting_year}",
            )
        )
        count += 1

    qn.total_questions = count
    db.session.commit()
    return serialize_questionnaire(qn)


def list_questions(questionnaire_id: str, page: int = 1, page_size: int = 25) -> dict[str, Any]:
    qn = db.session.get(Questionnaire, questionnaire_id)
    if not qn:
        raise NotFoundError(f"Questionnaire {questionnaire_id} not found")

    query = db.session.query(Question).filter_by(questionnaire_id=questionnaire_id)
    total = query.count()
    questions = (
        query.order_by(Question.question_code.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    doc_names = {d.id: d.filename for d in db.session.query(Document).all()}
    items: list[dict[str, Any]] = []
    for q in questions:
        ans = db.session.query(Answer).filter_by(question_id=q.id).first()
        ev_records: list[dict[str, Any]] = []
        if ans and ans.evidence_ids_json:
            evs = db.session.query(Evidence).filter(Evidence.id.in_(ans.evidence_ids_json)).all()
            ev_records = [
                {
                    "id": ev.id,
                    "document_id": ev.document_id or "",
                    "document_name": doc_names.get(ev.document_id or "", "Source"),
                    "source_type": ev.source_type,
                    "excerpt": ev.excerpt,
                    "page_number": ev.page_number,
                    "paragraph_ref": ev.paragraph_ref,
                    "excel_sheet": ev.excel_sheet,
                    "cell_ref": ev.cell_ref,
                    "source_url": ev.source_url,
                    "reporting_year": ev.reporting_year,
                    "facility_name": None,
                    "is_primary": ev.is_primary,
                    "duplicate_of_id": ev.duplicate_of_id,
                    "relevance_score": None,
                }
                for ev in evs
            ]

        items.append(
            {
                "id": ans.id if ans else q.id,
                "questionnaire_id": qn.id,
                "question_code": q.question_code,
                "question_text": q.question_text,
                "category": q.category,
                "mapped_metric": q.mapped_metric,
                "answer_text": ans.answer_text if ans else "",
                "status": ans.status if ans else "Not Started",
                "reporting_period": ans.reporting_period if ans else f"FY {qn.reporting_year}",
                "confidence": ans.confidence if ans else None,
                "verification_status": ans.verification_status if ans else "Pending",
                "reviewer_status": ans.reviewer_status if ans else "Pending",
                "rejection_reason": ans.rejection_reason if ans else None,
                "evidence": ev_records,
                "calculation_id": ans.calculation_id if ans else None,
                "has_conflict": ans.has_conflict if ans else False,
            }
        )

    return {"items": items, "total": total, "page": page, "page_size": page_size}


def _match_company_metrics(
    question_text: str,
    metrics: list[Any],
    calculations: list[Any],
) -> tuple[list[Any], list[Any]]:
    q_lower = question_text.lower()
    keyword_map = [
        (("scope 1", "direct ghg", "stationary combustion"), "scope 1"),
        (("scope 2", "location-based", "market-based", "indirect ghg"), "scope 2"),
        (("electricity", "grid", "energy", "mwh", "kwh"), "electricity"),
        (("water", "withdraw", "effluent"), "water"),
        (("waste", "landfill", "recycl"), "waste"),
        (("refrigerant", "r-134a", "r-410a", "hvac"), "refrigerant"),
        (("diesel", "backup gen", "fuel"), "diesel"),
    ]
    matched_metrics: list[Any] = []
    matched_calcs: list[Any] = []
    for triggers, target in keyword_map:
        if any(t in q_lower for t in triggers):
            for m in metrics:
                if target in m.metric_name.lower() and m not in matched_metrics:
                    matched_metrics.append(m)
            for c in calculations:
                if target in c.scope.lower() or target in c.category.lower():
                    if c not in matched_calcs:
                        matched_calcs.append(c)
    return matched_metrics, matched_calcs


def auto_fill_questionnaire(questionnaire_id: str) -> dict[str, Any]:
    """Ground every question in company metrics, calculations, and Hybrid RAG evidence."""
    from app.models.documents import ExtractedMetric
    from app.models.esg_governance import Calculation

    qn = db.session.get(Questionnaire, questionnaire_id)
    if not qn:
        raise NotFoundError(f"Questionnaire {questionnaire_id} not found")

    open_conflicts = {
        c.metric_name.lower()
        for c in db.session.query(Conflict).filter_by(company_id=qn.company_id, status="Open").all()
    }
    company_metrics = (
        db.session.query(ExtractedMetric)
        .filter_by(company_id=qn.company_id, reporting_year=qn.reporting_year)
        .order_by(ExtractedMetric.created_at.desc())
        .all()
    )
    company_calcs = (
        db.session.query(Calculation)
        .filter_by(company_id=qn.company_id, reporting_year=qn.reporting_year)
        .order_by(Calculation.created_at.desc())
        .all()
    )
    doc_names = {
        d.id: d.filename
        for d in db.session.query(Document).filter_by(company_id=qn.company_id).all()
    }

    questions = db.session.query(Question).filter_by(questionnaire_id=questionnaire_id).all()
    filled = 0
    not_found = 0

    for q in questions:
        ans = db.session.query(Answer).filter_by(question_id=q.id).first()
        if not ans:
            ans = Answer(question_id=q.id, reporting_period=f"FY {qn.reporting_year}")
            db.session.add(ans)

        matched_metrics, matched_calcs = _match_company_metrics(
            q.question_text, company_metrics, company_calcs
        )

        matches = search_evidence_records(
            query_text=q.question_text,
            company_id=qn.company_id,
            year=qn.reporting_year,
        )
        primary_matches = [m for m in matches if m.get("is_primary", True)]
        primary_matches.sort(key=lambda m: 0 if m.get("source_type") == "document" else 1)

        if not primary_matches and matched_metrics:
            metric_doc_ids = {m.document_id for m in matched_metrics if m.document_id}
            ev_rows = (
                db.session.query(Evidence)
                .filter(
                    Evidence.company_id == qn.company_id,
                    Evidence.document_id.in_(metric_doc_ids),
                )
                .all()
                if metric_doc_ids
                else []
            )
            for ev in ev_rows:
                primary_matches.append(
                    {
                        "id": ev.id,
                        "document_id": ev.document_id or "",
                        "document_name": doc_names.get(ev.document_id or "", "Source Document"),
                        "source_type": ev.source_type,
                        "excerpt": ev.excerpt,
                        "page_number": ev.page_number,
                        "excel_sheet": ev.excel_sheet,
                        "is_primary": ev.is_primary,
                        "relevance_score": 0.92,
                    }
                )

        if not primary_matches and not matched_metrics and not matched_calcs:
            ans.answer_text = ""
            ans.status = "Not Found"
            ans.evidence_ids_json = []
            ans.confidence = 0.0
            ans.verification_status = "Missing Evidence"
            _record_answer_audit(qn, q, ans, "QuestionnaireAutoFill")
            not_found += 1
            continue

        top = primary_matches[:3]
        citations = [
            f"[{m['document_name']} · Page {m['page_number'] or m.get('excel_sheet') or 'N/A'}]"
            for m in top
        ]
        answer_parts: list[str] = []
        if matched_metrics:
            primary_m = matched_metrics[0]
            q.mapped_metric = primary_m.metric_name
            m_doc = doc_names.get(primary_m.document_id, "Verified Document")
            answer_parts.append(
                f"{primary_m.metric_name}: {primary_m.normalized_value:g} "
                f"{primary_m.normalized_unit} (FY {qn.reporting_year}, from {m_doc})."
            )
        if matched_calcs:
            primary_c = matched_calcs[0]
            ans.calculation_id = primary_c.id
            answer_parts.append(
                f"Deterministic {primary_c.scope} Calculation: "
                f"{primary_c.result_tco2e:g} tCO2e "
                f"[{primary_c.factor_source} {primary_c.factor_version}]."
            )
        if not answer_parts and top:
            answer_parts.extend(m["excerpt"][:280].strip() for m in top)

        ans.answer_text = " ".join(answer_parts) + (
            f"\n\nSources: {'; '.join(citations)}" if citations else ""
        )
        ans.evidence_ids_json = [m["id"] for m in top]
        ans.source_refs_json = [
            {"document_id": m["document_id"], "citation": c}
            for m, c in zip(top, citations, strict=False)
        ]
        ans.confidence = top[0].get("relevance_score") if top else 0.9
        has_conflict = any(m_name in q.question_text.lower() for m_name in open_conflicts)
        ans.has_conflict = has_conflict
        ans.status = "Conflict Detected" if has_conflict else "Pending Review"
        ans.verification_status = "Conflict" if has_conflict else "Pending Review"
        _record_answer_audit(qn, q, ans, "QuestionnaireAutoFill")
        filled += 1

    qn.status = "auto_filled"
    db.session.commit()
    return {"questionnaire_id": qn.id, "filled": filled, "not_found": not_found}


def _record_answer_audit(
    questionnaire: Questionnaire,
    question: Question,
    answer: Answer,
    agent_task: str,
    reviewer_name: str | None = None,
) -> None:
    from app.models.agents import WorkflowRun
    from app.models.documents import ExtractedMetric
    from app.models.esg_governance import Calculation

    evidence_ids = answer.evidence_ids_json or []
    evidence_rows = (
        db.session.query(Evidence)
        .filter(Evidence.company_id == questionnaire.company_id, Evidence.id.in_(evidence_ids))
        .all()
        if evidence_ids
        else []
    )
    evidence_by_id = {evidence.id: evidence for evidence in evidence_rows}
    ordered_evidence = [evidence_by_id[eid] for eid in evidence_ids if eid in evidence_by_id]
    document_ids = {evidence.document_id for evidence in ordered_evidence if evidence.document_id}
    documents = (
        db.session.query(Document).filter(Document.id.in_(document_ids)).all()
        if document_ids
        else []
    )
    document_names = {document.id: document.filename for document in documents}

    sources: list[str] = []
    references: list[str] = []
    for evidence in ordered_evidence:
        src_name = (
            document_names.get(evidence.document_id or "")
            or (evidence.source_url or "").split("?")[0][:80]
            or "Evidence"
        )
        if src_name not in sources:
            sources.append(src_name)
        anchor = (
            f"Page {evidence.page_number}"
            if evidence.page_number
            else evidence.paragraph_ref or evidence.cell_ref or evidence.excel_sheet or "Section"
        )
        references.append(f"{src_name} · {anchor}")

    latest_wf = (
        db.session.query(WorkflowRun)
        .filter_by(company_id=questionnaire.company_id)
        .order_by(WorkflowRun.created_at.desc())
        .first()
    )
    calc_ref = answer.calculation_id
    if not calc_ref:
        latest_calc = (
            db.session.query(Calculation)
            .filter_by(
                company_id=questionnaire.company_id,
                reporting_year=questionnaire.reporting_year,
            )
            .order_by(Calculation.created_at.desc())
            .first()
        )
        if latest_calc:
            calc_ref = f"{latest_calc.scope}: {latest_calc.result_tco2e:.2f} tCO2e"

    metric_label = question.mapped_metric
    if not metric_label:
        q_lower = question.question_text.lower()
        metrics = (
            db.session.query(ExtractedMetric)
            .filter_by(
                company_id=questionnaire.company_id,
                reporting_year=questionnaire.reporting_year,
            )
            .all()
        )
        for m in metrics:
            if any(tok in q_lower for tok in m.metric_name.lower().split()[:2]):
                metric_label = f"{m.metric_name}: {m.normalized_value} {m.normalized_unit}"
                break

    db.session.add(
        AuditLog(
            company_id=questionnaire.company_id,
            workflow_id=latest_wf.id if latest_wf else None,
            question_id=question.id,
            agent_task=agent_task,
            source_document=", ".join(sources)[:255] or None,
            evidence_ref="; ".join(references)[:255] or None,
            extracted_metric=metric_label[:200] if metric_label else None,
            calculation_ref=calc_ref[:255] if calc_ref else None,
            verification_status=answer.verification_status,
            approval_status=answer.reviewer_status,
            reviewer_name=reviewer_name,
            final_answer_summary=answer.answer_text[:400],
        )
    )


def review_answer(
    answer_id: str,
    decision: str,
    reviewer_id: str | None = None,
    reason: str | None = None,
    updated_text: str | None = None,
) -> dict[str, Any]:
    ans = db.session.get(Answer, answer_id)
    if not ans:
        raise NotFoundError(f"Answer {answer_id} not found")
    if decision not in ("approve", "reject", "edit"):
        raise AppError(f"Unknown answer review decision: {decision}", status_code=400)

    if decision == "reject" and not (reason and reason.strip()):
        raise AppError("Rejection reason is mandatory", status_code=400)

    if updated_text is not None:
        ans.answer_text = updated_text
    if decision == "approve":
        ans.status = "Approved"
        ans.reviewer_status = "Approved"
        ans.verification_status = "Verified"
        ans.rejection_reason = None
    elif decision == "reject":
        ans.status = "Rejected"
        ans.reviewer_status = "Rejected"
        ans.rejection_reason = reason.strip() if reason else None

    if decision in ("approve", "reject", "edit"):
        q = db.session.get(Question, ans.question_id)
        qn = db.session.get(Questionnaire, q.questionnaire_id) if q else None
        reviewer = db.session.get(User, reviewer_id) if reviewer_id else None
        db.session.add(
            Approval(
                answer_id=ans.id,
                reviewer_id=reviewer_id,
                decision=decision.title(),
                reason=reason,
            )
        )
        if qn and q:
            _record_answer_audit(
                qn,
                q,
                ans,
                "HumanReview",
                reviewer.full_name if reviewer else None,
            )

    db.session.commit()
    return {"id": ans.id, "status": ans.status, "reviewer_status": ans.reviewer_status}
