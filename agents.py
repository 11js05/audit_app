import os
import json
from dotenv import load_dotenv
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

load_dotenv()

# ── Initialize the LLM (Groq + Llama 3) ──
llm = ChatGroq(
    api_key=os.getenv("GROQ_API_KEY"),
    model_name="llama-3.1-8b-instant",
    temperature=0
)

# ════════════════════════════════════════
# AGENT 1 — PARSER
# Takes raw OCR text → returns structured data
# ════════════════════════════════════════
def agent_parser(raw_text: str, doc_type: str) -> dict:
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a document parser for financial documents.
Extract structured information from the raw OCR text provided.
Return ONLY a valid JSON object with these fields:
{{
  "vendor_name": "company or person name",
  "doc_id": "invoice/receipt/order number",
  "date": "date on document",
  "total_amount": 0.00,
  "line_items": [
    {{"description": "item name", "quantity": 1, "unit_price": 0.00, "total": 0.00}}
  ],
  "tax": 0.00,
  "currency": "INR or USD etc"
}}
If a field is not found, use null. Return only JSON, no explanation."""),
        ("human", f"Document type: {doc_type}\n\nRaw text:\n{raw_text}")
    ])

    chain    = prompt | llm
    response = chain.invoke({})

    try:
        # Clean response and parse JSON
        text = response.content.strip()
        # Remove markdown code blocks if present
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception:
        return {"error": "Could not parse document", "raw_response": response.content}


# ════════════════════════════════════════
# AGENT 2 — AUDITOR
# Takes structured data → finds defects
# ════════════════════════════════════════
def agent_auditor(extracted_data: dict, doc_type: str, past_defect_count: int) -> dict:
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a financial auditor. 
Analyze the document data and check for these issues:
1. Price mismatches (unit price x quantity does not match line total)
2. Missing required fields (vendor name, date, total, doc ID)
3. Tax calculation errors
4. Duplicate or suspicious entries
5. Unreasonable amounts

Return ONLY a valid JSON object:
{{
  "status": "clean" or "defective" or "critical",
  "defect_count": 0,
  "defects": [
    {{"type": "defect type", "description": "what is wrong"}}
  ],
  "remarks": "overall summary"
}}
Status is 'critical' if past_defect_count is 3 or more.
Return only JSON, no explanation."""),
        ("human", f"""Document data: {json.dumps(extracted_data)}
Document type: {doc_type}
Past defects from this vendor: {past_defect_count}""")
    ])

    chain    = prompt | llm
    response = chain.invoke({})

    try:
        text = response.content.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception:
        return {
            "status": "defective",
            "defect_count": 1,
            "defects": [{"type": "parse error", "description": "Could not analyze document"}],
            "remarks": response.content
        }


# ════════════════════════════════════════
# AGENT 3 — ADVISOR
# Takes audit result → suggests email action
# ════════════════════════════════════════
def agent_advisor(audit_result: dict, vendor_name: str, past_defect_count: int) -> dict:
    prompt = ChatPromptTemplate.from_messages([
        ("system", """You are a financial communication advisor.
Based on the audit result, suggest the appropriate action and draft an email.

Rules:
- If status is 'clean': suggest releasing payment, draft a polite payment confirmation email
- If status is 'defective': suggest formal remarks, draft a professional email noting the issues
- If status is 'critical' or past defects >= 3: suggest last warning, draft a firm last warning email

Return ONLY a valid JSON object:
{{
  "action": "release_payment" or "formal_remarks" or "last_warning",
  "email_subject": "subject line here",
  "email_body": "full email body here",
  "reasoning": "why this action was chosen"
}}
Return only JSON, no explanation."""),
        ("human", f"""Vendor: {vendor_name}
Past defect count: {past_defect_count}
Audit result: {json.dumps(audit_result)}""")
    ])

    chain    = prompt | llm
    response = chain.invoke({})

    try:
        text = response.content.strip()
        text = text.replace("```json", "").replace("```", "").strip()
        return json.loads(text)
    except Exception:
        return {
            "action": "formal_remarks",
            "email_subject": "Audit Review Required",
            "email_body": "Please review the attached audit findings.",
            "reasoning": "Default due to processing error"
        }