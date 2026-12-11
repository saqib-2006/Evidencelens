import json
from io import BytesIO
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, DecodedStreamObject, NameObject

DATA = json.loads(Path(__file__).with_name("evaluation_cases.json").read_text(encoding="utf-8-sig"))

EXTERNAL_CASES = [
    ("relevant_support", "The Atlas pump operating pressure is 40 psi.",
     ["The Atlas pump operating pressure is 40 psi."], ["supported"], "supported"),
    ("wrong_number_context", "The Atlas pump operating pressure is 24 psi.",
     ["The Atlas pump has 24 valves. Its operating pressure is 40 psi."], ["supported"], "insufficient_evidence"),
    ("irrelevant_source", "The Atlas pump operates at a pressure of 40 psi.",
     ["The Boreal telescope uses a copper filter."], ["supported"], "insufficient_evidence"),
    ("direct_contradiction", "The Atlas pump operating pressure is 40 psi.",
     ["The Atlas pump operating pressure is 30 psi."], ["contradicted"], "contradicted"),
    ("conflicting_sources", "The Atlas pump operating pressure is 40 psi.",
     ["The Atlas pump operating pressure is 40 psi.", "The Atlas pump operating pressure is 30 psi."],
     ["supported", "contradicted"], "insufficient_evidence"),
    ("no_external_evidence", "The Atlas pump operating pressure is 40 psi.", [], [], "insufficient_evidence"),
]


def make_pdf(pages):
    writer = PdfWriter()
    for text in pages:
        page = writer.add_blank_page(width=700, height=400)
        font = DictionaryObject({
            NameObject("/Type"): NameObject("/Font"),
            NameObject("/Subtype"): NameObject("/Type1"),
            NameObject("/BaseFont"): NameObject("/Helvetica"),
        })
        page[NameObject("/Resources")] = DictionaryObject({
            NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
        })
        text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        content = DecodedStreamObject()
        content.set_data(f"BT /F1 10 Tf 20 350 Td ({text}) Tj ET".encode("ascii"))
        page.replace_contents(content)
    result = BytesIO()
    writer.write(result)
    return result.getvalue()


def mock_answer(claims, review_supported=True):
    async def post(*_args, **kwargs):
        properties = kwargs["json"]["format"]["properties"]
        if "claims" in properties:
            return model_response({"claims": claims})
        return model_response({"rationale": "Controlled review result.", "supported_and_responsive": review_supported})

    client = AsyncMock()
    client.__aenter__.return_value.post.side_effect = post
    return patch("main.httpx.AsyncClient", return_value=client)


def model_response(value):
    return httpx.Response(
        200, request=httpx.Request("POST", "http://localhost:11434/api/generate"),
        json={"response": json.dumps(value)},
    )
