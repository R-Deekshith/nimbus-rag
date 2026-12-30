from __future__ import annotations

from services.rag_service import _has_lexical_evidence, _rare_query_terms


def test_rare_term_gate_rejects_intern_leave_false_matches():
    corpus = [
        "Employee handbook guidance for ordinary work processes." for _ in range(10)
    ] + ["Travel claims must be submitted within 30 days with receipts."]
    query = "How many leave days are available to interns?"
    rare = _rare_query_terms(query, corpus)
    assert rare is not None
    assert not _has_lexical_evidence(
        query, corpus[-1], rare_terms=rare, score=0.2957
    )


def test_rare_term_gate_keeps_laptop_sop_and_rejects_handbook_collision():
    corpus = [
        "Generic employee handbook section about ordinary workplace guidance."
        for _ in range(10)
    ] + [
        (
            "Report a lost or stolen laptop to the IT helpdesk within 2 hours. "
            "IT locks the account and wipes the device remotely. MFA is mandatory."
        )
    ]
    query = "What should an employee do if their laptop is lost or stolen?"
    rare = _rare_query_terms(query, corpus)
    assert rare is not None
    assert _has_lexical_evidence(query, corpus[-1], rare_terms=rare, score=0.68)
    assert not _has_lexical_evidence(query, corpus[0], rare_terms=rare, score=0.32)


def test_rare_term_gate_keeps_learning_budget_chunk_only():
    filler = "This section describes expectations on learning at the company."
    evidence = "The annual learning budget is INR 25,000 per employee; unused amounts lapse on 31 March."
    corpus = [filler for _ in range(10)] + [evidence]
    query = "What is the employee learning budget and when does it expire?"
    rare = _rare_query_terms(query, corpus)
    assert rare is not None
    assert _has_lexical_evidence(query, evidence, rare_terms=rare, score=0.4271)
    assert not _has_lexical_evidence(query, filler, rare_terms=rare, score=0.3285)


def test_declaration_is_normalized_to_declare_for_precise_gift_retrieval():
    corpus = [
        "Employees must declare any gift worth more than INR 2,000 within 5 working days.",
        "Gift cards are not refundable. Approved refunds are paid within 7 working days.",
    ] + ["Generic company information unrelated to gift approvals." for _ in range(10)]
    query = "What is the gift declaration threshold and deadline?"
    rare = _rare_query_terms(query, corpus)
    assert rare is not None
    assert _has_lexical_evidence(query, corpus[0], rare_terms=rare, score=0.389)
    assert not _has_lexical_evidence(query, corpus[1], rare_terms=rare, score=0.3287)


def test_explicit_grade_query_excludes_other_grade_table_rows():
    query = "What are the G7 Tier 2 hotel, meals, and local travel limits?"
    corpus = [
        "G7, Tier 2 Hotel 6400 Meals 1450 Local travel 1020",
        "G12, Tier 2 Hotel 9900 Meals 2200 Local travel 1520",
    ] + ["Generic company document text." for _ in range(10)]
    rare = _rare_query_terms(query, corpus)
    assert rare is not None
    assert _has_lexical_evidence(query, corpus[0], rare_terms=rare, score=0.5755)
    assert not _has_lexical_evidence(query, corpus[1], rare_terms=rare, score=0.4797)


def test_supplier_schedule_query_does_not_cite_generic_late_delivery_contract():
    corpus = [
        "Supplier email: deliveries arrive every Tuesday and Friday.",
        "Vendor agreement: late delivery penalty is 2 percent per week.",
    ] + ["Generic company document text." for _ in range(10)]
    query = "When are supplier deliveries?"
    rare = _rare_query_terms(query, corpus)
    assert rare is not None
    assert _has_lexical_evidence(query, corpus[0], rare_terms=rare, score=0.5519)
    assert not _has_lexical_evidence(query, corpus[1], rare_terms=rare, score=0.4845)
